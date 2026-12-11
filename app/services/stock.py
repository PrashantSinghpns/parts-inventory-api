"""Stock rules: stock never goes negative, and every change writes an audit movement.

Each public method is one database transaction. The stock row is locked with
SELECT ... FOR UPDATE first, so two requests can't both take the last unit.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import InsufficientStockError
from app.models import StockMovement, User
from app.models.enums import MovementType
from app.repositories.stock import MovementRepository, StockRepository
from app.schemas.stock import StockAdjust, StockChange, StockLevel, StockTransfer
from app.services.base import transaction
from app.services.catalog import PartService, WarehouseService


class StockService:
    def __init__(self, db: Session):
        self.db = db
        self.stock = StockRepository(db)
        self.movements = MovementRepository(db)
        self.parts = PartService(db)
        self.warehouses = WarehouseService(db)

    # ---------- building block (no commit) ----------

    def apply_change(
        self,
        part_id: int,
        warehouse_id: int,
        delta: int,
        movement_type: MovementType,
        reference: str | None,
        user: User | None,
    ) -> StockLevel:
        """Change stock by `delta` and record it. Must run inside a transaction."""
        row = self.stock.get_for_update(part_id, warehouse_id)
        if row.quantity + delta < 0:
            raise InsufficientStockError(
                f"Not enough stock for part {part_id} in warehouse {warehouse_id}: "
                f"available {row.quantity}, requested {-delta}"
            )
        row.quantity += delta
        self.movements.add(
            StockMovement(
                part_id=part_id,
                warehouse_id=warehouse_id,
                movement_type=movement_type,
                quantity=delta,
                reference=reference,
                user_id=user.id if user else None,
            )
        )
        return StockLevel(part_id=part_id, warehouse_id=warehouse_id, quantity=row.quantity)

    def _check_exists(self, part_id: int, *warehouse_ids: int) -> None:
        self.parts.get(part_id)
        for warehouse_id in warehouse_ids:
            self.warehouses.get(warehouse_id)

    # ---------- public operations (one transaction each) ----------

    def stock_in(self, data: StockChange, user: User) -> StockLevel:
        self._check_exists(data.part_id, data.warehouse_id)
        with transaction(self.db):
            return self.apply_change(
                data.part_id,
                data.warehouse_id,
                data.quantity,
                MovementType.IN,
                data.reference,
                user,
            )

    def stock_out(self, data: StockChange, user: User) -> StockLevel:
        self._check_exists(data.part_id, data.warehouse_id)
        with transaction(self.db):
            return self.apply_change(
                data.part_id,
                data.warehouse_id,
                -data.quantity,
                MovementType.OUT,
                data.reference,
                user,
            )

    def transfer(self, data: StockTransfer, user: User) -> list[StockLevel]:
        self._check_exists(data.part_id, data.from_warehouse_id, data.to_warehouse_id)
        reference = data.reference or f"TRANSFER {data.from_warehouse_id}->{data.to_warehouse_id}"
        # Lock both rows in a fixed order (lowest warehouse id first). Two opposite
        # transfers then can't each hold one lock and wait for the other (deadlock).
        first, second = sorted([data.from_warehouse_id, data.to_warehouse_id])
        with transaction(self.db):
            self.stock.get_for_update(data.part_id, first)
            self.stock.get_for_update(data.part_id, second)
            source = self.apply_change(
                data.part_id,
                data.from_warehouse_id,
                -data.quantity,
                MovementType.TRANSFER_OUT,
                reference,
                user,
            )
            target = self.apply_change(
                data.part_id,
                data.to_warehouse_id,
                data.quantity,
                MovementType.TRANSFER_IN,
                reference,
                user,
            )
        return [source, target]

    def adjust(self, data: StockAdjust, user: User) -> StockLevel:
        self._check_exists(data.part_id, data.warehouse_id)
        with transaction(self.db):
            return self.apply_change(
                data.part_id,
                data.warehouse_id,
                data.quantity_change,
                MovementType.ADJUST,
                data.reason,
                user,
            )

    def list_movements(self, limit: int, offset: int, **filters):
        return self.movements.list_page(limit, offset, **filters)
