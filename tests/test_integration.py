"""Integration tests covering the full 13-step Lost & Found recovery workflow."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime, timedelta

import agent
import db
import security
import services


class TestEndToEndWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self.tmpdir.name, "test_integration.db")
        db.init_db(db.DB_PATH)
        self.uploads_dir = os.path.join(self.tmpdir.name, "uploads")
        os.makedirs(self.uploads_dir, exist_ok=True)
        security.reset_rate_limits()

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        self.tmpdir.cleanup()

    def test_full_thirteen_step_recovery_workflow(self) -> None:
        now = datetime.now().replace(second=0, microsecond=0)

        # 1. Create Found report
        found_res = services.create_item_report(
            item_type="found",
            reporter_name="Priya Finder",
            contact_email="priya.finder@campus.edu",
            description="Blue Samsung smartphone in silicone case found near Cafeteria",
            location="Cafeteria",
            incident_dt=now - timedelta(hours=1),
            hidden_detail="Lockscreen wallpaper is a golden retriever dog photo",
            uploads_dir=self.uploads_dir,
        )
        self.assertTrue(found_res["ok"])

        # 2. Create Lost report (3-4 hours earlier)
        lost_res = services.create_item_report(
            item_type="lost",
            reporter_name="Ananya Owner",
            contact_email="ananya.owner@campus.edu",
            description="Blue Samsung smartphone in silicone case lost near Cafeteria",
            location="Cafeteria",
            incident_dt=now - timedelta(hours=4),
            uploads_dir=self.uploads_dir,
        )
        self.assertTrue(lost_res["ok"])
        self.assertGreaterEqual(len(lost_res["high_confidence_matches"]), 1)
        match_id = lost_res["high_confidence_matches"][0]["id"]

        # 3. Retrieve paginated reports (hidden_detail must be redacted for regular user)
        page = services.list_reports_paginated(
            page=1,
            page_size=10,
            viewer_role="User",
            viewer_email="stranger@campus.edu",
        )
        self.assertEqual(page["total"], 2)
        for item in page["items"]:
            self.assertIsNone(item.get("hidden_detail"))

        # 4 & 5. Verification questions generated without leaking secret
        qs = agent.get_questions_for_match(match_id)
        self.assertEqual(len(qs), 3)
        for q in qs:
            self.assertNotIn("golden retriever", q.lower())

        # 6. Claimant submits verification answers -> queued for Human Review
        eval_res = agent.run_agent(
            match_id,
            "ANSWERS_EVALUATED",
            answers=[
                "Wallpaper is a golden retriever dog photo",
                "Blue silicone case",
                "Blue Samsung phone at Cafeteria",
            ],
            actor_email="ananya.owner@campus.edu",
        )
        self.assertEqual(eval_res["stage"], "HUMAN_REVIEW_PENDING")
        self.assertEqual(db.get_recovery_request_by_match(match_id)["status"], "pending_review")

        # 7. Authorized Human Reviewer approves & initiates recovery request
        rev_res = agent.submit_human_review(
            match_id,
            decision="approved",
            reviewer_email="reviewer@campus.edu",
            reviewer_role="Campus Investigator",
            review_notes="Wallpaper detail matches secret ground truth.",
        )
        self.assertEqual(rev_res["recovery_request"]["status"], "awaiting_handover")
        self.assertEqual(db.get_item(lost_res["item_id"])["status"], "matched")

        # 8. Finder confirms handover -> NOT recovered yet until Owner confirms
        finder_res = agent.confirm_finder_handover(
            match_id,
            actor_email="priya.finder@campus.edu",
            actor_role="Finder",
        )
        finder_req = finder_res["recovery_request"]
        self.assertEqual(finder_req["status"], "awaiting_handover")
        self.assertEqual(finder_req["finder_confirmed"], 1)
        self.assertEqual(finder_req["owner_confirmed"], 0)
        self.assertEqual(db.get_item(lost_res["item_id"])["status"], "matched")

        # 9. Owner confirms receipt -> NOW officially recovered!
        owner_res = agent.confirm_owner_receipt(
            match_id,
            actor_email="ananya.owner@campus.edu",
            actor_role="Owner / Claimant",
        )
        self.assertEqual(owner_res["recovery_request"]["status"], "recovered")
        self.assertEqual(db.get_item(lost_res["item_id"])["status"], "recovered")
        self.assertEqual(db.get_item(found_res["item_id"])["status"], "recovered")
        self.assertEqual(db.get_match(match_id)["status"], "recovered")

        # Verify notifications and full agent log trace
        owner_notifs = db.get_notifications(to_email="ananya.owner@campus.edu")
        finder_notifs = db.get_notifications(to_email="priya.finder@campus.edu")
        self.assertTrue(any("Possible match found" in n["subject"] for n in owner_notifs))
        self.assertTrue(any("Claim approved" in n["subject"] for n in owner_notifs))
        self.assertTrue(any("Recovery completed" in n["subject"] for n in owner_notifs))
        self.assertTrue(any("Recovery approved" in n["subject"] for n in finder_notifs))
        self.assertTrue(any("Thank you" in n["subject"] for n in finder_notifs))

        steps = [log["step"] for log in db.get_agent_logs(match_id=match_id)]
        for expected in (
            "MATCH_FOUND",
            "VERIFICATION_STARTED",
            "ANSWERS_EVALUATED",
            "HUMAN_REVIEW_PENDING",
            "HUMAN_REVIEWED",
            "RECOVERY_REQUESTED",
            "FINDER_CONFIRMED",
            "OWNER_CONFIRMED",
            "RECOVERED",
        ):
            self.assertIn(expected, steps)


if __name__ == "__main__":
    unittest.main()
