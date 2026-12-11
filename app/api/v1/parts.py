from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.models.enums import PartCategory
from app.schemas.catalog import PartCreate, PartDetail, PartRead, PartUpdate
from app.schemas.common import Page
from app.services.catalog import PartService

router = APIRouter(prefix="/parts", tags=["parts"])

SORT_PATTERN = r"^-?(name|part_number|unit_price|created_at)$"


@router.get("", response_model=Page[PartRead])
def list_parts(
    db: DbSession,
    _: CurrentUser,
    q: Annotated[
        str | None, Query(max_length=60, description="Search in name or part number")
    ] = None,
    category: PartCategory | None = None,
    supplier_id: int | None = None,
    sort: Annotated[
        str, Query(pattern=SORT_PATTERN, description="Field to sort by; prefix '-' for descending")
    ] = "name",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = PartService(db).list_page(
        limit, offset, q=q, category=category, supplier_id=supplier_id, sort=sort
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/{part_id}", response_model=PartDetail)
def get_part(part_id: int, db: DbSession, _: CurrentUser):
    """One part, with its supplier and the quantity held in each warehouse."""
    return PartService(db).get_detail(part_id)


@router.post("", response_model=PartRead, status_code=status.HTTP_201_CREATED)
def create_part(data: PartCreate, db: DbSession, _: AdminUser):
    return PartService(db).create(data)


@router.put("/{part_id}", response_model=PartRead)
def update_part(part_id: int, data: PartUpdate, db: DbSession, _: AdminUser):
    return PartService(db).update(part_id, data)


@router.delete("/{part_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_part(part_id: int, db: DbSession, _: AdminUser) -> Response:
    PartService(db).delete(part_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
