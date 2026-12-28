import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.notifier import Notifier
from app.repositories import OutboxRepository

logger = logging.getLogger("app.outbox")

BATCH = 20
MAX_ATTEMPTS = 5
INTERVAL = 2.0
CLEANUP_INTERVAL = 3600.0  # фоновая очистка раз в час
RETENTION_DAYS = 30


def deliver_pending(session: Session, notifier: Notifier, *, skip_locked: bool = True) -> int:
    delivered = 0
    for message in OutboxRepository(session).take_pending(BATCH, MAX_ATTEMPTS, skip_locked=skip_locked):
        message.attempts += 1
        try:
            notifier.send(message.id, message.recipient, message.subject, message.body)
        except Exception as exc:
            message.last_error = f"{type(exc).__name__}: {exc}"[:500]
            logger.warning(
                "Не доставлено сообщение %s (попытка %s): %s",
                message.id,
                message.attempts,
                exc,
                extra={"action": "notify_failed", "message_id": message.id},
            )
        else:
            message.sent_at = datetime.now(timezone.utc)
            delivered += 1
    session.commit()
    return delivered


def deliver_once(notifier: Notifier, *, skip_locked: bool = True) -> int:
    with SessionLocal() as session:
        return deliver_pending(session, notifier, skip_locked=skip_locked)


def clean_old_delivered(session: Session, days: int = RETENTION_DAYS) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    deleted = OutboxRepository(session).delete_delivered_older_than(cutoff)
    session.commit()
    if deleted > 0:
        logger.info("Удалено %s доставленных сообщений старше %s дней", deleted, days)
    return deleted


def clean_once(days: int = RETENTION_DAYS) -> int:
    with SessionLocal() as session:
        return clean_old_delivered(session, days)


async def run_outbox(notifier: Notifier) -> None:
    last_cleaned = 0.0
    while True:
        try:
            await asyncio.to_thread(deliver_once, notifier)
            now_ts = asyncio.get_event_loop().time()
            if now_ts - last_cleaned > CLEANUP_INTERVAL:
                await asyncio.to_thread(clean_once, RETENTION_DAYS)
                last_cleaned = now_ts
        except Exception:
            logger.exception("Сбой цикла доставки, повтор через %s с", INTERVAL)
        await asyncio.sleep(INTERVAL)