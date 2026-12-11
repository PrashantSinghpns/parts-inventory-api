"""Shared helpers for services."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError


@contextmanager
def transaction(db: Session) -> Iterator[None]:
    """Commit everything done inside the block, or roll it all back on any error.

    This is what makes a stock change and its movement row save together or not at all.
    """
    try:
        yield
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # A database constraint caught something the service checks missed
        # (for example two requests creating the same part_number at the same moment).
        raise ConflictError("The request conflicts with existing data") from exc
    except Exception:
        db.rollback()
        raise
