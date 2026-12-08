import asyncio
from collections.abc import AsyncIterable

from fastapi import APIRouter, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from starlette.concurrency import run_in_threadpool

from app.db import SessionLocal
from app.live import hub, seats_snapshot, viewers_hub

import json

router = APIRouter(prefix="/api/live", tags=["Реальное время"])


def load_snapshot() -> list[dict]:
    with SessionLocal() as session:
        return seats_snapshot(session)


@router.get("/seats", response_class=EventSourceResponse, summary="Поток свободных мест")
async def seats_stream() -> AsyncIterable[ServerSentEvent]:
    subscription = hub.subscribe()
    try:
        snapshot = await run_in_threadpool(load_snapshot)
        yield ServerSentEvent(event="snapshot", data=snapshot, retry=3000)
        while not (subscription.dropped and subscription.queue.empty()):
            payload = await subscription.queue.get()
            yield ServerSentEvent(event="seats", raw_data=payload)
    finally:
        hub.unsubscribe(subscription)

@router.get(
    "/events/{id}/viewers",
    response_class=EventSourceResponse,
    summary="Поток зрителей мероприятия",
)
async def event_viewers_stream(
    id: int,
    request: Request,
) -> AsyncIterable[ServerSentEvent]:
    subscription = viewers_hub.subscribe(id)

    print(
        f"[VIEWERS] CONNECT event={id}, "
        f"count={viewers_hub.count(id)}",
        flush=True,
    )

    try:
        yield ServerSentEvent(
            event="viewers",
            raw_data=json.dumps({
                "event_id": id,
                "count": viewers_hub.count(id),
            }),
        )

        while True:
            if await request.is_disconnected():
                break

            try:
                payload = await asyncio.wait_for(
                    subscription.queue.get(),
                    timeout=1.0,
                )

                yield ServerSentEvent(
                    event="viewers",
                    raw_data=payload,
                )

            except asyncio.TimeoutError:
                if await request.is_disconnected():
                    break

                yield ServerSentEvent(comment="ping")

    finally:
        viewers_hub.unsubscribe(id, subscription)

        print(
            f"[VIEWERS] DISCONNECT event={id}, "
            f"count={viewers_hub.count(id)}",
            flush=True,
        )

