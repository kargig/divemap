from datetime import UTC

import pytest
from fastapi import status


class TestUsers:
    """Test users endpoints."""

    def test_get_current_user_success(self, client, auth_headers, test_user):
        """Test getting current user profile with valid authentication."""
        response = client.get("/api/v1/auth/me", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["username"] == test_user.username
        assert data["email"] == test_user.email
        assert data["is_admin"] == test_user.is_admin
        assert "enabled" in data

    def test_get_current_user_unauthorized(self, client):
        """Test getting current user profile without authentication."""
        response = client.get("/api/v1/auth/me")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_current_user_success(self, client, auth_headers, test_user):
        """Test updating current user profile successfully.

        Note: username and email cannot be updated by regular users.
        """
        update_data = {
            "name": "Updated Name",
            "username": "should_be_ignored",
            "email": "should_be_ignored@example.com",
        }

        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == "Updated Name"
        # Username and email should remain unchanged
        assert data["username"] == test_user.username
        assert data["email"] == test_user.email

    def test_update_current_user_unauthorized(self, client):
        """Test updating current user profile without authentication."""
        update_data = {"name": "updatedname"}

        response = client.put("/api/v1/users/me", json=update_data)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_current_user_invalid_data(self, client, auth_headers):
        """Test updating current user with invalid data."""
        update_data = {
            "name": "",  # Too short (min_length=1)
            "password": "short",  # Too short (min_length=8)
        }

        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_current_user_partial(self, client, auth_headers, test_user):
        """Test updating current user with partial data."""
        update_data = {"name": "partialupdate"}

        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == "partialupdate"
        assert data["email"] == test_user.email  # Should remain unchanged

    def test_update_current_user_name(self, client, auth_headers, test_user):
        """Test updating current user name field."""
        update_data = {"name": "John Doe"}

        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == "John Doe"
        assert data["username"] == test_user.username  # Should remain unchanged
        assert data["email"] == test_user.email  # Should remain unchanged

    def test_update_current_user_name_empty(self, client, auth_headers, test_user):
        """Test updating current user name field to empty string (should be rejected)."""
        update_data = {"name": ""}

        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_username_success(self, client, auth_headers):
        """Test successfully updating a username."""
        update_data = {"username": "new_awesome_name"}
        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "new_awesome_name"

    def test_update_username_restricted(self, client, auth_headers):
        """Test that restricted usernames are rejected."""
        update_data = {"username": "Admin"}
        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )
        assert response.status_code == 400
        assert "reserved" in response.json()["detail"].lower()

    def test_update_username_restricted_generic_role(self, client, auth_headers):
        """Test that generic role usernames (sales, info) are rejected."""
        update_data = {"username": "sales"}
        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )
        assert response.status_code == 400
        assert "reserved" in response.json()["detail"].lower()

    def test_update_username_taken(self, client, auth_headers, test_user_other):
        """Test that taking an existing username is rejected."""
        update_data = {"username": test_user_other.username}
        response = client.put(
            "/api/v1/users/me", json=update_data, headers=auth_headers
        )
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
        # Empty string should be rejected due to min_length=1 validation


class TestAdminUserManagement:
    """Test admin user management endpoints."""

    def test_list_all_users_admin(self, client, admin_headers):
        """Test listing all users as admin."""
        response = client.get("/api/v1/users/admin/users", headers=admin_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        # Check that all required fields are present
        for user in data:
            assert "id" in user
            assert "username" in user
            assert "email" in user
            assert "is_admin" in user
            assert "is_moderator" in user
            assert "enabled" in user
            assert "created_at" in user

    def test_list_all_users_moderator_forbidden(self, client, moderator_headers):
        """Test listing all users as moderator (should be forbidden)."""
        response = client.get("/api/v1/users/admin/users", headers=moderator_headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in response.json()["detail"]

    def test_list_all_users_regular_user(self, client, auth_headers):
        """Test listing all users as regular user."""
        response = client.get("/api/v1/users/admin/users", headers=auth_headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in response.json()["detail"]

    def test_list_all_users_unauthorized(self, client):
        """Test listing all users without authentication."""
        response = client.get("/api/v1/users/admin/users")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_user_admin(self, client, admin_headers):
        """Test creating a new user as admin."""
        user_data = {
            "username": "newadminuser",
            "email": "newadmin@example.com",
            "password": "password123",
            "is_admin": False,
            "is_moderator": True,
            "enabled": True,
        }

        response = client.post(
            "/api/v1/users/admin/users", json=user_data, headers=admin_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["username"] == "newadminuser"
        assert data["email"] == "newadmin@example.com"
        assert data["is_admin"] is False
        assert data["is_moderator"] is True
        assert data["enabled"] is True

    def test_create_user_non_admin(self, client, auth_headers):
        """Test creating a new user as non-admin user."""
        user_data = {
            "username": "newuser",
            "email": "new@example.com",
            "password": "password123",
        }

        response = client.post(
            "/api/v1/users/admin/users", json=user_data, headers=auth_headers
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in response.json()["detail"]

    def test_create_user_duplicate_username(self, client, admin_headers, test_user):
        """Test creating user with duplicate username."""
        user_data = {
            "username": "testuser",  # Already exists
            "email": "different@example.com",
            "password": "password123",
        }

        response = client.post(
            "/api/v1/users/admin/users", json=user_data, headers=admin_headers
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Username or email already registered" in response.json()["detail"]

    def test_create_user_duplicate_email(self, client, admin_headers, test_user):
        """Test creating user with duplicate email."""
        user_data = {
            "username": "differentuser",
            "email": "test@example.com",  # Already exists
            "password": "password123",
        }

        response = client.post(
            "/api/v1/users/admin/users", json=user_data, headers=admin_headers
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Username or email already registered" in response.json()["detail"]

    def test_create_user_invalid_data(self, client, admin_headers):
        """Test creating user with invalid data."""
        user_data = {
            "username": "a",  # Too short
            "email": "invalid-email",
            "password": "123",  # Too short
        }

        response = client.post(
            "/api/v1/users/admin/users", json=user_data, headers=admin_headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_user_admin(self, client, admin_headers, test_user):
        """Test updating user as admin."""
        update_data = {
            "username": "updatedbyadmin",
            "email": "updatedbyadmin@example.com",
            "is_admin": True,
            "is_moderator": False,
            "enabled": False,
        }

        response = client.put(
            f"/api/v1/users/admin/users/{test_user.id}",
            json=update_data,
            headers=admin_headers,
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["username"] == "updatedbyadmin"
        assert data["email"] == "updatedbyadmin@example.com"
        assert data["is_admin"] is True
        assert data["is_moderator"] is False
        assert data["enabled"] is False

    def test_update_user_non_admin(self, client, auth_headers, test_user):
        """Test updating user as non-admin user."""
        update_data = {"username": "updatedbyuser"}

        response = client.put(
            f"/api/v1/users/admin/users/{test_user.id}",
            json=update_data,
            headers=auth_headers,
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in response.json()["detail"]

    def test_update_user_not_found(self, client, admin_headers):
        """Test updating non-existent user."""
        update_data = {"username": "updateduser"}

        response = client.put(
            "/api/v1/users/admin/users/999", json=update_data, headers=admin_headers
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "User not found" in response.json()["detail"]

    def test_update_user_partial(self, client, admin_headers, test_user):
        """Test updating user with partial data."""
        update_data = {"enabled": False}

        response = client.put(
            f"/api/v1/users/admin/users/{test_user.id}",
            json=update_data,
            headers=admin_headers,
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["enabled"] is False
        # Other fields should remain unchanged
        assert data["username"] == test_user.username
        assert data["email"] == test_user.email

    def test_delete_user_admin(self, client, admin_headers, test_user):
        """Test deleting user as admin."""
        response = client.delete(
            f"/api/v1/users/admin/users/{test_user.id}", headers=admin_headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert "User archived successfully" in response.json()["message"]

    def test_delete_user_non_admin(self, client, auth_headers, test_user):
        """Test deleting user as non-admin user."""
        response = client.delete(
            f"/api/v1/users/admin/users/{test_user.id}", headers=auth_headers
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in response.json()["detail"]

    def test_delete_user_not_found(self, client, admin_headers):
        """Test deleting non-existent user."""
        response = client.delete("/api/v1/users/admin/users/999", headers=admin_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "User not found" in response.json()["detail"]

    def test_delete_own_account(self, client, admin_headers, test_admin_user):
        """Test admin trying to delete their own account."""
        response = client.delete(
            f"/api/v1/users/admin/users/{test_admin_user.id}", headers=admin_headers
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Cannot delete your own account" in response.json()["detail"]

    def test_update_user_password_admin(self, client, admin_headers, test_user):
        """Test updating user password as admin."""
        new_password = "newpassword123"
        update_data = {"password": new_password}

        response = client.put(
            f"/api/v1/users/admin/users/{test_user.id}",
            json=update_data,
            headers=admin_headers,
        )

        assert response.status_code == status.HTTP_200_OK

        # Verify password login
        login_data = {"username": test_user.username, "password": new_password}
        login_response = client.post("/api/v1/auth/login", json=login_data)
        assert login_response.status_code == status.HTTP_200_OK
        assert "access_token" in login_response.json()


class TestPublicUserProfile:
    """Test public user profile endpoints."""

    def test_get_user_public_profile_success(
        self, client, test_user, test_diving_organization, db_session
    ):
        """Test getting public profile for an existing user."""
        # Create a certification for the user
        from app.models import UserCertification

        certification = UserCertification(
            user_id=test_user.id,
            diving_organization_id=test_diving_organization.id,
            certification_level="Advanced Open Water",
            is_active=True,
        )
        db_session.add(certification)
        db_session.commit()

        response = client.get(f"/api/v1/users/{test_user.username}/public")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check required fields
        assert data["username"] == test_user.username
        assert data["avatar_url"] is None  # No avatar set
        assert data["number_of_dives"] == test_user.number_of_dives
        assert "member_since" in data
        assert "certifications" in data
        assert "stats" in data

        # Check stats structure
        assert "dive_sites_rated" in data["stats"]
        assert "comments_posted" in data["stats"]
        assert isinstance(data["stats"]["dive_sites_rated"], int)
        assert isinstance(data["stats"]["comments_posted"], int)

        # Check certifications
        assert len(data["certifications"]) == 1
        cert = data["certifications"][0]
        assert cert["certification_level"] == "Advanced Open Water"
        assert cert["is_active"] is True
        assert "diving_organization" in cert
        assert cert["diving_organization"]["name"] == test_diving_organization.name
        assert (
            cert["diving_organization"]["acronym"] == test_diving_organization.acronym
        )

    def test_get_user_public_profile_not_found(self, client):
        """Test getting public profile for non-existent user."""
        response = client.get("/api/v1/users/nonexistentuser/public")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "User not found" in response.json()["detail"]

    def test_get_user_public_profile_disabled_user(self, client, db_session):
        """Test getting public profile for disabled user."""
        from app.models import User

        disabled_user = User(
            username="disableduser",
            email="disabled@example.com",
            password_hash="hashed_password",
            enabled=False,
        )
        db_session.add(disabled_user)
        db_session.commit()

        response = client.get("/api/v1/users/disableduser/public")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "User not found" in response.json()["detail"]

    def test_get_user_public_profile_with_avatar(self, client, test_user, db_session):
        """Test getting public profile for user with avatar."""
        # Update user to have an avatar
        test_user.avatar_url = "https://example.com/avatar.jpg"
        db_session.commit()

        response = client.get(f"/api/v1/users/{test_user.username}/public")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["avatar_url"] == "https://example.com/avatar.jpg"

    def test_get_user_public_profile_with_activity(
        self, client, test_user, test_dive_site, test_diving_center, db_session
    ):
        """Test getting public profile for user with activity."""
        # Create some ratings and comments
        from app.models import CenterComment, SiteComment, SiteRating

        # Add a site rating
        site_rating = SiteRating(
            dive_site_id=test_dive_site.id, user_id=test_user.id, score=4
        )
        db_session.add(site_rating)

        # Add a site comment
        site_comment = SiteComment(
            dive_site_id=test_dive_site.id,
            user_id=test_user.id,
            comment_text="Great dive site!",
        )
        db_session.add(site_comment)

        # Add a center comment
        center_comment = CenterComment(
            diving_center_id=test_diving_center.id,
            user_id=test_user.id,
            comment_text="Excellent service!",
        )
        db_session.add(center_comment)

        db_session.commit()

        response = client.get(f"/api/v1/users/{test_user.username}/public")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check stats
        assert data["stats"]["dive_sites_rated"] == 1
        assert (
            data["stats"]["comments_posted"] == 2
        )  # 1 site comment + 1 center comment

    def test_get_user_public_profile_no_activity(self, client, test_user):
        """Test getting public profile for user with no activity."""
        response = client.get(f"/api/v1/users/{test_user.username}/public")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check stats are zero
        assert data["stats"]["dive_sites_rated"] == 0
        assert data["stats"]["comments_posted"] == 0
        assert len(data["certifications"]) == 0

    def test_get_user_public_profile_special_characters(self, client):
        """Test getting public profile with special characters in username."""
        response = client.get("/api/v1/users/user@123/public")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "User not found" in response.json()["detail"]

    def test_get_user_public_profile_empty_username(self, client):
        """Test getting public profile with empty username."""
        response = client.get("/api/v1/users//public")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_user_visited_sites_and_unique_count(
        self, client, test_user, test_dive_site, db_session, auth_headers
    ):
        """Test getting visited sites list and unique visited count in profile stats with proper privacy checks."""
        from datetime import date

        from app.models import Dive

        # Create some logged dives for the user on the test dive site
        dive1 = Dive(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            dive_date=date(2026, 6, 1),
            is_private=False,
        )
        dive2 = Dive(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            dive_date=date(2026, 6, 2),
            is_private=False,
        )
        db_session.add(dive1)
        db_session.add(dive2)
        db_session.commit()

        # Check unique_dive_sites_logged in public profile endpoint
        response = client.get(f"/api/v1/users/{test_user.username}/public")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["stats"]["unique_dive_sites_logged"] == 1

        # 1. Check visited-sites list without authentication (should return 403 due to FastAPI HTTPBearer default)
        response_unauth = client.get(
            f"/api/v1/users/{test_user.username}/visited-sites"
        )
        assert response_unauth.status_code == status.HTTP_403_FORBIDDEN

        # 2. Check visited-sites list as the owner themselves (should succeed)
        response_visited = client.get(
            f"/api/v1/users/{test_user.username}/visited-sites", headers=auth_headers
        )
        assert response_visited.status_code == status.HTTP_200_OK
        visited_data = response_visited.json()
        assert len(visited_data) == 1
        assert visited_data[0]["dive_site"]["id"] == test_dive_site.id
        assert visited_data[0]["visit_count"] == 2

        # 3. Check visited-sites list of another user as a regular user (should return 403)
        # Create another user and get their token/headers
        from app.auth import get_password_hash
        from app.models import User

        other_user = User(
            username="other_stalker",
            email="other_stalker@example.com",
            password_hash=get_password_hash("securepass123"),
            enabled=True,
            email_verified=True,
        )
        db_session.add(other_user)
        db_session.commit()

        # Login as the other user to get auth headers
        login_response = client.post(
            "/api/v1/auth/login",
            json={"username": "other_stalker", "password": "securepass123"},
        )
        assert login_response.status_code == status.HTTP_200_OK
        other_token = login_response.json()["access_token"]
        other_headers = {"Authorization": f"Bearer {other_token}"}

        # Attempt to access test_user's visited sites as other_stalker
        response_forbidden = client.get(
            f"/api/v1/users/{test_user.username}/visited-sites", headers=other_headers
        )
        assert response_forbidden.status_code == status.HTTP_403_FORBIDDEN
        assert "not authorized to view" in response_forbidden.json()["detail"]


class TestUserProfileFeedbackHistory:
    def test_get_my_comments_success(
        self, client, test_user, test_dive_site, db_session, auth_headers
    ):
        """Test retrieving comments made by the current user with pagination"""
        from datetime import datetime, timedelta, timezone

        from app.models import SiteComment

        # Create some comments for the user with distinct timestamps for sorting
        now = datetime.now(UTC)
        comment1 = SiteComment(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            comment_text="Great dive site!",
            created_at=now - timedelta(minutes=5),
        )
        comment2 = SiteComment(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            comment_text="Visibility was okay.",
            created_at=now,
        )
        db_session.add(comment1)
        db_session.add(comment2)
        db_session.commit()

        # Retrieve comments
        response = client.get("/api/v1/users/me/comments", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2
        assert data["items"][0]["comment_text"] == "Visibility was okay."  # desc order
        assert data["items"][0]["dive_site"]["id"] == test_dive_site.id
        assert data["items"][0]["dive_site"]["name"] == test_dive_site.name

    def test_get_my_comments_unauthorized(self, client):
        """Test retrieving comments without authorization fails"""
        response = client.get("/api/v1/users/me/comments")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_my_ratings_success(
        self, client, test_user, test_dive_site, db_session, auth_headers
    ):
        """Test retrieving ratings submitted by the current user with pagination"""
        from app.models import SiteRating

        # Create some ratings for the user
        rating1 = SiteRating(
            user_id=test_user.id, dive_site_id=test_dive_site.id, score=4
        )
        db_session.add(rating1)
        db_session.commit()

        # Retrieve ratings
        response = client.get("/api/v1/users/me/ratings", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["score"] == 4
        assert data["items"][0]["dive_site"]["id"] == test_dive_site.id
        assert data["items"][0]["dive_site"]["name"] == test_dive_site.name

    def test_get_my_ratings_unauthorized(self, client):
        """Test retrieving ratings without authorization fails"""
        response = client.get("/api/v1/users/me/ratings")
        assert response.status_code == status.HTTP_403_FORBIDDEN
