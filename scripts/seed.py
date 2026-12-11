"""Fill the database with sample data: users, suppliers, warehouses, parts and opening stock.

Run after migrations:   python -m scripts.seed
Safe to run twice: it does nothing if the admin user already exists.
Part numbers and prices are made-up sample data, not real catalogue values.
"""

from decimal import Decimal

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Part, Supplier, Warehouse
from app.models.enums import MovementType, PartCategory, UserRole
from app.repositories.catalog import UserRepository
from app.schemas.user import UserCreate
from app.services.auth import AuthService
from app.services.base import transaction
from app.services.stock import StockService

SUPPLIERS = [
    ("Bosch Automotive", "orders@bosch.example.com", "Germany"),
    ("ZF Friedrichshafen", "sales@zf.example.com", "Germany"),
    ("Continental", "parts@continental.example.com", "Germany"),
    ("Brembo", "supply@brembo.example.com", "Italy"),
    ("Mahle", "orders@mahle.example.com", "Germany"),
]

WAREHOUSES = [
    ("PUN-01", "Pune Central Warehouse", "Pune"),
    ("NOI-01", "Noida Service Hub", "Noida"),
    ("CHE-01", "Chennai Port Store", "Chennai"),
]

# (part_number, name, category, unit price in INR, reorder level, supplier index)
PARTS = [
    ("11-42-7-500-001", "Oil filter element", PartCategory.FILTERS, "1450.00", 40, 4),
    ("13-71-7-500-002", "Engine air filter", PartCategory.FILTERS, "2350.00", 30, 4),
    ("64-11-9-500-003", "Cabin microfilter", PartCategory.FILTERS, "1890.00", 30, 4),
    ("13-32-7-500-004", "Fuel filter", PartCategory.FILTERS, "3200.00", 20, 0),
    ("12-12-0-500-005", "Spark plug (set of 4)", PartCategory.ENGINE, "4800.00", 25, 0),
    ("11-28-7-500-006", "Drive belt", PartCategory.ENGINE, "3650.00", 15, 2),
    ("11-51-8-500-007", "Water pump", PartCategory.ENGINE, "18500.00", 5, 4),
    ("11-53-7-500-008", "Thermostat housing", PartCategory.ENGINE, "9200.00", 8, 4),
    ("12-13-8-500-009", "Ignition coil", PartCategory.ENGINE, "6400.00", 12, 0),
    ("11-61-7-500-010", "Intake manifold gasket", PartCategory.ENGINE, "2100.00", 10, 4),
    ("34-11-6-500-011", "Front brake pads", PartCategory.BRAKES, "7800.00", 25, 3),
    ("34-21-6-500-012", "Rear brake pads", PartCategory.BRAKES, "6500.00", 25, 3),
    ("34-11-6-500-013", "Front brake disc", PartCategory.BRAKES, "14200.00", 10, 3),
    ("34-21-6-500-014", "Rear brake disc", PartCategory.BRAKES, "11800.00", 10, 3),
    ("34-35-6-500-015", "Brake wear sensor", PartCategory.BRAKES, "1650.00", 30, 2),
    ("83-13-0-500-016", "Brake fluid DOT 4 (1 L)", PartCategory.BRAKES, "1250.00", 40, 0),
    ("61-21-7-500-017", "AGM battery 70 Ah", PartCategory.ELECTRICAL, "21500.00", 6, 0),
    ("12-31-7-500-018", "Alternator", PartCategory.ELECTRICAL, "42000.00", 3, 0),
    ("12-41-8-500-019", "Starter motor", PartCategory.ELECTRICAL, "36500.00", 3, 0),
    ("63-11-7-500-020", "LED headlight module", PartCategory.ELECTRICAL, "58000.00", 2, 2),
    ("61-61-7-500-021", "Wiper blade set", PartCategory.ELECTRICAL, "3400.00", 20, 0),
    ("31-31-6-500-022", "Front shock absorber", PartCategory.SUSPENSION, "16800.00", 6, 1),
    ("33-52-6-500-023", "Rear shock absorber", PartCategory.SUSPENSION, "14900.00", 6, 1),
    ("31-12-6-500-024", "Control arm", PartCategory.SUSPENSION, "12300.00", 6, 1),
    ("31-35-6-500-025", "Stabiliser link", PartCategory.SUSPENSION, "2800.00", 15, 1),
    ("32-10-6-500-026", "Tie rod end", PartCategory.SUSPENSION, "3900.00", 12, 1),
    ("51-11-8-500-027", "Front bumper cover", PartCategory.BODY, "38500.00", 2, 2),
    ("51-16-7-500-028", "Side mirror glass", PartCategory.BODY, "5600.00", 8, 2),
    ("51-13-7-500-029", "Kidney grille", PartCategory.BODY, "9800.00", 5, 2),
    ("51-76-7-500-030", "Door trim clip set", PartCategory.BODY, "650.00", 50, 2),
]

# Opening stock per part, by warehouse index. Some parts start below reorder level
# so the low-stock report has something to show.
OPENING_STOCK = {0: 120, 1: 60, 2: 15}


def seed() -> None:
    db = SessionLocal()
    try:
        if UserRepository(db).get_by_email(settings.FIRST_ADMIN_EMAIL):
            print("Database already seeded; nothing to do.")
            return

        auth = AuthService(db)
        admin = auth.register(
            UserCreate(
                email=settings.FIRST_ADMIN_EMAIL,
                full_name="Admin User",
                password=settings.FIRST_ADMIN_PASSWORD,
                role=UserRole.ADMIN,
            )
        )
        auth.register(
            UserCreate(
                email="staff@example.com",
                full_name="Staff User",
                password="Staff@12345",
                role=UserRole.STAFF,
            )
        )

        with transaction(db):
            suppliers = [
                Supplier(name=name, contact_email=email, country=country)
                for name, email, country in SUPPLIERS
            ]
            warehouses = [Warehouse(code=c, name=n, city=city) for c, n, city in WAREHOUSES]
            db.add_all(suppliers + warehouses)
            db.flush()
            parts = [
                Part(
                    part_number=number,
                    name=name,
                    category=category,
                    unit_price=Decimal(price),
                    reorder_level=reorder,
                    supplier_id=suppliers[supplier_index].id,
                )
                for number, name, category, price, reorder, supplier_index in PARTS
            ]
            db.add_all(parts)
            db.flush()

            stock = StockService(db)
            for i, part in enumerate(parts):
                for wh_index, base_qty in OPENING_STOCK.items():
                    # Vary quantities; every 7th part gets very little stock.
                    qty = 2 if i % 7 == 6 else max(1, base_qty // (1 + i % 4))
                    stock.apply_change(
                        part.id,
                        warehouses[wh_index].id,
                        qty,
                        MovementType.IN,
                        "Opening stock",
                        admin,
                    )

        print(
            f"Seeded {len(SUPPLIERS)} suppliers, {len(WAREHOUSES)} warehouses, "
            f"{len(PARTS)} parts and 2 users ({settings.FIRST_ADMIN_EMAIL}, staff@example.com)."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
