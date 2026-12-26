"""
web服务器启动入口
"""
import uvicorn

from atguigu.common.event_loop import run_async
from atguigu.common.settings import get_settings

async def get_async_uvicorn():
    # 1、从uvicorn中获取server对象，server方法中才有异步方法启动uvicorn
    server = uvicorn.Server(config=uvicorn.Config(
        app="atguigu.app.app:app",
        host=get_settings().api_host,
        port=get_settings().api_port,
        loop="none" # 将默认的事件循环设置为none，一定不用用默认的，用自定义的
    ))
    # 2、异步启动uvicorn
    await server.serve()

if __name__ == '__main__':
    run_async(get_async_uvicorn())

    # uvicorn.run(app="atguigu.app.app:app",host=get_settings().api_host,port=get_settings().api_port)