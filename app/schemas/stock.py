from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.models.enums import MovementType
from app.schemas.common import ORMModel


class StockChange(BaseModel):
    """Body for stock in and stock out."""

    part_id: int
    warehouse_id: int
    quantity: int = Field(gt=0, le=100_000)
    reference: str | None = Field(default=None, max_length=120, examples=["PO-2026-0042"])


class StockTransfer(BaseModel):
    part_id: int
    from_warehouse_id: int
    to_warehouse_id: int
    quantity: int = Field(gt=0, le=100_000)
    reference: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def warehouses_must_differ(self) -> "StockTransfer":
        if self.from_warehouse_id == self.to_warehouse_id:
            raise ValueError("from_warehouse_id and to_warehouse_id must be different")
        return self


class StockAdjust(BaseModel):
    """Correct a count mistake. `quantity_change` can be positive or negative."""

    part_id: int
    warehouse_id: int
    quantity_change: int = Field(ge=-100_000, le=100_000)
    reason: str = Field(min_length=3, max_length=120)

    @model_validator(mode="after")
    def change_not_zero(self) -> "StockAdjust":
        if self.quantity_change == 0:
            raise ValueError("quantity_change cannot be 0")
        return self


class StockLevel(BaseModel):
    part_id: int
    warehouse_id: int
    quantity: int


class MovementRead(ORMModel):
    id: int
    part_id: int
    warehouse_id: int
    movement_type: MovementType
    quantity: int
    reference: str | None
    user_id: int | None
    created_at: datetime
