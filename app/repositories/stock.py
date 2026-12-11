"""Repositories for stock levels, movements, service orders and reports."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models import Part, ServiceOrder, Stock, StockMovement, Warehouse
from app.models.enums import MovementType, OrderStatus
from app.repositories.base import BaseRepository


class StockRepository(BaseRepository[Stock]):
    model = Stock

    def get_for_update(self, part_id: int, warehouse_id: int) -> Stock:
        """Return the stock row, locked until the transaction ends (SELECT ... FOR UPDATE).

        The row is created with quantity 0 if it doesn't exist yet. INSERT ... ON CONFLICT
        DO NOTHING makes that safe when two requests create the same row at the same time.
        """
        self.db.execute(
            insert(Stock)
            .values(part_id=part_id, warehouse_id=warehouse_id, quantity=0)
            .on_conflict_do_nothing(constraint="uq_stock_part_warehouse")
        )
        stmt = (
            select(Stock)
            .where(Stock.part_id == part_id, Stock.warehouse_id == warehouse_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalars(stmt).one()


class MovementRepository(BaseRepository[StockMovement]):
    model = StockMovement

    def list_page(
        self,
        limit: int,
        offset: int,
        part_id: int | None = None,
        warehouse_id: int | None = None,
        movement_type: MovementType | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[Sequence[StockMovement], int]:
        stmt = select(StockMovement).order_by(
            StockMovement.created_at.desc(), StockMovement.id.desc()
        )
        if part_id:
            stmt = stmt.where(StockMovement.part_id == part_id)
        if warehouse_id:
            stmt = stmt.where(StockMovement.warehouse_id == warehouse_id)
        if movement_type:
            stmt = stmt.where(StockMovement.movement_type == movement_type)
        if date_from:
            stmt = stmt.where(StockMovement.created_at >= date_from)
        if date_to:
            stmt = stmt.where(StockMovement.created_at <= date_to)
        return self.paginate(stmt, limit, offset)


class ServiceOrderRepository(BaseRepository[ServiceOrder]):
    model = ServiceOrder

    def list_page(
        self,
        limit: int,
        offset: int,
        status: OrderStatus | None = None,
        warehouse_id: int | None = None,
        vehicle_vin: str | None = None,
    ) -> tuple[Sequence[ServiceOrder], int]:
        stmt = select(ServiceOrder).order_by(ServiceOrder.created_at.desc(), ServiceOrder.id.desc())
        if status:
            stmt = stmt.where(ServiceOrder.status == status)
        if warehouse_id:
            stmt = stmt.where(ServiceOrder.warehouse_id == warehouse_id)
        if vehicle_vin:
            stmt = stmt.where(ServiceOrder.vehicle_vin == vehicle_vin.upper())
        return self.paginate(stmt, limit, offset)


class ReportRepository:
    def __init__(self, db):
        self.db = db

    def low_stock(self):
        """Parts whose total quantity across all warehouses is at or below reorder_level."""
        total_qty = func.coalesce(func.sum(Stock.quantity), 0).label("total_quantity")
        stmt = (
            select(
                Part.id,
                Part.part_number,
                Part.name,
                Part.category,
                total_qty,
                Part.reorder_level,
            )
            .outerjoin(Stock, Stock.part_id == Part.id)
            .group_by(Part.id)
            .having(func.coalesce(func.sum(Stock.quantity), 0) <= Part.reorder_level)
            .order_by((Part.reorder_level - func.coalesce(func.sum(Stock.quantity), 0)).desc())
        )
        return self.db.execute(stmt).all()

    def stock_value_by_warehouse(self):
        """Units and value (quantity x unit_price) held in each warehouse."""
        stmt = (
            select(
                Warehouse.id,
                Warehouse.code,
                Warehouse.name,
                func.count(Stock.id).filter(Stock.quantity > 0).label("distinct_parts"),
                func.coalesce(func.sum(Stock.quantity), 0).label("total_units"),
                func.coalesce(func.sum(Stock.quantity * Part.unit_price), 0).label("total_value"),
            )
            .outerjoin(Stock, Stock.warehouse_id == Warehouse.id)
            .outerjoin(Part, Part.id == Stock.part_id)
            .group_by(Warehouse.id)
            .order_by(Warehouse.code)
        )
        return self.db.execute(stmt).all()
