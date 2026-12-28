import pytest
from sqlalchemy import select
from app.models import OutboxMessage
from tests.conftest import in_days

def new_event(world, **fields) -> dict:
    body = {
        "title": "Новая лекция", "club_id": world["it"].id, "room_id": world["small"].id,
        "starts_at": in_days(2, 18).isoformat(), "ends_at": in_days(2, 20).isoformat(), "capacity": 2,
    }

    return body | fields

def test_organizer_creates_pending_event(client_for, world):
    response = client_for(world["irina"]).post("/api/events", json=new_event(world))
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["free_seats"] == 2

@pytest.mark.parametrize(
    ("start", "end", "code"),
    [
        (18, 20, 409),
        (19, 21, 409),
        (17, 19, 409),
        (20, 22, 201),
        (16, 18, 201),
    ],
)
def test_room_overlap(client_for, world, make_event, start, end, code):
    make_event(title="Занято", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    body = new_event(world, starts_at=in_days(2, start).isoformat(), ends_at=in_days(2, end).isoformat())
    response = client_for(world["irina"]).post("/api/events", json=body)
    assert response.status_code == code
    if code == 409:
        assert "Занято" in response.json()["detail"]

def test_cancelled_event_does_not_hold_room(client_for, world, make_event):
    make_event(status="cancelled", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    assert client_for(world["irina"]).post("/api/events", json=new_event(world)).status_code == 201

def test_capacity_not_above_room(client_for, world):
    response = client_for(world["irina"]).post("/api/events", json=new_event(world, capacity=3))
    assert response.status_code == 409
    assert "вмещает 2" in response.json()["detail"]

def test_end_after_start(client_for, world):
    body = new_event(world, starts_at=in_days(2, 20).isoformat(), ends_at=in_days(2, 18).isoformat())
    assert client_for(world["irina"]).post("/api/events", json=body).status_code == 422

def test_afisha_shows_only_published(client_for, make_event):
    make_event(title="Опубликовано")
    make_event(title="На модерации", status="pending", starts_at=in_days(3, 18), ends_at=in_days(3, 20))
    titles = [item["title"] for item in client_for().get("/api/events").json()["items"]]
    assert titles == ["Опубликовано"]

@pytest.mark.parametrize(("who", "code"), [(None, 404), ("anna", 404), ("gleb", 404), ("irina", 200), ("admin", 200)])
def test_unpublished_visible_only_to_own(client_for, world, make_event, who, code):
    event = make_event(status="pending")
    client = client_for(world[who] if who else None)
    assert client.get(f"/api/events/{event.id}").status_code == code


def test_cancel_event_permissions(client_for, world, make_event):
    event = make_event(club=world["it"], status="published")

    # Анонимный пользователь -> 401
    assert client_for(None).post(f"/api/events/{event.id}/cancel").status_code == 401

    # Обычный студент -> 403
    assert client_for(world["anna"]).post(f"/api/events/{event.id}/cancel").status_code == 403

    # Организатор чужого клуба (Шахматы) -> 403
    assert client_for(world["gleb"]).post(f"/api/events/{event.id}/cancel").status_code == 403

    # Организатор своего клуба (IT) -> 200
    res = client_for(world["irina"]).post(f"/api/events/{event.id}/cancel")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    # Администратор может отменить мероприятие в статусе pending
    pending_event = make_event(club=world["chess"], status="pending")
    res_admin = client_for(world["admin"]).post(f"/api/events/{pending_event.id}/cancel")
    assert res_admin.status_code == 200
    assert res_admin.json()["status"] == "cancelled"


def test_cancel_event_sends_emails_only_to_active_participants(client_for, world, make_event, session):
    event = make_event(club=world["it"], status="published")

    # Анна записывается (активная запись)
    res_anna = client_for(world["anna"]).post(f"/api/events/{event.id}/registrations")
    assert res_anna.status_code == 201

    # Борис записывается, затем отменяет запись (отмененная запись)
    res_boris = client_for(world["boris"]).post(f"/api/events/{event.id}/registrations")
    assert res_boris.status_code == 201
    res_cancel_boris = client_for(world["boris"]).delete(f"/api/events/{event.id}/registrations/me")
    assert res_cancel_boris.status_code == 204

    # Организатор отменяет мероприятие
    res = client_for(world["irina"]).post(f"/api/events/{event.id}/cancel")
    assert res.status_code == 200

    # Проверяем исходящие письма
    messages = session.scalars(
        select(OutboxMessage).where(OutboxMessage.kind == "event_cancelled")
    ).all()

    # Письмо должно быть ровно одно — только для Анны
    assert len(messages) == 1
    assert messages[0].recipient == world["anna"].email
    assert "Мероприятие отменено" in messages[0].subject


def test_cancel_event_conflict_on_repeat_or_started(client_for, world, make_event):
    event = make_event(club=world["it"], status="published")

    # Первая отмена успешна
    assert client_for(world["irina"]).post(f"/api/events/{event.id}/cancel").status_code == 200

    # Повторная отмена -> 409
    res_repeat = client_for(world["irina"]).post(f"/api/events/{event.id}/cancel")
    assert res_repeat.status_code == 409
    assert "Нельзя отменить мероприятие со статусом «cancelled»" in res_repeat.json()["detail"]


def test_cancelled_event_frees_room(client_for, world, make_event):
    event = make_event(club=world["it"], room=world["small"], status="published")

    payload = {
        "title": "Новое мероприятие",
        "club_id": world["chess"].id,
        "room_id": world["small"].id,
        "starts_at": event.starts_at.isoformat(),
        "ends_at": event.ends_at.isoformat(),
        "capacity": 2,
    }

    # Пока мероприятие активно — аудитория занята (409)
    res_busy = client_for(world["gleb"]).post("/api/events", json=payload)
    assert res_busy.status_code == 409

    # Организатор отменяет первое мероприятие
    client_for(world["irina"]).post(f"/api/events/{event.id}/cancel")

    # Теперь в этой же аудитории на это же время можно создать новое мероприятие (201)
    res_free = client_for(world["gleb"]).post("/api/events", json=payload)
    assert res_free.status_code == 201

