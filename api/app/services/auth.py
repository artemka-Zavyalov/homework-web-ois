import logging

from app.models import User
from app.security import hash_password
from app.uow import UnitOfWork

logger = logging.getLogger("app.auth")


class AuthService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    def register(self, email: str, full_name: str, password: str) -> User:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
        )
        self.uow.users.add(user)
        self.uow.commit()
        logger.info(
            "Зарегистрирован пользователь %s (%s)",
            user.id,
            user.email,
            extra={"action": "user_registered", "user_id": user.id, "email": user.email},
        )
        return user
