from datetime import datetime

from pydantic import BaseModel


class ActiveUserMessageLeaderboard(BaseModel):
    user_id: int
    username: str
    name: str | None = None
    avatar_url: str | None = None
    messages_sent: int
    rooms_participated: int
    last_message_at: datetime | None = None

    class Config:
        from_attributes = True


class MessagingSummaryStats(BaseModel):
    total_rooms: int
    total_messages: int
    active_users: int
    direct_rooms: int
    center_rooms: int
    group_rooms: int
    messages_last_24h: int
    messages_last_7d: int
    messages_last_30d: int


class AdminMessagingAnalyticsResponse(BaseModel):
    summary: MessagingSummaryStats
    active_users: list[ActiveUserMessageLeaderboard]
