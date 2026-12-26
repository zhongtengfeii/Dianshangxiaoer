from datetime import timedelta
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.enums import MessageRole, ConversationMode, TurnStatus
from atguigu.app.models.models import Message, Conversation, ConversationTurn
from atguigu.app.schemas import ChatMessageRequest
from atguigu.app.services.admin import AdminService
from atguigu.app.services.realtime import RealtimeService
from atguigu.common.settings import get_settings
from atguigu.common.utils import get_utcnow, get_uid

"""
这两个接口谁先调用
history先调用，因为打开界面就需要把历史记录进行展示
message只有当我们发送消息的时候才会调用
此时就有一个问题，他们都使用了_get_create_conversation方法，但还没有传入任何消息时
history先创建会话，而当message调用接口时，我能够直接拿取会话不就行了，为什么还要用_get_create_conversation方法呢
因为history创建的会话可能会过期，此时message就拿不到会话了从而导致错误，因此在这使用_get_create_conversation方法是为了让会话过期后
我自己也能创建一个会话
"""


class ChatService:

    def __init__(self, session: AsyncSession):
        self._session = session
        self._settings = get_settings()
        self.realtime_service = RealtimeService(session)
        self.admin_service = AdminService(session)

    # 返回用户全量的历史消息及回复当前的会话模式
    async def get_chat_history(self, user_id: str) -> dict[str, Any]:
        """
        返回用户全量的历史消息及回复当前的会话模式
        {
        "conversation_id": str    当前用户活跃的会话id
        "conversation_mode": str   当前用户活跃会话的模式
        "messages": []  当前用户所有会话下消息，返回用户全量的历史消息
        }
        """
        # 1、查询当前user_id下的会话id，我们要判断该user_id中还有无活跃的会话
        # 当前只有user_id,因此我们需要通过user去conversation表中通过user找到会话id
        # 然后再通过会话id去message表中找message_id
        stmt = select(Message).join(Conversation, Message.conversation_id == Conversation.id).where(
            Conversation.user_id == user_id
        ).order_by(Message.id)
        # Message.id.desc()表示降序，而id越大表示内容越新,.asc()表示从小到大，升序
        # 2、运行（当前用户所有消息）
        messages = (await self._session.scalars(stmt)).all()
        # 3、返回有效会话
        current_conversation = await self._get_create_conversation(user_id)
        # 调用该方法时，可能会创建新的会话，虽然返回了过来，但数据库中是没有的，因此需要提交一次
        await self._session.commit()

        # 4、返回
        # 返回的是固定模式，不能改动
        # 为什么要有两个conversation_id，内层的messages中的conversation_id是得到的消息
        # 此时会话可能是关闭的，但外层的conversation_id一定是活跃的id
        # 外层的conversation_id用于前端返回的当前历史，
        # 我们将message的conversation_id与外层的conversation_id比较，如果一致则为当前历史，不一致则为历史消息
        # 因此可以通过conversation_id将当前消息返回给用户看到
        return {
            "conversation_id": current_conversation.id,
            "conversation_mode": current_conversation.mode,
            "messages": [
                {
                    "conversation_id": message.conversation_id,  #
                    "role": message.role,
                    "content": message.content,
                }
                for message in messages
            ],
        }

    # 处理对话聊天的逻辑（写入数据到对应的表中，无需返回值）
    async def process_chat(self, user_id: str, payload: ChatMessageRequest):
        """
        处理对话聊天的逻辑（写入数据到对应的表中，无需返回值）
        """
        # 1、消息去重,看message表中是否有相同的message_id
        # 定义sql语句
        stmt = select(Message).where(Message.message_id == payload.message_id)
        # 执行sql语句
        message = await self._session.scalar(stmt)
        # 判断该条消息是否存在该条信息
        if message:
            return
        # 2、获取有需要的会话
        # 通过user_id去表中查找conversation_id
        conversation = await self._get_create_conversation(user_id)
        # 3、存储用户角色的消息
        # 构建实例对象
        message = Message(
            message_id=payload.message_id,
            conversation_id=conversation.id,
            role=MessageRole.USER,
            message_type=payload.type,
            content=payload.content,
        )
        # 添加
        self._session.add(message)
        # 修改当前会话有效时间
        conversation.last_active_at = get_utcnow()
        # 4、消息根据会话模式分流
        if conversation.mode == ConversationMode.AI:
            # 交给agent处理
            """
            此时我们不把消息在此处交给agent去处理，因为交给agent后，输入、分析、输出都需要时间，而此时用户只能等着啥都不能操作
            因此我们要采用返回一个结果给用户，后面agent运行完在返给用户
            """
            # 向轮次表中出入轮次状态为初始collecting的轮次记录
            await self._create_turn(conversation)
        else:
            # 交给人工处理,mode为QUEUED/HUMAN，不可能为CLOSED，因为此时是一个有效会话
            # 向realtime_events插入一条事件
            self.realtime_service.add_event(message, conversation, notify_staff=True)
        # 5、统一提交
        # 同一个session，同一个连接，则当会话成功而消息失败时，会话并不会被提交，只有当两者都成功时，才会被提交到数据库中
        await self._session.commit()

    # 返回当前有效的会话(校验会话是否有效，若有效则返回，若无效则创建新的会话)
    async def _get_create_conversation(self, user_id: str) -> Conversation:
        """
        返回当前有效的会话(校验会话是否有效，若有效则返回，若无效则创建新的会话)
        """
        # 1、查询当前用户有效会话
        # sql语句
        stmt = select(Conversation).where(
            Conversation.user_id == user_id,
            Conversation.mode != ConversationMode.CLOSED
        )
        # 运行语句
        # conversation仅用于记录user_id状态，此时user_id的状态只能存在一种，比如ai回复就不可能是人工
        # 因此取到的数据只能是一条或者没有
        conversation = await self._session.scalar(stmt)
        # 2、判断是否查询到有信息
        if conversation:
            # 此时get_utcnow() - conversation.last_active_at 为一个时间对象
            # 而get_settings().conversation_idle_timeout_minutes是一个字符串
            # 因此我们将字符串转换为时间对象去比较 timedelta()函数进行转换
            timeout = timedelta(minutes=self._settings.conversation_idle_timeout_minutes)
            # 判断当前会话是否失效，模式为ai，会话时间超过30min
            if conversation.mode == ConversationMode.AI and get_utcnow() - conversation.last_active_at > timeout:
                # 将该会话修改为closed模式
                conversation.mode = ConversationMode.CLOSED
                # 关闭后新建会话
                # conversation = Conversation(user_id=user_id, mode=ConversationMode.AI)
            else:
                return conversation

        # 此时逻辑为，当有消息且信息判断为ai且超时，则改为closed，并退出if，然后创建新会话
        # 当无消息，直接创建会话
        conversation = Conversation(id=get_uid("conv"), user_id=user_id, mode=ConversationMode.AI)

        # 3、将此时新创建的会话加入内存中，但没有提交到数据库中
        self._session.add(conversation)

        # 4、返回conversation
        return conversation

    # 创建会话轮次（复用或者创建）
    async def _create_turn(self, conversation: Conversation):
        """
        创建会话轮次（复用或者创建）
        """
        # 1、 查询表中是否有轮次
        # sql语句查询
        stmt = select(ConversationTurn).where(
            ConversationTurn.conversation_id == conversation.id,
            ConversationTurn.status == TurnStatus.COLLECTING,
        )
        # 运行
        turn = await self._session.scalar(stmt)
        # 2、不存在初始状态轮次
        if turn is None:
            # 此时创建新的轮次
            turn = ConversationTurn(
                conversation_id=conversation.id,
                status=TurnStatus.COLLECTING,
                collect_until=get_utcnow() + timedelta(milliseconds=self._settings.message_merge_delay_ms)
            )
            self._session.add(turn)
        return turn

    # 获取轮次信息,并且构建载荷数据
    # 返回值：1. 领取到的轮次，2.构建二阶段调用ai-service需要的载荷数据 3. 返回user_id
    async def claim_turn_build_payload(self):
        # 获取轮次
        stmt = select(ConversationTurn).where(
            ConversationTurn.status == TurnStatus.COLLECTING,
            ConversationTurn.collect_until <= get_utcnow()
        ).order_by(ConversationTurn.created_at)
        claimed_turn = await self._session.scalar(stmt)
        if claimed_turn is None:
            return None
        # 变更
        conversation = await self._session.scalar(
            select(Conversation).where(Conversation.id == claimed_turn.conversation_id))

        claimed_turn.status = TurnStatus.RUNNING
        claimed_turn.attempts += 1
        claimed_turn.snapshot_message_id = await self._get_latest_user_message_id(str(conversation.id))

        # 消息切分
        payload = await self._build_request_payload(claimed_turn, str(conversation.id))

        # 提交
        await self._session.commit()

        return claimed_turn, payload, str(conversation.user_id)

    # 结算轮次，并将消息保存到消息表和实时事件中
    async def finish_turn(self, claimed_turn, ai_result, error):
        stmt = select(Conversation).where(
            Conversation.id == claimed_turn.conversation_id,
        )
        conversation = await self._session.scalar(stmt)
        # 判断是否插话
        if claimed_turn.snapshot_message_id != await self._get_latest_user_message_id(claimed_turn.conversation_id):
            # 表示该轮次作废
            claimed_turn.status = TurnStatus.SUPERSEDED
            await self._session.commit()
            return
        # 判断是否异常
        if error is not None:
            if claimed_turn.attempts >= get_settings().ai_worker_max_attempts:
                self.admin_service.create_handoff(conversation, summary="AI 服务多次调用异常，系统自动降级转接人工客服")
                conversation.mode = ConversationMode.QUEUED
                self._save_ai_reply({"text": "当前智能助手正忙，已自动为您转接人工客服处理，请稍候"}, conversation)
            else:
                claimed_turn.status = TurnStatus.COLLECTING
                claimed_turn.collect_until = get_utcnow() + timedelta(
                    seconds=get_settings().ai_worker_retry_delay_seconds)
            await self._session.commit()
            return
        # 没有异常时，获取结果的type
        reply_type = ai_result["reply_type"]
        if reply_type == "REQUEST_HANDOFF":
            self.admin_service.create_handoff(conversation, summary=ai_result["summary"])
            conversation.mode = ConversationMode.QUEUED
        self._save_ai_reply(ai_result, conversation)
        await self._session.commit()

    # 用于获取最新一条消息的message_id
    async def _get_latest_user_message_id(self, conversation_id):
        stmt = select(func.max(Message.id)).where(
            Message.conversation_id == conversation_id,
            Message.role == MessageRole.USER,
        )
        return await self._session.scalar(stmt)

    # 用于构建消息荷载payload
    async def _build_request_payload(self,
                                     claimed_turn: ConversationTurn,
                                     conversation_id, ):
        # 获取当前消息
        # 获取当前消息的下限
        stmt = select(func.max(Message.id)).where(
            Message.conversation_id == conversation_id,
            Message.role != MessageRole.USER,
            Message.id < claimed_turn.snapshot_message_id
        )
        #
        no_user_latest_message_id = await self._session.scalar(stmt) or 0
        # 上线我们通过_get_latest_user_message_id函数获取到了
        # 获取当前轮次的所有消息
        current_turn_message_stmt = select(Message).where(
            Message.conversation_id == conversation_id,
            Message.id > no_user_latest_message_id,
            Message.id <= claimed_turn.snapshot_message_id,
        ).order_by(Message.id)
        current_turn_messages = (await self._session.scalars(current_turn_message_stmt)).all()

        # 获取历史消息
        history_messages_stmt = select(Message).where(
            Message.conversation_id == conversation_id,
            # Message.id <= no_user_latest_message_id,
            Message.id < current_turn_messages[0].id
        ).order_by(Message.id.desc()).limit(30)
        history_messages = (await self._session.scalars(history_messages_stmt)).all()

        # 返回payload格式的内容
        payload = {
            "conversation_id": conversation_id,
            "current_messages": [
                {
                    "type": current_turn_message.message_type,
                    "content": current_turn_message.content,
                }
                for current_turn_message in current_turn_messages
            ],
            "history_messages": [
                {
                    "type": history_message.message_type,
                    "role": history_message.role,
                    "content": history_message.content
                }
                for history_message in history_messages
            ]
        }
        return payload

    # 将得到的消息存储到消息表和实时事件表中
    def _save_ai_reply(self, ai_result, conversation):
        message = Message(
            message_id=get_uid("msg"),
            conversation_id=conversation.id,
            role=MessageRole.AI,
            message_type="text",
            content=ai_result
        )
        self._session.add(message)
        conversation.last_active_at = get_utcnow()
        self.realtime_service.add_event(
            message=message,
            conversation=conversation,
            notify_user=True,
            notify_staff=conversation.mode == ConversationMode.QUEUED
        )
