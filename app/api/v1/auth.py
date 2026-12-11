from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.schemas.user import Token, UserCreate, UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(db: DbSession, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    """Log in with email (as `username`) and password. Returns a JWT bearer token."""
    return Token(access_token=AuthService(db).login(form.username, form.password))


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: DbSession, _: AdminUser):
    """Create a new user. Admin only."""
    return AuthService(db).register(data)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user
