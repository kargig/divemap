from fastapi import status

from app.models import UserChatMessage, UserChatRoom, UserChatRoomMember


class TestAdminMessaging:
    """Test Admin Messaging Analytics endpoints."""

    def test_unauthenticated_access_denied(self, client):
        response = client.get("/api/v1/admin/messaging/analytics")
        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ]

    def test_non_admin_access_forbidden(self, client, auth_headers):
        response = client.get("/api/v1/admin/messaging/analytics", headers=auth_headers)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_analytics_empty(self, client, admin_headers):
        response = client.get(
            "/api/v1/admin/messaging/analytics", headers=admin_headers
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "summary" in data
        assert "active_users" in data
        assert "conversations" not in data  # Privacy protection: conversations omitted
        assert isinstance(data["active_users"], list)
        assert len(data["active_users"]) == 0

    def test_get_analytics_with_data(
        self, client, admin_headers, db_session, test_user
    ):
        # Create a room
        room = UserChatRoom(
            is_group=False,
            encrypted_dek="test_encrypted_dek",
            created_by_id=test_user.id,
        )
        db_session.add(room)
        db_session.commit()

        # Add member to active room
        member = UserChatRoomMember(
            room_id=room.id,
            user_id=test_user.id,
            role="MEMBER",
        )
        db_session.add(member)

        # Add a message to active room
        msg = UserChatMessage(
            room_id=room.id,
            sender_id=test_user.id,
            content=b"encrypted_content_bytes",
            message_type="TEXT",
        )
        db_session.add(msg)
        db_session.commit()

        response = client.get(
            "/api/v1/admin/messaging/analytics", headers=admin_headers
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["summary"]["total_messages"] >= 1
        assert data["summary"]["active_users"] >= 1
        assert "conversations" not in data

        # Check leaderboard
        leaderboard = data["active_users"]
        user_entry = next(
            (u for u in leaderboard if u["user_id"] == test_user.id), None
        )
        assert user_entry is not None
        assert user_entry["messages_sent"] >= 1
        assert user_entry["username"] == test_user.username
