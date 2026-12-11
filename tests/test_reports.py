from decimal import Decimal

from app.models import Part, Stock
from app.models.enums import PartCategory


def test_low_stock_lists_only_parts_at_or_below_reorder_level(
    client, db, staff_headers, supplier, warehouse, warehouse2
):
    low = Part(
        part_number="LOW-1",
        name="Brake sensor",
        category=PartCategory.BRAKES,
        unit_price=Decimal("100"),
        reorder_level=10,
        supplier_id=supplier.id,
    )
    ok = Part(
        part_number="OK-1",
        name="Wiper blade",
        category=PartCategory.ELECTRICAL,
        unit_price=Decimal("100"),
        reorder_level=10,
        supplier_id=supplier.id,
    )
    none = Part(
        part_number="NONE-1",
        name="Grille",
        category=PartCategory.BODY,
        unit_price=Decimal("100"),
        reorder_level=2,
        supplier_id=supplier.id,
    )
    db.add_all([low, ok, none])
    db.commit()
    # low: 3 + 4 = 7 across two warehouses (below 10). ok: 25. none: no stock rows at all.
    db.add_all(
        [
            Stock(part_id=low.id, warehouse_id=warehouse.id, quantity=3),
            Stock(part_id=low.id, warehouse_id=warehouse2.id, quantity=4),
            Stock(part_id=ok.id, warehouse_id=warehouse.id, quantity=25),
        ]
    )
    db.commit()

    response = client.get("/api/v1/reports/low-stock", headers=staff_headers)
    assert response.status_code == 200
    rows = {r["part_number"]: r for r in response.json()}
    assert set(rows) == {"LOW-1", "NONE-1"}
    assert rows["LOW-1"]["total_quantity"] == 7
    assert rows["LOW-1"]["shortfall"] == 3
    assert rows["NONE-1"]["total_quantity"] == 0


def test_stock_value_per_warehouse(client, db, admin_headers, stocked_part, warehouse, warehouse2):
    response = client.get("/api/v1/reports/stock-value", headers=admin_headers)
    assert response.status_code == 200
    rows = {r["warehouse_code"]: r for r in response.json()}
    assert rows["PUN-01"]["total_units"] == 50
    assert Decimal(rows["PUN-01"]["total_value"]) == Decimal("72500.00")  # 50 x 1450
    assert rows["PUN-01"]["distinct_parts"] == 1
    assert rows["NOI-01"]["total_units"] == 0
    assert Decimal(rows["NOI-01"]["total_value"]) == 0


def test_stock_value_is_admin_only(client, staff_headers):
    assert client.get("/api/v1/reports/stock-value", headers=staff_headers).status_code == 403
