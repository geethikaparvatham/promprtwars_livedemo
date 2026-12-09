"""FastAPI entrypoint and REST API for Lost & Found Detective (Vercel & Local)."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import agent
import ai_utils
import db
import matching
import security
import seed_data
import services

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV")) and db.get_items_count() == 0:
        seed_data.seed_sample_data(reset_first=False)
    yield


app = FastAPI(
    title="Lost & Found Detective API",
    version="1.0.0",
    lifespan=lifespan,
)

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _ensure_ready() -> None:
    db.init_db()
    if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV")) and db.get_items_count() == 0:
        seed_data.seed_sample_data(reset_first=False)


def _image_url(image_path: str | None) -> str | None:
    if not image_path:
        return None
    name = os.path.basename(image_path)
    full = os.path.join(services.UPLOADS_DIR, name)
    if os.path.exists(full):
        return f"/uploads/{name}"
    if os.path.exists(image_path):
        return f"/uploads/{name}"
    return None


def _serialize_item(
    item: dict[str, Any],
    *,
    viewer_role: str = "User",
    viewer_email: str | None = None,
) -> dict[str, Any]:
    redacted = security.redact_item_for_viewer(
        item,
        viewer_role=viewer_role,
        viewer_email=viewer_email,
    )
    redacted["image_url"] = _image_url(redacted.get("image_path"))
    redacted.pop("image_path", None)
    return redacted


def _parse_json_field(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, (dict, list)):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return default
    return default


class AnswersPayload(BaseModel):
    answers: list[str]


class ReviewPayload(BaseModel):
    decision: str
    review_notes: str = ""
    pickup_location: str = agent.SUGGESTED_PICKUP_LOCATION
    pickup_slot: str | None = None


@app.get("/", response_class=HTMLResponse)
@app.get("/app.py", response_class=HTMLResponse)
def serve_home() -> HTMLResponse:
    """Serve the SaaS single-page frontend."""
    _ensure_ready()
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/api/health")
def health_check() -> dict[str, str]:
    _ensure_ready()
    return {"status": "ok"}


@app.get("/uploads/{filename}")
def serve_upload(filename: str) -> FileResponse:
    safe_name = os.path.basename(filename)
    candidate = os.path.join(services.UPLOADS_DIR, safe_name)
    if not os.path.exists(candidate):
        fallback = os.path.join(BASE_DIR, "uploads", safe_name)
        if os.path.exists(fallback):
            candidate = fallback
        else:
            raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(candidate)


@app.get("/api/dashboard")
def get_dashboard(
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    total_lost = db.get_items_count(item_type="lost")
    total_found = db.get_items_count(item_type="found")
    open_lost = db.get_items_count(item_type="lost", status="open")
    open_found = db.get_items_count(item_type="found", status="open")
    matched_count = db.get_items_count(status="matched")
    recovered_count = db.get_items_count(status="recovered")
    review_count = db.get_items_count(status="review")

    recent_raw = db.get_items_summary(limit=8)
    recent_items = [
        _serialize_item(it, viewer_role=x_actor_role, viewer_email=x_actor_email)
        for it in recent_raw
    ]
    matches = db.get_matches(limit=20)
    high_matches = [m for m in matches if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD]
    top_matches = []
    for m in matches[:4]:
        lost = db.get_item(m["lost_id"]) or {}
        found = db.get_item(m["found_id"]) or {}
        top_matches.append(
            {
                "id": m["id"],
                "score": float(m.get("score") or 0.0),
                "status": m.get("status", "pending"),
                "reason": m.get("reason"),
                "lost_category": lost.get("category") or "item",
                "lost_location": lost.get("location") or "-",
                "found_location": found.get("location") or "-",
            }
        )

    logs = db.get_agent_logs()[-8:]
    logs.reverse()

    loc_counts: dict[str, int] = {}
    for it in db.get_items_summary(limit=200):
        loc = it.get("location") or "Unknown"
        loc_counts[loc] = loc_counts.get(loc, 0) + 1
    top_locations = [
        {"location": k, "count": v}
        for k, v in sorted(loc_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    return {
        "ok": True,
        "kpis": {
            "total_lost": total_lost,
            "open_lost": open_lost,
            "total_found": total_found,
            "open_found": open_found,
            "potential_matches": len(high_matches),
            "avg_heuristic_score": (
                round(sum(float(m["score"]) for m in high_matches) / len(high_matches), 1)
                if high_matches
                else None
            ),
            "recovered": recovered_count,
            "total_items": total_lost + total_found,
        },
        "status_breakdown": {
            "open": open_lost + open_found,
            "matched": matched_count,
            "recovered": recovered_count,
            "review": review_count,
        },
        "top_locations": top_locations,
        "recent_items": recent_items,
        "top_matches": top_matches,
        "recent_activity": logs,
    }


@app.post("/api/reports")
async def create_report(
    type: str = Form(...),
    reporter_name: str = Form(...),
    contact_email: str = Form(...),
    description: str = Form(...),
    location: str = Form(default=""),
    incident_dt: str = Form(default=""),
    hidden_detail: str = Form(default=""),
    photo: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    _ensure_ready()
    try:
        dt_obj = datetime.fromisoformat(incident_dt) if incident_dt.strip() else datetime.now()
    except ValueError:
        dt_obj = datetime.now()

    image_bytes = await photo.read() if photo is not None else None
    if image_bytes == b"":
        image_bytes = None

    res = services.create_item_report(
        item_type=type,
        reporter_name=reporter_name,
        contact_email=contact_email,
        description=description,
        location=None if not location or location == "Unknown" else location,
        incident_dt=dt_obj,
        image_bytes=image_bytes,
        image_filename=photo.filename if photo is not None else None,
        hidden_detail=hidden_detail or None,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Invalid report payload.")

    return {
        "ok": True,
        "item_id": res["item_id"],
        "image_url": _image_url(res.get("image_path")),
        "attributes": res["attributes"],
        "matches_count": len(res["matches"]),
        "high_confidence_count": len(res["high_confidence_matches"]),
        "top_match_id": res["high_confidence_matches"][0]["id"] if res["high_confidence_matches"] else None,
    }


@app.get("/api/reports")
def list_reports(
    item_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    location: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    paged = services.list_reports_paginated(
        item_type=item_type or None,
        status=status or None,
        location=location or None,
        search_query=q or None,
        page=page,
        page_size=page_size,
        viewer_role=x_actor_role,
        viewer_email=x_actor_email,
    )
    paged["items"] = [
        {**it, "image_url": _image_url(it.get("image_path"))} for it in paged["items"]
    ]
    for it in paged["items"]:
        it.pop("image_path", None)
    return {"ok": True, **paged}


@app.get("/api/matches")
def list_matches(
    filter_mode: str = Query(default="all"),
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    matches = db.get_matches()
    if filter_mode == "eligible":
        matches = [m for m in matches if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD]
    elif filter_mode == "recovered":
        matches = [m for m in matches if m.get("status") == "recovered"]
    elif filter_mode == "review":
        matches = [m for m in matches if m.get("status") == "review"]

    enriched = []
    for m in matches:
        lost = db.get_item(m["lost_id"])
        found = db.get_item(m["found_id"])
        enriched.append(
            {
                "id": m["id"],
                "lost_id": m["lost_id"],
                "found_id": m["found_id"],
                "score": float(m.get("score") or 0.0),
                "breakdown": _parse_json_field(
                    m.get("breakdown_json"),
                    {"image": 0.0, "text": 0.0, "time": 0.0, "location": 0.0},
                ),
                "reason": m.get("reason") or "",
                "status": m.get("status") or "pending",
                "eligible": float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD,
                "lost_item": (
                    _serialize_item(lost, viewer_role=x_actor_role, viewer_email=x_actor_email)
                    if lost
                    else None
                ),
                "found_item": (
                    _serialize_item(found, viewer_role=x_actor_role, viewer_email=x_actor_email)
                    if found
                    else None
                ),
            }
        )
    return {"ok": True, "matches": enriched}


@app.get("/api/locations")
def get_locations_data(
    zone: str = Query(default="Library"),
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    selected = zone if zone in matching.LOCATIONS else "Library"
    items = db.get_items_summary(limit=300)
    zone_counts: dict[str, dict[str, int]] = {loc: {"lost": 0, "found": 0} for loc in matching.LOCATIONS}
    zone_items = []
    for it in items:
        loc = it.get("location")
        if loc in zone_counts and it.get("type") in ("lost", "found"):
            zone_counts[loc][it["type"]] += 1
        if loc == selected:
            zone_items.append(_serialize_item(it, viewer_role=x_actor_role, viewer_email=x_actor_email))

    distances = sorted(
        [
            {
                "zone": other,
                "distance_m": int(round(matching.get_zone_distance(selected, other))),
                "lost": zone_counts[other]["lost"],
                "found": zone_counts[other]["found"],
            }
            for other in matching.LOCATIONS
            if other != selected
        ],
        key=lambda r: r["distance_m"],
    )
    return {
        "ok": True,
        "selected_zone": selected,
        "locations": list(matching.LOCATIONS),
        "zone_counts": zone_counts,
        "zone_items": zone_items[:8],
        "distances": distances,
    }


@app.get("/api/verification/{match_id}")
def get_verification_state(
    match_id: int,
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    match = db.get_match(match_id)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Match #{match_id} not found.")

    lost_item = db.get_item(match["lost_id"]) or {}
    found_item = db.get_item(match["found_id"]) or {}
    questions = agent.get_questions_for_match(match_id)
    verification = db.get_verification_by_match(match_id) or {}
    recovery_req = db.get_recovery_request_by_match(match_id)

    is_reviewer = x_actor_role.strip().lower() in ("reviewer", "admin", "campus investigator")
    answers = _parse_json_field(verification.get("answers_json"), [])

    return {
        "ok": True,
        "match": {
            "id": match["id"],
            "score": float(match.get("score") or 0.0),
            "status": match.get("status") or "pending",
            "reason": match.get("reason") or "",
        },
        "lost_item": _serialize_item(lost_item, viewer_role=x_actor_role, viewer_email=x_actor_email),
        "found_item": _serialize_item(found_item, viewer_role=x_actor_role, viewer_email=x_actor_email),
        "questions": questions,
        "verification": {
            "attempts": int(verification.get("attempts") or 0),
            "max_attempts": agent.MAX_VERIFICATION_ATTEMPTS,
            "verdict": verification.get("verdict") or "pending",
            "confidence": verification.get("confidence"),
            "ai_recommendation": verification.get("ai_recommendation"),
            "answers": answers if is_reviewer else [],
            "hidden_detail_reference": found_item.get("hidden_detail") if is_reviewer else None,
        },
        "recovery_request": recovery_req,
        "default_pickup_location": agent.SUGGESTED_PICKUP_LOCATION,
        "default_pickup_slot": agent.tomorrow_pickup_slot(),
    }


@app.post("/api/verification/{match_id}/answers")
def post_verification_answers(
    match_id: int,
    payload: AnswersPayload,
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
) -> dict[str, Any]:
    _ensure_ready()
    res = agent.run_agent_safe(
        match_id,
        "ANSWERS_EVALUATED",
        answers=payload.answers,
        actor_email=x_actor_email,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error") or "Verification submission failed.")
    return res


@app.post("/api/verification/{match_id}/review")
def post_human_review(
    match_id: int,
    payload: ReviewPayload,
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    res = agent.run_agent_safe(
        match_id,
        "HUMAN_REVIEWED",
        decision=payload.decision,
        actor_email=x_actor_email,
        actor_role=x_actor_role,
        review_notes=payload.review_notes,
        pickup_location=payload.pickup_location,
        pickup_slot=payload.pickup_slot,
    )
    if not res.get("ok"):
        code = 403 if res.get("error_type") == "AuthorizationError" else 400
        raise HTTPException(status_code=code, detail=res.get("error") or "Review failed.")
    return res


@app.post("/api/verification/{match_id}/confirm-finder")
def post_confirm_finder(
    match_id: int,
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Finder"),
) -> dict[str, Any]:
    _ensure_ready()
    res = agent.run_agent_safe(
        match_id,
        "FINDER_CONFIRMED",
        actor_email=x_actor_email,
        actor_role=x_actor_role,
    )
    if not res.get("ok"):
        code = 403 if res.get("error_type") == "AuthorizationError" else 400
        raise HTTPException(status_code=code, detail=res.get("error") or "Finder confirmation failed.")
    return res


@app.post("/api/verification/{match_id}/confirm-owner")
def post_confirm_owner(
    match_id: int,
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Owner / Claimant"),
) -> dict[str, Any]:
    _ensure_ready()
    res = agent.run_agent_safe(
        match_id,
        "OWNER_CONFIRMED",
        actor_email=x_actor_email,
        actor_role=x_actor_role,
    )
    if not res.get("ok"):
        code = 403 if res.get("error_type") == "AuthorizationError" else 400
        raise HTTPException(status_code=code, detail=res.get("error") or "Owner confirmation failed.")
    return res


@app.get("/api/notifications")
def list_notifications(
    recipient: str | None = Query(default=None),
    x_actor_email: str = Header(default="alex.mercer@campus.edu"),
    x_actor_role: str = Header(default="Campus Investigator"),
) -> dict[str, Any]:
    _ensure_ready()
    notifs = services.get_visible_notifications(
        viewer_role=x_actor_role,
        viewer_email=x_actor_email,
        recipient_filter=recipient,
    )
    return {"ok": True, "notifications": notifs}


@app.get("/api/recovery-history")
def get_recovery_history(
    match_id: int | None = Query(default=None),
) -> dict[str, Any]:
    _ensure_ready()
    matches = db.get_matches()
    verifications = {v["match_id"]: v for v in db.get_verifications()}
    requests = {r["match_id"]: r for r in db.get_recovery_requests()}
    all_logs = db.get_agent_logs()

    history_rows = []
    for m in matches:
        req = requests.get(m["id"])
        if not req and m.get("status") not in ("recovered", "review"):
            continue
        lost = db.get_item(m["lost_id"]) or {}
        found = db.get_item(m["found_id"]) or {}
        v = verifications.get(m["id"]) or {}
        history_rows.append(
            {
                "match_id": m["id"],
                "item": (lost.get("category") or found.get("category") or "item").title(),
                "location": found.get("location") or "-",
                "heuristic_score": round(float(m.get("score") or 0.0), 1),
                "ai_advisory": v.get("confidence"),
                "review_status": (req or {}).get("review_status") or "-",
                "finder_confirmed": bool(int((req or {}).get("finder_confirmed") or 0)),
                "owner_confirmed": bool(int((req or {}).get("owner_confirmed") or 0)),
                "status": (req or {}).get("status") or m.get("status") or "pending",
            }
        )

    logs = (
        db.get_agent_logs(match_id=match_id)
        if match_id is not None
        else all_logs
    )
    return {
        "ok": True,
        "summary": {
            "recovered": sum(1 for r in requests.values() if r.get("status") == "recovered"),
            "awaiting_handover": sum(1 for r in requests.values() if r.get("status") == "awaiting_handover"),
            "pending_review": sum(1 for r in requests.values() if r.get("status") == "pending_review"),
            "total_logs": len(all_logs),
        },
        "history": history_rows,
        "logs": logs,
    }


@app.get("/api/settings")
def get_settings_info() -> dict[str, Any]:
    _ensure_ready()
    return {
        "ok": True,
        "gemini_configured": ai_utils.is_gemini_configured(),
        "score_threshold": agent.SCORE_THRESHOLD,
        "max_attempts": agent.MAX_VERIFICATION_ATTEMPTS,
        "weights": {"image": 35, "text": 30, "location": 20, "time": 15},
    }


@app.post("/api/demo/load")
def load_demo_endpoint() -> dict[str, Any]:
    summary = seed_data.load_demo_data()
    return {"ok": True, **summary}


@app.post("/api/demo/reset")
def reset_demo_endpoint() -> dict[str, Any]:
    db.reset_db()
    return {"ok": True}
