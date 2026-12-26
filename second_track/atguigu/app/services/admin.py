from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.enums import HandoffStatus, ConversationMode, MessageRole
from atguigu.app.models.models import Handoff, Conversation, Message
from atguigu.app.services.realtime import RealtimeService
from atguigu.common.utils import get_uid, get_utcnow


class AdminService:

    def __init__(self, session: AsyncSession):
        self._session = session
        self._realtime_server = RealtimeService(session)

    # 创建工单
    def create_handoff(self, conversation: Conversation, summary: str):
        handoff = Handoff(
            conversation_id=conversation.id,
            user_id=conversation.user_id,
            summary=summary,
            status=HandoffStatus.WAITING
        )

        self._session.add(handoff)

    # 获取满足条件的工单
    async def get_handoffs(self):
        stmt = select(Handoff).where(
            Handoff.status.in_([HandoffStatus.WAITING, HandoffStatus.ACTIVE])
        ).order_by(Handoff.created_at)
        handoffs = (await self._session.scalars(stmt)).all()
        return list(handoffs)

    # 获取工单历史记录
    async def get_handoff_messages(self, handoff_id):
        stmt = select(Message).join(Handoff, Handoff.conversation_id == Message.conversation_id).where(
            Handoff.id == handoff_id
        ).order_by(Handoff.created_at)
        messages = (await self._session.scalars(stmt)).all()
        return {"messages": messages}

    # 获取接单，判断是否有人接单
    async def accept_handoff(self, handoff_id, staff_id):
        handoff, conversation = await self._get_handoff_and_conversation(handoff_id)
        if handoff.status == HandoffStatus.ACTIVE:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT)
        handoff.status = HandoffStatus.ACTIVE
        conversation.mode = ConversationMode.HUMAN
        handoff.staff_id = staff_id
        self._save_human_reply(conversation,reply_content=f"人工客服{staff_id}已接入")
        await self._session.commit()

    # 获取工单和会话
    async def _get_handoff_and_conversation(self, handoff_id):
        handoff = await self._session.scalar( select(Handoff).where(Handoff.id == handoff_id))
        if handoff is None:
            return None,None
        conversation = await self._session.scalar(
            select(Conversation).where(Conversation.id == handoff.conversation_id))
        return handoff, conversation

    # 保存到message表和实时事件表
    def _save_human_reply(self,conversation,reply_content):
        message = Message(
            message_id=get_uid("msg"),
            conversation_id=conversation.id,
            role=MessageRole.HUMAN,
            message_type="text",
            content={"text":reply_content}
        )
        self._session.add(message)
        conversation.last_active_at=get_utcnow()
        self._realtime_server.add_event(message,conversation,notify_user=True)

    # 获取人工回复消息并存入表中
    async def reply_messages(self, handoff_id, reply_ccontent):
        _,conversation = await self._get_handoff_and_conversation(handoff_id)
        self._save_human_reply(conversation,reply_ccontent)
        await self._session.commit()

    # 结束人工服务
    async def resolve_reply(self, handoff_id):
        handoff, conversation = await self._get_handoff_and_conversation(handoff_id)
        handoff.status = HandoffStatus.RESOLVED
        conversation.mode = ConversationMode.AI
        self._save_human_reply(conversation,reply_content="人工客服已结束服务，后续将由 AI 客服继续为您服务")
        await self._session.commit()
    # 获取数据
    async def get_metrics(self):
        return {
            "conversations": await self._get_count(Conversation.id),
            "handoffs": await self._get_count(Handoff.id),
            "queued":await  self._get_count(Conversation.id, Conversation.mode == ConversationMode.QUEUED),
            "human": await self._get_count(Conversation.id, Conversation.mode == ConversationMode.HUMAN)
        }
    # 获取满足条件的会话和工单数量
    async def _get_count(self, col, *condition_expr):
        return await self._session.scalar(select(func.count(col)).where(*condition_expr))


