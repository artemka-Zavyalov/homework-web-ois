from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select

from app.domain_events import EventCancelled, EventRescheduled, SeatsChanged
from app.live import notify_seats
from app.models import OutboxMessage

if TYPE_CHECKING:
    from app.uow import UnitOfWork

TOMSK = timezone(timedelta(hours=7))


def publish_seats(event: SeatsChanged | EventCancelled, uow: UnitOfWork) -> None:
    notify_seats(uow.session, event.event_id)


def notify_participants_about_new_time(event: EventRescheduled, uow: UnitOfWork) -> None:
    meeting = uow.events.get(event.event_id)
    start, end = event.starts_at.astimezone(TOMSK), event.ends_at.astimezone(TOMSK)
    for _, user in uow.registrations.participants(event.event_id):
        uow.outbox.add(
            kind="event_rescheduled",
            recipient=user.email,
            subject=f"Мероприятие перенесено: {meeting.title}",
            body=(
                f"{user.full_name}, мероприятие «{meeting.title}» пройдёт {start:%d.%m %H:%M}–{end:%H:%M}, "
                f"аудитория «{meeting.room.name}». Если не получается прийти — отмените запись, "
                "место достанется другому."
            ),
        )


def notify_participants_about_cancellation(event: EventCancelled, uow: UnitOfWork) -> None:
    meeting = uow.events.get(event.event_id)
    for _, user in uow.registrations.participants(event.event_id):
        uow.outbox.add(
            kind="event_cancelled",
            recipient=user.email,
            subject=f"Мероприятие отменено: {meeting.title}",
            body=f"{user.full_name}, мероприятие «{meeting.title}» отменено организатором.",
        )


def notify_organizers_when_sold_out(event: SeatsChanged, uow: UnitOfWork) -> None:
    meeting = uow.events.get(event.event_id)
    if meeting is None or meeting.status != "published":
        return

    active_count = uow.registrations.count_active(event.event_id)
    if active_count < meeting.capacity:
        return

    organizers = meeting.club.organizers
    if not organizers:
        return

    org_emails = [u.email for u in organizers]

    # Проверяем, отправляли ли уже уведомление о солдауте для этого мероприятия
    already_notified = uow.session.scalar(
        select(func.count())
        .select_from(OutboxMessage)
        .where(
            OutboxMessage.kind == "event_sold_out",
            OutboxMessage.recipient.in_(org_emails),
            OutboxMessage.subject == f"Мест не осталось: {meeting.title}",
        )
    )
    if already_notified:
        return

    for organizer in organizers:
        uow.outbox.add(
            kind="event_sold_out",
            recipient=organizer.email,
            subject=f"Мест не осталось: {meeting.title}",
            body=(
                f"{organizer.full_name}, на мероприятие «{meeting.title}» закончились "
                f"свободные места ({meeting.capacity} из {meeting.capacity})."
            ),
        )


HANDLERS: dict[type, list[Callable[[Any, UnitOfWork], None]]] = {
    SeatsChanged: [publish_seats, notify_organizers_when_sold_out],
    EventRescheduled: [notify_participants_about_new_time],
    EventCancelled: [notify_participants_about_cancellation, publish_seats],
}