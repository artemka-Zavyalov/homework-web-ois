from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends

from app.db import SessionDep
from app.services.events import EventService
from app.services.registrations import RegistrationService
from app.uow import UnitOfWork
from app.services.auth import AuthService


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


NowDep = Annotated[Callable[[], datetime], Depends(lambda: utc_now)]


def get_uow(session: SessionDep) -> UnitOfWork:
    return UnitOfWork(session)


UowDep = Annotated[UnitOfWork, Depends(get_uow)]


def get_event_service(uow: UowDep, now: NowDep = utc_now) -> EventService:
    return EventService(uow, now=now)


def get_registration_service(uow: UowDep, now: NowDep = utc_now) -> RegistrationService:
    return RegistrationService(uow, now=now)


EventServiceDep = Annotated[EventService, Depends(get_event_service)]
RegistrationServiceDep = Annotated[RegistrationService, Depends(get_registration_service)]

def get_auth_service(uow: UowDep) -> AuthService:
    return AuthService(uow)

AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]