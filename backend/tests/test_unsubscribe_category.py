from fastapi import status

from app.services.unsubscribe_token_service import unsubscribe_token_service


def test_unsubscribe_redirect_includes_allowlisted_category(
    client, db_session, test_user
):
    token_obj = unsubscribe_token_service.get_or_create_unsubscribe_token(
        test_user.id, db_session
    )

    response = client.get(
        f"/api/v1/unsubscribe?token={token_obj.token}&category=new_dive_sites",
        follow_redirects=False,
    )

    assert response.status_code == status.HTTP_302_FOUND
    assert "success=true" in response.headers["location"]
    assert "category=new_dive_sites" in response.headers["location"]


def test_unsubscribe_rejects_unknown_category(client, db_session, test_user):
    token_obj = unsubscribe_token_service.get_or_create_unsubscribe_token(
        test_user.id, db_session
    )

    response = client.get(
        (
            f"/api/v1/unsubscribe?token={token_obj.token}"
            "&category=new_dive_sites%26next=https://evil.example"
        ),
        follow_redirects=False,
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
