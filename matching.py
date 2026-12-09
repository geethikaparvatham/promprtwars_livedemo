"""Candidate retrieval and multi-signal scoring for Lost & Found Detective."""

from __future__ import annotations

import json
import math
from datetime import datetime
from functools import lru_cache
from typing import Any

import ai_utils
import db

LOCATIONS = (
    "Library",
    "Cafeteria",
    "Main Gate",
    "Hostel A",
    "Hostel B",
    "Sports Complex",
    "Lab Block",
    "Parking",
)

_PAIRWISE_DISTANCES_M: dict[tuple[str, str], float] = {
    ("Library", "Cafeteria"): 180.0,
    ("Library", "Lab Block"): 150.0,
    ("Library", "Main Gate"): 320.0,
    ("Library", "Hostel A"): 420.0,
    ("Library", "Hostel B"): 500.0,
    ("Library", "Sports Complex"): 620.0,
    ("Library", "Parking"): 350.0,
    ("Cafeteria", "Lab Block"): 220.0,
    ("Cafeteria", "Main Gate"): 280.0,
    ("Cafeteria", "Hostel A"): 300.0,
    ("Cafeteria", "Hostel B"): 380.0,
    ("Cafeteria", "Sports Complex"): 480.0,
    ("Cafeteria", "Parking"): 320.0,
    ("Main Gate", "Lab Block"): 400.0,
    ("Main Gate", "Hostel A"): 550.0,
    ("Main Gate", "Hostel B"): 650.0,
    ("Main Gate", "Sports Complex"): 750.0,
    ("Main Gate", "Parking"): 120.0,
    ("Hostel A", "Hostel B"): 140.0,
    ("Hostel A", "Lab Block"): 450.0,
    ("Hostel A", "Sports Complex"): 350.0,
    ("Hostel A", "Parking"): 520.0,
    ("Hostel B", "Lab Block"): 530.0,
    ("Hostel B", "Sports Complex"): 280.0,
    ("Hostel B", "Parking"): 600.0,
    ("Sports Complex", "Lab Block"): 680.0,
    ("Sports Complex", "Parking"): 700.0,
    ("Lab Block", "Parking"): 420.0,
}

ZONE_DISTANCE_MATRIX: dict[str, dict[str, float]] = {loc: {loc: 0.0} for loc in LOCATIONS}
for (_a, _b), _dist in _PAIRWISE_DISTANCES_M.items():
    ZONE_DISTANCE_MATRIX[_a][_b] = _dist
    ZONE_DISTANCE_MATRIX[_b][_a] = _dist


def get_zone_distance(loc_a: str | None, loc_b: str | None) -> float:
    """Return symmetric campus distance in metres between two named locations."""
    if not loc_a or not loc_b:
        return 600.0
    a = loc_a.strip()
    b = loc_b.strip()
    if a == b:
        return 0.0
    return ZONE_DISTANCE_MATRIX.get(a, {}).get(b, 600.0)


def _has_known_location(loc: str | None) -> bool:
    return bool(loc and loc.strip() in ZONE_DISTANCE_MATRIX)


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip())
        return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt
    except ValueError:
        return None


def compute_hours_difference(lost_ts: str | None, found_ts: str | None) -> float | None:
    """Return (found_time - lost_time) in hours, or None if timestamps cannot be parsed."""
    lost_dt = _parse_timestamp(lost_ts)
    found_dt = _parse_timestamp(found_ts)
    if lost_dt is None or found_dt is None:
        return None
    return (found_dt - lost_dt).total_seconds() / 3600.0


@lru_cache(maxsize=512)
def _cached_embed_text(text: str) -> tuple[float, ...]:
    return tuple(ai_utils.embed_text(text))


def _semantic_text(item: dict[str, Any]) -> str:
    parts = [
        item.get("caption") or "",
        f"Category: {item.get('category') or 'other'}",
        f"Color: {item.get('color') or 'unknown'}",
        f"Brand: {item.get('brand') or 'unknown'}",
        f"Features: {item.get('features') or ''}",
    ]
    return " | ".join(p.strip() for p in parts if p and p.strip())


def _get_semantic_embedding(item: dict[str, Any]) -> list[float]:
    raw = item.get("embedding_json")
    if isinstance(raw, list) and raw:
        return [float(x) for x in raw]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list) and parsed:
                return [float(x) for x in parsed]
        except json.JSONDecodeError:
            pass
    return list(_cached_embed_text(_semantic_text(item)))


def _clamp_01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def score_pair(lost_item: dict[str, Any], found_item: dict[str, Any]) -> dict[str, Any]:
    """Score a (lost, found) pair on a 0-100 scale with a 4-factor breakdown."""
    # 1. Image/semantic similarity (35%)
    sem_lost = _get_semantic_embedding(lost_item)
    sem_found = _get_semantic_embedding(found_item)
    image_factor = _clamp_01(ai_utils.cosine_similarity(sem_lost, sem_found))
    image_score = round(image_factor * 35.0, 2)

    # 2. Text similarity on raw descriptions (30%)
    desc_lost = list(_cached_embed_text((lost_item.get("description") or "").strip()))
    desc_found = list(_cached_embed_text((found_item.get("description") or "").strip()))
    text_factor = _clamp_01(ai_utils.cosine_similarity(desc_lost, desc_found))
    text_score = round(text_factor * 30.0, 2)

    # 3. Time proximity (15%): 0 if found before lost, else exp(-hours_diff / 24)
    hours_diff = compute_hours_difference(lost_item.get("timestamp"), found_item.get("timestamp"))
    if hours_diff is None or hours_diff < 0.0:
        time_factor = 0.0
    else:
        time_factor = math.exp(-hours_diff / 24.0)
    time_score = round(time_factor * 15.0, 2)

    # 4. Location proximity (20%): neutral 0.5 factor when location is unknown/missing
    if _has_known_location(lost_item.get("location")) and _has_known_location(found_item.get("location")):
        distance_m = get_zone_distance(lost_item.get("location"), found_item.get("location"))
        location_factor = math.exp(-distance_m / 300.0)
    else:
        location_factor = 0.5
    location_score = round(location_factor * 20.0, 2)

    total = round(min(100.0, image_score + text_score + time_score + location_score), 2)
    return {
        "total": total,
        "is_heuristic": True,
        "missing_image": not (lost_item.get("image_path") or found_item.get("image_path")),
        "missing_location": not (
            _has_known_location(lost_item.get("location")) and _has_known_location(found_item.get("location"))
        ),
        "breakdown": {
            "image": image_score,
            "text": text_score,
            "time": time_score,
            "location": location_score,
        },
    }


def find_matches(item_id: int, *, force_recompute: bool = False) -> list[dict[str, Any]]:
    """Compare item against open opposite-type items, reuse cached matches when valid, return top 3."""
    target = db.get_item(item_id)
    if target is None:
        return []

    opposite_type = "found" if target["type"] == "lost" else "lost"
    candidates = db.get_items(item_type=opposite_type, status="open")
    if not candidates:
        return []

    scored: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for candidate in candidates:
        if target["type"] == "lost":
            lost_item, found_item = target, candidate
        else:
            lost_item, found_item = candidate, target
        result = score_pair(lost_item, found_item)
        scored.append((lost_item, found_item, result))

    scored.sort(key=lambda entry: entry[2]["total"], reverse=True)
    top_matches = scored[:3]

    saved_matches: list[dict[str, Any]] = []
    for lost_item, found_item, result in top_matches:
        existing = db.get_matches(lost_id=lost_item["id"], found_id=found_item["id"])
        if existing and not force_recompute and abs(float(existing[0]["score"]) - result["total"]) < 0.05:
            match_row = dict(existing[0])
            match_row["breakdown"] = result["breakdown"]
            saved_matches.append(match_row)
            continue

        distance_m = get_zone_distance(lost_item.get("location"), found_item.get("location"))
        hours_diff = compute_hours_difference(lost_item.get("timestamp"), found_item.get("timestamp"))
        reason = ai_utils.generate_match_reason(
            lost_item=lost_item,
            found_item=found_item,
            score_result=result,
            distance_m=distance_m,
            hours_diff=hours_diff,
        )

        if existing:
            match_id = existing[0]["id"]
            db.update_match(
                match_id,
                {
                    "score": result["total"],
                    "breakdown_json": result["breakdown"],
                    "reason": reason,
                },
            )
            match_row = db.get_match(match_id)
        else:
            match_id = db.insert_match(
                {
                    "lost_id": lost_item["id"],
                    "found_id": found_item["id"],
                    "score": result["total"],
                    "breakdown_json": result["breakdown"],
                    "reason": reason,
                    "status": "pending",
                }
            )
            match_row = db.get_match(match_id)

        if match_row:
            match_row["breakdown"] = result["breakdown"]
            saved_matches.append(match_row)

    return saved_matches


def run_matching(item_id: int) -> list[dict[str, Any]]:
    """Alias for find_matches used after item intake."""
    return find_matches(item_id)
