from datetime import datetime

from app.models import Club, Event, Room


class FakeCatalogRepository:
    def __init__(
        self,
        clubs: list[Club] | None = None,
        rooms: list[Room] | None = None,
    ) -> None:
        self.clubs = list(clubs or [])
        self.rooms = list(rooms or [])

    def club(self, club_id: int) -> Club | None:
        for c in self.clubs:
            if c.id == club_id:
                return c
        return None

    def room(self, room_id: int) -> Room | None:
        for r in self.rooms:
            if r.id == room_id:
                return r
        return None


class FakeEventRepository:
    def __init__(self, events: list[Event] | None = None) -> None:
        self.events = list(events or [])

    def get(self, event_id: int, *, lock: bool = False) -> Event | None:
        for e in self.events:
            if e.id == event_id:
                return e
        return None

    def find_overlapping(
        self,
        room_id: int,
        starts_at: datetime,
        ends_at: datetime,
        exclude_id: int | None = None,
    ) -> Event | None:
        for event in self.events:
            if event.room_id != room_id:
                continue
            if event.status not in ("pending", "published"):
                continue
            if exclude_id is not None and event.id == exclude_id:
                continue
            # Логика полуинтервалов [starts_at, ends_at):
            if event.starts_at < ends_at and event.ends_at > starts_at:
                return event
        return None

    def add(self, event: Event) -> None:
        self.events.append(event)

    def delete(self, event: Event) -> None:
        if event in self.events:
            self.events.remove(event)


class FakeUnitOfWork:
    def __init__(
        self,
        clubs: list[Club] | None = None,
        rooms: list[Room] | None = None,
        events: list[Event] | None = None,
    ) -> None:
        self.catalog = FakeCatalogRepository(clubs=clubs, rooms=rooms)
        self.events = FakeEventRepository(events=events)
        self.flushed = False
        self.committed = False

    def flush(self) -> None:
        self.flushed = True

    def commit(self) -> None:
        self.committed = True