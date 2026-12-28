import logging
from datetime import date, datetime, time, timedelta, timezone
from collections.abc import Callable
from pydantic import ValidationError

from app.auth import can_manage, ensure_can_manage
from app.domain_events import SeatsChanged, EventRescheduled, EventCancelled
from app.errors import NotFound, Conflict, Invalid
from app.models import Event, User, Club
from app.schemas import EventCreate
from app.uow import UnitOfWork

logger = logging.getLogger("app.events")

TOMSK = timezone(timedelta(hours=7))

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EventService:
    def __init__(self, uow: UnitOfWork, now: Callable[[], datetime] = utc_now) -> None:
        self.uow = uow
        self.now = now

    def list_published(
            self, *, club_id: int | None, date_from: date | None, date_to: date | None, page: int, size: int
    ) -> tuple[list[Event], int]:
        starts_from = datetime.combine(date_from, time.min, TOMSK) if date_from else None
        starts_before = datetime.combine(date_to + timedelta(days=1), time.min, TOMSK) if date_to else None
        return self.uow.events.published_page(
            club_id=club_id, starts_from=starts_from, starts_before=starts_before,
            offset=(page - 1) * size, limit=size,
        )

    def get_visible(self, user: User | None, event_id: int) -> Event:
        event = self.uow.events.get_for_read(event_id)
        if event is None or (event.status != "published" and not can_manage(user, event.club)):
            raise NotFound("Мероприятие не найдено")
        return event

    def check_rules(self, data: dict, event_id: int | None = None) -> Club:
        club = self.uow.catalog.club(data["club_id"])
        if club is None:
            raise Invalid(f"Клуба {data['club_id']} нет")
        room = self.uow.catalog.room(data["room_id"])
        if room is None:
            raise Invalid(f"Аудитории {data['room_id']} нет")

        if data["capacity"] > room.capacity:
            raise Conflict(
                f"Аудитория «{room.name}» вмещает {room.capacity} человек, а указано {data['capacity']}"
            )

        other = self.uow.events.find_overlapping(
            data["room_id"], data["starts_at"], data["ends_at"], exclude_id=event_id
        )
        if other is not None:
            start, end = other.starts_at.astimezone(TOMSK), other.ends_at.astimezone(TOMSK)
            raise Conflict(f"Аудитория «{room.name}» занята: {other.title}, {start:%d.%m %H:%M}–{end:%H:%M}")
        return club

    def create(self, user: User, data: dict) -> Event:
        club = self.check_rules(data)
        ensure_can_manage(user, club)
        event = Event(**data, author=user)
        self.uow.events.add(event)
        self.uow.commit()
        logger.info("Создано мероприятие %s «%s», клуб %s", event.id, event.title, club.id,
                    extra={"action": "event_created", "event_id": event.id, "club_id": club.id, "user_id": user.id})
        return self.uow.events.get_for_read(event.id)

    def update(self, user: User, event_id: int, changes: dict) -> Event:
        event = self._get_managed(user, event_id)
        current = {name: getattr(event, name) for name in EventCreate.model_fields}
        try:
            checked = EventCreate.model_validate(current | changes).model_dump()
        except ValidationError as exc:
            raise Invalid(exc.errors(include_url=False, include_context=False, include_input=False)) from exc
        self.check_rules(checked, event_id=event_id)
        before = (event.starts_at, event.ends_at, event.capacity)
        for name, value in checked.items():
            setattr(event, name, value)
        if (event.starts_at, event.ends_at) != before[:2]:
            self.uow.record(EventRescheduled(event_id, event.starts_at, event.ends_at))
        if event.capacity != before[2]:
            self.uow.record(SeatsChanged(event_id))
        self.uow.commit()
        return self.uow.events.get_for_read(event_id)

    def delete(self, user: User, event_id: int) -> None:
        event = self._get_managed(user, event_id)
        self.uow.events.delete(event)
        self.uow.commit()

    def _get_managed(self, user: User, event_id: int) -> Event:
        event = self.uow.events.get(event_id)
        if event is None:
            raise NotFound("Мероприятие не найдено")
        ensure_can_manage(user, event.club)
        return event

    def cancel(self, user: User, event_id: int) -> Event:
        event = self._get_managed(user, event_id)
        if event.status not in ("pending", "published"):
            raise Conflict(f"Нельзя отменить мероприятие со статусом «{event.status}»")
        if event.starts_at <= self.now():
            raise Conflict("Нельзя отменить мероприятие, которое уже началось")

        event.status = "cancelled"
        self.uow.record(EventCancelled(event_id))
        self.uow.commit()
        logger.info(
            "Мероприятие %s отменено организатором %s",
            event.id,
            user.id,
            extra={"action": "event_cancelled", "event_id": event.id, "user_id": user.id},
        )
        return self.uow.events.get_for_read(event_id)