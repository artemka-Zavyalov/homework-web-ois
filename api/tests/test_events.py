import pytest

from tests.conftest import in_days
from app.models import Registration
from sqlalchemy import select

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


# --- Тесты PATCH /api/events/{id} ---

@pytest.mark.parametrize(
    ("who", "code"),
    [
        (None, 401),
        ("anna", 403),
        ("gleb", 403),
        ("irina", 200),
        ("admin", 200),
    ],
)
def test_patch_event_permissions(client_for, world, make_event, who, code):
    event = make_event()
    client = client_for(world[who] if who else None)
    response = client.patch(f"/api/events/{event.id}", json={"title": "Обновленный заголовок"})
    assert response.status_code == code


def test_patch_event_self_overlap_shift_allowed(client_for, world, make_event):
    # Сдвиг на час внутри своего же времени не должен вызывать 409
    event = make_event(starts_at=in_days(2, 18), ends_at=in_days(2, 21))
    client = client_for(world["irina"])
    body = {
        "starts_at": in_days(2, 19).isoformat(),
        "ends_at": in_days(2, 21).isoformat(),
    }
    response = client.patch(f"/api/events/{event.id}", json=body)
    assert response.status_code == 200


def test_patch_event_room_overlap_conflict(client_for, world, make_event):
    # Пересечение с другим мероприятием в той же комнате -> 409
    make_event(title="Другое событие", starts_at=in_days(2, 14), ends_at=in_days(2, 17))
    target = make_event(title="Наше событие", starts_at=in_days(2, 18), ends_at=in_days(2, 20))
    client = client_for(world["irina"])
    body = {
        "starts_at": in_days(2, 16).isoformat(),
        "ends_at": in_days(2, 19).isoformat(),
    }
    response = client.patch(f"/api/events/{target.id}", json=body)
    assert response.status_code == 409


def test_patch_event_capacity_limit(client_for, world, make_event):
    event = make_event(capacity=2)
    response = client_for(world["irina"]).patch(f"/api/events/{event.id}", json={"capacity": 5})
    assert response.status_code == 409
    assert "вмещает 2" in response.json()["detail"]


def test_patch_event_end_after_start(client_for, world, make_event):
    event = make_event()
    body = {
        "starts_at": in_days(2, 20).isoformat(),
        "ends_at": in_days(2, 18).isoformat(),
    }
    response = client_for(world["irina"]).patch(f"/api/events/{event.id}", json=body)
    assert response.status_code == 422


# --- Тесты DELETE /api/events/{id} ---

@pytest.mark.parametrize(
    ("who", "code"),
    [
        (None, 401),
        ("anna", 403),
        ("gleb", 403),
        ("irina", 204),
        ("admin", 204),
    ],
)
def test_delete_event_permissions(client_for, world, make_event, who, code):
    event = make_event()
    client = client_for(world[who] if who else None)
    response = client.delete(f"/api/events/{event.id}")
    assert response.status_code == code


def test_delete_event_cascades_registrations(client_for, world, session, make_event, make_registration):
    event = make_event()
    reg = make_registration(event=event, user=world["anna"])
    reg_id = reg.id

    response = client_for(world["irina"]).delete(f"/api/events/{event.id}")
    assert response.status_code == 204

    # Проверяем, что запись на мероприятие удалилась из БД вместе с событием
    deleted_reg = session.scalar(select(Registration).where(Registration.id == reg_id))
    assert deleted_reg is None
