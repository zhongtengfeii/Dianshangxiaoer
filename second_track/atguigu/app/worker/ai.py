import asyncio
import logging

import httpx

from atguigu.app.services.auth import encode_access_token
from atguigu.app.services.chat import ChatService
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import session_factory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIWorker:

    async def start(self):
        logger.info("AI Worker已经启动")

        # 轮询判断是否有轮次
        while True:
            claimed_turn = await self._claim_process_turn()
            if not claimed_turn:
                await asyncio.sleep(get_settings().ai_worker_poll_interval_ms / 1000)

    # 获取轮次信息
    async def _claim_process_turn(self) -> bool:
        async with session_factory() as session:
            # 获取实例
            chat_service = ChatService(session)
            # 获取轮次
            claimed_turn = await chat_service.claim_turn_build_payload()
            if claimed_turn is None:
                return False

            claimed_turn, payload, user_id = claimed_turn
            # 调用ai_services
            ai_result, error = await self._call_ai_service(payload, user_id)

            await chat_service.finish_turn(claimed_turn, ai_result, error)

            return True

    # 通过user_id做认证，payload给ai_service得到ai_result,error
    async def _call_ai_service(self, payload, user_id):
        # 双重认证
        access_token = encode_access_token(user_id)
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Internal-Service-Token": get_settings.internal_service_token,
        }
        timeout = httpx.Timeout(get_settings().ai_timeout_seconds, connect=3)

        try:
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
                response = await client.post(
                    f"{get_settings().ai_service_url}/internal/v1/agent/runs",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                return response.json(), None
        except Exception as exc:
            logger.exception("会话 %s 调用 AI Service 失败: %s", payload["conversation_id"], exc)
            return None, exc
