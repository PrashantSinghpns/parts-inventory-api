from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.models.enums import MovementType
from app.schemas.common import Page
from app.schemas.stock import (
    MovementRead,
    StockAdjust,
    StockChange,
    StockLevel,
    StockTransfer,
)
from app.services.stock import StockService

router = APIRouter(prefix="/stock", tags=["stock"])


@router.post("/in", response_model=StockLevel)
def stock_in(data: StockChange, db: DbSession, user: CurrentUser):
    """Receive parts into a warehouse."""
    return StockService(db).stock_in(data, user)


@router.post("/out", response_model=StockLevel)
def stock_out(data: StockChange, db: DbSession, user: CurrentUser):
    """Issue parts out of a warehouse. Returns 409 if there isn't enough stock."""
    return StockService(db).stock_out(data, user)


@router.post("/transfer", response_model=list[StockLevel])
def transfer(data: StockTransfer, db: DbSession, user: CurrentUser):
    """Move parts between two warehouses in one transaction."""
    return StockService(db).transfer(data, user)


@router.post("/adjust", response_model=StockLevel)
def adjust(data: StockAdjust, db: DbSession, user: CurrentUser):
    """Correct a counting mistake. Recorded as an ADJUST movement with a reason."""
    return StockService(db).adjust(data, user)


@router.get("/movements", response_model=Page[MovementRead])
def list_movements(
    db: DbSession,
    _: CurrentUser,
    part_id: int | None = None,
    warehouse_id: int | None = None,
    movement_type: MovementType | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = StockService(db).list_movements(
        limit,
        offset,
        part_id=part_id,
        warehouse_id=warehouse_id,
        movement_type=movement_type,
        date_from=date_from,
        date_to=date_to,
    )
    return Page(items=items, total=total, limit=limit, offset=offset)
