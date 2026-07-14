"""
1on1ポケット - Pydantic Schemas
"""
from app.schemas.boss import BossCreate, BossResponse, BossUpdate
from app.schemas.company import (
    CompanyCreate,
    CompanyListResponse,
    CompanyResponse,
    CompanyUpdate,
)
from app.schemas.condition import (
    ConditionCreate,
    ConditionListResponse,
    ConditionResponse,
    ConditionSummary,
    EmployeeCondition,
)
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeListResponse,
    EmployeeResponse,
    EmployeeUpdate,
)
from app.schemas.one_on_one import (
    AIQuestionRequest,
    AIQuestionResponse,
    OneOnOneCreate,
    OneOnOneListResponse,
    OneOnOneResponse,
    OneOnOneUpdate,
)
from app.schemas.subscription import SubscriptionResponse, SubscriptionUpdate
from app.schemas.system_admin import (
    SystemAdminCreate,
    SystemAdminResponse,
)

__all__ = [
    # Company
    "CompanyCreate",
    "CompanyUpdate",
    "CompanyResponse",
    "CompanyListResponse",
    # Subscription
    "SubscriptionUpdate",
    "SubscriptionResponse",
    # SystemAdmin
    "SystemAdminCreate",
    "SystemAdminResponse",
    # Boss
    "BossCreate",
    "BossUpdate",
    "BossResponse",
    # Employee
    "EmployeeCreate",
    "EmployeeUpdate",
    "EmployeeResponse",
    "EmployeeListResponse",
    # Condition
    "ConditionCreate",
    "ConditionResponse",
    "ConditionListResponse",
    "ConditionSummary",
    "EmployeeCondition",
    # OneOnOne
    "OneOnOneCreate",
    "OneOnOneUpdate",
    "OneOnOneResponse",
    "OneOnOneListResponse",
    "AIQuestionRequest",
    "AIQuestionResponse",
]
