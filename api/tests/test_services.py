import pytest

from app.errors import Conflict, Forbidden, NotFound
from app.models import Event
from app.services.events import EventService
from app.services.registrations import RegistrationService
from app.uow import UnitOfWork
from tests.conftest import in_days
from datetime import datetime, timedelta, timezone


@pytest.fixture
def uow(session):
    return UnitOfWork(session)


def fields(world, **changes) -> dict:
    return {
        "club_id": world["it"].id, "room_id": world["small"].id, "title": "Семинар", "description": "",
        "starts_at": in_days(2, 18), "ends_at": in_days(2, 20), "capacity": 2,
    } | changes


def test_room_capacity(uow, world):
    with pytest.raises(Conflict, match="вмещает 2 человек"):
        EventService(uow).check_rules(fields(world, capacity=3))


def test_room_overlap(uow, world, make_event):
    make_event(title="Занято", starts_at=in_days(2, 19), ends_at=in_days(2, 21))
    with pytest.raises(Conflict, match="занята: Занято"):
        EventService(uow).check_rules(fields(world))


def test_event_does_not_overlap_itself(uow, world, make_event):
    event = make_event(starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    EventService(uow).check_rules(fields(world), event_id=event.id)  # без ошибки


def test_foreign_club_is_forbidden(uow, world):
    with pytest.raises(Forbidden, match="не организатор клуба «IT»"):
        EventService(uow).create(world["gleb"], fields(world))


def test_hidden_event_is_not_found(uow, world, make_event):
    event = make_event(status="pending")
    with pytest.raises(NotFound):
        EventService(uow).get_visible(world["anna"], event.id)
    assert EventService(uow).get_visible(world["irina"], event.id).id == event.id


def test_register_twice(uow, world, make_event):
    event = make_event()
    service = RegistrationService(uow)
    service.register(world["anna"], event.id)
    with pytest.raises(Conflict, match="уже записаны"):
        service.register(world["anna"], event.id)


def test_constraint_becomes_conflict(uow, world, make_event):
    make_event(starts_at=in_days(2, 19), ends_at=in_days(2, 21))
    uow.events.add(Event(**fields(world), author=world["irina"]))  # мимо check_rules
    with pytest.raises(Conflict, match="только что заняли"):
        uow.commit()


def test_moderate_publish_success(uow, make_event):
    event = make_event(status="pending")
    res = EventService(uow).moderate(event.id, "published")
    assert res.status == "published"


def test_moderate_reject_success(uow, make_event):
    event = make_event(status="pending")
    res = EventService(uow).moderate(event.id, "rejected")
    assert res.status == "rejected"


def test_moderate_already_moderated_raises_conflict(uow, make_event):
    event = make_event(status="published")
    with pytest.raises(Conflict, match="только для мероприятий со статусом «pending»"):
        EventService(uow).moderate(event.id, "published")


def test_moderate_started_event_raises_conflict_br11(uow, make_event):
    past_start = datetime.now(timezone.utc) - timedelta(hours=1)
    event = make_event(status="pending", starts_at=past_start, ends_at=past_start + timedelta(hours=2))
    with pytest.raises(Conflict, match="уже началось"):
        EventService(uow).moderate(event.id, "published")


def test_br4_registration_time_boundaries(uow, world, make_event):
    # Мероприятие в будущем
    event = make_event(status="published", starts_at=in_days(2, 18), ends_at=in_days(2, 20))

    # За минуту до начала -> можно записаться
    service_before = RegistrationService(uow, now=lambda: event.starts_at - timedelta(minutes=1))
    reg = service_before.register(world["anna"], event.id)
    assert reg.status == "active"
    service_before.cancel(world["anna"], event.id)  # освобождаем

    # Ровно в момент начала -> нельзя (Conflict)
    service_exact = RegistrationService(uow, now=lambda: event.starts_at)
    with pytest.raises(Conflict, match="уже началось"):
        service_exact.register(world["anna"], event.id)

    # Через минуту после начала -> нельзя (Conflict)
    service_after = RegistrationService(uow, now=lambda: event.starts_at + timedelta(minutes=1))
    with pytest.raises(Conflict, match="уже началось"):
        service_after.register(world["anna"], event.id)


def test_br5_cancellation_time_boundaries(uow, world, make_event):
    event = make_event(status="published", starts_at=in_days(2, 18), ends_at=in_days(2, 20))

    # Записываемся заранее
    RegistrationService(uow, now=lambda: event.starts_at - timedelta(days=1)).register(world["anna"], event.id)

    # Ровно в момент начала -> отменить нельзя (Conflict)
    service_exact = RegistrationService(uow, now=lambda: event.starts_at)
    with pytest.raises(Conflict, match="уже началось"):
        service_exact.cancel(world["anna"], event.id)

    # Через минуту после начала -> отменить нельзя (Conflict)
    service_after = RegistrationService(uow, now=lambda: event.starts_at + timedelta(minutes=1))
    with pytest.raises(Conflict, match="уже началось"):
        service_after.cancel(world["anna"], event.id)

    # За минуту до начала -> отменить можно
    service_before = RegistrationService(uow, now=lambda: event.starts_at - timedelta(minutes=1))
    service_before.cancel(world["anna"], event.id)


def test_br11_moderation_time_boundaries(uow, make_event):
    event = make_event(status="pending", starts_at=in_days(2, 18), ends_at=in_days(2, 20))

    # Ровно в момент начала -> опубликовать нельзя (Conflict)
    service_exact = EventService(uow, now=lambda: event.starts_at)
    with pytest.raises(Conflict, match="уже началось"):
        service_exact.moderate(event.id, "published")

    # Через минуту после начала -> опубликовать нельзя (Conflict)
    service_after = EventService(uow, now=lambda: event.starts_at + timedelta(minutes=1))
    with pytest.raises(Conflict, match="уже началось"):
        service_after.moderate(event.id, "published")

    # За минуту до начала -> опубликовать можно
    service_before = EventService(uow, now=lambda: event.starts_at - timedelta(minutes=1))
    published = service_before.moderate(event.id, "published")
    assert published.status == "published"
