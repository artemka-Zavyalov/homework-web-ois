import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.live import hub
from app.logs import RequestLogMiddleware, setup_logging
from app.routers import auth, registrations, catalog, events, me, system, live
from app.admin import setup_admin
from app.settings import settings

from starlette.responses import JSONResponse

setup_logging(settings)

TAGS = [
    {"name": "Мероприятия", "description": "Афиша: создание, просмотр, изменение и удаление."},
    {"name": "Записи", "description": "Запись студентов на мероприятия."},
    {"name": "Вход", "description": "Регистрация, вход и выход. Сессия хранится в cookie `session`."},
    {"name": "Реальное время", "description": "Потоки Server-Sent Events."},
    {"name": "Справочники", "description": "Клубы и аудитории."},
    {"name": "Служебное", "description": "Проверка, что сервис жив."},
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    listener = asyncio.create_task(hub.listen())
    yield
    listener.cancel()

app = FastAPI(
    lifespan=lifespan,
    title="WEB-ОИС API",
    description="API студенческой афиши мероприятий. Бизнес-правила BR-1…BR-10 — в docs/tz.md.",
    version="0.6.0",
    openapi_tags=TAGS,
)

error_log = logging.getLogger("app.error")

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    error_log.error("Необработанное исключение: %s", exc, exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера"})

app.add_middleware(RequestLogMiddleware)

app.include_router(system.router)
app.include_router(catalog.router)
app.include_router(events.router)
app.include_router(auth.router)
app.include_router(registrations.router)
app.include_router(me.router)
app.include_router(live.router)

setup_admin(app)