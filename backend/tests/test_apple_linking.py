from datetime import timedelta
from unittest.mock import patch

from app.auth import create_access_token
from app.models import User


@patch("app.routers.users.verify_apple_token")
def test_link_and_unlink_apple(mock_verify, client, db_session, monkeypatch):
    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    monkeypatch.setenv("APPLE_APP_BUNDLE_ID", "blue.divemap.app")
    mock_verify.return_value = {
        "sub": "apple_link_123",
        "email": "local@example.com",
    }
    user = User(
        username="localappleuser",
        email="localapple@example.com",
        password_hash="somehash",
        has_local_password=True,
        enabled=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token(
        data={"sub": user.username}, expires_delta=timedelta(minutes=15)
    )
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Link Apple
    res = client.post(
        "/api/v1/users/me/apple/link",
        json={"identity_token": "valid_token"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["apple_id"] == "apple_link_123"

    db_session.refresh(user)
    assert user.apple_id == "apple_link_123"

    # 2. Unlink Apple (allowed: has real email/password login)
    res = client.delete("/api/v1/users/me/apple/unlink", headers=headers)
    assert res.status_code == 200
    assert res.json()["apple_id"] is None

    db_session.refresh(user)
    assert user.apple_id is None


def test_link_apple_disabled_when_not_configured(client, db_session, monkeypatch):
    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APPLE_APP_BUNDLE_ID", raising=False)
    user = User(
        username="localuser_apple2",
        email="localapple2@example.com",
        password_hash="somehash",
        enabled=True,
    )
    db_session.add(user)
    db_session.commit()

    token = create_access_token(
        data={"sub": user.username}, expires_delta=timedelta(minutes=15)
    )
    headers = {"Authorization": f"Bearer {token}"}

    res = client.post(
        "/api/v1/users/me/apple/link",
        json={"identity_token": "valid_token"},
        headers=headers,
    )
    assert res.status_code == 503
    assert "not configured" in res.json()["detail"].lower()


def test_unlink_apple_blocked_for_apple_only_user(client, db_session):
    """Apple-only users have a real/relay email + random password_hash; cannot unlink."""
    user = User(
        username="appleonly",
        email="appleonly@privaterelay.appleid.com",
        password_hash="random_unused_hash",
        has_local_password=False,
        apple_id="apple_only_1",
        enabled=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token(
        data={"sub": user.username}, expires_delta=timedelta(minutes=15)
    )
    headers = {"Authorization": f"Bearer {token}"}

    res = client.delete("/api/v1/users/me/apple/unlink", headers=headers)
    assert res.status_code == 400
    assert "no other login method" in res.json()["detail"].lower()

    db_session.refresh(user)
    assert user.apple_id == "apple_only_1"


def test_unlink_apple_allowed_with_local_password(client, db_session):
    user = User(
        username="localplusapple",
        email="localplusapple@example.com",
        password_hash="somehash",
        has_local_password=True,
        apple_id="apple_local_1",
        enabled=True,
    )
    db_session.add(user)
    db_session.commit()

    token = create_access_token(
        data={"sub": user.username}, expires_delta=timedelta(minutes=15)
    )
    headers = {"Authorization": f"Bearer {token}"}

    res = client.delete("/api/v1/users/me/apple/unlink", headers=headers)
    assert res.status_code == 200
    assert res.json()["apple_id"] is None


@patch("app.routers.users.verify_apple_token")
def test_link_apple_already_linked_to_another_user(
    mock_verify, client, db_session, monkeypatch
):
    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    mock_verify.return_value = {
        "sub": "apple_collision_999",
        "email": "diver@example.com",
    }
    user1 = User(
        username="user_apple1",
        email="user1@example.com",
        apple_id="apple_collision_999",
        password_hash="somehash",
        enabled=True,
    )
    user2 = User(
        username="user_apple2",
        email="user2@example.com",
        password_hash="somehash",
        enabled=True,
    )
    db_session.add_all([user1, user2])
    db_session.commit()

    token = create_access_token(
        data={"sub": user2.username}, expires_delta=timedelta(minutes=15)
    )
    headers = {"Authorization": f"Bearer {token}"}

    res = client.post(
        "/api/v1/users/me/apple/link",
        json={"identity_token": "valid_token"},
        headers=headers,
    )
    assert res.status_code == 400
    assert "already linked" in res.json()["detail"].lower()
