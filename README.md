# Vehicle Parts Inventory API

![CI](https://github.com/PrashantSinghpns/parts-inventory-api/actions/workflows/ci.yml/badge.svg)

A REST API for a vehicle workshop's spare parts: suppliers, warehouses, stock movements and
service orders. Stock can never go negative, every change is recorded in an audit log, and
stock updates are safe when two requests run at the same time.

**Stack:** Python 3.12 · FastAPI · Pydantic v2 · PostgreSQL 16 · SQLAlchemy 2.0 · Alembic ·
JWT auth · pytest · ruff · Docker · GitHub Actions

## Features

- **About 30 endpoints** with JSON in and out, plus auto-generated Swagger docs at `/docs`
- **JWT login with roles.** Admins manage the catalogue, users and reports. Staff move stock and handle orders.
- **Parts catalogue** with search, category and supplier filters, sorting and pagination
- **Stock operations** (in, out, transfer between warehouses, adjust). Each one is a single database transaction.
- **Row-level locking** (`SELECT ... FOR UPDATE`), so two users can't both take the last unit
- **Audit trail.** Every stock change writes a `stock_movements` row that is never edited.
- **Service orders** with a status flow. Starting an order issues its parts, and cancelling it returns them.
- **Reports:** low stock against reorder level, and stock value per warehouse (SQL `GROUP BY`)
- **77 tests at 98% coverage** against a real PostgreSQL database, including a concurrency test
- **CI** runs lint, a migration check, tests and a Docker build on every push

## Quick start with Docker

```bash
git clone https://github.com/PrashantSinghpns/parts-inventory-api.git
cd parts-inventory-api
cp .env.example .env                          # Windows: copy .env.example .env
docker compose up --build -d                  # starts Postgres + API, runs migrations
docker compose exec api python -m scripts.seed   # sample data + login users
```

Open http://localhost:8000/docs, click **Authorize** and log in with:

| Role  | Email               | Password      |
|-------|---------------------|---------------|
| admin | admin@example.com   | Admin@12345   |
| staff | staff@example.com   | Staff@12345   |

## Run without Docker for the API (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
docker compose up -d db            # only the database in Docker
alembic upgrade head               # create the tables
python -m scripts.seed             # sample data
uvicorn app.main:app --reload
```

## Tests and lint

The tests need PostgreSQL running (`docker compose up -d db`). They create and use a separate
`parts_inventory_test` database, so your dev data is never touched.

```bash
pytest --cov=app        # 77 tests, 98% coverage
ruff check . && ruff format --check .
```

## API overview

All routes are under `/api/v1`.

| Area | Endpoints |
|------|-----------|
| Auth | `POST /auth/login`, `POST /auth/register` (admin), `GET /auth/me` |
| Parts | `GET /parts?q=&category=&supplier_id=&sort=-unit_price&limit=&offset=`, `GET /parts/{id}` (with stock per warehouse), `POST`, `PUT`, `DELETE` (admin) |
| Suppliers | `GET /suppliers`, `GET /suppliers/{id}`, `POST`, `PUT`, `DELETE` (admin) |
| Warehouses | `GET /warehouses`, `GET /warehouses/{id}`, `POST`, `PUT`, `DELETE` (admin) |
| Stock | `POST /stock/in`, `/stock/out`, `/stock/transfer`, `/stock/adjust`, `GET /stock/movements` |
| Service orders | `POST /service-orders`, `GET /service-orders`, `GET /service-orders/{id}`, `PATCH /service-orders/{id}/status` |
| Reports | `GET /reports/low-stock`, `GET /reports/stock-value` (admin) |
| Health | `GET /health` |

Errors return JSON `{"detail": "..."}` with 401 (not logged in), 403 (wrong role),
404 (not found), 409 (conflict, such as insufficient stock or a duplicate part number),
400 (invalid status change) or 422 (invalid input).

## Database design

```mermaid
erDiagram
    SUPPLIERS ||--o{ PARTS : supplies
    PARTS ||--o{ STOCK : "held as"
    WAREHOUSES ||--o{ STOCK : holds
    PARTS ||--o{ STOCK_MOVEMENTS : "changed by"
    WAREHOUSES ||--o{ STOCK_MOVEMENTS : "changed in"
    USERS ||--o{ STOCK_MOVEMENTS : records
    WAREHOUSES ||--o{ SERVICE_ORDERS : "supplies parts for"
    SERVICE_ORDERS ||--|{ SERVICE_ORDER_ITEMS : contains
    PARTS ||--o{ SERVICE_ORDER_ITEMS : "used in"
```

- `stock` has one row per (part, warehouse), with `CHECK (quantity >= 0)`.
- `stock_movements` stores a signed `quantity` (+ in, − out) with a type, a reference and a user.
- `service_order_items.unit_price_at_order` copies the price, so later price changes don't change old orders.

## Design decisions

- **Layers:** routers (HTTP) → services (business rules) → repositories (SQL) → models.
  The services don't know about HTTP; they raise domain errors that one handler maps to status codes.
- **Transactions:** a stock change and its movement row are committed together, or both are rolled back.
  A transfer is one transaction covering both warehouses.
- **Concurrency:** the stock row is locked with `SELECT ... FOR UPDATE` before it changes.
  Transfers lock rows in a fixed order to avoid deadlocks. `tests/test_concurrency.py` proves
  that only one of two simultaneous requests gets the last unit.
- **Belt and braces:** the database also enforces the rules (CHECK constraints, unique constraints,
  foreign keys), so a bug in the code still can't corrupt the data.
- **Test isolation:** each test runs in a transaction that's rolled back afterwards.

## Project structure

```
app/
  main.py              app factory, routers, error handlers
  core/                config, security (bcrypt + JWT), domain exceptions
  db/                  SQLAlchemy base and session
  models/              tables
  schemas/             Pydantic request/response models
  repositories/        database queries
  services/            business rules (stock, orders, reports)
  api/                 dependencies (auth, roles) and v1 routes
alembic/               migrations
scripts/seed.py        sample data
tests/                 pytest suite
.github/workflows/     CI pipeline
```

## Deploy on AWS EC2 (free tier)

1. Launch a t2.micro or t3.micro instance (Ubuntu) and allow inbound port 8000 in its security group.
2. Install Docker: `sudo apt update && sudo apt install -y docker.io docker-compose-v2`
3. Clone the repo, create `.env` with a strong `SECRET_KEY` and database password.
4. `sudo docker compose up --build -d`, then `sudo docker compose exec api python -m scripts.seed`
5. Open `http://<public-ip>:8000/docs`. Stop the instance when you're not using it.
