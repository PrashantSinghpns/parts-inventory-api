from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.repositories.catalog import UserRepository
from app.schemas.user import UserCreate
from app.services.base import transaction


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    def register(self, data: UserCreate) -> User:
        email = data.email.lower()
        if self.users.get_by_email(email):
            raise ConflictError(f"A user with email {email} already exists")
        with transaction(self.db):
            user = self.users.add(
                User(
                    email=email,
                    full_name=data.full_name,
                    hashed_password=hash_password(data.password),
                    role=data.role,
                )
            )
        return user

    def login(self, email: str, password: str) -> str:
        user = self.users.get_by_email(email)
        # Same message for unknown email and wrong password, so attackers can't probe emails.
        if user is None or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Incorrect email or password")
        if not user.is_active:
            raise AuthenticationError("This account is disabled")
        return create_access_token(user.id)

    def user_from_token(self, token: str) -> User:
        user_id = decode_access_token(token)
        if user_id is None or not user_id.isdigit():
            raise AuthenticationError("Invalid or expired token")
        user = self.users.get(int(user_id))
        if user is None or not user.is_active:
            raise AuthenticationError("Invalid or expired token")
        return user
