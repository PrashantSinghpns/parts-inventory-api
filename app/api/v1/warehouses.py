from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.schemas.catalog import WarehouseCreate, WarehouseRead, WarehouseUpdate
from app.schemas.common import Page
from app.services.catalog import WarehouseService

router = APIRouter(prefix="/warehouses", tags=["warehouses"])


@router.get("", response_model=Page[WarehouseRead])
def list_warehouses(
    db: DbSession,
    _: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = WarehouseService(db).list_page(limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/{warehouse_id}", response_model=WarehouseRead)
def get_warehouse(warehouse_id: int, db: DbSession, _: CurrentUser):
    return WarehouseService(db).get(warehouse_id)


@router.post("", response_model=WarehouseRead, status_code=status.HTTP_201_CREATED)
def create_warehouse(data: WarehouseCreate, db: DbSession, _: AdminUser):
    return WarehouseService(db).create(data)


@router.put("/{warehouse_id}", response_model=WarehouseRead)
def update_warehouse(warehouse_id: int, data: WarehouseUpdate, db: DbSession, _: AdminUser):
    return WarehouseService(db).update(warehouse_id, data)


@router.delete("/{warehouse_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_warehouse(warehouse_id: int, db: DbSession, _: AdminUser) -> Response:
    WarehouseService(db).delete(warehouse_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
