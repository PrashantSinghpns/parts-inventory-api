"""Stock rules: quantities, transactions, transfers and the movement audit trail."""

from app.models import Stock, StockMovement

STOCK = "/api/v1/stock"


def get_qty(db, part_id, warehouse_id):
    row = db.query(Stock).filter_by(part_id=part_id, warehouse_id=warehouse_id).one_or_none()
    db.refresh(row) if row else None
    return row.quantity if row else 0


def test_stock_in_creates_row_and_movement(client, db, staff_headers, part, warehouse):
    payload = {
        "part_id": part.id,
        "warehouse_id": warehouse.id,
        "quantity": 20,
        "reference": "PO-1",
    }
    response = client.post(f"{STOCK}/in", json=payload, headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["quantity"] == 20

    movement = db.query(StockMovement).filter_by(part_id=part.id).one()
    assert movement.movement_type == "IN"
    assert movement.quantity == 20
    assert movement.reference == "PO-1"


def test_stock_in_adds_to_existing_quantity(client, staff_headers, stocked_part, warehouse):
    payload = {"part_id": stocked_part.id, "warehouse_id": warehouse.id, "quantity": 5}
    response = client.post(f"{STOCK}/in", json=payload, headers=staff_headers)
    assert response.json()["quantity"] == 55


def test_stock_out_reduces_quantity(client, staff_headers, stocked_part, warehouse):
    payload = {"part_id": stocked_part.id, "warehouse_id": warehouse.id, "quantity": 15}
    response = client.post(f"{STOCK}/out", json=payload, headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["quantity"] == 35


def test_stock_out_more_than_available_returns_409_and_changes_nothing(
    client, db, staff_headers, stocked_part, warehouse
):
    payload = {"part_id": stocked_part.id, "warehouse_id": warehouse.id, "quantity": 51}
    response = client.post(f"{STOCK}/out", json=payload, headers=staff_headers)
    assert response.status_code == 409
    assert "available 50" in response.json()["detail"]
    assert get_qty(db, stocked_part.id, warehouse.id) == 50
    assert db.query(StockMovement).count() == 0


def test_stock_out_exactly_all_units_leaves_zero(client, staff_headers, stocked_part, warehouse):
    payload = {"part_id": stocked_part.id, "warehouse_id": warehouse.id, "quantity": 50}
    assert client.post(f"{STOCK}/out", json=payload, headers=staff_headers).json()["quantity"] == 0


def test_zero_or_negative_quantity_returns_422(client, staff_headers, part, warehouse):
    for qty in (0, -5):
        payload = {"part_id": part.id, "warehouse_id": warehouse.id, "quantity": qty}
        assert client.post(f"{STOCK}/in", json=payload, headers=staff_headers).status_code == 422


def test_stock_in_unknown_part_or_warehouse_returns_404(client, staff_headers, part, warehouse):
    bad_part = {"part_id": 999_999, "warehouse_id": warehouse.id, "quantity": 1}
    bad_wh = {"part_id": part.id, "warehouse_id": 999_999, "quantity": 1}
    assert client.post(f"{STOCK}/in", json=bad_part, headers=staff_headers).status_code == 404
    assert client.post(f"{STOCK}/in", json=bad_wh, headers=staff_headers).status_code == 404


def test_transfer_moves_stock_and_writes_two_movements(
    client, db, staff_headers, stocked_part, warehouse, warehouse2
):
    payload = {
        "part_id": stocked_part.id,
        "from_warehouse_id": warehouse.id,
        "to_warehouse_id": warehouse2.id,
        "quantity": 20,
    }
    response = client.post(f"{STOCK}/transfer", json=payload, headers=staff_headers)
    assert response.status_code == 200
    assert [level["quantity"] for level in response.json()] == [30, 20]

    types = {m.movement_type for m in db.query(StockMovement).all()}
    assert types == {"TRANSFER_OUT", "TRANSFER_IN"}


def test_transfer_with_insufficient_stock_rolls_back_both_sides(
    client, db, staff_headers, stocked_part, warehouse, warehouse2
):
    payload = {
        "part_id": stocked_part.id,
        "from_warehouse_id": warehouse.id,
        "to_warehouse_id": warehouse2.id,
        "quantity": 999,
    }
    assert client.post(f"{STOCK}/transfer", json=payload, headers=staff_headers).status_code == 409
    assert get_qty(db, stocked_part.id, warehouse.id) == 50
    assert get_qty(db, stocked_part.id, warehouse2.id) == 0
    assert db.query(StockMovement).count() == 0


def test_transfer_to_same_warehouse_returns_422(client, staff_headers, stocked_part, warehouse):
    payload = {
        "part_id": stocked_part.id,
        "from_warehouse_id": warehouse.id,
        "to_warehouse_id": warehouse.id,
        "quantity": 1,
    }
    assert client.post(f"{STOCK}/transfer", json=payload, headers=staff_headers).status_code == 422


def test_adjust_up_and_down(client, staff_headers, stocked_part, warehouse):
    base = {"part_id": stocked_part.id, "warehouse_id": warehouse.id, "reason": "Cycle count"}
    down = client.post(
        f"{STOCK}/adjust", json={**base, "quantity_change": -3}, headers=staff_headers
    )
    assert down.json()["quantity"] == 47
    up = client.post(f"{STOCK}/adjust", json={**base, "quantity_change": 10}, headers=staff_headers)
    assert up.json()["quantity"] == 57


def test_adjust_cannot_go_negative(client, staff_headers, stocked_part, warehouse):
    payload = {
        "part_id": stocked_part.id,
        "warehouse_id": warehouse.id,
        "quantity_change": -60,
        "reason": "Damaged",
    }
    assert client.post(f"{STOCK}/adjust", json=payload, headers=staff_headers).status_code == 409


def test_adjust_zero_returns_422(client, staff_headers, stocked_part, warehouse):
    payload = {
        "part_id": stocked_part.id,
        "warehouse_id": warehouse.id,
        "quantity_change": 0,
        "reason": "Nothing",
    }
    assert client.post(f"{STOCK}/adjust", json=payload, headers=staff_headers).status_code == 422


def test_movements_history_filters(client, staff_headers, part, warehouse, warehouse2):
    for wh, qty in ((warehouse, 10), (warehouse2, 4)):
        client.post(
            f"{STOCK}/in",
            json={"part_id": part.id, "warehouse_id": wh.id, "quantity": qty},
            headers=staff_headers,
        )
    client.post(
        f"{STOCK}/out",
        json={"part_id": part.id, "warehouse_id": warehouse.id, "quantity": 3},
        headers=staff_headers,
    )

    all_moves = client.get(f"{STOCK}/movements", headers=staff_headers).json()
    assert all_moves["total"] == 3
    assert all_moves["items"][0]["quantity"] == -3  # newest first

    by_wh = client.get(
        f"{STOCK}/movements", params={"warehouse_id": warehouse.id}, headers=staff_headers
    ).json()
    assert by_wh["total"] == 2

    outs = client.get(
        f"{STOCK}/movements", params={"movement_type": "OUT"}, headers=staff_headers
    ).json()
    assert outs["total"] == 1

    future = client.get(
        f"{STOCK}/movements", params={"date_from": "2999-01-01T00:00:00Z"}, headers=staff_headers
    ).json()
    assert future["total"] == 0
