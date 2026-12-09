"""FastAPI & Vercel entrypoint tests for app.py."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

import app as fastapi_module
import db
import security
import services


class TestFastAPIEntrypoint(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_path = db.DB_PATH
        self.orig_uploads = services.UPLOADS_DIR
        db.DB_PATH = os.path.join(self.tmpdir.name, "test_api.db")
        services.UPLOADS_DIR = os.path.join(self.tmpdir.name, "uploads")
        os.makedirs(services.UPLOADS_DIR, exist_ok=True)
        db.init_db(db.DB_PATH)
        security.reset_rate_limits()
        self.client = TestClient(fastapi_module.app)

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        services.UPLOADS_DIR = self.orig_uploads
        self.tmpdir.cleanup()

    def test_entrypoint_export_and_static_ui(self) -> None:
        self.assertTrue(hasattr(fastapi_module, "app"))
        r_home = self.client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("Lost &amp; Found Detective", r_home.text)
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.json()["status"], "ok")

    def test_full_rest_workflow(self) -> None:
        now = datetime.now().replace(second=0, microsecond=0)

        # Create Found & Lost wallet
        r_found = self.client.post(
            "/api/reports",
            data={
                "type": "found",
                "reporter_name": "Priya Nair",
                "contact_email": "priya@campus.edu",
                "location": "Library",
                "incident_dt": (now - timedelta(hours=1)).isoformat(),
                "description": "Black Woodland leather wallet found at Library",
                "hidden_detail": "Student ID card of Rahul and movie ticket",
            },
        )
        self.assertEqual(r_found.status_code, 200)

        r_lost = self.client.post(
            "/api/reports",
            data={
                "type": "lost",
                "reporter_name": "Rahul Verma",
                "contact_email": "rahul@campus.edu",
                "location": "Library",
                "incident_dt": (now - timedelta(hours=4)).isoformat(),
                "description": "Black Woodland leather wallet lost at Library",
            },
        )
        self.assertEqual(r_lost.status_code, 200)
        match_id = r_lost.json()["top_match_id"]
        self.assertIsNotNone(match_id)

        # Public reports must redact hidden_detail
        r_rep = self.client.get("/api/reports", headers={"X-Actor-Role": "User", "X-Actor-Email": "other@campus.edu"})
        self.assertEqual(r_rep.status_code, 200)
        for item in r_rep.json()["items"]:
            self.assertIsNone(item.get("hidden_detail"))

        # Submit verification answers -> Human Review -> Finder + Owner confirm -> Recovered
        r_ans = self.client.post(
            f"/api/verification/{match_id}/answers",
            json={"answers": ["Student ID of Rahul and movie ticket", "Black Woodland wallet", "Library"]},
            headers={"X-Actor-Email": "rahul@campus.edu"},
        )
        self.assertEqual(r_ans.status_code, 200)

        # Unauthorized review blocked
        r_unauth = self.client.post(
            f"/api/verification/{match_id}/review",
            json={"decision": "approved"},
            headers={"X-Actor-Role": "User", "X-Actor-Email": "attacker@campus.edu"},
        )
        self.assertEqual(r_unauth.status_code, 403)

        # Reviewer approves
        r_rev = self.client.post(
            f"/api/verification/{match_id}/review",
            json={"decision": "approved", "review_notes": "Verified"},
            headers={"X-Actor-Role": "Campus Investigator", "X-Actor-Email": "admin@campus.edu"},
        )
        self.assertEqual(r_rev.status_code, 200)

        # Finder + Owner confirm
        r_f = self.client.post(
            f"/api/verification/{match_id}/confirm-finder",
            headers={"X-Actor-Role": "Finder", "X-Actor-Email": "priya@campus.edu"},
        )
        self.assertEqual(r_f.status_code, 200)

        r_o = self.client.post(
            f"/api/verification/{match_id}/confirm-owner",
            headers={"X-Actor-Role": "Owner / Claimant", "X-Actor-Email": "rahul@campus.edu"},
        )
        self.assertEqual(r_o.status_code, 200)
        self.assertEqual(r_o.json()["recovery_request"]["status"], "recovered")


if __name__ == "__main__":
    unittest.main()
