from datetime import datetime, timezone

from fastapi import APIRouter

from app.auth import CurrentUser
from app.db import SessionDep
from app.errors import Forbidden
from app.outbox import MAX_ATTEMPTS
from app.repositories import OutboxRepository
from app.schemas import ErrorResponse, OutboxStats

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])

FORBIDDEN = {
    401: {"model": ErrorResponse, "description": "Не выполнен вход"},
    403: {"model": ErrorResponse, "description": "Доступ только для администраторов"},
}


@router.get(
    "/outbox-stats",
    response_model=OutboxStats,
    responses=FORBIDDEN,
    summary="Состояние очереди отправки писем",
)
def get_outbox_stats(user: CurrentUser, session: SessionDep):
    if user.role != "admin":
        raise Forbidden("Доступ только для администраторов")
    now = datetime.now(timezone.utc)
    return OutboxRepository(session).stats(MAX_ATTEMPTS, now)