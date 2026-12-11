"""Two requests try to take the last unit at the same moment: exactly one must win.

This test uses real, committed transactions on separate connections (not the rollback
fixture), because row locking only shows up between separate transactions.
"""

import threading
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import InsufficientStockError
from app.db.session import SessionLocal, engine
from app.models import Part, Stock, Supplier, User, Warehouse
from app.models.enums import PartCategory, UserRole
from app.schemas.stock import StockChange
from app.services.stock import StockService


def _setup_last_unit() -> tuple[int, int, int]:
    with Session(engine) as db:
        supplier = Supplier(name="Race Supplier")
        warehouse = Warehouse(code="RACE-01", name="Race", city="Pune")
        user = User(
            email="race@test.com", full_name="Race", hashed_password="x", role=UserRole.STAFF
        )
        db.add_all([supplier, warehouse, user])
        db.commit()
        part = Part(
            part_number="RACE-PART",
            name="Last unit",
            category=PartCategory.ENGINE,
            unit_price=Decimal("1"),
            supplier_id=supplier.id,
        )
        db.add(part)
        db.commit()
        db.add(Stock(part_id=part.id, warehouse_id=warehouse.id, quantity=1))
        db.commit()
        return part.id, warehouse.id, user.id


def _clean_up() -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE stock_movements, stock, service_order_items, service_orders, "
                "parts, suppliers, warehouses, users RESTART IDENTITY CASCADE"
            )
        )


def test_only_one_of_two_simultaneous_requests_gets_the_last_unit():
    part_id, warehouse_id, user_id = _setup_last_unit()
    barrier = threading.Barrier(2)
    results: list[str] = []

    def take_last_unit() -> None:
        db = SessionLocal()
        try:
            user = db.get(User, user_id)
            barrier.wait()  # both threads start at the same time
            StockService(db).stock_out(
                StockChange(part_id=part_id, warehouse_id=warehouse_id, quantity=1), user
            )
            results.append("ok")
        except InsufficientStockError:
            results.append("insufficient")
        finally:
            db.close()

    try:
        threads = [threading.Thread(target=take_last_unit) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert sorted(results) == ["insufficient", "ok"]
        with Session(engine) as db:
            assert db.query(Stock).filter_by(part_id=part_id).one().quantity == 0
    finally:
        _clean_up()
