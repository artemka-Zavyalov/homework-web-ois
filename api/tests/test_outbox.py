import concurrent.futures
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import OutboxMessage
from app.outbox import clean_old_delivered, deliver_pending


class RecordingNotifier:
    def __init__(self) -> None:
        self.delivered_ids: list[int] = []

    def send(self, message_id: int, recipient: str, subject: str, body: str) -> None:
        self.delivered_ids.append(message_id)


def test_outbox_stats_permissions(client_for, world):
    # Анонимный -> 401
    assert client_for(None).get("/api/admin/outbox-stats").status_code == 401

    # Студент -> 403
    assert client_for(world["anna"]).get("/api/admin/outbox-stats").status_code == 403

    # Организатор -> 403
    assert client_for(world["irina"]).get("/api/admin/outbox-stats").status_code == 403

    # Администратор -> 200
    res = client_for(world["admin"]).get("/api/admin/outbox-stats")
    assert res.status_code == 200
    data = res.json()
    assert "pending" in data
    assert "exhausted" in data
    assert "oldest_pending_age_seconds" in data


def test_outbox_stats_counts_and_age(client_for, world, session):
    now = datetime.now(timezone.utc)

    # 1. Сообщение в очереди (создано 10 минут назад)
    msg1 = OutboxMessage(
        kind="test",
        recipient="user1@test.local",
        subject="Test 1",
        body="Body",
        created_at=now - timedelta(minutes=10),
        attempts=0,
    )
    # 2. Еще одно сообщение в очереди (создано 2 минуты назад)
    msg2 = OutboxMessage(
        kind="test",
        recipient="user2@test.local",
        subject="Test 2",
        body="Body",
        created_at=now - timedelta(minutes=2),
        attempts=1,
    )
    # 3. Сообщение, исчерпавшее попытки (attempts=5)
    msg_exhausted = OutboxMessage(
        kind="test",
        recipient="failed@test.local",
        subject="Failed",
        body="Body",
        created_at=now - timedelta(hours=1),
        attempts=5,
    )
    # 4. Уже доставленное сообщение
    msg_sent = OutboxMessage(
        kind="test",
        recipient="sent@test.local",
        subject="Sent",
        body="Body",
        created_at=now - timedelta(hours=2),
        attempts=1,
        sent_at=now - timedelta(hours=2),
    )

    session.add_all([msg1, msg2, msg_exhausted, msg_sent])
    session.commit()

    res = client_for(world["admin"]).get("/api/admin/outbox-stats")
    assert res.status_code == 200
    data = res.json()

    assert data["pending"] == 2
    assert data["exhausted"] == 1
    assert data["oldest_pending_age_seconds"] is not None
    # Возраст самого старого недоставленного (msg1, 10 минут = 600 с)
    assert 550 <= data["oldest_pending_age_seconds"] <= 650


def test_cleanup_deletes_only_old_delivered_messages(session):
    now = datetime.now(timezone.utc)

    # Доставлено 35 дней назад -> должно быть удалено
    old_delivered = OutboxMessage(
        kind="test",
        recipient="a@test.local",
        subject="Old",
        body="Body",
        sent_at=now - timedelta(days=35),
    )
    # Доставлено 5 дней назад -> остается
    recent_delivered = OutboxMessage(
        kind="test",
        recipient="b@test.local",
        subject="Recent",
        body="Body",
        sent_at=now - timedelta(days=5),
    )
    # НЕ доставлено, создано 40 дней назад -> НЕ удаляется никогда
    old_pending = OutboxMessage(
        kind="test",
        recipient="c@test.local",
        subject="Pending",
        body="Body",
        created_at=now - timedelta(days=40),
        sent_at=None,
    )

    session.add_all([old_delivered, recent_delivered, old_pending])
    session.commit()

    deleted_count = clean_old_delivered(session, days=30)
    assert deleted_count == 1

    remaining = session.scalars(select(OutboxMessage)).all()
    remaining_recipients = {m.recipient for m in remaining}

    assert "a@test.local" not in remaining_recipients
    assert "b@test.local" in remaining_recipients
    assert "c@test.local" in remaining_recipients


def test_concurrent_delivery_skip_locked_experiment(session):
    # Эксперимент: 20 сообщений в очереди
    for i in range(20):
        session.add(
            OutboxMessage(
                kind="test",
                recipient=f"student{i}@test.local",
                subject=f"Notice {i}",
                body="Hello",
            )
        )
    session.commit()

    notifier = RecordingNotifier()

    # Запускаем два потока доставки с skip_locked=True
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(deliver_pending, session, notifier, skip_locked=True)
        f2 = executor.submit(deliver_pending, session, notifier, skip_locked=True)
        concurrent.futures.wait([f1, f2])

    # С skip_locked=True каждое сообщение доставляется ровно 1 раз
    assert len(notifier.delivered_ids) == len(set(notifier.delivered_ids))