"""
枚举
StrEnum：返回的就是str值
Enum：返回的是一个枚举对象，需要枚举对象.value获取str值
"""
from enum import StrEnum


class MessageRole(StrEnum):
    """
    消息角色枚举
    """
    AI = "AI"
    USER = "USER"
    HUMAN = "HUMAN"

class ConversationMode(StrEnum):
    """
    会话模式枚举
    """
    AI = "AI"
    QUEUED = "QUEUED"
    HUMAN = "HUMAN"
    CLOSED = "CLOSED"

class TurnStatus(StrEnum):
    """
    会话轮次状态枚举
    """
    COLLECTING = "COLLECTING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    SUPERSEDED = "SUPERSEDED"
    FAILED = "FAILED"


class HandoffStatus(StrEnum):
    """
    工单状态枚举
    """
    WAITING = "WAITING"
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"

# class Test(Enum):
#     NAME = "TOM"

# if __name__ == '__main__':
    # print(Test.NAME == "TOM")