"""Recovery Agent: enforces human review and dual-party handover confirmations."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import db
import security
from agents.notification_agent import NotificationAgent

SUGGESTED_PICKUP_LOCATION = "Main Gate security desk"


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tomorrow_pickup_slot() -> str:
    """Return a clean default pickup window for tomorrow."""
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    return f"{tomorrow}, 10:00 AM - 12:00 PM"


class RecoveryAgent:
    """Manages human review decisions, recovery requests, and dual handover confirmations."""

    def __init__(self, notifier: NotificationAgent | None = None) -> None:
        self.notifier = notifier or NotificationAgent()

    def ensure_pending_review(self, match_id: int, requested_by: str) -> dict[str, Any]:
        """Create or update a pending_review recovery request without duplicating rows."""
        clean_requester = security.validate_email(requested_by)
        existing = db.get_recovery_request_by_match(match_id)
        if existing:
            return existing
        req_id = db.insert_recovery_request(
            {
                "match_id": match_id,
                "requested_by": clean_requester,
                "review_status": "pending_review",
                "status": "pending_review",
                "pickup_location": SUGGESTED_PICKUP_LOCATION,
                "pickup_slot": tomorrow_pickup_slot(),
            }
        )
        return db.get_recovery_request(req_id) or {}

    def submit_human_review(
        self,
        match_id: int,
        *,
        decision: str,
        reviewer_email: str,
        reviewer_role: str,
        review_notes: str = "",
        pickup_location: str = SUGGESTED_PICKUP_LOCATION,
        pickup_slot: str | None = None,
    ) -> dict[str, Any]:
        """Authorize and apply a human reviewer's approval or rejection."""
        security.require_reviewer(reviewer_role, reviewer_email)
        clean_reviewer = security.validate_email(reviewer_email)
        clean_notes = security.sanitize_text(review_notes, max_length=500)
        norm_decision = (decision or "").strip().lower()
        if norm_decision not in ("approved", "rejected"):
            raise security.ValidationError("Human review decision must be 'approved' or 'rejected'.")

        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")
        lost_item = db.get_item(match["lost_id"])
        found_item = db.get_item(match["found_id"])
        if lost_item is None or found_item is None:
            raise ValueError(f"Missing lost/found item for Match #{match_id}.")

        verification = db.get_verification_by_match(match_id)
        if verification is None or not verification.get("answers_json"):
            raise security.ValidationError("Cannot review a claim before verification answers are submitted.")

        existing_req = db.get_recovery_request_by_match(match_id)
        if existing_req and existing_req.get("review_status") == "approved" and norm_decision == "approved":
            raise security.ValidationError(
                f"Duplicate recovery request blocked: Match #{match_id} is already approved."
            )

        req = existing_req or self.ensure_pending_review(match_id, lost_item["contact_email"])
        slot = security.sanitize_text(pickup_slot or tomorrow_pickup_slot(), max_length=80)
        loc = security.sanitize_text(pickup_location or SUGGESTED_PICKUP_LOCATION, max_length=120)

        if norm_decision == "approved":
            db.update_verification(
                verification["id"],
                {
                    "verdict": "approved",
                    "reviewed_by": clean_reviewer,
                    "review_notes": clean_notes or "Approved after human evidence review.",
                },
            )
            db.update_recovery_request(
                req["id"],
                {
                    "reviewer_email": clean_reviewer,
                    "review_status": "approved",
                    "review_notes": clean_notes or "Approved for handover.",
                    "pickup_location": loc,
                    "pickup_slot": slot,
                    "status": "awaiting_handover",
                },
            )
            db.update_match(match_id, {"status": "matched"})
            db.update_item(lost_item["id"], {"status": "matched"})
            db.update_item(found_item["id"], {"status": "matched"})

            self.notifier.notify_recovery_initiated(
                lost_item=lost_item,
                found_item=found_item,
                match_id=match_id,
                pickup_location=loc,
                pickup_slot=slot,
            )
        else:
            db.update_verification(
                verification["id"],
                {
                    "verdict": "rejected",
                    "reviewed_by": clean_reviewer,
                    "review_notes": clean_notes or "Rejected during human evidence review.",
                },
            )
            db.update_recovery_request(
                req["id"],
                {
                    "reviewer_email": clean_reviewer,
                    "review_status": "rejected",
                    "review_notes": clean_notes or "Claim rejected.",
                    "status": "rejected",
                },
            )
            db.update_match(match_id, {"status": "review"})
            db.update_item(lost_item["id"], {"status": "review"})
            db.update_item(found_item["id"], {"status": "review"})

            self.notifier.notify_user(
                lost_item["contact_email"],
                f"Claim review update (Match #{match_id})",
                (
                    f"Hi {lost_item['reporter_name']},\n\n"
                    f"A human reviewer could not confirm ownership for Match #{match_id}. "
                    f"Notes: {clean_notes or 'Insufficient ownership evidence.'}"
                ),
            )

        return db.get_recovery_request(req["id"]) or {}

    def confirm_finder_handover(
        self,
        match_id: int,
        *,
        actor_email: str,
        actor_role: str = "Finder",
    ) -> dict[str, Any]:
        """Record finder handover confirmation; only completes recovery once owner also confirms."""
        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")
        found_item = db.get_item(match["found_id"])
        if found_item is None:
            raise ValueError(f"Found item missing for Match #{match_id}.")

        security.require_match_participant(
            actor_email,
            found_item["contact_email"],
            actor_role=actor_role,
            action_label="finder handover confirmation",
        )

        req = db.get_recovery_request_by_match(match_id)
        if req is None or req.get("review_status") != "approved":
            raise security.AuthorizationError(
                "Human reviewer approval is required before confirming handover."
            )
        if int(req.get("finder_confirmed") or 0) == 1:
            return req

        db.update_recovery_request(
            req["id"],
            {
                "finder_confirmed": 1,
                "finder_confirmed_at": _utc_timestamp(),
            },
        )
        return self._finalize_if_both_confirmed(match_id)

    def confirm_owner_receipt(
        self,
        match_id: int,
        *,
        actor_email: str,
        actor_role: str = "Owner",
    ) -> dict[str, Any]:
        """Record owner receipt confirmation; only completes recovery once finder also confirms."""
        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")
        lost_item = db.get_item(match["lost_id"])
        if lost_item is None:
            raise ValueError(f"Lost item missing for Match #{match_id}.")

        security.require_match_participant(
            actor_email,
            lost_item["contact_email"],
            actor_role=actor_role,
            action_label="owner receipt confirmation",
        )

        req = db.get_recovery_request_by_match(match_id)
        if req is None or req.get("review_status") != "approved":
            raise security.AuthorizationError(
                "Human reviewer approval is required before confirming receipt."
            )
        if int(req.get("owner_confirmed") or 0) == 1:
            return req

        db.update_recovery_request(
            req["id"],
            {
                "owner_confirmed": 1,
                "owner_confirmed_at": _utc_timestamp(),
            },
        )
        return self._finalize_if_both_confirmed(match_id)

    def _finalize_if_both_confirmed(self, match_id: int) -> dict[str, Any]:
        """Transition match and both items to 'recovered' ONLY when review + finder + owner confirm."""
        req = db.get_recovery_request_by_match(match_id)
        if req is None:
            raise ValueError(f"Recovery request missing for Match #{match_id}.")

        if (
            req.get("review_status") == "approved"
            and int(req.get("finder_confirmed") or 0) == 1
            and int(req.get("owner_confirmed") or 0) == 1
            and req.get("status") != "recovered"
        ):
            match = db.get_match(match_id)
            lost_item = db.get_item(match["lost_id"]) if match else None
            found_item = db.get_item(match["found_id"]) if match else None

            db.update_recovery_request(req["id"], {"status": "recovered"})
            if match:
                db.update_match(match_id, {"status": "recovered"})
            if lost_item:
                db.update_item(lost_item["id"], {"status": "recovered"})
            if found_item:
                db.update_item(found_item["id"], {"status": "recovered"})
            if lost_item and found_item:
                self.notifier.notify_recovery_completed(lost_item, found_item, match_id)

        return db.get_recovery_request_by_match(match_id) or {}
