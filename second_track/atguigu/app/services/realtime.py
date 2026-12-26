from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.models import Message, Conversation, RealtimeEvent
from atguigu.common.utils import get_utcnow


class RealtimeService:

    def __init__(self,session:AsyncSession):
        self._session = session


    def add_event(self,message:Message,conversation:Conversation,*,notify_user:bool=False,notify_staff:bool=False):
        """
        通用实时事件通知方法，调用方可以在任何需要给两个端展示数据的时候调用
        """
        # 确定目标通道
        # user为Ture则往用户端进行推送数据
        # staff为Ture则往客服端进行推送数据，而我们的客服仅一个，因此直接固定
        target_channels =  []
        if notify_user:
            target_channels.append(conversation.user_id)
        if notify_staff:
            target_channels.append("staff")

        # 确定通道数据
        channel_data = {
            "conversation_mode":conversation.mode,  # 会话模式，用于用户端右上角徽章的实时变化，客服端没有
            "role":message.role,   # 头像及气泡区位置
            "content":message.content,  # 消息内容
        }
        # 插入表中

        for channel in target_channels:
            self._session.add(RealtimeEvent(target=channel,data=channel_data))

    async def claim_event(self):
        stmt = select(RealtimeEvent).where(RealtimeEvent.published_at.is_(None)).order_by(RealtimeEvent.created_at)
        return await  self._session.scalar(stmt)

    async def mark_event(self, event):
        event.published_at = get_utcnow()
        await self._session.commit()

