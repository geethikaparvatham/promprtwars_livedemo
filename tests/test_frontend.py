"""Frontend Streamlit AppTest tests for navigation, validation, accessibility, and recovery UI."""

from __future__ import annotations

import datetime as dt
import os
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

import db
import security
import seed_data

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _find_btn(at: AppTest, *, label: str | None = None, key: str | None = None):
    for b in at.button:
        if key is not None and b.key == key:
            return b
        if label is not None and b.label == label:
            return b
    raise AssertionError(f"Button not found: label={label}, key={key}")


def _find_text_input(at: AppTest, label_contains: str):
    for ti in at.text_input:
        if label_contains.lower() in (ti.label or "").lower():
            return ti
    raise AssertionError(f"text_input not found containing '{label_contains}'")


class TestFrontendUI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self.tmpdir.name, "test_frontend.db")
        db.init_db(db.DB_PATH)
        security.reset_rate_limits()

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        self.tmpdir.cleanup()

    def test_empty_states_accessibility_and_form_validation(self) -> None:
        at = AppTest.from_file(os.path.join(PROJECT_DIR, "streamlit_app.py")).run(timeout=30)
        self.assertFalse(at.exception)

        # Accessibility landmarks present
        all_md = "\n".join(m.value for m in at.markdown)
        self.assertIn('<main role="main">', all_md)
        self.assertIn('<header role="banner">', all_md)
        self.assertIn("No items reported yet", all_md)

        # Navigate to Report Lost Item and trigger validation error
        [b for b in at.sidebar.button if b.key == "sidebar_nav_Report Lost Item"][0].click().run(timeout=30)
        _find_btn(at, label="Submit Lost Report").click().run(timeout=30)
        self.assertFalse(at.exception)
        self.assertGreaterEqual(len(at.error), 1)

    def test_navigation_and_full_ui_recovery_flow(self) -> None:
        seed_data.seed_sample_data(reset_first=True)
        at = AppTest.from_file(os.path.join(PROJECT_DIR, "streamlit_app.py")).run(timeout=30)
        self.assertFalse(at.exception)

        # Navigate across all 10 routes
        routes = [
            "Dashboard",
            "Report Lost Item",
            "Report Found Item",
            "All Reports",
            "AI Matches",
            "Location Tracker",
            "Ownership Verification",
            "Notifications",
            "Recovery History",
            "Settings",
        ]
        for route in routes:
            [b for b in at.sidebar.button if b.key == f"sidebar_nav_{route}"][0].click().run(timeout=30)
            self.assertFalse(at.exception, f"Route {route} threw exception: {at.exception}")
            self.assertEqual(at.session_state["nav_page"], route)

        # Submit new Lost Wallet matching seeded Found wallet at Library
        [b for b in at.sidebar.button if b.key == "sidebar_nav_Report Lost Item"][0].click().run(timeout=30)
        _find_text_input(at, "Reporter Name").set_value("Rahul Claimant")
        _find_text_input(at, "Contact Email").set_value("rahul.claimant@campus.edu")
        [s for s in at.selectbox if s.label == "Campus Location *"][0].set_value("Library")
        lost_dt = dt.datetime.now() - dt.timedelta(hours=6)
        at.date_input[0].set_value(lost_dt.date())
        at.time_input[0].set_value(lost_dt.time().replace(second=0, microsecond=0))
        at.text_area[0].set_value("Black Woodland leather bifold wallet lost near Library reading tables")
        _find_btn(at, label="Submit Lost Report").click().run(timeout=30)
        self.assertFalse(at.exception)
        self.assertTrue(any("potential matches found" in i.value for i in at.info))

        new_wallet_id = max(i["id"] for i in db.get_items())
        match_id = db.get_matches(lost_id=new_wallet_id)[0]["id"]

        # Open Ownership Verification -> Submit answers -> Human Review -> Dual Confirmations
        _find_btn(at, key=f"post_submit_verif_{new_wallet_id}").click().run(timeout=30)
        self.assertEqual(at.session_state["nav_page"], "Ownership Verification")

        _find_text_input(at, "Answer 1").set_value("Contains student ID card of Rahul and a movie ticket")
        _find_text_input(at, "Answer 2").set_value("Black Woodland leather wallet")
        _find_text_input(at, "Answer 3").set_value("Woodland black wallet at Library")
        _find_btn(at, label="Submit Answers for Human Review").click().run(timeout=30)
        self.assertFalse(at.exception)

        # Reviewer (default Campus Investigator) approves human review
        _find_btn(at, label="Approve & Initiate Recovery").click().run(timeout=30)
        self.assertFalse(at.exception)

        # Switch profile email to Finder (priya.nair@campus.edu) to confirm handover
        at.session_state["user_profile"] = {
            "name": "Priya Nair",
            "email": "priya.nair@campus.edu",
            "role": "Finder",
        }
        at.run(timeout=30)
        _find_btn(at, key=f"btn_finder_confirm_{match_id}").click().run(timeout=30)
        self.assertFalse(at.exception)

        # Switch profile email to Owner (rahul.claimant@campus.edu) to confirm receipt
        at.session_state["user_profile"] = {
            "name": "Rahul Claimant",
            "email": "rahul.claimant@campus.edu",
            "role": "Owner / Claimant",
        }
        at.run(timeout=30)
        _find_btn(at, key=f"btn_owner_confirm_{match_id}").click().run(timeout=30)
        self.assertFalse(at.exception)

        self.assertTrue(any("Recovery complete" in s.value for s in at.success))
        self.assertEqual(db.get_match(match_id)["status"], "recovered")


if __name__ == "__main__":
    unittest.main()
