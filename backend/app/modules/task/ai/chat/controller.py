"""AI 对话路由装配入口。

原先 1191 行的 controller 按职责拆分到同目录的子路由模块，本模块只负责把子路由
挂到统一的 ``/ai/chat`` 前缀下，保持 URL、权限码与响应模型不变：

- ``chat_router``：会话、任务产物、对话（含 WebSocket）
- ``model_router``：模型配置
- ``knowledge_router``：知识库
- ``eval_router``：评测与回答反馈
- ``ops_router``：运维值班、工具与审批
- ``trace_router``：运行轨迹与记忆
"""

from fastapi import APIRouter

from app.core.router_class import OperationLogRoute

from .chat_router import router as chat_router
from .eval_router import router as eval_router
from .knowledge_router import router as knowledge_router
from .model_router import router as model_router
from .ops_router import router as ops_router
from .trace_router import router as trace_router

ChatRouter = APIRouter(route_class=OperationLogRoute, prefix="/ai/chat", tags=["任务管理 / AI"])

for _sub_router in (chat_router, model_router, knowledge_router, eval_router, ops_router, trace_router):
    ChatRouter.include_router(_sub_router)
