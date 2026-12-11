"""Schemas for suppliers, warehouses and parts."""

from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import PartCategory
from app.schemas.common import ORMModel

# ---------- Suppliers ----------


class SupplierBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, max_length=60)


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, max_length=60)


class SupplierRead(ORMModel, SupplierBase):
    id: int


# ---------- Warehouses ----------


class WarehouseBase(BaseModel):
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$", examples=["PUN-01"])
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=60)


class WarehouseCreate(WarehouseBase):
    pass


class WarehouseUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=20, pattern=r"^[A-Z0-9-]+$")
    name: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=60)


class WarehouseRead(ORMModel, WarehouseBase):
    id: int


# ---------- Parts ----------


class PartBase(BaseModel):
    part_number: str = Field(min_length=3, max_length=40, examples=["11-42-7-953-129"])
    name: str = Field(min_length=2, max_length=160, examples=["Oil filter element"])
    category: PartCategory
    unit_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2, examples=["1450.00"])
    reorder_level: int = Field(default=10, ge=0)
    supplier_id: int


class PartCreate(PartBase):
    pass


class PartUpdate(BaseModel):
    part_number: str | None = Field(default=None, min_length=3, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=160)
    category: PartCategory | None = None
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    reorder_level: int | None = Field(default=None, ge=0)
    supplier_id: int | None = None


class PartRead(ORMModel, PartBase):
    id: int


class WarehouseStock(BaseModel):
    warehouse_id: int
    warehouse_code: str
    quantity: int


class PartDetail(PartRead):
    supplier_name: str
    total_quantity: int
    stock: list[WarehouseStock]
