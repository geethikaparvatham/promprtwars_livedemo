"""Agent Orchestrator coordinating Matching, Verification, Notification, and Recovery agents."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import db
import security
from agents.matching_agent import MatchingAgent
from agents.notification_agent import NotificationAgent
from agents.recovery_agent import RecoveryAgent, SUGGESTED_PICKUP_LOCATION, tomorrow_pickup_slot
from agents.verification_agent import VerificationAgent

SCORE_THRESHOLD = 60.0
VERIFICATION_PASS_CONFIDENCE = 0.7
MAX_VERIFICATION_ATTEMPTS = 2
ADMIN_EMAIL = "admin@campus-lostfound.local"

PIPELINE_STEPS = (
    "INTAKE_ANALYZED",
    "MATCH_SEARCH",
    "MATCH_FOUND",
    "VERIFICATION_STARTED",
    "ANSWERS_EVALUATED",
    "HUMAN_REVIEW_PENDING",
    "HUMAN_REVIEWED",
    "RECOVERY_REQUESTED",
    "FINDER_CONFIRMED",
    "OWNER_CONFIRMED",
    "NOTIFIED",
    "RECOVERED",
)


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_agent_step(match_id: int | None, step: str, status: str, detail: str) -> int:
    """Persist an auditable step in agent_log."""
    return db.insert_agent_log(
        {
            "match_id": match_id,
            "step": step,
            "status": status,
            "detail": detail,
            "created_at": _utc_timestamp(),
        }
    )


class AgentOrchestrator:
    """State-machine orchestrator enforcing human review and dual-party recovery rules."""

    def __init__(self) -> None:
        self.matching_agent = MatchingAgent()
        self.verification_agent = VerificationAgent()
        self.notification_agent = NotificationAgent()
        self.recovery_agent = RecoveryAgent(notifier=self.notification_agent)

    def update_status(self, item_id: int, status: str) -> bool:
        """Update item status across allowed lifecycle states."""
        if status not in ("open", "matched", "review", "recovered"):
            raise security.ValidationError(f"Invalid item status: {status}")
        return db.update_item(item_id, {"status": status})

    def run(
        self,
        match_id: int | None,
        stage: str,
        *,
        item_id: int | None = None,
        answers: list[str] | None = None,
        actor_email: str | None = None,
        actor_role: str = "User",
        decision: str | None = None,
        review_notes: str = "",
        pickup_location: str = SUGGESTED_PICKUP_LOCATION,
        pickup_slot: str | None = None,
    ) -> dict[str, Any]:
        """Execute a named workflow stage safely with consistent error and log handling."""
        normalized_stage = (stage or "").strip().upper()

        if normalized_stage == "INTAKE_ANALYZED":
            if item_id is None:
                raise security.ValidationError("item_id is required for INTAKE_ANALYZED.")
            item = db.get_item(item_id)
            cat = item.get("category", "item") if item else "item"
            log_agent_step(
                None,
                "INTAKE_ANALYZED",
                "completed",
                f"Analyzed {item['type'] if item else ''} item #{item_id} ({cat}) and stored embeddings.",
            )
            return self.run(None, "MATCH_SEARCH", item_id=item_id)

        if normalized_stage == "MATCH_SEARCH":
            if item_id is None:
                raise security.ValidationError("item_id is required for MATCH_SEARCH.")
            log_agent_step(
                None,
                "MATCH_SEARCH",
                "completed",
                f"Searching open opposite-type items for item #{item_id}.",
            )
            matches = self.matching_agent.search_matches(item_id)
            triggered: list[dict[str, Any]] = []
            for match in matches:
                if float(match.get("score") or 0.0) >= SCORE_THRESHOLD:
                    triggered.append(self.run(match["id"], "MATCH_FOUND"))
            return {
                "ok": True,
                "stage": "MATCH_SEARCH",
                "item_id": item_id,
                "matches": matches,
                "triggered_verifications": triggered,
            }

        if match_id is None:
            raise security.ValidationError(f"match_id is required for stage '{normalized_stage}'.")

        match = db.get_match(match_id)
        if match is None:
            raise ValueError(f"Match #{match_id} not found.")
        lost_item = db.get_item(match["lost_id"])
        found_item = db.get_item(match["found_id"])
        if lost_item is None or found_item is None:
            raise ValueError(f"Missing lost/found item for Match #{match_id}.")

        if normalized_stage == "MATCH_FOUND":
            score = float(match.get("score") or 0.0)
            if score < SCORE_THRESHOLD:
                log_agent_step(
                    match_id,
                    "MATCH_FOUND",
                    "skipped",
                    f"Match #{match_id} heuristic score {score:.1f} is below threshold {SCORE_THRESHOLD}.",
                )
                return {"ok": True, "stage": "MATCH_FOUND", "skipped": True, "score": score}

            log_agent_step(
                match_id,
                "MATCH_FOUND",
                "completed",
                f"Match #{match_id} exceeded threshold ({score:.1f}%): Lost #{lost_item['id']} <-> Found #{found_item['id']}.",
            )
            if lost_item.get("status") == "open":
                self.update_status(lost_item["id"], "matched")
            if found_item.get("status") == "open":
                self.update_status(found_item["id"], "matched")
            if match.get("status") == "pending":
                db.update_match(match_id, {"status": "matched"})

            notif_id = self.notification_agent.notify_possible_match(lost_item, match)
            if notif_id is not None:
                log_agent_step(
                    match_id,
                    "NOTIFIED",
                    "completed",
                    f"Sent 'Possible match found' notification to {lost_item['contact_email']}.",
                )
            return self.run(match_id, "VERIFICATION_STARTED")

        if normalized_stage == "VERIFICATION_STARTED":
            questions = self.verification_agent.generate_questions(match_id)
            log_agent_step(
                match_id,
                "VERIFICATION_STARTED",
                "completed",
                f"Generated {len(questions)} ownership verification questions for Match #{match_id}.",
            )
            return {
                "ok": True,
                "stage": "VERIFICATION_STARTED",
                "match_id": match_id,
                "questions": questions,
            }

        if normalized_stage == "ANSWERS_EVALUATED":
            if answers is None:
                raise security.ValidationError("answers list is required for ANSWERS_EVALUATED.")
            security.check_rate_limit(
                "verify_answers",
                actor_email or lost_item["contact_email"],
                max_calls=5,
                window_seconds=60,
            )

            eval_result = self.verification_agent.evaluate_answers(
                match_id,
                answers,
                max_attempts=MAX_VERIFICATION_ATTEMPTS,
            )
            confidence = eval_result["overall_confidence"]
            attempts = eval_result["attempts"]
            rec = eval_result["ai_recommendation"]

            log_agent_step(
                match_id,
                "ANSWERS_EVALUATED",
                "completed",
                f"Attempt {attempts}/{MAX_VERIFICATION_ATTEMPTS} advisory AI confidence: {confidence * 100:.1f}% ({rec}).",
            )

            # Route evidence to Human Review (AI NEVER independently confirms ownership!)
            req = self.recovery_agent.ensure_pending_review(match_id, lost_item["contact_email"])
            db.update_match(match_id, {"status": "review"})
            self.update_status(lost_item["id"], "review")
            self.update_status(found_item["id"], "review")

            log_agent_step(
                match_id,
                "HUMAN_REVIEW_PENDING",
                "pending",
                f"Verification evidence queued for authorized human review (Advisory: {rec}).",
            )
            self.notification_agent.notify_human_review_pending(
                ADMIN_EMAIL,
                match_id,
                lost_item,
                found_item,
                confidence,
                rec,
            )
            log_agent_step(
                match_id,
                "NOTIFIED",
                "completed",
                f"Notified human reviewer ({ADMIN_EMAIL}) for Match #{match_id}.",
            )

            return {
                **eval_result,
                "ok": True,
                "stage": "HUMAN_REVIEW_PENDING",
                "match_id": match_id,
                "recovery_request": req,
            }

        if normalized_stage in ("HUMAN_REVIEWED", "RECOVERY_REQUESTED"):
            req = self.recovery_agent.submit_human_review(
                match_id,
                decision=decision or "approved",
                reviewer_email=actor_email or "",
                reviewer_role=actor_role,
                review_notes=review_notes,
                pickup_location=pickup_location,
                pickup_slot=pickup_slot or tomorrow_pickup_slot(),
            )
            approved = req.get("review_status") == "approved"
            log_agent_step(
                match_id,
                "HUMAN_REVIEWED",
                "passed" if approved else "review",
                f"Human reviewer ({actor_email}) {req.get('review_status')} Match #{match_id}.",
            )
            if approved:
                log_agent_step(
                    match_id,
                    "RECOVERY_REQUESTED",
                    "completed",
                    f"Initiated recovery request #{req.get('id')} awaiting finder & owner confirmation.",
                )
                log_agent_step(
                    match_id,
                    "NOTIFIED",
                    "completed",
                    "Sent pickup & handover confirmation requests to owner and finder.",
                )
            return {
                "ok": True,
                "stage": "RECOVERY_REQUESTED" if approved else "HUMAN_REVIEWED",
                "match_id": match_id,
                "recovery_request": req,
            }

        if normalized_stage == "FINDER_CONFIRMED":
            req = self.recovery_agent.confirm_finder_handover(
                match_id,
                actor_email=actor_email or "",
                actor_role=actor_role,
            )
            log_agent_step(
                match_id,
                "FINDER_CONFIRMED",
                "completed",
                f"Finder ({actor_email}) confirmed item handover for Match #{match_id}.",
            )
            if req.get("status") == "recovered":
                log_agent_step(
                    match_id,
                    "RECOVERED",
                    "completed",
                    f"Both parties confirmed! Lost #{lost_item['id']} and Found #{found_item['id']} marked recovered.",
                )
            return {"ok": True, "stage": req.get("status", "awaiting_handover").upper(), "match_id": match_id, "recovery_request": req}

        if normalized_stage == "OWNER_CONFIRMED":
            req = self.recovery_agent.confirm_owner_receipt(
                match_id,
                actor_email=actor_email or "",
                actor_role=actor_role,
            )
            log_agent_step(
                match_id,
                "OWNER_CONFIRMED",
                "completed",
                f"Owner ({actor_email}) confirmed item receipt for Match #{match_id}.",
            )
            if req.get("status") == "recovered":
                log_agent_step(
                    match_id,
                    "RECOVERED",
                    "completed",
                    f"Both parties confirmed! Lost #{lost_item['id']} and Found #{found_item['id']} marked recovered.",
                )
            return {"ok": True, "stage": req.get("status", "awaiting_handover").upper(), "match_id": match_id, "recovery_request": req}

        raise security.ValidationError(f"Unknown agent stage: {stage}")

    async def run_async(self, match_id: int | None, stage: str, **kwargs: Any) -> dict[str, Any]:
        """Asynchronous wrapper for non-blocking agent execution."""
        return await asyncio.to_thread(self.run, match_id, stage, **kwargs)
