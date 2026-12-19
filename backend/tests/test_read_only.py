from unittest.mock import patch

from fastapi import status

from app.read_only import is_read_only


class TestReadOnlyMode:
    def test_is_read_only_false_by_default(self, monkeypatch):
        monkeypatch.delenv("READ_ONLY", raising=False)
        assert is_read_only() is False

    def test_is_read_only_true_for_true_and_1(self, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        assert is_read_only() is True
        monkeypatch.setenv("READ_ONLY", "1")
        assert is_read_only() is True

    def test_get_health_allowed_when_read_only(self, client, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "healthy"

    def test_get_stats_allowed_when_read_only(self, client, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        response = client.get("/api/v1/stats")
        assert response.status_code == status.HTTP_200_OK

    def test_login_refused_when_read_only(self, client, test_user, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        with patch("app.routers.auth.turnstile_service") as mock_service:
            mock_service.is_enabled.return_value = False
            response = client.post(
                "/api/v1/auth/login",
                json={
                    "username": "testuser",
                    "password": "TestPass123!",
                    "turnstile_token": "valid_token",
                },
            )
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.headers["Retry-After"] == "60"
        assert response.json()["detail"] == "Divemap is read-only on this standby."

    def test_refresh_refused_when_read_only(self, client, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        response = client.post("/api/v1/auth/refresh")
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.headers["Retry-After"] == "60"

    def test_put_refused_when_read_only(self, client, monkeypatch):
        monkeypatch.setenv("READ_ONLY", "true")
        response = client.put("/api/v1/auth/me", json={"name": "Nope"})
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE

    def test_login_works_when_read_only_unset(self, client, test_user, monkeypatch):
        monkeypatch.delenv("READ_ONLY", raising=False)
        with patch("app.routers.auth.turnstile_service") as mock_service:
            mock_service.is_enabled.return_value = False
            response = client.post(
                "/api/v1/auth/login",
                json={
                    "username": "testuser",
                    "password": "TestPass123!",
                    "turnstile_token": "valid_token",
                },
            )
        assert response.status_code == status.HTTP_200_OK
