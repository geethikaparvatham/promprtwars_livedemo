"""Verification Agent: generates ownership questions and advisory evidence for human review."""

from __future__ import annotations

import json
from typing import Any

import ai_utils
import db
import security


def parse_json_list(raw: Any) -> list[str]:
    """Safely parse a JSON list of strings."""
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except json.JSONDecodeError:
            pass
    return []


class VerificationAgent:
    """Handles question generation and advisory AI evidence scoring (never auto-approves)."""

    def generate_questions(self, match_id: int) -> list[str]:
        """Generate 3 non-leaking ownership questions from FOUND item and persist them."""
        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")

        existing = db.get_verification_by_match(match_id)
        if existing and existing.get("questions_json"):
            existing_qs = parse_json_list(existing.get("questions_json"))
            if len(existing_qs) == 3:
                return existing_qs

        lost_item = db.get_item(match["lost_id"])
        found_item = db.get_item(match["found_id"])
        if lost_item is None or found_item is None:
            raise ValueError(f"Lost or Found item missing for Match #{match_id}.")

        questions = ai_utils.generate_verification_questions(lost_item, found_item)
        if existing:
            db.update_verification(existing["id"], {"questions_json": questions})
        else:
            db.insert_verification(
                {
                    "match_id": match_id,
                    "questions_json": questions,
                    "answers_json": None,
                    "verdict": "pending",
                    "confidence": None,
                    "attempts": 0,
                    "ai_recommendation": None,
                }
            )
        return questions

    def get_questions_for_match(self, match_id: int) -> list[str]:
        """Return existing 3 verification questions or generate them on demand."""
        verification = db.get_verification_by_match(match_id)
        if verification and verification.get("questions_json"):
            qs = parse_json_list(verification.get("questions_json"))
            if len(qs) == 3:
                return qs
        return self.generate_questions(match_id)

    def evaluate_answers(
        self,
        match_id: int,
        answers: list[str],
        *,
        max_attempts: int = 2,
    ) -> dict[str, Any]:
        """Score claimant answers as advisory evidence and queue for human review."""
        clean_answers = security.validate_verification_answers(answers)

        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")

        lost_item = db.get_item(match["lost_id"])
        found_item = db.get_item(match["found_id"])
        if lost_item is None or found_item is None:
            raise ValueError(f"Lost or Found item missing for Match #{match_id}.")

        verification = db.get_verification_by_match(match_id)
        if verification is None:
            questions = self.generate_questions(match_id)
            verification = db.get_verification_by_match(match_id)
        else:
            questions = parse_json_list(verification.get("questions_json"))
            if len(questions) < 3:
                questions = self.generate_questions(match_id)

        current_attempts = int((verification or {}).get("attempts") or 0)
        if current_attempts >= max_attempts:
            raise security.ValidationError(
                f"Maximum verification attempts ({max_attempts}) already used for Match #{match_id}."
            )

        evaluation = ai_utils.evaluate_verification_answers(
            lost_item=lost_item,
            found_item=found_item,
            questions=questions,
            answers=clean_answers,
        )
        confidence = max(0.0, min(1.0, float(evaluation.get("overall_confidence", 0.0))))
        ai_recommendation = str(
            evaluation.get("ai_recommendation")
            or ("recommended_approve" if confidence >= 0.7 else "needs_review")
        )
        attempts = current_attempts + 1

        # IMPORTANT: AI never confirms ownership independently; verdict stays 'pending_review'
        db.update_verification(
            verification["id"],
            {
                "answers_json": clean_answers,
                "verdict": "pending_review",
                "confidence": confidence,
                "attempts": attempts,
                "ai_recommendation": ai_recommendation,
            },
        )

        return {
            "per_question_verdict": evaluation.get("per_question_verdict", []),
            "overall_confidence": confidence,
            "advisory_pass": confidence >= 0.7,
            "ai_recommendation": ai_recommendation,
            "advisory_only": True,
            "verdict": "pending_review",
            "attempts": attempts,
            "source": evaluation.get("source", "fallback"),
        }
