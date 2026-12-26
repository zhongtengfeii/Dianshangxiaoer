from fastapi import APIRouter,status

from atguigu.app.depencies import StaffRoleDep, AdminRoleDep
from atguigu.app.schemas import ReplyMessageRequest
from atguigu.app.services.admin import AdminService

router = APIRouter(prefix="/api/v1", tags=["客服与服务端接口路由"])


@router.get("/handoffs")
# 查看工单
async def get_handoffs_endpoint(
        _: StaffRoleDep,
        admin_service: AdminService
):
    return await admin_service.get_handoffs()

# 查看历史
@router.get("/handoffs/{handoff_id}/messages")
async def get_handoff_messages_endpoint(handoff_id,
                                        _: StaffRoleDep,
                                        admin_service: AdminService
                                        ):
    return await admin_service.get_handoff_messages(handoff_id)

# 接单
@router.post("/handoffs/{handoff_id}/accept",status_code=status.HTTP_204_NO_CONTENT)
async def accept_handoff_endpoint(handoff_id,
                                  staff_role: StaffRoleDep,
                                  admin_service: AdminService
                                  ):
    return await admin_service.accept_handoff(handoff_id,staff_role.user_id)

# 人工回复
@router.post("/handoffs/{handoff_id}/message",status_code=status.HTTP_204_NO_CONTENT)
async def reply_messages_endpoint(handoff_id,
                                  _: StaffRoleDep,
                                  admin_service: AdminService,
                                  payload: ReplyMessageRequest
                                  ):
    return await admin_service.reply_messages(handoff_id,payload.text)

# 结束
@router.post("/handoffs/{handoff_id}/resolve",status_code=status.HTTP_204_NO_CONTENT)
async def resolve_reply_endpoint(handoff_id,
                                  _: StaffRoleDep,
                                  admin_service: AdminService,
                                  ):
    return await admin_service.resolve_reply(handoff_id)
# 查询运营指标
@router.get("/dmin/metrics")
async def get_metrics_endpoint(_: AdminRoleDep,
                                admin_service: AdminService,
                                ):
    return await admin_service.get_metrics()