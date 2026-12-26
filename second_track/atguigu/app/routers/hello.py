"""
测试路由
"""
from fastapi import APIRouter
from sqlalchemy import text

from atguigu.infrastructure.db import session_factory

router = APIRouter(tags=["测试"])
@router.get("/hello")
async def hello():
    return "Hello, World!"


@router.get("/get_db")
async def get_db():
    async with session_factory() as session:
        result = await session.execute(text("select 1"))
        print(result.scalar())