"""Public agent service facade delegating to modular agents in `agents/`."""

from __future__ import annotations

from typing import Any

import security
from agents.orchestrator import (
    ADMIN_EMAIL,
    MAX_VERIFICATION_ATTEMPTS,
    PIPELINE_STEPS,
    SCORE_THRESHOLD,
    SUGGESTED_PICKUP_LOCATION,
    VERIFICATION_PASS_CONFIDENCE,
    AgentOrchestrator,
    tomorrow_pickup_slot,
)

_ORCHESTRATOR = AgentOrchestrator()


def search_matches(item_id: int, *, force_recompute: bool = False) -> list[dict[str, Any]]:
    """Tool: search for top opposite-type candidate matches for an item."""
    return _ORCHESTRATOR.matching_agent.search_matches(item_id, force_recompute=force_recompute)


def generate_questions(match_id: int) -> list[str]:
    """Tool: generate 3 ownership verification questions from FOUND item and save to DB."""
    return _ORCHESTRATOR.verification_agent.generate_questions(match_id)


def evaluate_answers(match_id: int, answers: list[str]) -> dict[str, Any]:
    """Tool: evaluate claimant answers as advisory evidence for human review."""
    return _ORCHESTRATOR.verification_agent.evaluate_answers(
        match_id,
        answers,
        max_attempts=MAX_VERIFICATION_ATTEMPTS,
    )


def notify_user(email: str, subject: str, body: str) -> int:
    """Tool: persist a notification in the notifications table."""
    return _ORCHESTRATOR.notification_agent.notify_user(email, subject, body)


def update_status(item_id: int, status: str) -> bool:
    """Tool: set an item's status to open, matched, review, or recovered."""
    return _ORCHESTRATOR.update_status(item_id, status)


def get_questions_for_match(match_id: int) -> list[str]:
    """Return the 3 verification questions for a match, generating them if needed."""
    return _ORCHESTRATOR.verification_agent.get_questions_for_match(match_id)


def run_agent(match_id: int | None, stage: str, **kwargs: Any) -> dict[str, Any]:
    """Advance the Lost & Found workflow state machine."""
    return _ORCHESTRATOR.run(match_id, stage, **kwargs)


def run_agent_safe(match_id: int | None, stage: str, **kwargs: Any) -> dict[str, Any]:
    """Execute a workflow stage with centralized error handling (never leaks stack traces)."""
    try:
        return _ORCHESTRATOR.run(match_id, stage, **kwargs)
    except (security.ValidationError, security.AuthorizationError, security.RateLimitError, ValueError) as exc:
        return {"ok": False, "error": str(exc), "error_type": type(exc).__name__}
    except Exception:
        return {
            "ok": False,
            "error": "An unexpected internal workflow error occurred. Please try again.",
            "error_type": "InternalError",
        }


def submit_human_review(
    match_id: int,
    *,
    decision: str,
    reviewer_email: str,
    reviewer_role: str,
    review_notes: str = "",
    pickup_location: str = SUGGESTED_PICKUP_LOCATION,
    pickup_slot: str | None = None,
) -> dict[str, Any]:
    """Authorized human review decision (approved/rejected) & recovery initiation."""
    return _ORCHESTRATOR.run(
        match_id,
        "HUMAN_REVIEWED",
        decision=decision,
        actor_email=reviewer_email,
        actor_role=reviewer_role,
        review_notes=review_notes,
        pickup_location=pickup_location,
        pickup_slot=pickup_slot,
    )


def confirm_finder_handover(match_id: int, *, actor_email: str, actor_role: str = "Finder") -> dict[str, Any]:
    """Record finder handover confirmation."""
    return _ORCHESTRATOR.run(
        match_id,
        "FINDER_CONFIRMED",
        actor_email=actor_email,
        actor_role=actor_role,
    )


def confirm_owner_receipt(match_id: int, *, actor_email: str, actor_role: str = "Owner") -> dict[str, Any]:
    """Record owner receipt confirmation."""
    return _ORCHESTRATOR.run(
        match_id,
        "OWNER_CONFIRMED",
        actor_email=actor_email,
        actor_role=actor_role,
    )


def run_matching_agent(item_id: int) -> dict[str, Any]:
    """Run intake-to-match-to-verification-init pipeline for an item."""
    return run_agent(None, "INTAKE_ANALYZED", item_id=item_id)


def start_verification_agent(match_id: int) -> dict[str, Any]:
    """Start verification (and notify owner if needed) for a match."""
    return run_agent(match_id, "MATCH_FOUND")


def submit_verification_answers(match_id: int, answers: list[str]) -> dict[str, Any]:
    """Evaluate claimant answers and route to human review."""
    return run_agent(match_id, "ANSWERS_EVALUATED", answers=answers)


__all__ = [
    "ADMIN_EMAIL",
    "MAX_VERIFICATION_ATTEMPTS",
    "PIPELINE_STEPS",
    "SCORE_THRESHOLD",
    "SUGGESTED_PICKUP_LOCATION",
    "VERIFICATION_PASS_CONFIDENCE",
    "confirm_finder_handover",
    "confirm_owner_receipt",
    "evaluate_answers",
    "generate_questions",
    "get_questions_for_match",
    "notify_user",
    "run_agent",
    "run_agent_safe",
    "run_matching_agent",
    "search_matches",
    "start_verification_agent",
    "submit_human_review",
    "submit_verification_answers",
    "tomorrow_pickup_slot",
    "update_status",
]
