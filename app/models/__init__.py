"""Import every model here so SQLAlchemy and Alembic can see all tables."""

from app.models.part import Part
from app.models.service_order import ServiceOrder, ServiceOrderItem
from app.models.stock import Stock, StockMovement
from app.models.supplier import Supplier
from app.models.user import User
from app.models.warehouse import Warehouse

__all__ = [
    "Part",
    "ServiceOrder",
    "ServiceOrderItem",
    "Stock",
    "StockMovement",
    "Supplier",
    "User",
    "Warehouse",
]
