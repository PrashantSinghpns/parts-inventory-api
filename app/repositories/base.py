"""Generic repository: the shared database code every resource needs.

Each concrete repository inherits from BaseRepository and only adds its own queries.
Repositories never commit; the service layer decides when a transaction ends.
"""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.db.base import Base


class BaseRepository[ModelT: Base]:
    model: type[ModelT]

    def __init__(self, db: Session):
        self.db = db

    def get(self, obj_id: int) -> ModelT | None:
        return self.db.get(self.model, obj_id)

    def get_by(self, **filters: Any) -> ModelT | None:
        return self.db.scalars(select(self.model).filter_by(**filters)).first()

    def exists(self, **filters: Any) -> bool:
        return self.get_by(**filters) is not None

    def add(self, obj: ModelT) -> ModelT:
        self.db.add(obj)
        self.db.flush()  # sends the INSERT so obj.id is available, without committing
        return obj

    def update(self, obj: ModelT, data: dict[str, Any]) -> ModelT:
        for field, value in data.items():
            setattr(obj, field, value)
        self.db.flush()
        return obj

    def delete(self, obj: ModelT) -> None:
        self.db.delete(obj)
        self.db.flush()

    def paginate(self, stmt: Select, limit: int, offset: int) -> tuple[Sequence[ModelT], int]:
        """Run a SELECT with LIMIT/OFFSET and also return the total row count."""
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        items = self.db.scalars(stmt.limit(limit).offset(offset)).all()
        return items, total or 0
