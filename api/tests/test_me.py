from tests.conftest import in_days

def test_my_registrations_only_active_sorted_and_own(client_for, world, make_event, make_registration):
    # События в разное время
    event_earlier = make_event(title="Раннее событие", starts_at=in_days(2, 10), ends_at=in_days(2, 12))
    event_later = make_event(title="Позднее событие", starts_at=in_days(5, 18), ends_at=in_days(5, 20))
    event_cancelled = make_event(title="Отмененная запись", starts_at=in_days(3, 14), ends_at=in_days(3, 16))
    event_other_user = make_event(title="Чужое событие", starts_at=in_days(1, 10), ends_at=in_days(1, 12))

    # Записи Анны: 2 активные и 1 отмененная
    make_registration(event=event_later, user=world["anna"], status="active")
    make_registration(event=event_earlier, user=world["anna"], status="active")
    make_registration(event=event_cancelled, user=world["anna"], status="cancelled")

    # Запись Бориса
    make_registration(event=event_other_user, user=world["boris"], status="active")

    # Запрашиваем записи от имени Анны
    response = client_for(world["anna"]).get("/api/me/registrations")
    assert response.status_code == 200
    items = response.json()

    # Должны вернуться только 2 активные записи Анны (без отмененной и без записи Бориса)
    titles = [item["title"] for item in items]
    assert titles == ["Раннее событие", "Позднее событие"]