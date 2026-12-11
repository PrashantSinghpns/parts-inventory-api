from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, str_enum
from app.models.enums import OrderStatus


class ServiceOrder(TimestampMixin, Base):
    """A workshop job on a vehicle that consumes parts from one warehouse."""

    __tablename__ = "service_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    vehicle_vin: Mapped[str] = mapped_column(String(17), index=True)
    customer_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[OrderStatus] = mapped_column(
        str_enum(OrderStatus),
        default=OrderStatus.OPEN,
        index=True,
    )
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    items: Mapped[list["ServiceOrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def total_amount(self) -> Decimal:
        return sum((item.quantity * item.unit_price_at_order for item in self.items), Decimal("0"))


class ServiceOrderItem(Base):
    __tablename__ = "service_order_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    service_order_id: Mapped[int] = mapped_column(
        ForeignKey("service_orders.id", ondelete="CASCADE"), index=True
    )
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id", ondelete="RESTRICT"))
    quantity: Mapped[int] = mapped_column(Integer)
    # Price is copied at order time so later price changes don't rewrite history.
    unit_price_at_order: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped[ServiceOrder] = relationship(back_populates="items")
