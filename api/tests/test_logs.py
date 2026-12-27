import json
import logging
import io

from starlette.testclient import TestClient

from app.logs import JsonFormatter, RequestIdFilter, request_id_var
from app.main import app


def test_registration_rejected_logs_reason(client_for, world, make_event, caplog):
    event = make_event(capacity=1)
    anna = client_for(world["anna"])
    boris = client_for(world["boris"])

    # Заполняем единственное место
    assert anna.post(f"/api/events/{event.id}/registrations").status_code == 201

    # Попытка записаться, когда мест нет -> 409
    with caplog.at_level(logging.INFO, logger="app.registrations"):
        resp = boris.post(f"/api/events/{event.id}/registrations")
        assert resp.status_code == 409

    record = next(r for r in caplog.records if getattr(r, "action", None) == "register_rejected")
    assert record.reason == "no_seats"
    assert record.event_id == event.id
    assert record.user_id == world["boris"].id


def test_login_failed_logs_warning_with_email(caplog):
    client = TestClient(app, base_url="https://testserver")
    with caplog.at_level(logging.WARNING, logger="app.auth"):
        resp = client.post("/api/auth/login", json={"email": "intruder@test.local", "password": "wrong"})
        assert resp.status_code == 401

    record = next(r for r in caplog.records if getattr(r, "action", None) == "login_failed")
    assert record.levelno == logging.WARNING
    assert record.email == "intruder@test.local"


def test_unhandled_exception_logs_error_and_returns_500(caplog):
    @app.get("/api/test-crash-simulation-route")
    def crash_endpoint():
        raise RuntimeError("Тестовый сбой сервера")

    client = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="app.error"):
        response = client.get("/api/test-crash-simulation-route")
        assert response.status_code == 500
        assert response.json() == {"detail": "Внутренняя ошибка сервера"}

    record = next(r for r in caplog.records if r.name == "app.error" and r.levelno == logging.ERROR)
    assert "Тестовый сбой сервера" in record.getMessage()
    assert record.exc_info is not None


def test_json_formatter_produces_valid_json():
    token = request_id_var.set("test-request-id-123")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())

    logger = logging.getLogger("test.json.formatter")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)

    try:
        logger.info("Проверка структуры JSON", extra={"custom_tag": "audit"})
        output = stream.getvalue().strip()
        data = json.loads(output)

        assert data["level"] == "INFO"
        assert data["request_id"] == "test-request-id-123"
        assert data["message"] == "Проверка структуры JSON"
        assert data["custom_tag"] == "audit"
    finally:
        request_id_var.reset(token)
        logger.removeHandler(handler)
