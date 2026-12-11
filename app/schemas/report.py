from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import PartCategory


class LowStockItem(BaseModel):
    part_id: int
    part_number: str
    name: str
    category: PartCategory
    total_quantity: int
    reorder_level: int
    shortfall: int


class WarehouseStockValue(BaseModel):
    warehouse_id: int
    warehouse_code: str
    warehouse_name: str
    distinct_parts: int
    total_units: int
    total_value: Decimal
