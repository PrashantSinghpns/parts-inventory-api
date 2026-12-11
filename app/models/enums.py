"""Fixed sets of values used by the models and the API."""

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    STAFF = "staff"


class PartCategory(StrEnum):
    ENGINE = "engine"
    BRAKES = "brakes"
    ELECTRICAL = "electrical"
    SUSPENSION = "suspension"
    BODY = "body"
    FILTERS = "filters"


class MovementType(StrEnum):
    IN = "IN"
    OUT = "OUT"
    TRANSFER_IN = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"
    ADJUST = "ADJUST"


class OrderStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
