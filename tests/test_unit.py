"""Unit tests for similarity, scoring weights, validation, and state transitions."""

from __future__ import annotations

import os
import tempfile
import unittest

import agent
import ai_utils
import db
import matching
import security


class TestSimilarityAndMatching(unittest.TestCase):
    def test_cosine_similarity_bounds_and_orthogonality(self) -> None:
        v1 = ai_utils.embed_text("black woodland leather wallet")
        v2 = ai_utils.embed_text("black woodland leather wallet")
        v3 = ai_utils.embed_text("red steel bicycle helmet")
        self.assertAlmostEqual(ai_utils.cosine_similarity(v1, v2), 1.0, places=4)
        self.assertGreater(ai_utils.cosine_similarity(v1, v2), ai_utils.cosine_similarity(v1, v3))
        self.assertEqual(ai_utils.cosine_similarity([], v1), 0.0)

    def test_zone_distance_symmetry_and_zero_diagonal(self) -> None:
        for loc_a in matching.LOCATIONS:
            self.assertEqual(matching.get_zone_distance(loc_a, loc_a), 0.0)
            for loc_b in matching.LOCATIONS:
                self.assertEqual(
                    matching.get_zone_distance(loc_a, loc_b),
                    matching.get_zone_distance(loc_b, loc_a),
                )

    def test_time_similarity_found_before_lost_is_zero(self) -> None:
        lost = {
            "description": "Blue Samsung phone",
            "caption": "blue Samsung phone",
            "category": "phone",
            "color": "blue",
            "brand": "Samsung",
            "features": "blue case",
            "location": "Cafeteria",
            "timestamp": "2026-12-09T12:00:00",
        }
        found_earlier = dict(lost, timestamp="2026-12-09T10:00:00")
        res = matching.score_pair(lost, found_earlier)
        self.assertEqual(res["breakdown"]["time"], 0.0)
        self.assertTrue(res["is_heuristic"])

    def test_score_pair_weights_and_missing_image_location(self) -> None:
        lost = {
            "description": "Silver Apple laptop with corner dent",
            "caption": "silver Apple laptop",
            "category": "laptop",
            "color": "silver",
            "brand": "Apple",
            "features": "corner dent",
            "image_path": None,
            "location": None,
            "timestamp": "2026-12-09T09:00:00",
        }
        found = dict(lost, timestamp="2026-12-09T11:00:00")
        res = matching.score_pair(lost, found)
        self.assertTrue(res["missing_image"])
        self.assertTrue(res["missing_location"])
        # Neutral 0.5 location factor => 10.0 / 20
        self.assertEqual(res["breakdown"]["location"], 10.0)
        self.assertAlmostEqual(
            res["total"],
            sum(res["breakdown"].values()),
            places=1,
        )


class TestValidationAndAdvisoryLogic(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self.tmpdir.name, "test_unit.db")
        db.init_db(db.DB_PATH)
        security.reset_rate_limits()

    def tearDown(self) -> None:
        db.DB_PATH = self.orig_db_path
        self.tmpdir.cleanup()

    def test_input_validation_and_sanitization(self) -> None:
        clean = security.validate_item_payload(
            item_type="FOUND",
            reporter_name="<b>Priya</b> Nair",
            contact_email="PRIYA@CAMPUS.EDU",
            description="Black leather wallet <script>alert(1)</script> found at Library",
            location="Library",
            allowed_locations=matching.LOCATIONS,
            hidden_detail="Student ID of Rahul",
        )
        self.assertEqual(clean["type"], "found")
        self.assertEqual(clean["contact_email"], "priya@campus.edu")
        self.assertNotIn("<script>", clean["description"])
        self.assertNotIn("<b>", clean["reporter_name"])

        with self.assertRaises(security.ValidationError):
            security.validate_email("not-an-email")

    def test_verification_never_auto_approves_and_queues_human_review(self) -> None:
        lost_id = db.insert_item(
            {
                "type": "lost",
                "reporter_name": "Rahul",
                "contact_email": "rahul@campus.edu",
                "description": "Black Woodland leather wallet",
                "location": "Library",
                "timestamp": "2026-12-09T09:00:00",
                "category": "wallet",
                "color": "black",
                "brand": "Woodland",
                "features": "leather",
                "caption": "Black Woodland wallet",
                "embedding_json": ai_utils.embed_text("Black Woodland wallet"),
                "status": "open",
            }
        )
        found_id = db.insert_item(
            {
                "type": "found",
                "reporter_name": "Priya",
                "contact_email": "priya@campus.edu",
                "description": "Black Woodland leather wallet",
                "location": "Library",
                "timestamp": "2026-12-09T11:00:00",
                "category": "wallet",
                "color": "black",
                "brand": "Woodland",
                "features": "leather",
                "caption": "Black Woodland wallet",
                "hidden_detail": "Contains student ID of Rahul and movie ticket",
                "embedding_json": ai_utils.embed_text("Black Woodland wallet"),
                "status": "open",
            }
        )
        matches = agent.search_matches(lost_id)
        self.assertGreaterEqual(len(matches), 1)
        match_id = matches[0]["id"]

        res = agent.run_agent(
            match_id,
            "ANSWERS_EVALUATED",
            answers=[
                "Student ID of Rahul and a movie ticket",
                "Black leather Woodland wallet",
                "Lost at Library around 9 AM",
            ],
            actor_email="rahul@campus.edu",
        )
        self.assertTrue(res["advisory_only"])
        self.assertEqual(res["stage"], "HUMAN_REVIEW_PENDING")
        # Must NOT be marked recovered by AI alone
        self.assertNotEqual(db.get_item(lost_id)["status"], "recovered")
        self.assertNotEqual(db.get_item(found_id)["status"], "recovered")


if __name__ == "__main__":
    unittest.main()
