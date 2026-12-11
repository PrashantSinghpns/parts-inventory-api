from decimal import Decimal

from app.models import Stock, StockMovement

ORDERS = "/api/v1/service-orders"
VIN = "WBA8E9G50GNT12345"


def create_order(client, headers, part_id, warehouse_id, quantity=4):
    payload = {
        "vehicle_vin": VIN,
        "customer_name": "Rahul Sharma",
        "warehouse_id": warehouse_id,
        "items": [{"part_id": part_id, "quantity": quantity}],
    }
    return client.post(ORDERS, json=payload, headers=headers)


def set_status(client, headers, order_id, status):
    return client.patch(f"{ORDERS}/{order_id}/status", json={"status": status}, headers=headers)


def qty(db, part_id, warehouse_id):
    row = db.query(Stock).filter_by(part_id=part_id, warehouse_id=warehouse_id).one()
    db.refresh(row)
    return row.quantity


def test_create_order(client, staff_headers, stocked_part, warehouse):
    response = create_order(client, staff_headers, stocked_part.id, warehouse.id)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "open"
    assert body["order_number"].startswith("SO-")
    assert Decimal(body["total_amount"]) == Decimal("5800.00")  # 4 x 1450.00
    assert body["items"][0]["unit_price_at_order"] == "1450.00"


def test_creating_order_does_not_touch_stock(client, db, staff_headers, stocked_part, warehouse):
    create_order(client, staff_headers, stocked_part.id, warehouse.id)
    assert qty(db, stocked_part.id, warehouse.id) == 50


def test_invalid_vin_returns_422(client, staff_headers, stocked_part, warehouse):
    payload = {
        "vehicle_vin": "WBA8E9G50GNT1234O",  # contains the letter O
        "customer_name": "Test",
        "warehouse_id": warehouse.id,
        "items": [{"part_id": stocked_part.id, "quantity": 1}],
    }
    assert client.post(ORDERS, json=payload, headers=staff_headers).status_code == 422


def test_duplicate_parts_in_order_returns_422(client, staff_headers, stocked_part, warehouse):
    payload = {
        "vehicle_vin": VIN,
        "customer_name": "Test",
        "warehouse_id": warehouse.id,
        "items": [
            {"part_id": stocked_part.id, "quantity": 1},
            {"part_id": stocked_part.id, "quantity": 2},
        ],
    }
    assert client.post(ORDERS, json=payload, headers=staff_headers).status_code == 422


def test_order_with_unknown_part_returns_404(client, staff_headers, warehouse):
    assert create_order(client, staff_headers, 999_999, warehouse.id).status_code == 404


def test_start_order_issues_parts(client, db, staff_headers, stocked_part, warehouse):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    response = set_status(client, staff_headers, order["id"], "in_progress")
    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"
    assert qty(db, stocked_part.id, warehouse.id) == 46
    movement = db.query(StockMovement).one()
    assert movement.reference == order["order_number"]


def test_start_order_without_enough_stock_returns_409(
    client, db, staff_headers, stocked_part, warehouse
):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id, quantity=60).json()
    response = set_status(client, staff_headers, order["id"], "in_progress")
    assert response.status_code == 409
    # Status and stock are unchanged because the whole transaction rolled back.
    assert client.get(f"{ORDERS}/{order['id']}", headers=staff_headers).json()["status"] == "open"
    assert qty(db, stocked_part.id, warehouse.id) == 50


def test_complete_order(client, staff_headers, stocked_part, warehouse):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    set_status(client, staff_headers, order["id"], "in_progress")
    response = set_status(client, staff_headers, order["id"], "completed")
    assert response.json()["status"] == "completed"


def test_cancel_in_progress_order_returns_parts(client, db, staff_headers, stocked_part, warehouse):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    set_status(client, staff_headers, order["id"], "in_progress")
    response = set_status(client, staff_headers, order["id"], "cancelled")
    assert response.json()["status"] == "cancelled"
    assert qty(db, stocked_part.id, warehouse.id) == 50
    assert db.query(StockMovement).count() == 2  # OUT then IN


def test_cancel_open_order_does_not_move_stock(client, db, staff_headers, stocked_part, warehouse):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    set_status(client, staff_headers, order["id"], "cancelled")
    assert db.query(StockMovement).count() == 0


def test_invalid_transitions_return_400(client, staff_headers, stocked_part, warehouse):
    order = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    # open -> completed skips in_progress
    assert set_status(client, staff_headers, order["id"], "completed").status_code == 400
    set_status(client, staff_headers, order["id"], "cancelled")
    # nothing can follow cancelled
    assert set_status(client, staff_headers, order["id"], "in_progress").status_code == 400


def test_list_orders_with_filters(client, staff_headers, stocked_part, warehouse):
    first = create_order(client, staff_headers, stocked_part.id, warehouse.id).json()
    create_order(client, staff_headers, stocked_part.id, warehouse.id)
    set_status(client, staff_headers, first["id"], "in_progress")

    assert client.get(ORDERS, headers=staff_headers).json()["total"] == 2
    in_progress = client.get(ORDERS, params={"status": "in_progress"}, headers=staff_headers)
    assert in_progress.json()["total"] == 1
    by_vin = client.get(ORDERS, params={"vehicle_vin": VIN.lower()}, headers=staff_headers)
    assert by_vin.json()["total"] == 2


def test_get_missing_order_returns_404(client, staff_headers):
    assert client.get(f"{ORDERS}/999999", headers=staff_headers).status_code == 404
