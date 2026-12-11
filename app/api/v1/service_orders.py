from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.models.enums import OrderStatus
from app.schemas.common import Page
from app.schemas.service_order import ServiceOrderCreate, ServiceOrderRead, StatusUpdate
from app.services.service_order import ServiceOrderService

router = APIRouter(prefix="/service-orders", tags=["service orders"])


@router.post("", response_model=ServiceOrderRead, status_code=status.HTTP_201_CREATED)
def create_order(data: ServiceOrderCreate, db: DbSession, user: CurrentUser):
    return ServiceOrderService(db).create(data, user)


@router.get("", response_model=Page[ServiceOrderRead])
def list_orders(
    db: DbSession,
    _: CurrentUser,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    warehouse_id: int | None = None,
    vehicle_vin: Annotated[str | None, Query(min_length=17, max_length=17)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = ServiceOrderService(db).list_page(
        limit, offset, status=status_filter, warehouse_id=warehouse_id, vehicle_vin=vehicle_vin
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/{order_id}", response_model=ServiceOrderRead)
def get_order(order_id: int, db: DbSession, _: CurrentUser):
    return ServiceOrderService(db).get(order_id)


@router.patch("/{order_id}/status", response_model=ServiceOrderRead)
def change_status(order_id: int, data: StatusUpdate, db: DbSession, user: CurrentUser):
    """Move the order along: open -> in_progress -> completed, or cancel it.

    Setting `in_progress` issues the parts from stock; cancelling an in-progress order
    returns them.
    """
    return ServiceOrderService(db).change_status(order_id, data.status, user)
