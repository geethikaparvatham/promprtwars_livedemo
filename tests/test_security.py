"""Security tests covering validation, uploads, authorization, PII redaction, and rate limits."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from datetime import datetime

from PIL import Image

import agent
import db
import security
import services


class TestSecurityControls(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self.tmpdir.name, "test_security.db")
        db.init_db(db.DB_PATH)
        self.uploads_dir = os.path.join(self.tmpdir.name, "uploads")
        os.makedirs(self.uploads_dir, exist_ok=True)
        security.reset_rate_limits()

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        self.tmpdir.cleanup()

    def test_invalid_inputs_rejected(self) -> None:
        res = services.create_item_report(
            item_type="lost",
            reporter_name="A",
            contact_email="bad-email",
            description="short",
            location="UnknownPlace",
            incident_dt=datetime.now(),
            uploads_dir=self.uploads_dir,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_type"], "ValidationError")

    def test_invalid_and_oversized_image_uploads_rejected(self) -> None:
        # Spoofed extension with non-image bytes
        with self.assertRaises(security.ValidationError):
            security.validate_and_save_image(b"not a real png payload", "evil.png", self.uploads_dir)

        # Disallowed extension
        buf = io.BytesIO()
        Image.new("RGB", (50, 50), color=(10, 20, 30)).save(buf, format="PNG")
        with self.assertRaises(security.ValidationError):
            security.validate_and_save_image(buf.getvalue(), "payload.svg", self.uploads_dir)

        # Oversized (> 5 MB)
        oversized = b"0" * (security.MAX_IMAGE_BYTES + 10)
        with self.assertRaises(security.ValidationError):
            security.validate_and_save_image(oversized, "huge.png", self.uploads_dir)

        # Valid PNG succeeds & strips EXIF
        saved = security.validate_and_save_image(buf.getvalue(), "valid.png", self.uploads_dir)
        self.assertTrue(os.path.exists(saved))

    def test_unauthorized_review_handover_duplicate_and_pii_protection(self) -> None:
        found_res = services.create_item_report(
            item_type="found",
            reporter_name="Finder Bob",
            contact_email="bob.finder@campus.edu",
            description="Silver Apple laptop found near Lab Block",
            location="Lab Block",
            incident_dt=datetime(2026, 12, 9, 12, 0),
            hidden_detail="GEN Z sticker on lid",
            uploads_dir=self.uploads_dir,
        )
        lost_res = services.create_item_report(
            item_type="lost",
            reporter_name="Owner Alice",
            contact_email="alice.owner@campus.edu",
            description="Silver Apple laptop lost near Lab Block",
            location="Lab Block",
            incident_dt=datetime(2026, 12, 9, 9, 0),
            uploads_dir=self.uploads_dir,
        )
        match_id = lost_res["high_confidence_matches"][0]["id"]

        # Private hidden_detail and email masked for third-party user
        raw_found = db.get_item(found_res["item_id"])
        redacted = security.redact_item_for_viewer(
            raw_found,
            viewer_role="User",
            viewer_email="attacker@campus.edu",
        )
        self.assertIsNone(redacted["hidden_detail"])
        self.assertNotEqual(redacted["contact_email"], "bob.finder@campus.edu")

        # Notifications scoped away from non-participants
        stranger_notifs = services.get_visible_notifications(
            viewer_role="User",
            viewer_email="attacker@campus.edu",
        )
        self.assertEqual(len(stranger_notifs), 0)

        # Submit claimant answers -> queued for review
        agent.run_agent(
            match_id,
            "ANSWERS_EVALUATED",
            answers=["GEN Z sticker on lid", "Silver MacBook", "Lab Block"],
            actor_email="alice.owner@campus.edu",
        )

        # Cannot confirm handover before human approval
        with self.assertRaises(security.AuthorizationError):
            agent.confirm_finder_handover(match_id, actor_email="bob.finder@campus.edu")

        # Non-reviewer role cannot approve human review
        with self.assertRaises(security.AuthorizationError):
            agent.submit_human_review(
                match_id,
                decision="approved",
                reviewer_email="attacker@campus.edu",
                reviewer_role="User",
            )

        # Authorized reviewer approves
        agent.submit_human_review(
            match_id,
            decision="approved",
            reviewer_email="admin@campus.edu",
            reviewer_role="Reviewer",
        )

        # Duplicate approval / recovery request blocked
        with self.assertRaises(security.ValidationError):
            agent.submit_human_review(
                match_id,
                decision="approved",
                reviewer_email="admin@campus.edu",
                reviewer_role="Reviewer",
            )

        # Wrong email cannot confirm finder handover or owner receipt
        with self.assertRaises(security.AuthorizationError):
            agent.confirm_finder_handover(match_id, actor_email="attacker@campus.edu")
        with self.assertRaises(security.AuthorizationError):
            agent.confirm_owner_receipt(match_id, actor_email="attacker@campus.edu")

    def test_rate_limit_blocks_excess_requests(self) -> None:
        for _ in range(5):
            security.check_rate_limit("verify_answers", "spam@campus.edu", max_calls=5, window_seconds=60)
        with self.assertRaises(security.RateLimitError):
            security.check_rate_limit("verify_answers", "spam@campus.edu", max_calls=5, window_seconds=60)


if __name__ == "__main__":
    unittest.main()
