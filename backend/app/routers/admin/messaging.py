from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.auth import get_current_admin_user
from app.database import get_db
from app.models import (
    User,
    UserChatMessage,
    UserChatRoom,
    UserChatRoomMember,
)
from app.schemas.admin_messaging import (
    ActiveUserMessageLeaderboard,
    AdminMessagingAnalyticsResponse,
    MessagingSummaryStats,
)

router = APIRouter()


@router.get('/analytics', response_model=AdminMessagingAnalyticsResponse)
async def get_messaging_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """Get high-level messaging analytics for admins (summary counts and active user leaderboard).

    For user privacy, individual conversations, group rosters, and message contents are not exposed.
    """
    now = datetime.now(UTC)

    # 1. High-level Summary Metrics
    total_rooms = db.query(func.count(UserChatRoom.id)).scalar() or 0
    total_messages = db.query(func.count(UserChatMessage.id)).scalar() or 0
    active_users = (
        db.query(func.count(func.distinct(UserChatMessage.sender_id)))
        .filter(UserChatMessage.sender_id.isnot(None))
        .scalar()
        or 0
    )

    direct_rooms = (
        db.query(func.count(UserChatRoom.id))
        .filter(UserChatRoom.is_group == False, UserChatRoom.diving_center_id.is_(None))  # noqa: E712
        .scalar()
        or 0
    )
    center_rooms = (
        db.query(func.count(UserChatRoom.id))
        .filter(UserChatRoom.diving_center_id.isnot(None))
        .scalar()
        or 0
    )
    group_rooms = (
        db.query(func.count(UserChatRoom.id))
        .filter(UserChatRoom.is_group == True, UserChatRoom.diving_center_id.is_(None))  # noqa: E712
        .scalar()
        or 0
    )

    messages_last_24h = (
        db.query(func.count(UserChatMessage.id))
        .filter(UserChatMessage.created_at >= now - timedelta(days=1))
        .scalar()
        or 0
    )
    messages_last_7d = (
        db.query(func.count(UserChatMessage.id))
        .filter(UserChatMessage.created_at >= now - timedelta(days=7))
        .scalar()
        or 0
    )
    messages_last_30d = (
        db.query(func.count(UserChatMessage.id))
        .filter(UserChatMessage.created_at >= now - timedelta(days=30))
        .scalar()
        or 0
    )

    summary = MessagingSummaryStats(
        total_rooms=total_rooms,
        total_messages=total_messages,
        active_users=active_users,
        direct_rooms=direct_rooms,
        center_rooms=center_rooms,
        group_rooms=group_rooms,
        messages_last_24h=messages_last_24h,
        messages_last_7d=messages_last_7d,
        messages_last_30d=messages_last_30d,
    )

    # 2. Active Users Leaderboard
    user_msg_subquery = (
        db.query(
            UserChatMessage.sender_id,
            func.count(UserChatMessage.id).label('messages_sent'),
            func.max(UserChatMessage.created_at).label('last_message_at'),
        )
        .filter(UserChatMessage.sender_id.isnot(None))
        .group_by(UserChatMessage.sender_id)
        .subquery()
    )

    user_room_subquery = (
        db.query(
            UserChatRoomMember.user_id,
            func.count(func.distinct(UserChatRoomMember.room_id)).label('rooms_count'),
        )
        .group_by(UserChatRoomMember.user_id)
        .subquery()
    )

    user_rows = (
        db.query(
            User,
            user_msg_subquery.c.messages_sent,
            user_msg_subquery.c.last_message_at,
            func.coalesce(user_room_subquery.c.rooms_count, 0).label('rooms_count'),
        )
        .join(user_msg_subquery, User.id == user_msg_subquery.c.sender_id)
        .outerjoin(user_room_subquery, User.id == user_room_subquery.c.user_id)
        .order_by(desc(user_msg_subquery.c.messages_sent))
        .limit(100)
        .all()
    )

    active_users_list = [
        ActiveUserMessageLeaderboard(
            user_id=u.id,
            username=u.username,
            name=u.name,
            avatar_url=u.avatar_url,
            messages_sent=sent,
            rooms_participated=rooms_cnt,
            last_message_at=last_msg,
        )
        for u, sent, last_msg, rooms_cnt in user_rows
    ]

    return AdminMessagingAnalyticsResponse(
        summary=summary,
        active_users=active_users_list,
    )
