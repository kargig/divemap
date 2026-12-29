import pytest
from fastapi import status
from unittest.mock import patch, AsyncMock
import uuid
from app.models import ChatSession

class TestChatAPIIDOR:
    
    @pytest.mark.asyncio
    @patch("app.services.chat.chat_service.openai_service.get_chat_completion", new_callable=AsyncMock)
    async def test_chat_session_message_idor(self, mock_openai, client, auth_headers_other_user, test_user, db_session):
        """Test that a user cannot append messages to another user's chat session."""
        # Create a session belonging to test_user (User A)
        session_id = str(uuid.uuid4())
        session = ChatSession(id=session_id, user_id=test_user.id)
        db_session.add(session)
        db_session.commit()
        
        mock_openai.side_effect = [("Hi", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15})]
        
        # Try to use this session_id to send a message as auth_headers_other_user (User B)
        response = client.post("/api/v1/chat/message", json={
            "message": "Hi",
            "history": [],
            "session_id": session_id
        }, headers=auth_headers_other_user)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "Not authorized" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_chat_session_detail_idor(self, client, auth_headers_other_user, test_user, db_session):
        """Test that a user cannot view the transcript of another user's chat session."""
        # Create a session belonging to test_user (User A)
        session_id = str(uuid.uuid4())
        session = ChatSession(id=session_id, user_id=test_user.id)
        db_session.add(session)
        db_session.commit()
        
        # Try to access the session details as auth_headers_other_user (User B)
        response = client.get(f"/api/v1/chat/sessions/{session_id}", headers=auth_headers_other_user)
        
        # Should return 404 to avoid leaking the existence of the session entirely
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "Chat session not found" in response.json()["detail"]

    def test_context_resolver_private_dive_owner_scoped(
        self, db_session, test_user, test_user_other, test_dive_site
    ):
        """resolve_page_context must not leak private dive logs to non-owners or disabled users."""
        from datetime import date

        from app.models import Dive
        from app.services.chat.context_resolver import resolve_page_context

        priv_dive = Dive(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            dive_date=date(2026, 2, 1),
            max_depth=30.0,
            duration=40,
            is_private=True,
            dive_information="PRIVATE-MARKER-XYZ",
            gas_bottles_used="TX18/45",
        )
        pub_dive = Dive(
            user_id=test_user.id,
            dive_site_id=test_dive_site.id,
            dive_date=date(2026, 2, 2),
            max_depth=20.0,
            duration=30,
            is_private=False,
            dive_information="PUBLIC-MARKER-ABC",
        )
        db_session.add_all([priv_dive, pub_dive])
        db_session.commit()

        ctx_other = resolve_page_context(
            db_session, {"path": f"/dives/{priv_dive.id}"}, test_user_other
        )
        assert "PRIVATE-MARKER-XYZ" not in ctx_other
        assert "TX18/45" not in ctx_other

        ctx_owner = resolve_page_context(
            db_session, {"path": f"/dives/{priv_dive.id}"}, test_user
        )
        assert "PRIVATE-MARKER-XYZ" in ctx_owner

        ctx_pub = resolve_page_context(
            db_session, {"path": f"/dives/{pub_dive.id}"}, test_user_other
        )
        assert "PUBLIC-MARKER-ABC" in ctx_pub

        test_user.enabled = False
        db_session.commit()
        ctx_disabled = resolve_page_context(
            db_session, {"path": f"/dives/{priv_dive.id}"}, test_user
        )
        assert "PRIVATE-MARKER-XYZ" not in ctx_disabled
