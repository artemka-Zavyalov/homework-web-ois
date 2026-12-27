from datetime import datetime, timezone, timedelta
import pytest

from app.errors import Conflict, Invalid
from app.models import Club, Event, Room
from app.services.events import EventService
from tests.fakes import FakeUnitOfWork

T0 = datetime(2026, 4, 1, 12, 0, tzinfo=timezone.utc)


def test_check_rules_success() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    uow = FakeUnitOfWork(clubs=[club], rooms=[room])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 25,
        "starts_at": T0 + timedelta(hours=1),
        "ends_at": T0 + timedelta(hours=3),
    }
    res_club = service.check_rules(data)
    assert res_club.id == 1


def test_check_rules_club_not_found() -> None:
    room = Room(id=10, name="Аудитория 101", capacity=30)
    uow = FakeUnitOfWork(clubs=[], rooms=[room])
    service = EventService(uow)

    data = {
        "club_id": 999,
        "room_id": 10,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=1),
        "ends_at": T0 + timedelta(hours=2),
    }
    with pytest.raises(Invalid, match="Клуба 999 нет"):
        service.check_rules(data)


def test_check_rules_room_not_found() -> None:
    club = Club(id=1, name="IT Club")
    uow = FakeUnitOfWork(clubs=[club], rooms=[])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 999,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=1),
        "ends_at": T0 + timedelta(hours=2),
    }
    with pytest.raises(Invalid, match="Аудитории 999 нет"):
        service.check_rules(data)


def test_check_rules_capacity_exceeded() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    uow = FakeUnitOfWork(clubs=[club], rooms=[room])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 50,
        "starts_at": T0 + timedelta(hours=1),
        "ends_at": T0 + timedelta(hours=2),
    }
    with pytest.raises(Conflict, match="вмещает 30 человек, а указано 50"):
        service.check_rules(data)


def test_check_rules_room_overlap() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    existing_event = Event(
        id=100,
        title="Лекция",
        club_id=1,
        room_id=10,
        starts_at=T0 + timedelta(hours=2),
        ends_at=T0 + timedelta(hours=4),
        status="published",
    )
    uow = FakeUnitOfWork(clubs=[club], rooms=[room], events=[existing_event])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=3),
        "ends_at": T0 + timedelta(hours=5),
    }
    with pytest.raises(Conflict, match="Аудитория «Аудитория 101» занята"):
        service.check_rules(data)


def test_check_rules_cancelled_event_does_not_overlap() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    cancelled_event = Event(
        id=100,
        title="Отмененное",
        club_id=1,
        room_id=10,
        starts_at=T0 + timedelta(hours=2),
        ends_at=T0 + timedelta(hours=4),
        status="cancelled",
    )
    uow = FakeUnitOfWork(clubs=[club], rooms=[room], events=[cancelled_event])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=2),
        "ends_at": T0 + timedelta(hours=4),
    }
    # Отмененное мероприятие не должно блокировать время
    res_club = service.check_rules(data)
    assert res_club.id == 1


def test_check_rules_exclude_self_overlap() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    current_event = Event(
        id=100,
        title="Моё мероприятие",
        club_id=1,
        room_id=10,
        starts_at=T0 + timedelta(hours=2),
        ends_at=T0 + timedelta(hours=4),
        status="published",
    )
    uow = FakeUnitOfWork(clubs=[club], rooms=[room], events=[current_event])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=1),
        "ends_at": T0 + timedelta(hours=3),
    }
    # Передаем event_id=100, чтобы не конфликтовать с самим собой при обновлении
    res_club = service.check_rules(data, event_id=100)
    assert res_club.id == 1


def test_check_rules_adjacent_events_no_overlap() -> None:
    club = Club(id=1, name="IT Club")
    room = Room(id=10, name="Аудитория 101", capacity=30)
    existing_event = Event(
        id=100,
        title="Предыдущее",
        club_id=1,
        room_id=10,
        starts_at=T0 + timedelta(hours=1),
        ends_at=T0 + timedelta(hours=2),
        status="published",
    )
    uow = FakeUnitOfWork(clubs=[club], rooms=[room], events=[existing_event])
    service = EventService(uow)

    data = {
        "club_id": 1,
        "room_id": 10,
        "capacity": 20,
        "starts_at": T0 + timedelta(hours=2),
        "ends_at": T0 + timedelta(hours=3),
    }
    # Стыкующиеся границы [1, 2) и [2, 3) не должны конфликтовать
    res_club = service.check_rules(data)
    assert res_club.id == 1