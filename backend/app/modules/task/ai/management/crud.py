"""AI 智能体中心 CRUD。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_crud import CRUDBase
from app.core.base_schema import AuthSchema

from .model import AiAgentModel, AiMcpServerModel, AiSkillModel, AiTeamModel
from .schema import (
    AiAgentCreateSchema,
    AiAgentUpdateSchema,
    AiMcpCreateSchema,
    AiMcpUpdateSchema,
    AiSkillCreateSchema,
    AiSkillUpdateSchema,
    AiTeamCreateSchema,
    AiTeamUpdateSchema,
)


class AiAgentCRUD(CRUDBase[AiAgentModel, AiAgentCreateSchema, AiAgentUpdateSchema]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=AiAgentModel, auth=auth, db=db)


class AiTeamCRUD(CRUDBase[AiTeamModel, AiTeamCreateSchema, AiTeamUpdateSchema]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=AiTeamModel, auth=auth, db=db)


class AiSkillCRUD(CRUDBase[AiSkillModel, AiSkillCreateSchema, AiSkillUpdateSchema]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=AiSkillModel, auth=auth, db=db)


class AiMcpCRUD(CRUDBase[AiMcpServerModel, AiMcpCreateSchema, AiMcpUpdateSchema]):
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        super().__init__(model=AiMcpServerModel, auth=auth, db=db)
