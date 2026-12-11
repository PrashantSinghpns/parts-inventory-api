from fastapi import APIRouter

from app.api.v1 import auth, health, parts, reports, service_orders, stock, suppliers, warehouses

api_router = APIRouter()
for module in (health, auth, suppliers, warehouses, parts, stock, service_orders, reports):
    api_router.include_router(module.router)
