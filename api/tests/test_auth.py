from starlette.testclient import TestClient
from app.main import app

def test_login_same_response_for_wrong_password_and_unknown_email(client_for, world):
    client = TestClient(app, base_url="https://testserver")

    # Неверный пароль к существующему пользователю
    resp_wrong_pw = client.post(
        "/api/auth/login",
        json={"email": world["anna"].email, "password": "wrong-password-999"},
    )
    # Несуществующий email
    resp_unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nonexistent_user_12345@test.local", "password": "any-password"},
    )

    assert resp_wrong_pw.status_code == 401
    assert resp_unknown_email.status_code == 401
    # Ответы должны быть идентичными для предотвращения перебора пользователей
    assert resp_wrong_pw.json() == resp_unknown_email.json()


def test_logout_invalidates_session(client_for, world):
    client = client_for(world["anna"])

    # До выхода запрос авторизован
    assert client.get("/api/auth/me").status_code == 200

    # Выполняем выход
    logout_resp = client.post("/api/auth/logout")
    assert logout_resp.status_code in (200, 204)

    # После выхода сессия недействительна -> 401
    assert client.get("/api/auth/me").status_code == 401