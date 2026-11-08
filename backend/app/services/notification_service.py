"""
Notification Service

Core service for creating and managing notifications.
Handles user preference matching, area filtering, and email queuing via SQS.
"""

import logging
import math
import os
from datetime import UTC, datetime

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.models import (
    Dive,
    DiveSite,
    DivingCenter,
    Notification,
    NotificationPreference,
    ParsedDiveTrip,
    PushSubscription,
    User,
    UserChatRoom,
    UserChatRoomMember,
)
from app.services.email_service import EmailService
from app.services.sqs_service import SQSService
from app.services.unsubscribe_token_service import unsubscribe_token_service
from app.utils import utcnow

logger = logging.getLogger(__name__)

# Constants for admin notification URLs
ADMIN_USERS_URL = "/admin/users"
ADMIN_OWNERSHIP_REQUESTS_URL = "/admin/ownership-requests"
ADMIN_ALERTS_CATEGORY = "admin_alerts"


def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the distance between two points using the Haversine formula.
    Returns distance in kilometers.
    """
    # Convert decimal degrees to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))

    # Radius of earth in kilometers
    r = 6371

    return c * r


class NotificationService:
    """Service for creating and managing notifications."""

    def __init__(self):
        """Initialize notification service with AWS services."""
        self.sqs_service = SQSService()
        self.email_service = EmailService()

    def create_notification(
        self,
        user_id: int,
        category: str,
        title: str,
        message: str,
        link_url: str | None = None,
        entity_type: str | None = None,
        entity_id: int | None = None,
        db: Session = None,
    ) -> Notification | None:
        """
        Create a notification record for a user.

        Args:
            user_id: User ID to notify
            category: Notification category
            title: Notification title
            message: Notification message
            link_url: Optional URL to related content
            entity_type: Optional entity type ('dive_site', 'dive', 'diving_center', 'dive_trip')
            entity_id: Optional entity ID
            db: Database session

        Returns:
            Notification instance or None if creation failed
        """
        try:
            notification = Notification(
                user_id=user_id,
                category=category,
                title=title,
                message=message,
                link_url=link_url,
                entity_type=entity_type,
                entity_id=entity_id,
                is_read=False,
                email_sent=False,
            )

            db.add(notification)
            db.commit()
            db.refresh(notification)

            logger.info(f"Created notification {notification.id} for user {user_id}")
            return notification

        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            db.rollback()
            return None

    def _get_entity_location(
        self, entity_type: str, entity_id: int, db: Session
    ) -> dict[str, float] | None:
        """Get latitude/longitude for an entity."""
        try:
            if entity_type == "dive_site":
                entity = db.query(DiveSite).filter(DiveSite.id == entity_id).first()
                if entity and entity.latitude and entity.longitude:
                    return {
                        "lat": float(entity.latitude),
                        "lng": float(entity.longitude),
                    }

            elif entity_type == "diving_center":
                entity = (
                    db.query(DivingCenter).filter(DivingCenter.id == entity_id).first()
                )
                if entity and entity.location:
                    # DivingCenter uses ST_Point, need to extract lat/lng
                    from sqlalchemy import text

                    result = db.execute(
                        text(
                            "SELECT ST_Y(location) as lat, ST_X(location) as lng FROM diving_centers WHERE id = :id"
                        ),
                        {"id": entity_id},
                    ).first()
                    if result:
                        return {"lat": float(result.lat), "lng": float(result.lng)}

            elif entity_type == "dive":
                entity = db.query(Dive).filter(Dive.id == entity_id).first()
                if entity and entity.dive_site_id:
                    dive_site = (
                        db.query(DiveSite)
                        .filter(DiveSite.id == entity.dive_site_id)
                        .first()
                    )
                    if dive_site and dive_site.latitude and dive_site.longitude:
                        return {
                            "lat": float(dive_site.latitude),
                            "lng": float(dive_site.longitude),
                        }

            elif entity_type == "dive_trip":
                entity = (
                    db.query(ParsedDiveTrip)
                    .filter(ParsedDiveTrip.id == entity_id)
                    .first()
                )
                if entity and entity.diving_center_id:
                    center = (
                        db.query(DivingCenter)
                        .filter(DivingCenter.id == entity.diving_center_id)
                        .first()
                    )
                    if center and center.location:
                        from sqlalchemy import text

                        result = db.execute(
                            text(
                                "SELECT ST_Y(location) as lat, ST_X(location) as lng FROM diving_centers WHERE id = :id"
                            ),
                            {"id": entity.diving_center_id},
                        ).first()
                        if result:
                            return {"lat": float(result.lat), "lng": float(result.lng)}

            return None

        except Exception as e:
            logger.error(f"Error getting entity location: {e}")
            return None

    def _matches_area_filter(
        self,
        preference: NotificationPreference,
        entity_location: dict[str, float] | None,
        entity_country: str | None = None,
        entity_region: str | None = None,
    ) -> bool:
        """
        Check if notification matches user's area filter preference.

        Args:
            preference: NotificationPreference instance
            entity_location: Dict with 'lat' and 'lng' keys
            entity_country: Optional country name
            entity_region: Optional region name

        Returns:
            True if matches area filter, False otherwise
        """
        area_filter = preference.area_filter
        if not area_filter:
            # No area filter means notify for all areas
            return True

        # Check country filter
        if "country" in area_filter and area_filter["country"]:
            if entity_country != area_filter["country"]:
                return False

        # Check region filter
        if "region" in area_filter and area_filter["region"]:
            if entity_region != area_filter["region"]:
                return False

        # Check radius filter (requires location)
        if "radius_km" in area_filter and area_filter["radius_km"] and entity_location:
            if "center_lat" in area_filter and "center_lng" in area_filter:
                distance = calculate_distance(
                    area_filter["center_lat"],
                    area_filter["center_lng"],
                    entity_location["lat"],
                    entity_location["lng"],
                )
                if distance > area_filter["radius_km"]:
                    return False

        return True

    def _get_users_to_notify(
        self,
        category: str,
        entity_location: dict[str, float] | None = None,
        entity_country: str | None = None,
        entity_region: str | None = None,
        db: Session = None,
    ) -> list[tuple[User, NotificationPreference]]:
        """
        Get list of users and their preferences who should receive notifications.
        Returns a list of tuples (User, NotificationPreference).
        """
        from sqlalchemy import or_

        # optimized join to prevent N+1 queries
        results = (
            db.query(User, NotificationPreference)
            .join(NotificationPreference, User.id == NotificationPreference.user_id)
            .filter(
                NotificationPreference.category == category,
                User.enabled == True,
                User.deleted_at.is_(None),
                or_(
                    NotificationPreference.enable_website == True,
                    NotificationPreference.enable_email == True,
                    NotificationPreference.enable_push == True,
                ),
            )
            .all()
        )

        users_to_notify = []
        for user, preference in results:
            if not self._matches_area_filter(
                preference, entity_location, entity_country, entity_region
            ):
                continue

            if preference.enable_email and user.email_notifications_opted_out:
                if preference.enable_website or getattr(
                    preference, "enable_push", False
                ):
                    preference.enable_email = False
                    users_to_notify.append((user, preference))
                continue

            users_to_notify.append((user, preference))

        return users_to_notify

    def check_email_opted_out(self, user_id: int, db: Session) -> bool:
        """
        Check if user has globally opted out of email notifications.

        Args:
            user_id: User ID to check
            db: Database session

        Returns:
            True if user has opted out, False otherwise
        """
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        return user.email_notifications_opted_out

    def get_unsubscribe_token_for_user(self, user_id: int, db: Session):
        """
        Get user's unsubscribe token (creates if doesn't exist).

        Args:
            user_id: User ID
            db: Database session

        Returns:
            UnsubscribeToken object
        """
        return unsubscribe_token_service.get_or_create_unsubscribe_token(user_id, db)

    def _queue_email_notification(
        self,
        notification: Notification,
        user: User,
        template_name: str,
        db: Session = None,
    ) -> bool:
        """
        Queue email notification via SQS, or send directly if SQS is unavailable.

        In production: Emails are queued to SQS and processed by Lambda.
        In development: If SQS is unavailable, emails are sent directly.

        Args:
            notification: Notification object
            user: User object
            template_name: Email template name
            db: Database session (optional, for opt-out check and token generation)
        """
        # Check global opt-out before queuing (if db session provided)
        if db and self.check_email_opted_out(user.id, db):
            logger.debug(
                f"User {user.id} has global email opt-out, skipping email queue"
            )
            return False

        notification_data = {
            "title": notification.title,
            "message": notification.message,
            "link_url": notification.link_url,
            "category": notification.category,
        }

        # Fetch additional metadata if this is a new dive site email
        if db and template_name == "new_dive_site" and notification.entity_id:
            try:
                from app.models import AvailableTag, DiveSite, DiveSiteTag, User

                dive_site = (
                    db.query(DiveSite)
                    .filter(DiveSite.id == notification.entity_id)
                    .first()
                )
                if dive_site:
                    notification_data["site_country"] = dive_site.country or ""
                    notification_data["site_region"] = dive_site.region or ""

                    if dive_site.created_by:
                        creator = (
                            db.query(User)
                            .filter(User.id == dive_site.created_by)
                            .first()
                        )
                        if creator:
                            notification_data["site_creator_name"] = (
                                creator.name or creator.username or "A user"
                            )
                    else:
                        notification_data["site_creator_name"] = "A user"

                    # Fetch tags associated with this dive site
                    tags = (
                        db.query(AvailableTag.name)
                        .join(DiveSiteTag, AvailableTag.id == DiveSiteTag.tag_id)
                        .filter(DiveSiteTag.dive_site_id == dive_site.id)
                        .all()
                    )

                    if tags:
                        notification_data["site_tags"] = [t[0] for t in tags]
                    else:
                        notification_data["site_tags"] = []
            except Exception as e:
                logger.warning(
                    f"Failed to fetch extra metadata for dive site notification: {e}"
                )

        # Get unsubscribe token if needed (exclude admin alerts and email verification)
        unsubscribe_token = None
        if db and template_name not in ["admin_alert", "email_verification"]:
            try:
                token_obj = self.get_unsubscribe_token_for_user(user.id, db)
                unsubscribe_token = token_obj.token if token_obj else None
            except Exception as e:
                logger.warning(
                    f"Failed to get unsubscribe token for user {user.id}: {e}"
                )
                # Continue without token - email will still be sent

        # Check if we should force direct email sending (e.g., local development)
        # This prevents using production SQS queue when testing locally
        force_direct_email = os.getenv("FORCE_DIRECT_EMAIL", "false").lower() == "true"

        # Try to queue to SQS first (production path), unless forced to send directly
        sqs_success = False
        if not force_direct_email:
            sqs_success = self.sqs_service.send_email_task(
                notification_id=notification.id,
                user_email=user.email,
                user_id=user.id,
                notification_data=notification_data,
                unsubscribe_token=unsubscribe_token,
            )
        else:
            logger.info(
                f"FORCE_DIRECT_EMAIL enabled, skipping SQS queue for notification {notification.id}"
            )

        # If SQS is not available or forced to send directly (e.g., local development), send email directly
        if not sqs_success:
            logger.info(
                f"SQS unavailable, sending email directly for notification {notification.id}"
            )
            # Send email directly via EmailService (development fallback)
            email_success = self.email_service.send_notification_email(
                user_email=user.email,
                notification=notification_data,
                template_name=template_name,
                user_id=user.id,
                db=db,
                unsubscribe_token=unsubscribe_token,
            )

            if email_success and db:
                # Mark email as sent in database
                try:
                    notification.email_sent = True
                    notification.email_sent_at = datetime.now(UTC)
                    db.commit()
                    logger.info(
                        f"Email sent directly and marked as sent for notification {notification.id}"
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to update email_sent status for notification {notification.id}: {e}"
                    )
                    db.rollback()

            return email_success

        return sqs_success

    def _queue_push_notifications(
        self, notification: Notification, user: User, db: Session
    ) -> int:
        """
        Queue push notifications for all active user devices.

        Args:
            notification: Notification object
            user: User object
            db: Database session

        Returns:
            Number of push notifications queued
        """
        # Fetch active subscriptions (fail_count < 10)
        subscriptions = (
            db.query(PushSubscription)
            .filter(
                PushSubscription.user_id == user.id, PushSubscription.fail_count < 10
            )
            .all()
        )

        if not subscriptions:
            return 0

        # Construct generic payload
        # IMPORTANT: We never send the actual notification message/PII in the push
        # to prevent lock-screen shoulder surfing.
        frontend_base_url = os.getenv("FRONTEND_URL", "https://divemap.blue").rstrip(
            "/"
        )
        link_url = notification.link_url or "/"
        target_url = (
            link_url
            if link_url.startswith("http://") or link_url.startswith("https://")
            else f"{frontend_base_url}{link_url if link_url.startswith('/') else '/' + link_url}"
        )

        payload = {
            "title": "Divemap Notification",
            "body": "You have a new update on Divemap",
            "url": target_url,
            "tag": getattr(notification, "_push_tag", notification.category),
        }

        # Override body for specific categories with generic but helpful text
        if notification.category == "user_chat_message":
            payload["body"] = "You have a new message from a buddy"
        elif notification.category == "new_dive_sites":
            payload["body"] = "A new dive site was added in your area"
        elif notification.category == "new_dives":
            payload["body"] = "A buddy just logged a new dive"

        # Prepare batch tasks
        tasks = []
        for sub in subscriptions:
            tasks.append(
                {
                    "subscription_id": sub.id,
                    "endpoint": sub.endpoint,
                    "p256dh": sub.p256dh,
                    "auth": sub.auth,
                    "payload": payload,
                }
            )

        if not tasks:
            return 0

        # Send to SQS
        success_count = self.sqs_service.send_push_tasks(tasks)
        logger.info(f"Queued {success_count} push notifications for user {user.id}")
        return success_count

    async def notify_admins_pending_edit(self, edit_request_id: int, db: Session):
        """
        Notify admins and moderators about a new pending dive site edit request.
        """
        from sqlalchemy import or_

        from app.models import DiveSiteEditRequest, NotificationPreference, User

        # 1. Fetch the request details
        edit_req = (
            db.query(DiveSiteEditRequest)
            .filter(DiveSiteEditRequest.id == edit_request_id)
            .first()
        )
        if not edit_req or not edit_req.dive_site or not edit_req.requested_by:
            return

        dive_site_name = edit_req.dive_site.name
        requester_name = edit_req.requested_by.username

        # 2. Identify ALL active admins and moderators, bypassing _get_users_to_notify
        # to ensure new admins who haven't explicitly saved a preference yet still get website alerts
        notifiable_staff = (
            db.query(User)
            .filter(
                User.enabled == True,
                User.deleted_at.is_(None),
                or_(User.is_admin == True, User.is_moderator == True),
            )
            .all()
        )

        # 3. Build notification details
        title = "Pending Dive Site Edit"
        message = f"User '{requester_name}' suggested an edit for '{dive_site_name}'. Please review."
        link_url = "/admin/dive-sites/edit-requests"

        # 4. Fetch all 'moderation' preferences in a single query
        staff_ids = [u.id for u in notifiable_staff]
        preferences = []
        if staff_ids:
            preferences = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id.in_(staff_ids),
                    NotificationPreference.category == "moderation",
                )
                .all()
            )

        pref_map = {p.user_id: p for p in preferences}

        # 5. Dispatch
        for staff_member in notifiable_staff:
            preference = pref_map.get(staff_member.id)

            enable_website = preference.enable_website if preference else True
            enable_push = (
                getattr(preference, "enable_push", True) if preference else True
            )
            enable_email = preference.enable_email if preference else True
            frequency = preference.frequency if preference else "immediate"

            # If the user has explicitly disabled ALL forms of this notification, skip entirely
            if not enable_website and not enable_email and not enable_push:
                continue

            # We must ALWAYS create the core DB notification if email or push is enabled,
            # because the SQS tasks require a valid notification.id to track delivery state.
            notification = self.create_notification(
                user_id=staff_member.id,
                category="moderation",
                title=title,
                message=message,
                link_url=link_url,
                entity_type="edit_request",
                entity_id=edit_request_id,
                db=db,
            )

            if notification:
                # If they explicitly disabled website notifications, we can mark it as 'read'
                # instantly so it doesn't clutter their unread badge, but still exists for the SQS task.
                if not enable_website:
                    notification.is_read = True

                if enable_email and frequency == "immediate":
                    self._queue_email_notification(
                        notification, staff_member, "system_notification", db
                    )

                if enable_push:
                    self._queue_push_notifications(notification, staff_member, db)

        # Commit all created notifications
        try:
            db.commit()
        except Exception as e:
            from app.monitoring import logger

            logger.error(
                f"Error committing notifications for edit request {edit_request_id}: {e}"
            )
            db.rollback()

    async def notify_admins_pending_certification_edit(
        self, edit_request_id: int, db: Session | None = None
    ):
        """
        Notify admins and moderators about a new pending certification edit request.
        """
        if db is None:
            from app.database import SessionLocal

            isolated_db = SessionLocal()
            try:
                await self._notify_admins_pending_certification_edit_worker(
                    edit_request_id, isolated_db
                )
            finally:
                isolated_db.close()
        else:
            await self._notify_admins_pending_certification_edit_worker(
                edit_request_id, db
            )

    async def _notify_admins_pending_certification_edit_worker(
        self, edit_request_id: int, db: Session
    ):
        from app.models import (
            CertificationEditRequest,
            NotificationPreference,
            User,
        )

        edit_req = (
            db.query(CertificationEditRequest)
            .filter(CertificationEditRequest.id == edit_request_id)
            .first()
        )
        if not edit_req or not edit_req.certification or not edit_req.user:
            return

        cert = edit_req.certification
        org = cert.diving_organization
        cert_name = cert.name
        org_name = org.acronym or org.name if org else "Agency"
        requester_name = edit_req.user.username

        # AdminLayout only allows is_admin into /admin/*; notify admins only so the
        # link is usable. Moderators retain API approve/reject access.
        notifiable_staff = (
            db.query(User)
            .filter(
                User.enabled == True,
                User.deleted_at.is_(None),
                User.is_admin == True,
            )
            .all()
        )

        title = "Pending Certification Edit"
        message = f"User '{requester_name}' suggested a curriculum correction for '{cert_name}' ({org_name}). Please review."
        link_url = "/admin/pending-edits?tab=certifications"

        staff_ids = [u.id for u in notifiable_staff]
        preferences = []
        if staff_ids:
            preferences = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id.in_(staff_ids),
                    NotificationPreference.category == "moderation",
                )
                .all()
            )

        pref_map = {p.user_id: p for p in preferences}

        for staff_member in notifiable_staff:
            preference = pref_map.get(staff_member.id)
            enable_website = preference.enable_website if preference else True
            enable_push = (
                getattr(preference, "enable_push", True) if preference else True
            )
            enable_email = preference.enable_email if preference else True
            frequency = preference.frequency if preference else "immediate"

            if not enable_website and not enable_email and not enable_push:
                continue

            notification = self.create_notification(
                user_id=staff_member.id,
                category="moderation",
                title=title,
                message=message,
                link_url=link_url,
                entity_type="certification_edit_request",
                entity_id=edit_request_id,
                db=db,
            )

            if notification:
                if not enable_website:
                    notification.is_read = True

                if enable_email and frequency == "immediate":
                    self._queue_email_notification(
                        notification, staff_member, "system_notification", db
                    )

                if enable_push:
                    self._queue_push_notifications(notification, staff_member, db)

        try:
            db.commit()
        except Exception as e:
            from app.monitoring import logger

            logger.error(
                f"Error committing notifications for certification edit request {edit_request_id}: {e}"
            )
            db.rollback()

    async def notify_users_for_new_dive_site(
        self, dive_site_id: int, db: Session
    ) -> int:
        """
        Notify users about a new dive site.

        Args:
            dive_site_id: Dive site ID
            db: Database session

        Returns:
            Number of notifications created
        """
        dive_site = db.query(DiveSite).filter(DiveSite.id == dive_site_id).first()
        if not dive_site:
            logger.error(f"Dive site {dive_site_id} not found")
            return 0

        # Get entity location
        entity_location = None
        if dive_site.latitude and dive_site.longitude:
            entity_location = {
                "lat": float(dive_site.latitude),
                "lng": float(dive_site.longitude),
            }

        # Get users to notify
        user_prefs = self._get_users_to_notify(
            category="new_dive_sites",
            entity_location=entity_location,
            entity_country=dive_site.country,
            entity_region=dive_site.region,
            db=db,
        )

        creator_id = dive_site.created_by
        if creator_id:
            user_prefs = [(u, p) for u, p in user_prefs if u.id != creator_id]

        notification_count = 0
        for user, preference in user_prefs:
            link_url = f"/dive-sites/{dive_site_id}"

            if preference.enable_website:
                notification = self.create_notification(
                    user_id=user.id,
                    category="new_dive_sites",
                    title=f"New Dive Site: {dive_site.name}",
                    message=f"A new dive site '{dive_site.name}' has been added.",
                    link_url=link_url,
                    entity_type="dive_site",
                    entity_id=dive_site_id,
                    db=db,
                )
            else:
                notification = Notification(
                    user_id=user.id,
                    category="new_dive_sites",
                    title=f"New Dive Site: {dive_site.name}",
                    message=f"A new dive site '{dive_site.name}' has been added.",
                    link_url=link_url,
                    entity_type="dive_site",
                    entity_id=dive_site_id,
                )

            if notification:
                notification_count += 1
                if preference.enable_email and preference.frequency == "immediate":
                    self._queue_email_notification(
                        notification, user, "new_dive_site", db
                    )
                if getattr(preference, "enable_push", False):
                    self._queue_push_notifications(notification, user, db)

        logger.info(
            f"Created {notification_count} notifications for dive site {dive_site_id}"
        )
        return notification_count

    async def notify_users_for_new_dive(self, dive_id: int, db: Session) -> int:
        """Notify users about a new dive."""
        dive = db.query(Dive).filter(Dive.id == dive_id).first()
        if not dive:
            logger.error(f"Dive {dive_id} not found")
            return 0

        # Get dive site location
        entity_location = None
        if dive.dive_site_id:
            dive_site = (
                db.query(DiveSite).filter(DiveSite.id == dive.dive_site_id).first()
            )
            if dive_site and dive_site.latitude and dive_site.longitude:
                entity_location = {
                    "lat": float(dive_site.latitude),
                    "lng": float(dive_site.longitude),
                }

        users = self._get_users_to_notify(
            category="new_dives", entity_location=entity_location, db=db
        )

        # Exclude the creator from notifications (they don't need to be notified about their own dive)
        creator_id = dive.user_id
        if creator_id:
            users = [user for user in users if user.id != creator_id]

        notification_count = 0
        for user in users:
            preference = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id == user.id,
                    NotificationPreference.category == "new_dives",
                )
                .first()
            )

            if not preference:
                continue

            link_url = f"/dives/{dive_id}"
            notification = self.create_notification(
                user_id=user.id,
                category="new_dives",
                title=f"New Dive: {dive.name or 'Untitled Dive'}",
                message="A new dive has been logged.",
                link_url=link_url,
                entity_type="dive",
                entity_id=dive_id,
                db=db,
            )

            if notification:
                notification_count += 1
                if preference.enable_email and preference.frequency == "immediate":
                    self._queue_email_notification(notification, user, "new_dive", db)

                # Queue push notification if enabled
                if preference.enable_push:
                    self._queue_push_notifications(notification, user, db)

        return notification_count

    async def notify_users_for_new_diving_center(
        self, center_id: int, db: Session
    ) -> int:
        """Notify users about a new diving center."""
        center = db.query(DivingCenter).filter(DivingCenter.id == center_id).first()
        if not center:
            logger.error(f"Diving center {center_id} not found")
            return 0

        # Get center location
        entity_location = None
        if center.location:
            from sqlalchemy import text

            result = db.execute(
                text(
                    "SELECT ST_Y(location) as lat, ST_X(location) as lng FROM diving_centers WHERE id = :id"
                ),
                {"id": center_id},
            ).first()
            if result:
                entity_location = {"lat": float(result.lat), "lng": float(result.lng)}

        users = self._get_users_to_notify(
            category="new_diving_centers",
            entity_location=entity_location,
            entity_country=center.country,
            entity_region=center.region,
            db=db,
        )

        # Exclude the owner from notifications (they don't need to be notified about their own center)
        owner_id = center.owner_id
        if owner_id:
            users = [user for user in users if user.id != owner_id]

        notification_count = 0
        for user in users:
            preference = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id == user.id,
                    NotificationPreference.category == "new_diving_centers",
                )
                .first()
            )

            if not preference:
                continue

            link_url = f"/diving-centers/{center_id}"
            notification = self.create_notification(
                user_id=user.id,
                category="new_diving_centers",
                title=f"New Diving Center: {center.name}",
                message=f"A new diving center '{center.name}' has been added.",
                link_url=link_url,
                entity_type="diving_center",
                entity_id=center_id,
                db=db,
            )

            if notification:
                notification_count += 1
                if preference.enable_email and preference.frequency == "immediate":
                    self._queue_email_notification(
                        notification, user, "new_diving_center", db
                    )

        return notification_count

    async def notify_users_for_new_dive_trip(self, trip_id: int, db: Session) -> int:
        """Notify users about a new dive trip."""
        trip = db.query(ParsedDiveTrip).filter(ParsedDiveTrip.id == trip_id).first()
        if not trip:
            logger.error(f"Dive trip {trip_id} not found")
            return 0

        # Get center location
        entity_location = None
        if trip.diving_center_id:
            from sqlalchemy import text

            result = db.execute(
                text(
                    "SELECT ST_Y(location) as lat, ST_X(location) as lng FROM diving_centers WHERE id = :id"
                ),
                {"id": trip.diving_center_id},
            ).first()
            if result:
                entity_location = {"lat": float(result.lat), "lng": float(result.lng)}

        users = self._get_users_to_notify(
            category="new_dive_trips", entity_location=entity_location, db=db
        )

        # Exclude the diving center owner from notifications (they don't need to be notified about their own trips)
        if trip.diving_center_id:
            diving_center = (
                db.query(DivingCenter)
                .filter(DivingCenter.id == trip.diving_center_id)
                .first()
            )
            if diving_center and diving_center.owner_id:
                users = [user for user in users if user.id != diving_center.owner_id]

        notification_count = 0
        for user in users:
            preference = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id == user.id,
                    NotificationPreference.category == "new_dive_trips",
                )
                .first()
            )

            if not preference:
                continue

            link_url = f"/dive-trips/{trip_id}"
            notification = self.create_notification(
                user_id=user.id,
                category="new_dive_trips",
                title=f"New Dive Trip: {getattr(trip, 'title', None) or f'Trip on {trip.trip_date}'}",
                message="A new dive trip has been posted.",
                link_url=link_url,
                entity_type="dive_trip",
                entity_id=trip_id,
                db=db,
            )

            if notification:
                notification_count += 1
                if preference.enable_email and preference.frequency == "immediate":
                    self._queue_email_notification(
                        notification, user, "new_dive_trip", db
                    )

        return notification_count

    async def notify_chat_message(
        self, room_id: str, sender_id: int, message_id: int, db: Session
    ) -> int:
        """
        Notify chat room members about a new message.
        Only notifies users who are currently 'offline' for this room.
        """
        room = db.query(UserChatRoom).filter(UserChatRoom.id == room_id).first()
        if not room:
            logger.error(f"Chat room {room_id} not found")
            return 0

        sender = db.query(User).filter(User.id == sender_id).first()
        sender_name = sender.name or sender.username if sender else "A buddy"

        # Find all active members of the room except the sender
        members = (
            db.query(UserChatRoomMember)
            .filter(
                UserChatRoomMember.room_id == room_id,
                UserChatRoomMember.user_id != sender_id,
                UserChatRoomMember.left_at.is_(None),
            )
            .all()
        )

        notification_count = 0
        for member in members:
            # Check if user has a preference for chat notifications
            # We use a default 'website' notification if no preference exists
            preference = (
                db.query(NotificationPreference)
                .filter(
                    NotificationPreference.user_id == member.user_id,
                    NotificationPreference.category == "user_chat_message",
                )
                .first()
            )

            # If no preference or explicitly enabled
            should_notify_website = not preference or preference.enable_website
            should_notify_push = not preference or preference.enable_push
            should_notify_email = (
                preference
                and preference.enable_email
                and preference.frequency == "immediate"
            )

            if should_notify_website or should_notify_push or should_notify_email:
                user = db.query(User).filter(User.id == member.user_id).first()
                if not user or not user.enabled:
                    continue

                # Check for an existing unread chat notification for this room
                existing_notification = (
                    db.query(Notification)
                    .filter(
                        Notification.user_id == user.id,
                        Notification.category == "user_chat_message",
                        Notification.entity_type == "chat_message",
                        Notification.is_read == False,
                        Notification.link_url == "/messages",
                    )
                    .order_by(desc(Notification.created_at))
                    .first()
                )

                if existing_notification:
                    # Update the existing notification's timestamp and ID to the latest message
                    existing_notification.entity_id = message_id
                    existing_notification.created_at = utcnow()
                    # We don't increment the notification_count because no *new* DB row was created,
                    # but we STILL want to send the push notification to wake up their phone.
                    notification = existing_notification
                elif should_notify_website:
                    # Create a new in-app notification record only if website notifications are enabled
                    notification = self.create_notification(
                        user_id=user.id,
                        category="user_chat_message",
                        title=f"New message from {sender_name}",
                        message="You have a new message in your chat.",
                        link_url="/messages",
                        entity_type="chat_message",
                        entity_id=message_id,
                        db=db,
                    )
                    if notification:
                        notification_count += 1
                else:
                    # If website notifications are off but push or email is on, we still need a notification object
                    # to generate the payload, but we don't save it to the DB as an in-app alert.
                    notification = Notification(
                        user_id=user.id,
                        category="user_chat_message",
                        title=f"New message from {sender_name}",
                        message="You have a new message in your chat.",
                        link_url="/messages",
                        entity_type="chat_message",
                        entity_id=message_id,
                        created_at=utcnow(),
                    )

                if notification:
                    # Queue email if requested (only for the first message to avoid email spam)
                    if should_notify_email and not existing_notification:
                        self._queue_email_notification(
                            notification, user, "user_chat_message", db
                        )

                    # Always queue push if push notifications are allowed
                    if should_notify_push:
                        # For push, we want a room-specific tag so Android groups them by room
                        notification_for_push = notification
                        # We temporarily attach the room_id to the object just for the push payload builder
                        notification_for_push._push_tag = f"chat_room_{room_id}"
                        self._queue_push_notifications(notification_for_push, user, db)

        return notification_count

    async def notify_system_event(
        self, user_id: int, title: str, message: str, link_url: str, db: Session
    ) -> Notification | None:
        """
        Send a system notification (e.g., buddy requests) respecting user preferences.
        """
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.enabled:
            return None

        preference = (
            db.query(NotificationPreference)
            .filter(
                NotificationPreference.user_id == user_id,
                NotificationPreference.category == "system",
            )
            .first()
        )

        # Default website and push to True if no preference exists, email defaults to False
        should_notify_website = not preference or preference.enable_website
        should_notify_push = not preference or preference.enable_push
        should_notify_email = (
            preference
            and preference.enable_email
            and preference.frequency == "immediate"
        )

        notification = None

        if should_notify_website or should_notify_push or should_notify_email:
            if should_notify_website:
                notification = self.create_notification(
                    user_id=user_id,
                    category="system",
                    title=title,
                    message=message,
                    link_url=link_url,
                    db=db,
                )
            else:
                notification = Notification(
                    user_id=user_id,
                    category="system",
                    title=title,
                    message=message,
                    link_url=link_url,
                    created_at=utcnow(),
                )

            if notification:
                if should_notify_push:
                    self._queue_push_notifications(notification, user, db)

                if should_notify_email:
                    # We fall back to a generic template if a specific one isn't created yet
                    # 'test_email' is safe as a fallback, but 'system_alert' would be better if we add one.
                    self._queue_email_notification(notification, user, "test_email", db)

        return notification

    def _get_admins_to_notify(self, db: Session) -> list[User]:
        """
        Get list of admin users who should receive admin alerts.

        Returns admins who have admin_alerts preferences enabled,
        or all enabled admins if no preferences exist.

        Args:
            db: Database session

        Returns:
            List of User objects (admins)
        """
        # Get all admin users who have admin_alerts preference enabled
        admin_preferences = (
            db.query(NotificationPreference)
            .filter(
                NotificationPreference.category == ADMIN_ALERTS_CATEGORY,
                or_(
                    NotificationPreference.enable_website == True,
                    NotificationPreference.enable_email == True,
                ),
            )
            .all()
        )

        # Get admin users from preferences
        admin_ids = {pref.user_id for pref in admin_preferences}

        # Query admins - if we have preferences, filter by those user IDs, otherwise get all admins
        if admin_ids:
            admins = (
                db.query(User)
                .filter(
                    User.id.in_(admin_ids) if admin_ids else False,
                    User.is_admin == True,
                    User.enabled == True,
                )
                .all()
            )
        else:
            # If no admins have preferences, notify all admins anyway (they should have default preferences)
            admins = (
                db.query(User).filter(User.is_admin == True, User.enabled == True).all()
            )

        return admins

    def _get_admin_preferences_map(
        self, admin_ids: list[int], db: Session
    ) -> dict[int, NotificationPreference]:
        """
        Get admin notification preferences in bulk to avoid N+1 queries.

        Args:
            admin_ids: List of admin user IDs
            db: Database session

        Returns:
            Dictionary mapping admin user_id to NotificationPreference
        """
        if not admin_ids:
            return {}

        preferences = (
            db.query(NotificationPreference)
            .filter(
                NotificationPreference.user_id.in_(admin_ids),
                NotificationPreference.category == ADMIN_ALERTS_CATEGORY,
            )
            .all()
        )

        return {pref.user_id: pref for pref in preferences}

    async def notify_admins_for_user_registration(
        self, user_id: int, db: Session
    ) -> int:
        """
        Notify all admin users about a new user registration.

        Args:
            user_id: ID of the newly registered user
            db: Database session

        Returns:
            Number of admin notifications created
        """
        # Get the newly registered user
        new_user = db.query(User).filter(User.id == user_id).first()
        if not new_user:
            logger.error(f"User {user_id} not found")
            return 0

        # Check if we've already sent notifications for this user registration
        # (to prevent duplicate notifications if this function is called multiple times)
        existing_notification = (
            db.query(Notification)
            .filter(
                Notification.entity_type == "user",
                Notification.entity_id == user_id,
                Notification.category == ADMIN_ALERTS_CATEGORY,
            )
            .first()
        )

        if existing_notification:
            logger.debug(
                f"Admin notifications already sent for user registration {user_id}, skipping"
            )
            return 0

        # Get admins to notify (using helper method)
        admins = self._get_admins_to_notify(db)

        # Load preferences in bulk to avoid N+1 queries
        admin_ids = [admin.id for admin in admins]
        preferences_map = self._get_admin_preferences_map(admin_ids, db)

        notification_count = 0

        for admin in admins:
            # Create notification
            notification = self.create_notification(
                user_id=admin.id,
                category=ADMIN_ALERTS_CATEGORY,
                title=f"New User Registration: {new_user.username}",
                message=f"A new user '{new_user.username}' ({new_user.email}) has registered and requires review.",
                link_url=ADMIN_USERS_URL,
                entity_type="user",
                entity_id=user_id,
                db=db,
            )

            if notification:
                notification_count += 1

                # Get admin's preference from the map (already loaded)
                preference = preferences_map.get(admin.id)

                # Default behavior if no preference exists: website and push ON, email OFF
                should_queue_push = not preference or preference.enable_push
                should_queue_email = (
                    preference
                    and preference.enable_email
                    and preference.frequency == "immediate"
                )

                if should_queue_push:
                    self._queue_push_notifications(notification, admin, db)

                if should_queue_email:
                    self._queue_email_notification(
                        notification, admin, "admin_alert", db
                    )

        logger.info(
            f"Created {notification_count} admin notifications for user registration {user_id}"
        )
        return notification_count

    async def notify_admins_for_diving_center_claim(
        self,
        diving_center_id: int,
        user_id: int,
        claim_reason: str | None,
        db: Session,
    ) -> int:
        """
        Notify all admin users about a diving center ownership claim.

        Args:
            diving_center_id: ID of the diving center being claimed
            user_id: ID of the user claiming ownership
            claim_reason: Optional reason provided by the user
            db: Database session

        Returns:
            Number of admin notifications created
        """
        # Get the diving center
        diving_center = (
            db.query(DivingCenter).filter(DivingCenter.id == diving_center_id).first()
        )
        if not diving_center:
            logger.error(f"Diving center {diving_center_id} not found")
            return 0

        # Get the user making the claim
        claiming_user = db.query(User).filter(User.id == user_id).first()
        if not claiming_user:
            logger.error(f"User {user_id} not found")
            return 0

        # Get admins to notify (using helper method)
        admins = self._get_admins_to_notify(db)

        # Load preferences in bulk to avoid N+1 queries
        admin_ids = [admin.id for admin in admins]
        preferences_map = self._get_admin_preferences_map(admin_ids, db)

        notification_count = 0

        # Build message with claim reason if provided
        message = (
            f"User '{claiming_user.username}' ({claiming_user.email}) has claimed ownership of "
            f"diving center '{diving_center.name}' (ID: {diving_center_id})."
        )
        if claim_reason:
            message += f" Reason: '{claim_reason}'."

        for admin in admins:
            # Create notification
            notification = self.create_notification(
                user_id=admin.id,
                category=ADMIN_ALERTS_CATEGORY,
                title=f"Diving Center Ownership Claim: {diving_center.name}",
                message=message,
                link_url=ADMIN_OWNERSHIP_REQUESTS_URL,
                entity_type="diving_center",
                entity_id=diving_center_id,
                db=db,
            )

            if notification:
                notification_count += 1

                # Get admin's preference from the map (already loaded)
                preference = preferences_map.get(admin.id)

                # Default behavior if no preference exists: website and push ON, email OFF
                should_queue_push = not preference or preference.enable_push
                should_queue_email = (
                    preference
                    and preference.enable_email
                    and preference.frequency == "immediate"
                )

                if should_queue_push:
                    self._queue_push_notifications(notification, admin, db)

                if should_queue_email:
                    self._queue_email_notification(
                        notification, admin, "admin_alert", db
                    )

        logger.info(
            f"Created {notification_count} admin notifications for diving center claim {diving_center_id}"
        )
        return notification_count


notification_service = NotificationService()
