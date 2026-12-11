"""Repositories for users, suppliers, warehouses and parts."""

from collections.abc import Sequence

from sqlalchemy import Select, asc, desc, func, or_, select

from app.models import Part, ServiceOrderItem, Stock, StockMovement, Supplier, User, Warehouse
from app.models.enums import PartCategory
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_email(self, email: str) -> User | None:
        return self.get_by(email=email.lower())


class SupplierRepository(BaseRepository[Supplier]):
    model = Supplier

    def list_page(
        self, limit: int, offset: int, q: str | None = None
    ) -> tuple[Sequence[Supplier], int]:
        stmt = select(Supplier).order_by(Supplier.name)
        if q:
            stmt = stmt.where(Supplier.name.ilike(f"%{q}%"))
        return self.paginate(stmt, limit, offset)

    def has_parts(self, supplier_id: int) -> bool:
        return (
            self.db.scalar(select(func.count(Part.id)).where(Part.supplier_id == supplier_id)) > 0
        )


class WarehouseRepository(BaseRepository[Warehouse]):
    model = Warehouse

    def list_page(self, limit: int, offset: int) -> tuple[Sequence[Warehouse], int]:
        return self.paginate(select(Warehouse).order_by(Warehouse.code), limit, offset)

    def has_stock_history(self, warehouse_id: int) -> bool:
        stmt = select(func.count(StockMovement.id)).where(
            StockMovement.warehouse_id == warehouse_id
        )
        return self.db.scalar(stmt) > 0


# Allowed values for ?sort= on GET /parts. A leading "-" means descending.
PART_SORT_FIELDS = {
    "name": Part.name,
    "part_number": Part.part_number,
    "unit_price": Part.unit_price,
    "created_at": Part.created_at,
}


class PartRepository(BaseRepository[Part]):
    model = Part

    def list_page(
        self,
        limit: int,
        offset: int,
        q: str | None = None,
        category: PartCategory | None = None,
        supplier_id: int | None = None,
        sort: str = "name",
    ) -> tuple[Sequence[Part], int]:
        stmt: Select = select(Part)
        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(or_(Part.name.ilike(pattern), Part.part_number.ilike(pattern)))
        if category:
            stmt = stmt.where(Part.category == category)
        if supplier_id:
            stmt = stmt.where(Part.supplier_id == supplier_id)

        direction = desc if sort.startswith("-") else asc
        column = PART_SORT_FIELDS[sort.lstrip("-")]
        stmt = stmt.order_by(direction(column), Part.id)
        return self.paginate(stmt, limit, offset)

    def stock_by_warehouse(self, part_id: int) -> list[tuple[int, str, int]]:
        """(warehouse_id, warehouse_code, quantity) for every warehouse that holds the part."""
        stmt = (
            select(Warehouse.id, Warehouse.code, Stock.quantity)
            .join(Stock, Stock.warehouse_id == Warehouse.id)
            .where(Stock.part_id == part_id)
            .order_by(Warehouse.code)
        )
        return [tuple(row) for row in self.db.execute(stmt).all()]

    def is_in_use(self, part_id: int) -> bool:
        """True if the part has stock history or appears on a service order."""
        movements = self.db.scalar(
            select(func.count(StockMovement.id)).where(StockMovement.part_id == part_id)
        )
        order_items = self.db.scalar(
            select(func.count(ServiceOrderItem.id)).where(ServiceOrderItem.part_id == part_id)
        )
        return (movements or 0) + (order_items or 0) > 0
