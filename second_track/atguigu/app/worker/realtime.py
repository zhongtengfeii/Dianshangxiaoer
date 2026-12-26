import asyncio
import json
import logging
from redis import RedisError

from atguigu.app.services.realtime import RealtimeService
from atguigu.infrastructure.db import session_factory
from atguigu.infrastructure.redis_client import redis_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealtimeWorker:
    def __init__(self):
        self._session_factor = session_factory
        self._redis_client = redis_client

    async def start(self):
        while True:
            claimed_event = await self._claim_process_event()
            if not claimed_event:
                await asyncio.sleep(1)

    async def _claim_process_event(self):
        async with self._session_factor as session:
            realtime_service = RealtimeService(session)
            event = await realtime_service.claim_event()
            if event is None:
                return False
            target_channel = event.target
            target_channel_data = event.data
            try:
                await self._redis_client.publish(target_channel, json.dumps(target_channel_data, ensure_ascii=False))
            except RedisError as exc:
                logger.error(f"发布者发布事件到Redis通道失败,原因:{exc}")
                return False

            await realtime_service.mark_event(event)

            return True




