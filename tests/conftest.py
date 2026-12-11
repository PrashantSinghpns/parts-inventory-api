"""Test setup.

Tests run against a separate PostgreSQL database (parts_inventory_test), never the dev one.
Each test runs inside a transaction that is rolled back afterwards, so tests can't affect
each other and the database is empty at the start of every test.
"""

import os

# Point the app at the test database BEFORE any app module reads the settings.
os.environ["POSTGRES_DB"] = os.environ.get("TEST_POSTGRES_DB", "parts_inventory_test")

from collections.abc import Iterator  # noqa: E402
from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401
from app.core.config import settings  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Part, Stock, Supplier, User, Warehouse  # noqa: E402
from app.models.enums import PartCategory, UserRole  # noqa: E402


def _create_test_database_if_missing() -> None:
    admin_url = settings.database_url.rsplit("/", 1)[0] + "/postgres"
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": settings.POSTGRES_DB},
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{settings.POSTGRES_DB}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def create_schema() -> Iterator[None]:
    _create_test_database_if_missing()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Iterator[Session]:
    """A session whose commits only release savepoints; everything is rolled back at the end."""
    connection = engine.connect()
    outer = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    yield session
    session.close()
    outer.rollback()
    connection.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# ---------- data fixtures ----------


def make_user(db: Session, email: str, role: UserRole, password: str = "Password123") -> User:
    user = User(
        email=email,
        full_name=email.split("@")[0],
        hashed_password=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def admin_user(db: Session) -> User:
    return make_user(db, "admin@test.com", UserRole.ADMIN)


@pytest.fixture
def staff_user(db: Session) -> User:
    return make_user(db, "staff@test.com", UserRole.STAFF)


@pytest.fixture
def admin_headers(admin_user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(admin_user.id)}"}


@pytest.fixture
def staff_headers(staff_user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(staff_user.id)}"}


@pytest.fixture
def supplier(db: Session) -> Supplier:
    obj = Supplier(name="Bosch", contact_email="bosch@example.com", country="Germany")
    db.add(obj)
    db.commit()
    return obj


@pytest.fixture
def warehouse(db: Session) -> Warehouse:
    obj = Warehouse(code="PUN-01", name="Pune Central", city="Pune")
    db.add(obj)
    db.commit()
    return obj


@pytest.fixture
def warehouse2(db: Session) -> Warehouse:
    obj = Warehouse(code="NOI-01", name="Noida Hub", city="Noida")
    db.add(obj)
    db.commit()
    return obj


@pytest.fixture
def part(db: Session, supplier: Supplier) -> Part:
    obj = Part(
        part_number="11-42-7-500-001",
        name="Oil filter element",
        category=PartCategory.FILTERS,
        unit_price=Decimal("1450.00"),
        reorder_level=10,
        supplier_id=supplier.id,
    )
    db.add(obj)
    db.commit()
    return obj


@pytest.fixture
def stocked_part(db: Session, part: Part, warehouse: Warehouse) -> Part:
    """`part` with 50 units in `warehouse`."""
    db.add(Stock(part_id=part.id, warehouse_id=warehouse.id, quantity=50))
    db.commit()
    return part
