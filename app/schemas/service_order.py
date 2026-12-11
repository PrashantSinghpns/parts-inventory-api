from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import OrderStatus
from app.schemas.common import ORMModel


class OrderItemCreate(BaseModel):
    part_id: int
    quantity: int = Field(gt=0, le=1_000)


class ServiceOrderCreate(BaseModel):
    vehicle_vin: str = Field(min_length=17, max_length=17, examples=["WBA8E9G50GNT12345"])
    customer_name: str = Field(min_length=2, max_length=120)
    warehouse_id: int
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)

    @field_validator("vehicle_vin")
    @classmethod
    def vin_format(cls, value: str) -> str:
        value = value.upper()
        # A VIN is 17 characters and never uses I, O or Q (they look like 1 and 0).
        if not value.isalnum() or any(c in value for c in "IOQ"):
            raise ValueError("VIN must be 17 letters/digits and cannot contain I, O or Q")
        return value

    @field_validator("items")
    @classmethod
    def no_duplicate_parts(cls, items: list[OrderItemCreate]) -> list[OrderItemCreate]:
        part_ids = [item.part_id for item in items]
        if len(part_ids) != len(set(part_ids)):
            raise ValueError("each part can appear only once in an order")
        return items


class StatusUpdate(BaseModel):
    status: OrderStatus


class OrderItemRead(ORMModel):
    id: int
    part_id: int
    quantity: int
    unit_price_at_order: Decimal


class ServiceOrderRead(ORMModel):
    id: int
    order_number: str
    vehicle_vin: str
    customer_name: str
    status: OrderStatus
    warehouse_id: int
    created_by: int | None
    created_at: datetime
    items: list[OrderItemRead]
    total_amount: Decimal
