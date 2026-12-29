import pytest
from fastapi import status
from app.models import User

def test_archive_self(client, auth_headers, test_user, db_session):
    """User can archive their own account."""
    response = client.delete("/api/v1/users/me", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == "Account archived successfully"
    
    db_session.refresh(test_user)
    assert test_user.deleted_at is not None
    assert test_user.enabled is False

def test_login_after_archive_fails(client, test_user, db_session):
    """Archived user cannot log in."""
    from datetime import datetime, timezone
    test_user.deleted_at = datetime.now(timezone.utc)
    test_user.enabled = False
    db_session.commit()
    
    login_data = {
        "username": test_user.username,
        "password": "TestPassword123!"
    }
    response = client.post("/api/v1/auth/login", json=login_data)
    # The current auth system returns 401/403 for disabled users
    assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]

def test_admin_soft_delete_user(client, admin_headers, test_user, db_session):
    """Admin can soft delete (archive) a user."""
    response = client.delete(f"/api/v1/users/admin/users/{test_user.id}", headers=admin_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == "User archived successfully"
    
    db_session.refresh(test_user)
    assert test_user.deleted_at is not None
    assert test_user.enabled is False

def test_admin_hard_delete_user(client, admin_headers, test_user, db_session):
    """Admin can hard delete a user with force=true."""
    user_id = test_user.id
    response = client.delete(f"/api/v1/users/admin/users/{user_id}?force=true", headers=admin_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == "User permanently deleted"
    
    # Verify user is gone from DB
    deleted_user = db_session.query(User).filter(User.id == user_id).first()
    assert deleted_user is None

def test_admin_restore_user(client, admin_headers, test_user, db_session):
    """Admin can restore an archived user."""
    from datetime import datetime, timezone
    test_user.deleted_at = datetime.now(timezone.utc)
    test_user.enabled = False
    db_session.commit()
    
    response = client.post(f"/api/v1/users/admin/users/{test_user.id}/restore", headers=admin_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == "User restored successfully"
    
    db_session.refresh(test_user)
    assert test_user.deleted_at is None
    assert test_user.enabled is True

def test_restore_user_unauthorized(client, auth_headers, test_user, db_session):
    """Regular user cannot restore accounts."""
    from datetime import datetime, timezone
    test_user.deleted_at = datetime.now(timezone.utc)
    test_user.enabled = False
    db_session.commit()
    
    response = client.post(f"/api/v1/users/admin/users/{test_user.id}/restore", headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN

def test_public_profile_hidden_after_archive(client, test_user, db_session):
    """Archived user profile is not visible to public."""
    username = test_user.username
    from datetime import datetime, timezone
    test_user.deleted_at = datetime.now(timezone.utc)
    test_user.enabled = False
    db_session.commit()
    
    response = client.get(f"/api/v1/users/{username}/public")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_disabled_admin_blocked_across_admin_routes(client, db_session):
    """Disabled admin JWTs cannot access admin routes or re-enable themselves."""
    from app.auth import create_access_token, get_password_hash

    dis_admin = User(
        username="disabledadmin",
        email="disabledadmin@example.com",
        password_hash=get_password_hash("AdminPass123!"),
        enabled=False,
        is_admin=True,
        email_verified=True,
    )
    db_session.add(dis_admin)
    db_session.commit()
    hdr = {"Authorization": f"Bearer {create_access_token({'sub': dis_admin.username})}"}

    assert client.get("/api/v1/users/admin/users", headers=hdr).status_code == 403
    assert (
        client.put(
            f"/api/v1/users/admin/users/{dis_admin.id}",
            json={"enabled": True},
            headers=hdr,
        ).status_code
        == 403
    )


def test_disabled_oauth_login_blocked(client, db_session):
    """Disabled users cannot sign in via Google or Apple OAuth."""
    from unittest.mock import patch

    from app.auth import get_password_hash

    g_user = User(
        username="gdisabled",
        email="gdisabled@example.com",
        password_hash=get_password_hash("Pass12345!"),
        google_id="g-disabled-id",
        enabled=False,
        email_verified=True,
    )
    a_user = User(
        username="adisabled",
        email="adisabled@example.com",
        password_hash=get_password_hash("Pass12345!"),
        apple_id="a-disabled-id",
        enabled=False,
        email_verified=True,
    )
    db_session.add_all([g_user, a_user])
    db_session.commit()

    with patch(
        "app.routers.auth.verify_google_token",
        return_value={
            "sub": "g-disabled-id",
            "email": "gdisabled@example.com",
            "email_verified": True,
        },
    ):
        assert (
            client.post("/api/v1/auth/google-login", json={"token": "t"}).status_code
            == 403
        )

    with (
        patch("app.routers.auth.is_apple_auth_configured", return_value=True),
        patch(
            "app.routers.auth.verify_apple_token",
            return_value={
                "sub": "a-disabled-id",
                "email": "adisabled@example.com",
                "email_verified": "true",
            },
        ),
    ):
        assert (
            client.post(
                "/api/v1/auth/apple-login", json={"identity_token": "t"}
            ).status_code
            == 403
        )


def test_admin_disable_revokes_refresh_tokens_and_pats(
    client, admin_headers, test_user, db_session
):
    """Disabling a user revokes active refresh tokens and deactivates PATs."""
    from types import SimpleNamespace

    from app.auth import get_password_hash
    from app.models import PersonalAccessToken, RefreshToken
    from app.token_service import token_service

    req = SimpleNamespace(
        headers={"User-Agent": "test"}, client=SimpleNamespace(host="127.0.0.1")
    )
    token_service.create_refresh_token(test_user, req, db_session)
    pat = PersonalAccessToken(
        user_id=test_user.id,
        name="cli",
        token_prefix="123456789012",
        token_hash=get_password_hash("dm_pat_123456789012secret"),
        is_active=True,
    )
    db_session.add(pat)
    db_session.commit()

    resp = client.put(
        f"/api/v1/users/admin/users/{test_user.id}",
        json={"enabled": False},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    db_session.refresh(pat)
    assert pat.is_active is False
    active_rt = (
        db_session.query(RefreshToken)
        .filter(RefreshToken.user_id == test_user.id, RefreshToken.is_revoked == False)
        .count()
    )
    assert active_rt == 0


def test_password_change_revokes_refresh_tokens_and_requires_current(
    client, auth_headers, test_user, db_session
):
    """Password changes revoke refresh tokens; PUT /me requires current_password."""
    from types import SimpleNamespace

    from app.token_service import token_service

    req = SimpleNamespace(
        headers={"User-Agent": "test"}, client=SimpleNamespace(host="127.0.0.1")
    )
    rt1 = token_service.create_refresh_token(test_user, req, db_session)
    cp = client.post(
        "/api/v1/users/me/change-password",
        json={"current_password": "TestPass123!", "new_password": "NewPassword456!"},
        headers=auth_headers,
    )
    assert cp.status_code == 200
    assert token_service.refresh_access_token(rt1, req, db_session) is None

    no_cur = client.put(
        "/api/v1/users/me",
        json={"password": "HijackPassword789!"},
        headers=auth_headers,
    )
    assert no_cur.status_code == 400

    rt2 = token_service.create_refresh_token(test_user, req, db_session)
    with_cur = client.put(
        "/api/v1/users/me",
        json={
            "current_password": "NewPassword456!",
            "password": "FinalPassword789!",
        },
        headers=auth_headers,
    )
    assert with_cur.status_code == 200
    assert token_service.refresh_access_token(rt2, req, db_session) is None
