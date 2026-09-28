"""Importa todos los modelos para que Flask-Migrate/Alembic vea el esquema completo."""
from app.database.models.access_token import AccessToken
from app.database.models.authorization import Authorization, AuthorizationDetail
from app.database.models.catalogues import (
    FoodType,
    MenuType,
    RequestCondition,
    RequestState,
    StaffType,
)
from app.database.models.configuration import Configuration
from app.database.models.delivery import Delivery, DeliveryDetail
from app.database.models.history import OperationHistory
from app.database.models.permission import Permission
from app.database.models.quota import Quota
from app.database.models.request import Request, RequestDetail
from app.database.models.role import Role, RolePermission
from app.database.models.sector import Sector
from app.database.models.staff import Staff
from app.database.models.user import User

__all__ = [
    "AccessToken",
    "Authorization",
    "AuthorizationDetail",
    "Configuration",
    "Delivery",
    "DeliveryDetail",
    "FoodType",
    "MenuType",
    "OperationHistory",
    "Permission",
    "Personal",
    "Quota",
    "Request",
    "RequestCondition",
    "RequestDetail",
    "RequestState",
    "Role",
    "RolePermission",
    "Sector",
    "Staff",
    "StaffType",
    "User",
]
