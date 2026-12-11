"""Service orders: a workshop job that consumes parts.

Status flow:  open -> in_progress -> completed
              open / in_progress -> cancelled
Starting work issues the parts from stock; cancelling started work returns them.
"""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidStatusTransitionError, NotFoundError
from app.models import ServiceOrder, ServiceOrderItem, User
from app.models.enums import MovementType, OrderStatus
from app.repositories.stock import ServiceOrderRepository
from app.schemas.service_order import ServiceOrderCreate
from app.services.base import transaction
from app.services.catalog import PartService, WarehouseService
from app.services.stock import StockService

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.OPEN: {OrderStatus.IN_PROGRESS, OrderStatus.CANCELLED},
    OrderStatus.IN_PROGRESS: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}


def new_order_number() -> str:
    return f"SO-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:6].upper()}"


class ServiceOrderService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ServiceOrderRepository(db)
        self.parts = PartService(db)
        self.warehouses = WarehouseService(db)
        self.stock = StockService(db)

    def get(self, order_id: int) -> ServiceOrder:
        order = self.repo.get(order_id)
        if order is None:
            raise NotFoundError(f"Service order {order_id} not found")
        return order

    def list_page(self, limit: int, offset: int, **filters):
        return self.repo.list_page(limit, offset, **filters)

    def create(self, data: ServiceOrderCreate, user: User) -> ServiceOrder:
        self.warehouses.get(data.warehouse_id)
        items = [
            ServiceOrderItem(
                part_id=item.part_id,
                quantity=item.quantity,
                unit_price_at_order=self.parts.get(item.part_id).unit_price,
            )
            for item in data.items
        ]
        with transaction(self.db):
            order = self.repo.add(
                ServiceOrder(
                    order_number=new_order_number(),
                    vehicle_vin=data.vehicle_vin,
                    customer_name=data.customer_name,
                    warehouse_id=data.warehouse_id,
                    created_by=user.id,
                    status=OrderStatus.OPEN,
                    items=items,
                )
            )
        return order

    def change_status(self, order_id: int, new_status: OrderStatus, user: User) -> ServiceOrder:
        order = self.get(order_id)
        current = order.status
        if new_status not in ALLOWED_TRANSITIONS[current]:
            raise InvalidStatusTransitionError(
                f"Cannot change status from '{current}' to '{new_status}'"
            )

        with transaction(self.db):
            if new_status == OrderStatus.IN_PROGRESS:
                # Issue every part; if one is short, the whole order rolls back.
                for item in order.items:
                    self.stock.apply_change(
                        item.part_id,
                        order.warehouse_id,
                        -item.quantity,
                        MovementType.OUT,
                        order.order_number,
                        user,
                    )
            elif new_status == OrderStatus.CANCELLED and current == OrderStatus.IN_PROGRESS:
                for item in order.items:
                    self.stock.apply_change(
                        item.part_id,
                        order.warehouse_id,
                        item.quantity,
                        MovementType.IN,
                        f"{order.order_number} cancelled",
                        user,
                    )
            order.status = new_status
        return order
