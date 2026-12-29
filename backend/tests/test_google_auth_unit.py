import os
import types

import pytest
from fastapi import HTTPException

from app.google_auth import (
    GoogleAuthError,
    authenticate_google_user,
    get_or_create_google_user,
    validate_google_config,
    verify_google_token,
)
from app.models import User


def test_validate_google_config_missing(monkeypatch):
    import app.google_auth as gauth
    # Ensure all client ID envs are cleared
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_MOBILE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_ALLOWED_CLIENT_IDS", raising=False)
    monkeypatch.setattr(gauth, "GOOGLE_CLIENT_ID", None, raising=False)
    with pytest.raises(ValueError):
        gauth.validate_google_config()


def test_verify_google_token_invalid_format(monkeypatch):
    import app.google_auth as gauth
    # Ensure module-level constant matches
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-client-id")
    monkeypatch.setattr(gauth, "GOOGLE_CLIENT_ID", "dummy-client-id", raising=False)
    with pytest.raises(GoogleAuthError):
        verify_google_token("not-a-jwt")


def test_verify_google_token_success(monkeypatch):
    import app.google_auth as gauth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-client-id")
    monkeypatch.delenv("GOOGLE_MOBILE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_ALLOWED_CLIENT_IDS", raising=False)

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "dummy-client-id",
                "iss": "accounts.google.com",
                "email": "user@example.com",
                "email_verified": True,
                "sub": "google-sub-123",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    info = gauth.verify_google_token("header.payload.sig")
    assert info["email"] == "user@example.com"
    assert info["sub"] == "google-sub-123"


def test_verify_google_token_mobile_client_id_success(monkeypatch):
    import app.google_auth as gauth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-web-client-id")
    monkeypatch.setenv("GOOGLE_MOBILE_CLIENT_ID", "dummy-mobile-client-id")
    monkeypatch.delenv("GOOGLE_ALLOWED_CLIENT_IDS", raising=False)

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "dummy-mobile-client-id",
                "iss": "https://accounts.google.com",
                "email": "mobile_user@example.com",
                "email_verified": True,
                "sub": "google-sub-456",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    info = gauth.verify_google_token("header.payload.sig")
    assert info["email"] == "mobile_user@example.com"
    assert info["sub"] == "google-sub-456"
    assert info["aud"] == "dummy-mobile-client-id"


def test_verify_google_token_allowed_client_ids_success(monkeypatch):
    import app.google_auth as gauth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-web-client-id")
    monkeypatch.setenv("GOOGLE_ALLOWED_CLIENT_IDS", "extra-client-1, extra-client-2")

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "extra-client-2",
                "iss": "accounts.google.com",
                "email": "extra_user@example.com",
                "email_verified": True,
                "sub": "google-sub-789",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    info = gauth.verify_google_token("header.payload.sig")
    assert info["aud"] == "extra-client-2"


def test_verify_google_token_wrong_audience(monkeypatch):
    import app.google_auth as gauth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-web-client-id")
    monkeypatch.setenv("GOOGLE_MOBILE_CLIENT_ID", "dummy-mobile-client-id")

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "unauthorized-client-id",
                "iss": "accounts.google.com",
                "email": "attacker@example.com",
                "sub": "google-sub-bad",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    with pytest.raises(GoogleAuthError) as exc_info:
        gauth.verify_google_token("header.payload.sig")
    assert "Wrong audience" in str(exc_info.value)
    assert "unauthorized-client-id not in allowed client IDs" in str(exc_info.value)


def test_verify_google_token_wrong_issuer(monkeypatch):
    import app.google_auth as gauth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-client-id")

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "dummy-client-id",
                "iss": "https://evil-issuer.com",
                "email": "user@example.com",
                "sub": "google-sub-123",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    with pytest.raises(GoogleAuthError) as exc_info:
        gauth.verify_google_token("header.payload.sig")
    assert "Wrong issuer" in str(exc_info.value)


def test_get_or_create_google_user_existing_updates(db_session):
    # Create existing verified user without google_id or name
    user = User(
        username="existing",
        email="user@example.com",
        password_hash="x",
        enabled=True,
        email_verified=True,
    )
    db_session.add(user)
    db_session.commit()

    info = {
        "email": "user@example.com",
        "sub": "sub-1",
        "name": "Full Name",
        "email_verified": True,
    }
    u = get_or_create_google_user(db_session, info)
    assert u.id == user.id
    assert u.google_id == "sub-1"
    assert u.name == "Full Name"


def test_get_or_create_google_user_rejects_unverified_local_account(db_session):
    user = User(
        username="pre_registered",
        email="victim@example.com",
        password_hash="x",
        enabled=True,
        email_verified=False,
        has_local_password=True,
    )
    db_session.add(user)
    db_session.commit()

    info = {
        "email": "victim@example.com",
        "sub": "sub-victim",
        "email_verified": True,
    }
    with pytest.raises(GoogleAuthError, match="not been verified"):
        get_or_create_google_user(db_session, info)
    db_session.refresh(user)
    assert user.google_id is None
    assert user.email_verified is False


def test_verify_google_token_rejects_unverified_email(monkeypatch):
    import app.google_auth as gauth

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "dummy-client-id")

    class DummyIdToken:
        @staticmethod
        def verify_oauth2_token(token, request, audience=None):
            return {
                "aud": "dummy-client-id",
                "iss": "accounts.google.com",
                "email": "unverified@example.com",
                "email_verified": False,
                "sub": "google-sub-unverified",
            }

    monkeypatch.setattr(gauth, "id_token", DummyIdToken)

    with pytest.raises(GoogleAuthError, match="not verified"):
        gauth.verify_google_token("header.payload.sig")


def test_get_or_create_google_user_blocks_plus_addressed_duplicate(db_session):
    """george+foobar@gmail.com must not create a second account when
    george@gmail.com is already registered."""
    user = User(username="george", email="george@gmail.com", password_hash="x", enabled=True)
    db_session.add(user)
    db_session.commit()

    info = {"email": "george+foobar@gmail.com", "sub": "google-sub-2"}
    with pytest.raises(GoogleAuthError, match="base address"):
        get_or_create_google_user(db_session, info)


def test_get_or_create_google_user_allows_plus_addressed_first_account(db_session):
    """A plus-addressed email whose base address has no account may
    register exactly once."""
    info = {"email": "george+divemap@gmail.com", "sub": "google-sub-3"}
    u = get_or_create_google_user(db_session, info)
    assert u.username == "george"
    assert u.email == "george+divemap@gmail.com"


def test_authenticate_google_user_unauthorized(monkeypatch, db_session):
    import app.google_auth as gauth

    def fake_verify(_token):
        raise gauth.GoogleAuthError("bad token")

    monkeypatch.setattr(gauth, "verify_google_token", fake_verify)
    with pytest.raises(HTTPException) as ei:
        authenticate_google_user("token", db_session)
    assert ei.value.status_code == 401


