"""
两个工具的定义
"""
import uuid
from datetime import datetime, UTC


def get_uid(prefix:str):
    """
    生成随机id
    :param prefix: 前缀
    :return: 前缀_id->str
    """
    return f"{prefix}_{uuid.uuid4()}"


def get_utcnow():
    """
    生成当前时间
    :return: datetime
    """
    return datetime.now(tz=UTC)