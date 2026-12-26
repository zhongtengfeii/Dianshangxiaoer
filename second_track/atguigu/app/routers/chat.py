from fastapi import APIRouter, status

from atguigu.app.depencies import  ChatServiceDep, UserRoleDep
from atguigu.app.schemas import ChatMessageRequest

# prefix用于给下面的所有路由添加一个前提
router = APIRouter(prefix="/api/v1", tags=["用于对话聊天及历史信息的路由"])


# 业务逻辑不能写在路由层
@router.post("/chat/messages",status_code=status.HTTP_204_NO_CONTENT)

async def chat_endpoint(
        chat_service: ChatServiceDep,
        user_role_info: UserRoleDep, # 用于校验令牌、
        payload: ChatMessageRequest,
):

    await chat_service.process_chat(user_role_info.user_id, payload)


# 该接口不需要接东西，只需要返回东西即可
@router.get("/chat/history")
async def get_chat_history_endpoint(chat_service: ChatServiceDep, user_role_info: UserRoleDep):
    return await chat_service.get_chat_history(user_role_info.user_id)

