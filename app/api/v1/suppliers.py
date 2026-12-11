from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.schemas.catalog import SupplierCreate, SupplierRead, SupplierUpdate
from app.schemas.common import Page
from app.services.catalog import SupplierService

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


@router.get("", response_model=Page[SupplierRead])
def list_suppliers(
    db: DbSession,
    _: CurrentUser,
    q: Annotated[str | None, Query(max_length=60, description="Search by name")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = SupplierService(db).list_page(limit, offset, q)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/{supplier_id}", response_model=SupplierRead)
def get_supplier(supplier_id: int, db: DbSession, _: CurrentUser):
    return SupplierService(db).get(supplier_id)


@router.post("", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(data: SupplierCreate, db: DbSession, _: AdminUser):
    return SupplierService(db).create(data)


@router.put("/{supplier_id}", response_model=SupplierRead)
def update_supplier(supplier_id: int, data: SupplierUpdate, db: DbSession, _: AdminUser):
    return SupplierService(db).update(supplier_id, data)


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(supplier_id: int, db: DbSession, _: AdminUser) -> Response:
    SupplierService(db).delete(supplier_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
