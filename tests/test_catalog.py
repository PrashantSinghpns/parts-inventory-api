"""CRUD tests for suppliers, warehouses and parts."""

from decimal import Decimal

from app.models import Part
from app.models.enums import PartCategory

PARTS = "/api/v1/parts"
SUPPLIERS = "/api/v1/suppliers"
WAREHOUSES = "/api/v1/warehouses"


def part_payload(supplier_id, **overrides):
    payload = {
        "part_number": "34-11-6-500-011",
        "name": "Front brake pads",
        "category": "brakes",
        "unit_price": "7800.00",
        "reorder_level": 25,
        "supplier_id": supplier_id,
    }
    payload.update(overrides)
    return payload


# ---------- suppliers ----------


def test_create_and_get_supplier(client, admin_headers):
    response = client.post(
        SUPPLIERS, json={"name": "Brembo", "country": "Italy"}, headers=admin_headers
    )
    assert response.status_code == 201
    supplier_id = response.json()["id"]

    response = client.get(f"{SUPPLIERS}/{supplier_id}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Brembo"


def test_duplicate_supplier_name_returns_409(client, admin_headers, supplier):
    response = client.post(SUPPLIERS, json={"name": "Bosch"}, headers=admin_headers)
    assert response.status_code == 409


def test_update_supplier(client, admin_headers, supplier):
    response = client.put(
        f"{SUPPLIERS}/{supplier.id}", json={"phone": "+49 711 400"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["phone"] == "+49 711 400"
    assert response.json()["name"] == "Bosch"  # untouched fields stay the same


def test_list_suppliers_with_search(client, staff_headers, supplier):
    response = client.get(SUPPLIERS, params={"q": "bos"}, headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_cannot_delete_supplier_with_parts(client, admin_headers, part):
    response = client.delete(f"{SUPPLIERS}/{part.supplier_id}", headers=admin_headers)
    assert response.status_code == 409


def test_delete_supplier_without_parts(client, admin_headers, supplier):
    assert client.delete(f"{SUPPLIERS}/{supplier.id}", headers=admin_headers).status_code == 204
    assert client.get(f"{SUPPLIERS}/{supplier.id}", headers=admin_headers).status_code == 404


def test_staff_cannot_create_supplier(client, staff_headers):
    response = client.post(SUPPLIERS, json={"name": "Mahle"}, headers=staff_headers)
    assert response.status_code == 403


# ---------- warehouses ----------


def test_create_warehouse(client, admin_headers):
    payload = {"code": "CHE-01", "name": "Chennai Port Store", "city": "Chennai"}
    response = client.post(WAREHOUSES, json=payload, headers=admin_headers)
    assert response.status_code == 201
    assert response.json()["code"] == "CHE-01"


def test_warehouse_code_must_be_uppercase(client, admin_headers):
    payload = {"code": "che-01", "name": "Chennai", "city": "Chennai"}
    assert client.post(WAREHOUSES, json=payload, headers=admin_headers).status_code == 422


def test_duplicate_warehouse_code_returns_409(client, admin_headers, warehouse):
    payload = {"code": "PUN-01", "name": "Another", "city": "Pune"}
    assert client.post(WAREHOUSES, json=payload, headers=admin_headers).status_code == 409


def test_update_and_list_warehouses(client, admin_headers, warehouse, warehouse2):
    response = client.put(
        f"{WAREHOUSES}/{warehouse.id}", json={"name": "Pune Main"}, headers=admin_headers
    )
    assert response.json()["name"] == "Pune Main"
    response = client.get(WAREHOUSES, headers=admin_headers)
    assert [w["code"] for w in response.json()["items"]] == ["NOI-01", "PUN-01"]


def test_cannot_delete_warehouse_with_stock_history(client, admin_headers, stocked_part, warehouse):
    client.post(
        "/api/v1/stock/in",
        json={"part_id": stocked_part.id, "warehouse_id": warehouse.id, "quantity": 1},
        headers=admin_headers,
    )
    assert client.delete(f"{WAREHOUSES}/{warehouse.id}", headers=admin_headers).status_code == 409


def test_delete_empty_warehouse(client, admin_headers, warehouse):
    assert client.delete(f"{WAREHOUSES}/{warehouse.id}", headers=admin_headers).status_code == 204


# ---------- parts ----------


def test_create_part(client, admin_headers, supplier):
    response = client.post(PARTS, json=part_payload(supplier.id), headers=admin_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["part_number"] == "34-11-6-500-011"
    assert Decimal(body["unit_price"]) == Decimal("7800.00")


def test_create_part_with_unknown_supplier_returns_404(client, admin_headers):
    response = client.post(PARTS, json=part_payload(999_999), headers=admin_headers)
    assert response.status_code == 404


def test_duplicate_part_number_returns_409(client, admin_headers, part):
    payload = part_payload(part.supplier_id, part_number=part.part_number)
    assert client.post(PARTS, json=payload, headers=admin_headers).status_code == 409


def test_negative_price_returns_422(client, admin_headers, supplier):
    payload = part_payload(supplier.id, unit_price="-1")
    assert client.post(PARTS, json=payload, headers=admin_headers).status_code == 422


def test_invalid_category_returns_422(client, admin_headers, supplier):
    payload = part_payload(supplier.id, category="tyres")
    assert client.post(PARTS, json=payload, headers=admin_headers).status_code == 422


def test_get_part_detail_includes_stock(client, staff_headers, stocked_part):
    response = client.get(f"{PARTS}/{stocked_part.id}", headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["supplier_name"] == "Bosch"
    assert body["total_quantity"] == 50
    assert body["stock"] == [
        {
            "warehouse_id": body["stock"][0]["warehouse_id"],
            "warehouse_code": "PUN-01",
            "quantity": 50,
        }
    ]


def test_get_missing_part_returns_404(client, staff_headers):
    assert client.get(f"{PARTS}/999999", headers=staff_headers).status_code == 404


def test_update_part(client, admin_headers, part):
    response = client.put(
        f"{PARTS}/{part.id}", json={"unit_price": "1500.50"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert Decimal(response.json()["unit_price"]) == Decimal("1500.50")


def test_update_part_to_existing_number_returns_409(client, admin_headers, db, part):
    other = Part(
        part_number="OTHER-001",
        name="Other",
        category=PartCategory.BODY,
        unit_price=Decimal("10"),
        supplier_id=part.supplier_id,
    )
    db.add(other)
    db.commit()
    response = client.put(
        f"{PARTS}/{other.id}", json={"part_number": part.part_number}, headers=admin_headers
    )
    assert response.status_code == 409


def test_delete_unused_part(client, admin_headers, part):
    assert client.delete(f"{PARTS}/{part.id}", headers=admin_headers).status_code == 204


def test_cannot_delete_part_with_stock_history(client, admin_headers, part, warehouse):
    client.post(
        "/api/v1/stock/in",
        json={"part_id": part.id, "warehouse_id": warehouse.id, "quantity": 5},
        headers=admin_headers,
    )
    assert client.delete(f"{PARTS}/{part.id}", headers=admin_headers).status_code == 409


def test_list_parts_search_filter_sort_paginate(client, admin_headers, db, supplier):
    for i, (name, category, price) in enumerate(
        [
            ("Front brake pads", PartCategory.BRAKES, "7800"),
            ("Rear brake pads", PartCategory.BRAKES, "6500"),
            ("Oil filter", PartCategory.FILTERS, "1450"),
        ]
    ):
        db.add(
            Part(
                part_number=f"TEST-{i}",
                name=name,
                category=category,
                unit_price=Decimal(price),
                supplier_id=supplier.id,
            )
        )
    db.commit()

    response = client.get(PARTS, params={"q": "brake"}, headers=admin_headers)
    assert response.json()["total"] == 2

    response = client.get(PARTS, params={"category": "filters"}, headers=admin_headers)
    assert [p["name"] for p in response.json()["items"]] == ["Oil filter"]

    response = client.get(PARTS, params={"sort": "-unit_price"}, headers=admin_headers)
    assert [p["name"] for p in response.json()["items"]][0] == "Front brake pads"

    response = client.get(PARTS, params={"limit": 2, "offset": 2}, headers=admin_headers)
    body = response.json()
    assert body["total"] == 3 and len(body["items"]) == 1


def test_invalid_sort_field_returns_422(client, admin_headers):
    response = client.get(PARTS, params={"sort": "password"}, headers=admin_headers)
    assert response.status_code == 422
