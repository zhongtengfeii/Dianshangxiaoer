from typing import Annotated, Any

from fastapi import APIRouter, Depends,status

from atguigu.app.depencies import get_chat_service, ChatServiceDep, AsyncSessionDep, UserRoleDep
from atguigu.app.schemas import ChatMessageRequest
from atguigu.app.services.chat import ChatService

# prefix用于给下面的所有路由添加一个前提
router = APIRouter(prefix="/api/v1", tags=["用于对话聊天及历史信息的路由"])


# 业务逻辑不能写在路由层
# todo 路由层，1.接客户端发送的数据，2.调用逻辑处理，3.将处理后的结果返固给客户端

# todo status_code 表示返回该状态码，该路由只需要接收东西，不需要返回值，因为后续的回答由实时推送链路送到前端
@router.post("/chat/messages",status_code=status.HTTP_204_NO_CONTENT)
# 路由层函数定义采用名字加endpoint来取名

 # 第一版 依赖注入 我们想要数据类型和Depends同时有，Depends(函数对象)
 # 第二版 依赖注入 通过 Annotated 打包，Annotated[数据类型,变量的元数据，可以是调用后的结果]
 # 第三版 将Annotated搬到depencise中


# chat_service 在进入路由逻辑之前就需要获取到值，才能给后面的使用
# 这样使用会让Fastapi在进入路由逻辑前就帮你调到函数获取到值了
# 在这里Fastapi会将前端给过来的json序列化给我们转换成数据模型对象
async def chat_endpoint(
        # 第一版
        # chat_service:ChatService=Depends(get_chat_service)
        # 第二版
        # chat_service: Annotated[ChatService,Depends(get_chat_service)]
        # 第三版
        chat_service: ChatServiceDep,
        user_role_info: UserRoleDep, # 用于校验令牌、
        payload: ChatMessageRequest,
        # session:AsyncSessionDep,
):
    # todo 1.接收客户端的数据

    # todo 2.调用service组件进行逻辑处理

    # 第一版：通过类实例化对象，再通过对象.方法获取结果
    # chat_service = ChatService()
    # processed_result = chat_service.process_chat()
    # 第二版：定义实例化方法，放入depencies中，用于统一管理
    # chat_service = get_chat_service()
    # processed_result = chat_service.process_chat()

    # 第三版：前两个都是我们自己调用，我们希望程序自己调用返回给我们结果即可
    # 此时，采用依赖注入Depends
    # processed_result = await chat_service.process_chat(user_role_info.user_id,payload)
    await chat_service.process_chat(user_role_info.user_id, payload)

    # todo 3.返回给客户端需要的数据
    # 该路由不需要返回值，因为后续的回答由实时推送链路送到前端
    # return processed_result

# 该接口不需要接东西，只需要返回东西即可
@router.get("/chat/history")
# 返回一个字典对象，fastapi会将字典对象转换成json格式字符串再返回给前端
# 对象是服务器内部的，对象是不能传输的给前端的，但可以传输对象里面的字符串，所以要序列化/反序列化得到字符串
# 文件里发东西和写东西都不能用对象
# _: UserRoleDep 这里的下划线是因为我不会用到user_role_info里面的信息，而下划线表示数据不使用，但校验依旧执行
async def get_chat_history_endpoint(chat_service: ChatServiceDep, user_role_info: UserRoleDep)->dict[str,Any]:
    return await chat_service.get_chat_history(user_role_info.user_id)

