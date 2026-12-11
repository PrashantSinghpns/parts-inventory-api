"""Unit tests: business rules tested without HTTP or a database.

The repositories are swapped for mocks, so these tests check only the service logic.
"""

from unittest.mock import MagicMock

import pytest

from app.core.exceptions import InsufficientStockError, InvalidStatusTransitionError
from app.models import ServiceOrder
from app.models.enums import MovementType, OrderStatus
from app.services.service_order import ALLOWED_TRANSITIONS, ServiceOrderService
from app.services.stock import StockService


def make_stock_service(current_quantity: int) -> StockService:
    service = StockService(db=MagicMock())
    service.stock = MagicMock()
    service.stock.get_for_update.return_value = MagicMock(quantity=current_quantity)
    service.movements = MagicMock()
    return service


def test_apply_change_adds_quantity_and_records_movement():
    service = make_stock_service(current_quantity=10)
    level = service.apply_change(1, 2, 5, MovementType.IN, "PO-1", user=None)
    assert level.quantity == 15
    movement = service.movements.add.call_args.args[0]
    assert movement.quantity == 5
    assert movement.movement_type == MovementType.IN


def test_apply_change_refuses_to_go_negative():
    service = make_stock_service(current_quantity=3)
    with pytest.raises(InsufficientStockError):
        service.apply_change(1, 2, -4, MovementType.OUT, None, user=None)
    service.movements.add.assert_not_called()


def test_finished_orders_have_no_next_status():
    assert ALLOWED_TRANSITIONS[OrderStatus.COMPLETED] == set()
    assert ALLOWED_TRANSITIONS[OrderStatus.CANCELLED] == set()


def test_change_status_rejects_invalid_jump():
    service = ServiceOrderService(db=MagicMock())
    service.repo = MagicMock()
    service.repo.get.return_value = ServiceOrder(id=1, status=OrderStatus.OPEN, items=[])
    with pytest.raises(InvalidStatusTransitionError):
        service.change_status(1, OrderStatus.COMPLETED, user=MagicMock())
