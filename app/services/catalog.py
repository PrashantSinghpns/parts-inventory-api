"""Business rules for suppliers, warehouses and parts."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Part, Supplier, Warehouse
from app.repositories.catalog import PartRepository, SupplierRepository, WarehouseRepository
from app.schemas.catalog import (
    PartCreate,
    PartDetail,
    PartRead,
    PartUpdate,
    SupplierCreate,
    SupplierUpdate,
    WarehouseCreate,
    WarehouseStock,
    WarehouseUpdate,
)
from app.services.base import transaction


class SupplierService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = SupplierRepository(db)

    def get(self, supplier_id: int) -> Supplier:
        supplier = self.repo.get(supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier {supplier_id} not found")
        return supplier

    def list_page(self, limit: int, offset: int, q: str | None = None):
        return self.repo.list_page(limit, offset, q)

    def create(self, data: SupplierCreate) -> Supplier:
        if self.repo.exists(name=data.name):
            raise ConflictError(f"Supplier '{data.name}' already exists")
        with transaction(self.db):
            return self.repo.add(Supplier(**data.model_dump()))

    def update(self, supplier_id: int, data: SupplierUpdate) -> Supplier:
        supplier = self.get(supplier_id)
        changes = data.model_dump(exclude_unset=True)
        new_name = changes.get("name")
        if new_name and new_name != supplier.name and self.repo.exists(name=new_name):
            raise ConflictError(f"Supplier '{new_name}' already exists")
        with transaction(self.db):
            return self.repo.update(supplier, changes)

    def delete(self, supplier_id: int) -> None:
        supplier = self.get(supplier_id)
        if self.repo.has_parts(supplier_id):
            raise ConflictError("Supplier has parts; reassign or delete them first")
        with transaction(self.db):
            self.repo.delete(supplier)


class WarehouseService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = WarehouseRepository(db)

    def get(self, warehouse_id: int) -> Warehouse:
        warehouse = self.repo.get(warehouse_id)
        if warehouse is None:
            raise NotFoundError(f"Warehouse {warehouse_id} not found")
        return warehouse

    def list_page(self, limit: int, offset: int):
        return self.repo.list_page(limit, offset)

    def create(self, data: WarehouseCreate) -> Warehouse:
        if self.repo.exists(code=data.code):
            raise ConflictError(f"Warehouse code '{data.code}' already exists")
        with transaction(self.db):
            return self.repo.add(Warehouse(**data.model_dump()))

    def update(self, warehouse_id: int, data: WarehouseUpdate) -> Warehouse:
        warehouse = self.get(warehouse_id)
        changes = data.model_dump(exclude_unset=True)
        new_code = changes.get("code")
        if new_code and new_code != warehouse.code and self.repo.exists(code=new_code):
            raise ConflictError(f"Warehouse code '{new_code}' already exists")
        with transaction(self.db):
            return self.repo.update(warehouse, changes)

    def delete(self, warehouse_id: int) -> None:
        warehouse = self.get(warehouse_id)
        if self.repo.has_stock_history(warehouse_id):
            raise ConflictError("Warehouse has stock history and cannot be deleted")
        with transaction(self.db):
            self.repo.delete(warehouse)


class PartService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PartRepository(db)
        self.suppliers = SupplierService(db)

    def get(self, part_id: int) -> Part:
        part = self.repo.get(part_id)
        if part is None:
            raise NotFoundError(f"Part {part_id} not found")
        return part

    def get_detail(self, part_id: int) -> PartDetail:
        part = self.get(part_id)
        stock = [
            WarehouseStock(warehouse_id=wid, warehouse_code=code, quantity=qty)
            for wid, code, qty in self.repo.stock_by_warehouse(part_id)
        ]
        return PartDetail(
            **PartRead.model_validate(part).model_dump(),
            supplier_name=part.supplier.name,
            total_quantity=sum(s.quantity for s in stock),
            stock=stock,
        )

    def list_page(self, limit: int, offset: int, **filters):
        return self.repo.list_page(limit, offset, **filters)

    def create(self, data: PartCreate) -> Part:
        self.suppliers.get(data.supplier_id)  # 404 if the supplier doesn't exist
        if self.repo.exists(part_number=data.part_number):
            raise ConflictError(f"Part number '{data.part_number}' already exists")
        with transaction(self.db):
            return self.repo.add(Part(**data.model_dump()))

    def update(self, part_id: int, data: PartUpdate) -> Part:
        part = self.get(part_id)
        changes = data.model_dump(exclude_unset=True)
        if "supplier_id" in changes:
            self.suppliers.get(changes["supplier_id"])
        new_number = changes.get("part_number")
        if (
            new_number
            and new_number != part.part_number
            and self.repo.exists(part_number=new_number)
        ):
            raise ConflictError(f"Part number '{new_number}' already exists")
        with transaction(self.db):
            return self.repo.update(part, changes)

    def delete(self, part_id: int) -> None:
        part = self.get(part_id)
        if self.repo.is_in_use(part_id):
            raise ConflictError("Part has stock history or service orders and cannot be deleted")
        with transaction(self.db):
            self.repo.delete(part)
