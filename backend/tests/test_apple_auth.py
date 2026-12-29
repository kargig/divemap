from unittest.mock import MagicMock, patch

import jwt
import pytest

from app.apple_auth import (
    AppleAuthError,
    _generate_valid_username,
    get_allowed_audiences,
    get_apple_client_id,
    get_or_create_apple_user,
    is_apple_auth_configured,
    verify_apple_token,
)
from app.models import User


def test_is_apple_auth_configured(monkeypatch):
    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APPLE_APP_BUNDLE_ID", raising=False)
    assert is_apple_auth_configured() is False

    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    assert is_apple_auth_configured() is True

    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    monkeypatch.setenv("APPLE_APP_BUNDLE_ID", "blue.divemap.app")
    assert is_apple_auth_configured() is True


def test_get_apple_client_id(monkeypatch):
    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    assert get_apple_client_id() is None

    monkeypatch.setenv("APPLE_CLIENT_ID", "  blue.divemap.app.web  ")
    assert get_apple_client_id() == "blue.divemap.app.web"


def test_get_allowed_audiences_no_fallback(monkeypatch):
    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APPLE_APP_BUNDLE_ID", raising=False)
    assert get_allowed_audiences() == []

    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    assert get_allowed_audiences() == ["blue.divemap.app.web"]


def test_verify_apple_token_not_configured(monkeypatch):
    monkeypatch.delenv("APPLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APPLE_APP_BUNDLE_ID", raising=False)
    with pytest.raises(AppleAuthError, match="not configured"):
        verify_apple_token("header.payload.signature")


def test_verify_apple_token_empty():
    with pytest.raises(AppleAuthError, match="Token is required"):
        verify_apple_token("")

    with pytest.raises(AppleAuthError, match="Token is required"):
        verify_apple_token(None)  # type: ignore


def test_verify_apple_token_invalid_format():
    with pytest.raises(AppleAuthError, match="Invalid token format"):
        verify_apple_token("invalid.token")


def test_verify_apple_token_success(monkeypatch):
    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    fake_token = "header.payload.signature"
    expected_claims = {
        "iss": "https://appleid.apple.com",
        "aud": "blue.divemap.app.web",
        "sub": "001234.appleid",
        "email": "diver@privaterelay.appleid.com",
    }

    mock_jwks = MagicMock()
    mock_key = MagicMock()
    mock_key.key = "fake-public-key"
    mock_jwks.get_signing_key_from_jwt.return_value = mock_key

    with patch("jwt.decode", return_value=expected_claims):
        claims = verify_apple_token(fake_token, jwks_client=mock_jwks)
        assert claims["sub"] == "001234.appleid"
        assert claims["email"] == "diver@privaterelay.appleid.com"


def test_verify_apple_token_expired(monkeypatch):
    monkeypatch.setenv("APPLE_CLIENT_ID", "blue.divemap.app.web")
    fake_token = "header.payload.signature"

    mock_jwks = MagicMock()
    mock_key = MagicMock()
    mock_key.key = "fake-public-key"
    mock_jwks.get_signing_key_from_jwt.return_value = mock_key

    with patch("jwt.decode", side_effect=jwt.ExpiredSignatureError("Token expired")):
        with pytest.raises(AppleAuthError, match="Apple token has expired"):
            verify_apple_token(fake_token, jwks_client=mock_jwks)


def test_generate_valid_username():
    mock_db = MagicMock()
    # No existing user with this username
    mock_db.query.return_value.filter.return_value.first.return_value = None

    username = _generate_valid_username(mock_db, "ocean.diver+apple@example.com")
    assert username == "ocean_diver"


def test_generate_valid_username_custom_domain():
    mock_db = MagicMock()
    # No existing user with this username
    mock_db.query.return_value.filter.return_value.first.return_value = None

    assert _generate_valid_username(mock_db, "sales@scubafoobar.com") == "sales_scubafoobar"


def test_get_or_create_apple_user_missing_sub():
    mock_db = MagicMock()
    with pytest.raises(AppleAuthError, match="missing 'sub' claim"):
        get_or_create_apple_user(mock_db, {})


def test_get_or_create_apple_user_existing_apple_id():
    mock_db = MagicMock()
    existing_user = User(
        id=1,
        username="existing_diver",
        email="diver@example.com",
        apple_id="apple.001",
        name=None,
    )
    mock_db.query.return_value.filter.return_value.first.return_value = existing_user

    user = get_or_create_apple_user(
        mock_db,
        {"sub": "apple.001", "email": "diver@example.com"},
        {"name": {"firstName": "Jacques", "lastName": "Cousteau"}},
    )

    assert user.id == 1
    assert user.name == "Jacques Cousteau"
    mock_db.commit.assert_called()


def test_get_or_create_apple_user_link_by_email():
    mock_db = MagicMock()
    existing_user = User(
        id=2,
        username="email_diver",
        email="diver@example.com",
        apple_id=None,
        email_verified=True,
        has_local_password=True,
    )
    # First query by apple_id returns None, second by email returns existing_user
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        None,
        existing_user,
    ]

    user = get_or_create_apple_user(
        mock_db,
        {"sub": "apple.002", "email": "diver@example.com", "email_verified": "true"},
    )

    assert user.apple_id == "apple.002"
    assert user.email_verified is True
    mock_db.commit.assert_called()


def test_get_or_create_apple_user_rejects_unverified_local_account():
    mock_db = MagicMock()
    existing_user = User(
        id=3,
        username="pre_reg",
        email="victim@example.com",
        apple_id=None,
        email_verified=False,
        has_local_password=True,
    )
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        None,
        existing_user,
    ]

    with pytest.raises(AppleAuthError, match="not been verified"):
        get_or_create_apple_user(
            mock_db,
            {
                "sub": "apple.003",
                "email": "victim@example.com",
                "email_verified": "true",
            },
        )
    assert existing_user.apple_id is None
    assert existing_user.email_verified is False
    mock_db.commit.assert_not_called()


def test_get_or_create_apple_user_new_user():
    mock_db = MagicMock()
    # Both queries return None (user not found by apple_id or email)
    # And username collision check returns None
    mock_db.query.return_value.filter.return_value.first.return_value = None

    user = get_or_create_apple_user(
        mock_db,
        {"sub": "apple.003", "email": "new.diver@privaterelay.appleid.com"},
        {"name": {"firstName": "Sylvia", "lastName": "Earle"}},
    )

    assert user.email == "new.diver@privaterelay.appleid.com"
    assert user.apple_id == "apple.003"
    assert user.name == "Sylvia Earle"
    assert user.email_verified is True
    assert mock_db.add.called
    assert mock_db.add.call_args_list[0][0][0] == user
    mock_db.commit.assert_called()
