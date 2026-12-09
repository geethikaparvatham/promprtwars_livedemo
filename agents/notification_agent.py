"""Notification Agent responsible for persisting user and reviewer notifications."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import db
import security


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class NotificationAgent:
    """Delivers and deduplicates workflow notifications in SQLite."""

    def notify_user(self, email: str, subject: str, body: str) -> int:
        """Persist a validated notification entry."""
        clean_email = security.validate_email(email)
        clean_subject = security.sanitize_text(subject, max_length=200)
        clean_body = security.sanitize_text(body, max_length=2000)
        return db.insert_notification(
            {
                "to_email": clean_email,
                "subject": clean_subject,
                "body": clean_body,
                "created_at": _utc_timestamp(),
            }
        )

    def already_notified_match_found(self, email: str, match_id: int) -> bool:
        """Prevent duplicate 'Possible match found' alerts for the same match."""
        existing = db.get_notifications(to_email=email.strip().lower())
        marker = f"Match #{match_id}"
        return any(
            "Possible match found" in (n.get("subject") or "") and marker in (n.get("body") or "")
            for n in existing
        )

    def notify_possible_match(
        self,
        lost_item: dict[str, Any],
        match: dict[str, Any],
    ) -> int | None:
        """Inform the lost-item owner that a candidate match scored above threshold."""
        owner_email = lost_item["contact_email"]
        match_id = match["id"]
        if self.already_notified_match_found(owner_email, match_id):
            return None
        score = float(match.get("score") or 0.0)
        return self.notify_user(
            owner_email,
            f"Possible match found for your lost {lost_item.get('category') or 'item'}",
            (
                f"Hi {lost_item['reporter_name']},\n\n"
                f"Our Matching Agent found a possible match (Match #{match_id}, heuristic score {score:.1f}%).\n"
                f"Item: {lost_item.get('description')}\n"
                f"Match explanation: {match.get('reason') or 'Attributes and location align.'}\n\n"
                "Please open Ownership Verification to answer 3 verification questions for human review."
            ),
        )

    def notify_human_review_pending(
        self,
        admin_email: str,
        match_id: int,
        lost_item: dict[str, Any],
        found_item: dict[str, Any],
        confidence: float,
        recommendation: str,
    ) -> int:
        """Notify human reviewer that claimant evidence is ready for review."""
        return self.notify_user(
            admin_email,
            f"Human review needed for Match #{match_id} ({recommendation})",
            (
                f"Claimant submitted verification answers for Match #{match_id} "
                f"(Lost #{lost_item['id']} <-> Found #{found_item['id']}).\n"
                f"AI Advisory Confidence: {confidence * 100:.1f}% ({recommendation}).\n"
                "Please inspect the evidence in Ownership Verification to approve or reject the recovery request."
            ),
        )

    def notify_recovery_initiated(
        self,
        lost_item: dict[str, Any],
        found_item: dict[str, Any],
        match_id: int,
        pickup_location: str,
        pickup_slot: str,
    ) -> None:
        """Notify both owner and finder that human review approved handover."""
        self.notify_user(
            lost_item["contact_email"],
            f"Claim approved, pickup details (Match #{match_id})",
            (
                f"Hi {lost_item['reporter_name']},\n\n"
                f"A human reviewer has approved your ownership claim for Match #{match_id}.\n"
                f"Suggested pickup location: {pickup_location}\n"
                f"Suggested time slot: {pickup_slot}\n"
                f"Finder contact: {found_item['reporter_name']} ({found_item['contact_email']})\n\n"
                "After receiving your item, please confirm receipt to complete recovery."
            ),
        )
        self.notify_user(
            found_item["contact_email"],
            f"Recovery approved: please confirm handover (Match #{match_id})",
            (
                f"Hi {found_item['reporter_name']},\n\n"
                f"A human reviewer approved the owner's claim for Found #{found_item['id']} (Match #{match_id}).\n"
                f"Suggested handover location: {pickup_location}\n"
                f"Suggested time slot: {pickup_slot}\n"
                f"Verified owner: {lost_item['reporter_name']} ({lost_item['contact_email']})\n\n"
                "Please confirm handover in the app once you hand over the item."
            ),
        )

    def notify_recovery_completed(
        self,
        lost_item: dict[str, Any],
        found_item: dict[str, Any],
        match_id: int,
    ) -> None:
        """Notify both parties once finder handover and owner receipt are both confirmed."""
        self.notify_user(
            lost_item["contact_email"],
            f"Recovery completed (Match #{match_id})",
            (
                f"Hi {lost_item['reporter_name']},\n\n"
                f"Both finder handover and owner receipt have been confirmed for Match #{match_id}. "
                "Your item is now officially marked Recovered."
            ),
        )
        self.notify_user(
            found_item["contact_email"],
            f"Thank you — item recovery recorded (Match #{match_id})",
            (
                f"Hi {found_item['reporter_name']},\n\n"
                f"Match #{match_id} has been confirmed by both parties and recorded as Recovered. "
                "Thank you for helping return the item!"
            ),
        )
