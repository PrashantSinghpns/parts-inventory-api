from decimal import Decimal

from sqlalchemy.orm import Session

from app.repositories.stock import ReportRepository
from app.schemas.report import LowStockItem, WarehouseStockValue


class ReportService:
    def __init__(self, db: Session):
        self.repo = ReportRepository(db)

    def low_stock(self) -> list[LowStockItem]:
        return [
            LowStockItem(
                part_id=row.id,
                part_number=row.part_number,
                name=row.name,
                category=row.category,
                total_quantity=row.total_quantity,
                reorder_level=row.reorder_level,
                shortfall=row.reorder_level - row.total_quantity,
            )
            for row in self.repo.low_stock()
        ]

    def stock_value(self) -> list[WarehouseStockValue]:
        return [
            WarehouseStockValue(
                warehouse_id=row.id,
                warehouse_code=row.code,
                warehouse_name=row.name,
                distinct_parts=row.distinct_parts,
                total_units=row.total_units,
                total_value=Decimal(row.total_value).quantize(Decimal("0.01")),
            )
            for row in self.repo.stock_value_by_warehouse()
        ]
