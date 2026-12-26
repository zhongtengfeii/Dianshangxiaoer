from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from atguigu.app.models.models import Base
from atguigu.common.event_loop import run_async
from atguigu.common.settings import get_settings

# 1、创建引擎
engine = create_async_engine(url=get_settings().database_url,echo=False)
# 2、创建session工厂
session_factory = async_sessionmaker(engine,expire_on_commit=False)
# 3、从session工厂中拿去session
async def get_async_session() -> AsyncGenerator[AsyncSession]:
    async with session_factory() as session:
        # return 当return返回给你session后，会执行后面的释放资源的代码，
        # 导致你拿到错误的session或者空session，不安全或者让业务出现问题
        # yield 会在你获取到session后，会停在这，后面的代码就不会被执行
        # 保持session不被释放
        # 只要方法中有yield，则返回值一定是生成器对象，该处为异步生成器对象
        yield session
# 4、创建表
async def init_db():
    async with  engine.begin() as con:
        await con.run_sync(Base.metadata.drop_all)
        await con.run_sync(Base.metadata.create_all)

if __name__ == '__main__':
    run_async(init_db())