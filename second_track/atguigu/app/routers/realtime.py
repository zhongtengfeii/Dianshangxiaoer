import asyncio

from fastapi import APIRouter,WebSocket

from atguigu.app.services.auth import decode_access_token
from atguigu.infrastructure.redis_client import redis_client

router = APIRouter(prefix="/api/v1", tags=["实时事件路由，充当Redis的订阅者"])


@router.websocket("/realtime")
async def realtime_endpoint(ws:WebSocket):
    await ws.accept()
    user_info = await ws.receive_json()
    access_token = user_info["token"]
    current_user = decode_access_token(access_token)
    target_channel = current_user.user_id if current_user.user_id == "user" else "staff"
    await ws.send_json({"event_type":"connected"})

    async with redis_client.pubsub() as pubsub:
        await pubsub.subscribe(target_channel)

        async def forward_event():
            async for message in pubsub.listen():
                if message['type'] == "message":
                    data = message['data']
                    print(f"消息内容:{data}")
                    await ws.send_text(data)

        async def disconnected():
            while True:
                await ws.receive_text()

        tasks = [asyncio.create_task(forward_event()),
                 asyncio.create_task(disconnected())]
        done, pending = await asyncio.wait(*tasks, return_when=asyncio.FIRST_COMPLETED)

        for pd in pending:
            pd.cancel()

        await asyncio.gather(*tasks, return_exceptions=True)
