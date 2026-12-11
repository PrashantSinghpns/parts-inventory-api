from fastapi import APIRouter

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.schemas.report import LowStockItem, WarehouseStockValue
from app.services.report import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/low-stock", response_model=list[LowStockItem])
def low_stock(db: DbSession, _: CurrentUser):
    """Parts whose total stock across all warehouses is at or below their reorder level."""
    return ReportService(db).low_stock()


@router.get("/stock-value", response_model=list[WarehouseStockValue])
def stock_value(db: DbSession, _: AdminUser):
    """Units and total value (quantity x unit price) held in each warehouse. Admin only."""
    return ReportService(db).stock_value()
