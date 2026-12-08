import asyncio
import json
import logging
from dataclasses import dataclass, field

import psycopg
from sqlalchemy import select, func, make_url
from sqlalchemy.orm import Session

from app.db import DATABASE_URL
from app.models import FREE_SEATS, Event

CHANNEL = "seats"
logger= logging.getLogger("app.live")

LISTEN_DSN = make_url(DATABASE_URL).set(drivername="postgresql").render_as_string(hide_password=False)


def notify_seats(session: Session, event_id: int, status: str | None = None) -> None:
    session.flush()
    event = session.get(Event, event_id)
    if event is None:
        return
    current_status = status or event.status

    if current_status in ("rejected", "cancelled"):
        free = 0
    else:
        free = session.scalar(select(FREE_SEATS).where(Event.id == event_id))
        if free is None:
            free = 0

    payload_data: dict = {
        "event_id": event_id,
        "free_seats": free,
    }
    # Для отмены, отклонения и публикации расширяем сообщение статусом
    if current_status in ("rejected", "cancelled") or status is not None:
        payload_data["status"] = current_status

    payload = json.dumps(payload_data)
    session.execute(select(func.pg_notify(CHANNEL, payload)))

def seats_snapshot(session: Session) -> list[dict]:
    rows = session.execute(
        select(Event.id, FREE_SEATS).where(Event.status == "published", Event.starts_at > func.now())
    ).all()
    return [{"event_id": event_id, "free_seats": free} for event_id, free in rows]


@dataclass(eq=False)
class Subscription:
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    dropped: bool = False


class SeatsHub:

    def __init__(self) -> None:
        self._subscriptions: set[Subscription] = set()

    @property
    def size(self) -> int:
        return len(self._subscriptions)

    def subscribe(self) -> Subscription:
        subscription = Subscription()
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(self, payload: str) -> None:
        for subscription in list(self._subscriptions):
            try:
                subscription.queue.put_nowait(payload)
            except asyncio.QueueFull:
                subscription.dropped = True
                self._subscriptions.discard(subscription)

    async def listen(self) -> None:
        """Одно соединение LISTEN на весь процесс. Оборвалось — через 2 секунды заново."""
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(LISTEN_DSN, autocommit=True) as conn:
                    await conn.execute(f"LISTEN {CHANNEL}")
                    logger.info("live: слушаю канал %s", CHANNEL)
                    async for notify in conn.notifies():
                        self.publish(notify.payload)
            except psycopg.OperationalError as exc:
                logger.warning("live: нет соединения с базой (%s), повтор через 2 с", exc)
                await asyncio.sleep(2)


hub = SeatsHub()


class ViewersHub:
    def __init__(self) -> None:
        self._viewers: dict[int, set[Subscription]] = {}

    def count(self, event_id: int) -> int:
        return len(self._viewers.get(event_id, set()))

    def subscribe(self, event_id: int) -> Subscription:
        subscription = Subscription()
        self._viewers.setdefault(event_id, set()).add(subscription)

        self.publish(event_id, self.count(event_id))
        return subscription

    def unsubscribe(
        self,
        event_id: int,
        subscription: Subscription,
    ) -> None:
        subs = self._viewers.get(event_id)

        if subs is None or subscription not in subs:
            return

        subs.remove(subscription)

        count = len(subs)

        if count == 0:
            self._viewers.pop(event_id, None)

        self.publish(event_id, count)

    def publish(self, event_id: int, count: int) -> None:
        subs = self._viewers.get(event_id)

        if not subs:
            return

        payload = json.dumps({
            "event_id": event_id,
            "count": count,
        })

        for sub in list(subs):
            try:
                sub.queue.put_nowait(payload)
            except asyncio.QueueFull:
                sub.dropped = True
                subs.discard(sub)


viewers_hub = ViewersHub()
