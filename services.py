"""Backend service layer separating intake, report queries, and authorization from UI."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import agent
import ai_utils
import db
import matching
import security

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
UPLOADS_DIR = "/tmp/uploads" if _IS_VERCEL else os.path.join(BASE_DIR, "uploads")


def build_semantic_embedding_text(attrs: dict[str, str]) -> str:
    """Build deterministic semantic search string from extracted caption and attributes."""
    parts = [
        attrs.get("caption", ""),
        f"Category: {attrs.get('category', 'other')}",
        f"Color: {attrs.get('color', 'unknown')}",
        f"Brand: {attrs.get('brand', 'unknown')}",
        f"Features: {attrs.get('distinguishing_features', '')}",
    ]
    return " | ".join(p.strip() for p in parts if p and p.strip())


def create_item_report(
    *,
    item_type: str,
    reporter_name: str,
    contact_email: str,
    description: str,
    location: str | None,
    incident_dt: datetime,
    image_bytes: bytes | None = None,
    image_filename: str | None = None,
    hidden_detail: str | None = None,
    uploads_dir: str = UPLOADS_DIR,
) -> dict[str, Any]:
    """Validate, sanitize, index via AI, persist, and run matching for a Lost/Found report."""
    try:
        validated = security.validate_item_payload(
            item_type=item_type,
            reporter_name=reporter_name,
            contact_email=contact_email,
            description=description,
            location=location,
            allowed_locations=matching.LOCATIONS,
            hidden_detail=hidden_detail,
        )
        security.check_rate_limit("create_report", validated["contact_email"], max_calls=15, window_seconds=60)

        image_path: str | None = None
        if image_bytes is not None:
            image_path = security.validate_and_save_image(
                image_bytes,
                image_filename or "upload.png",
                uploads_dir,
            )

        attrs = ai_utils.analyze_image(image_path, validated["description"])
        embed_input = build_semantic_embedding_text(attrs)
        embedding = ai_utils.embed_text(embed_input)

        item_id = db.insert_item(
            {
                "type": validated["type"],
                "reporter_name": validated["reporter_name"],
                "contact_email": validated["contact_email"],
                "image_path": image_path,
                "description": validated["description"],
                "timestamp": incident_dt.isoformat(timespec="seconds"),
                "location": validated["location"],
                "category": attrs["category"],
                "color": attrs["color"],
                "brand": attrs["brand"],
                "features": attrs["distinguishing_features"],
                "caption": attrs["caption"],
                "hidden_detail": validated["hidden_detail"],
                "embedding_json": embedding,
                "status": "open",
            }
        )

        pipeline_result = agent.run_agent(None, "INTAKE_ANALYZED", item_id=item_id)
        matches = pipeline_result.get("matches", [])
        high_conf = [m for m in matches if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD]

        return {
            "ok": True,
            "item_id": item_id,
            "image_path": image_path,
            "attributes": attrs,
            "matches": matches,
            "high_confidence_matches": high_conf,
        }
    except (security.ValidationError, security.RateLimitError) as exc:
        return {"ok": False, "error": str(exc), "error_type": type(exc).__name__}
    except Exception:
        return {
            "ok": False,
            "error": "Unable to submit report due to an unexpected internal error.",
            "error_type": "InternalError",
        }


def list_reports_paginated(
    *,
    item_type: str | None = None,
    status: str | None = None,
    location: str | None = None,
    search_query: str | None = None,
    page: int = 1,
    page_size: int = 12,
    viewer_role: str = "User",
    viewer_email: str | None = None,
) -> dict[str, Any]:
    """Return redacted, paginated item summaries plus total count."""
    safe_page = max(1, int(page))
    safe_size = max(1, min(50, int(page_size)))
    offset = (safe_page - 1) * safe_size

    total = db.get_items_count(
        item_type=item_type,
        status=status,
        location=location,
        search_query=search_query,
    )
    rows = db.get_items_summary(
        item_type=item_type,
        status=status,
        location=location,
        search_query=search_query,
        limit=safe_size,
        offset=offset,
    )
    redacted = [
        security.redact_item_for_viewer(r, viewer_role=viewer_role, viewer_email=viewer_email)
        for r in rows
    ]
    total_pages = max(1, (total + safe_size - 1) // safe_size)
    return {
        "items": redacted,
        "total": total,
        "page": min(safe_page, total_pages),
        "page_size": safe_size,
        "total_pages": total_pages,
    }


def get_visible_notifications(
    *,
    viewer_role: str,
    viewer_email: str | None,
    recipient_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Scope notifications to authorized viewers (Reviewers/Admins see all; users see their own)."""
    role_norm = (viewer_role or "").strip().lower()
    is_privileged = role_norm in ("reviewer", "admin", "campus investigator")
    if is_privileged:
        target = None if (not recipient_filter or recipient_filter == "All recipients") else recipient_filter
        return db.get_notifications(to_email=target)

    clean_email = (viewer_email or "").strip().lower()
    if not clean_email:
        return []
    return db.get_notifications(to_email=clean_email)
