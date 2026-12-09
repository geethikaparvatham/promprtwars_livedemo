"""Gemini API utilities for vision feature extraction, embeddings, and reasoning."""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any

import numpy as np
from dotenv import load_dotenv
from PIL import Image

load_dotenv()

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover - handled gracefully if dependency missing
    genai = None  # type: ignore[assignment]

GEMINI_TIMEOUT_SECONDS = 15.0
EMBEDDING_DIM = 256
_MAX_CACHE_ENTRIES = 512

_VISION_CACHE: dict[str, dict[str, str]] = {}
_EMBED_CACHE: dict[str, list[float]] = {}
_REASON_CACHE: dict[str, str] = {}


def _cache_set(cache: dict[str, Any], key: str, value: Any) -> None:
    if len(cache) >= _MAX_CACHE_ENTRIES:
        oldest_key = next(iter(cache))
        cache.pop(oldest_key, None)
    cache[key] = value


def _hash_image_and_desc(image_path: str | None, description: str) -> str:
    h = hashlib.blake2b(digest_size=16)
    h.update((description or "").strip().encode("utf-8"))
    if image_path and os.path.exists(image_path):
        try:
            with open(image_path, "rb") as f:
                h.update(f.read(262144))
        except OSError:
            pass
    return h.hexdigest()

_VISION_MODELS = [
    os.getenv("GEMINI_VISION_MODEL", "gemini-2.5-flash"),
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]
_EMBEDDING_MODELS = [
    os.getenv("GEMINI_EMBEDDING_MODEL", "models/text-embedding-004"),
    "models/gemini-embedding-001",
]

_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "wallet": ("wallet", "purse", "cardholder", "billfold"),
    "phone": ("phone", "iphone", "smartphone", "android", "pixel", "galaxy"),
    "laptop": ("laptop", "macbook", "notebook", "thinkpad", "chromebook"),
    "keys": ("key", "keys", "keychain", "fob"),
    "backpack": ("backpack", "bag", "rucksack", "tote", "satchel", "duffel"),
    "headphones": ("headphones", "earbuds", "airpods", "earphones", "headset"),
    "watch": ("watch", "smartwatch", "fitbit", "timepiece"),
    "water bottle": ("bottle", "flask", "hydroflask", "tumbler", "thermos"),
    "glasses": ("glasses", "sunglasses", "spectacles", "eyewear"),
    "id card": ("id", "badge", "passport", "license", "student card"),
    "charger": ("charger", "cable", "adapter", "powerbank", "power bank"),
    "umbrella": ("umbrella", "parasol"),
    "book": ("book", "textbook", "notebook", "journal", "diary"),
    "clothing": ("jacket", "hoodie", "coat", "sweater", "scarf", "cap", "hat"),
}

_COLOR_WORDS = (
    "black",
    "white",
    "silver",
    "gray",
    "grey",
    "blue",
    "navy",
    "red",
    "crimson",
    "green",
    "olive",
    "yellow",
    "gold",
    "orange",
    "purple",
    "pink",
    "brown",
    "tan",
    "beige",
    "clear",
    "transparent",
)

_BRAND_WORDS = (
    "apple",
    "samsung",
    "sony",
    "bose",
    "jbl",
    "anker",
    "dell",
    "hp",
    "lenovo",
    "asus",
    "acer",
    "nike",
    "adidas",
    "puma",
    "hydro flask",
    "hydroflask",
    "yeti",
    "stanley",
    "casio",
    "fossil",
    "rolex",
    "ray-ban",
    "oakley",
    "logitech",
    "jansport",
    "herschel",
    "samsonite",
    "woodland",
    "mit press",
)


def _get_api_key() -> str:
    load_dotenv(override=False)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key == "your_gemini_api_key_here":
        return ""
    return key


def is_gemini_configured() -> bool:
    """Return True when a non-placeholder GEMINI_API_KEY and SDK are available."""
    return bool(_get_api_key()) and genai is not None


def _configure_genai() -> bool:
    key = _get_api_key()
    if not key or genai is None:
        return False
    genai.configure(api_key=key)
    return True


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _parse_json_safely(raw_text: str) -> dict[str, Any] | None:
    cleaned = _strip_json_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _normalize_str(value: Any, default: str = "unknown") -> str:
    if value is None:
        return default
    if isinstance(value, list):
        items = [str(v).strip() for v in value if str(v).strip()]
        return ", ".join(items) if items else default
    text = str(value).strip()
    return text if text else default


def _fallback_analyze_description(description: str) -> dict[str, str]:
    desc_lower = (description or "").lower()

    category = "other"
    for cat, keywords in _CATEGORY_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", desc_lower) for kw in keywords):
            category = cat
            break

    colors = [
        c for c in _COLOR_WORDS if re.search(rf"\b{re.escape(c)}\b", desc_lower)
    ]
    color = ", ".join(dict.fromkeys(colors)) if colors else "unknown"

    brands = [
        b.title() for b in _BRAND_WORDS if re.search(rf"\b{re.escape(b)}\b", desc_lower)
    ]
    brand = ", ".join(dict.fromkeys(brands)) if brands else "unknown"

    stopwords = {
        "the", "and", "for", "with", "that", "this", "from", "near", "lost", "found",
        "item", "left", "inside", "outside", "around", "very", "some", "has", "have",
        "was", "were", "are", "its", "my", "our", "into", "onto", "about",
    }
    tokens = re.findall(r"[a-z0-9\-]{3,}", desc_lower)
    keywords = [
        tok for tok in dict.fromkeys(tokens)
        if tok not in stopwords and tok not in colors
    ]
    distinguishing_features = ", ".join(keywords[:6]) if keywords else "none noted"

    summary_parts = [p for p in (color if color != "unknown" else "", brand if brand != "unknown" else "", category) if p]
    prefix = " ".join(summary_parts).strip() or "item"
    clean_desc = " ".join((description or "").split())
    caption = f"{prefix}: {clean_desc[:140]}" if clean_desc else prefix

    return {
        "category": category,
        "color": color,
        "brand": brand,
        "distinguishing_features": distinguishing_features,
        "caption": caption,
        "source": "fallback",
    }


def analyze_image(image_path: str | None, description: str) -> dict[str, str]:
    """Extract structured item attributes using Gemini multimodal, with caching and keyword fallback."""
    cache_key = _hash_image_and_desc(image_path, description)
    if cache_key in _VISION_CACHE:
        return dict(_VISION_CACHE[cache_key])

    if not _configure_genai():
        result = _fallback_analyze_description(description)
        _cache_set(_VISION_CACHE, cache_key, result)
        return dict(result)

    prompt = (
        "You are an expert lost-and-found intake analyst. "
        "Inspect the provided image (if present) and the user's description, then return ONLY a JSON object "
        "with these exact keys:\n"
        '- "category": short item type (e.g. "wallet", "phone", "backpack", "keys", "water bottle")\n'
        '- "color": primary color(s), or "unknown"\n'
        '- "brand": visible or stated brand/make, or "unknown"\n'
        '- "distinguishing_features": concise comma-separated notable marks, stickers, damage, or accessories\n'
        '- "caption": one clear descriptive sentence summarizing the item for semantic search\n\n'
        f"User description: {description or 'No description provided.'}"
    )

    contents: list[Any] = [prompt]
    if image_path and os.path.exists(image_path):
        try:
            with Image.open(image_path) as img:
                contents.append(img.copy())
        except Exception:
            pass

    for model_name in dict.fromkeys(_VISION_MODELS):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                contents,
                generation_config=genai.types.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
                request_options={"timeout": GEMINI_TIMEOUT_SECONDS},
            )
            raw_text = getattr(response, "text", "") or ""
            parsed = _parse_json_safely(raw_text)
            if parsed and any(parsed.get(k) for k in ("category", "caption", "color")):
                result = {
                    "category": _normalize_str(parsed.get("category"), "other").lower()[:60],
                    "color": _normalize_str(parsed.get("color"), "unknown").lower()[:60],
                    "brand": _normalize_str(parsed.get("brand"), "unknown")[:60],
                    "distinguishing_features": _normalize_str(
                        parsed.get("distinguishing_features"), "none noted"
                    )[:240],
                    "caption": _normalize_str(parsed.get("caption"), description[:140] or "Lost/found item")[:240],
                    "source": "gemini",
                }
                _cache_set(_VISION_CACHE, cache_key, result)
                return dict(result)
        except Exception:
            continue

    result = _fallback_analyze_description(description)
    _cache_set(_VISION_CACHE, cache_key, result)
    return dict(result)


_EMBED_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "near", "lost", "found",
    "item", "left", "inside", "outside", "around", "was", "were", "are", "its",
    "my", "our", "into", "onto", "about", "on", "at", "in", "of", "to", "a", "an",
    "by", "beside", "floor", "table", "tables", "desk", "room", "second", "first",
}


def _fallback_hash_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic hashed bag-of-words unit vector fallback."""
    vec = np.zeros(dim, dtype=np.float32)
    raw_tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    tokens = [t for t in raw_tokens if len(t) >= 2 and t not in _EMBED_STOPWORDS]
    if not tokens:
        tokens = raw_tokens
    if not tokens:
        return vec.tolist()

    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec.tolist()


def embed_text(text: str) -> list[float]:
    """Generate a text embedding vector via Gemini embeddings, with cache and hashed BoW fallback."""
    clean_text = (text or "").strip()
    if not clean_text:
        return [0.0] * EMBEDDING_DIM

    cache_key = hashlib.blake2b(clean_text.encode("utf-8"), digest_size=16).hexdigest()
    if cache_key in _EMBED_CACHE:
        return list(_EMBED_CACHE[cache_key])

    if _configure_genai():
        for model_name in dict.fromkeys(_EMBEDDING_MODELS):
            try:
                result = genai.embed_content(
                    model=model_name,
                    content=clean_text,
                    task_type="retrieval_document",
                    request_options={"timeout": GEMINI_TIMEOUT_SECONDS},
                )
                embedding = result.get("embedding") if isinstance(result, dict) else None
                if isinstance(embedding, list) and embedding:
                    vec = [float(x) for x in embedding]
                    _cache_set(_EMBED_CACHE, cache_key, vec)
                    return list(vec)
            except Exception:
                continue

    vec = _fallback_hash_embedding(clean_text)
    _cache_set(_EMBED_CACHE, cache_key, vec)
    return list(vec)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two embedding vectors."""
    vec_a = np.asarray(a, dtype=np.float32)
    vec_b = np.asarray(b, dtype=np.float32)
    if vec_a.size == 0 or vec_b.size == 0 or vec_a.shape != vec_b.shape:
        return 0.0
    denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / denom)


def _format_hours_phrase(hours_diff: float | None) -> str:
    if hours_diff is None:
        return "with unknown time gap"
    if hours_diff < 0:
        return f"reported {abs(hours_diff):.1f} hours before the lost timestamp"
    if hours_diff < 1.0:
        mins = max(1, int(round(hours_diff * 60)))
        return f"{mins} minutes later"
    if hours_diff < 48.0:
        return f"{hours_diff:.1f} hours later"
    days = hours_diff / 24.0
    return f"{days:.1f} days later"


def _fallback_match_reason(
    lost_item: dict[str, Any],
    found_item: dict[str, Any],
    distance_m: float,
    hours_diff: float | None,
) -> str:
    matches: list[str] = []
    lost_cat = (lost_item.get("category") or "").strip().lower()
    found_cat = (found_item.get("category") or "").strip().lower()
    lost_col = (lost_item.get("color") or "").strip().lower()
    found_col = (found_item.get("color") or "").strip().lower()
    lost_brand = (lost_item.get("brand") or "").strip().lower()
    found_brand = (found_item.get("brand") or "").strip().lower()

    if lost_cat and lost_cat == found_cat and lost_cat != "other":
        matches.append(f"matching {lost_cat}")
    if lost_col and lost_col == found_col and lost_col != "unknown":
        matches.append("same color")
    if lost_brand and lost_brand == found_brand and lost_brand != "unknown":
        matches.append(f"same brand ({found_item.get('brand')})")

    lead = ", ".join(matches).capitalize() if matches else "Similar item description and features"
    loc_phrase = "at the same location" if distance_m == 0 else f"{int(round(distance_m))} m away"
    time_phrase = _format_hours_phrase(hours_diff)
    return f"{lead}, found {loc_phrase} {time_phrase}."


def generate_match_reason(
    lost_item: dict[str, Any],
    found_item: dict[str, Any],
    score_result: dict[str, Any],
    distance_m: float,
    hours_diff: float | None,
) -> str:
    """Ask Gemini for a one-sentence factual match explanation, with template fallback."""
    if not _configure_genai():
        return _fallback_match_reason(lost_item, found_item, distance_m, hours_diff)

    facts = {
        "lost": {
            "category": lost_item.get("category"),
            "color": lost_item.get("color"),
            "brand": lost_item.get("brand"),
            "features": lost_item.get("features"),
            "location": lost_item.get("location"),
            "description": lost_item.get("description"),
        },
        "found": {
            "category": found_item.get("category"),
            "color": found_item.get("color"),
            "brand": found_item.get("brand"),
            "features": found_item.get("features"),
            "location": found_item.get("location"),
            "description": found_item.get("description"),
        },
        "distance_metres": int(round(distance_m)),
        "hours_difference": round(hours_diff, 2) if hours_diff is not None else None,
        "score": score_result.get("total"),
        "breakdown": score_result.get("breakdown"),
    }

    prompt = (
        "Write ONE concise, human-readable sentence explaining why this lost and found item may match, "
        "like: 'Same color and brand, found 200 m away 2 hours later.' "
        "Use ONLY facts present in the JSON below. Do not invent details or mention hidden secrets.\n\n"
        f"{json.dumps(facts)}"
    )

    reason_key = hashlib.blake2b(
        json.dumps(
            {
                "l": lost_item.get("id"),
                "f": found_item.get("id"),
                "d": round(distance_m, 1),
                "h": round(hours_diff, 1) if hours_diff is not None else None,
            },
            sort_keys=True,
        ).encode("utf-8"),
        digest_size=16,
    ).hexdigest()
    if reason_key in _REASON_CACHE:
        return _REASON_CACHE[reason_key]

    for model_name in dict.fromkeys(_VISION_MODELS):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(temperature=0.2),
                request_options={"timeout": GEMINI_TIMEOUT_SECONDS},
            )
            text = " ".join((getattr(response, "text", "") or "").split()).strip()
            if text:
                _cache_set(_REASON_CACHE, reason_key, text[:280])
                return text[:280]
        except Exception:
            continue

    fallback = _fallback_match_reason(lost_item, found_item, distance_m, hours_diff)
    _cache_set(_REASON_CACHE, reason_key, fallback)
    return fallback


_VERIFICATION_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "near", "was", "were",
    "are", "have", "has", "had", "its", "your", "there", "inside", "outside",
    "about", "into", "onto", "item", "found", "lost", "around", "some", "very",
    "yes", "none", "unknown", "other", "small", "large", "detail",
}


def _extract_meaningful_tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {
        tok for tok in tokens
        if len(tok) >= 3 and tok not in _VERIFICATION_STOPWORDS
    }


def _token_match_ratio(answer_text: str, target_tokens: set[str]) -> float:
    if not answer_text.strip():
        return 0.0
    if not target_tokens:
        return 0.6 if len(answer_text.strip()) >= 5 else 0.2
    ans_tokens = _extract_meaningful_tokens(answer_text)
    if not ans_tokens:
        return 0.0

    matched = 0
    for tgt in target_tokens:
        if any(ans == tgt or ans.startswith(tgt) or tgt.startswith(ans) for ans in ans_tokens):
            matched += 1
    denom = min(len(target_tokens), 4)
    return min(1.0, matched / max(1, denom))


def _fallback_verification_questions(found_item: dict[str, Any]) -> list[str]:
    category = (found_item.get("category") or "item").strip().lower()
    if category in ("", "unknown", "other"):
        category = "item"

    has_hidden = bool((found_item.get("hidden_detail") or "").strip())
    q1 = (
        f"What specific secret detail, sticker, engraving, tag, or inside item is on or inside your {category}?"
        if has_hidden
        else f"What unique personal mark, text, or inside contents distinguish your {category}?"
    )
    q2 = (
        f"What notable scratches, wear marks, case/strap details, or accessories are on this {category}?"
    )
    q3 = (
        f"What is the brand/color of your {category}, and where and roughly when did you last have it?"
    )
    return [q1, q2, q3]


def _sanitize_question(question: str, hidden_detail: str) -> str | None:
    """Reject a generated question if it leaks distinctive tokens from hidden_detail."""
    hidden_tokens = _extract_meaningful_tokens(hidden_detail)
    if not hidden_tokens:
        return question
    q_tokens = _extract_meaningful_tokens(question)
    # If >= 2 distinctive hidden_detail tokens appear directly in the question, consider it leaked
    if len(hidden_tokens & q_tokens) >= 2:
        return None
    return question


def generate_verification_questions(
    lost_item: dict[str, Any],
    found_item: dict[str, Any],
) -> list[str]:
    """Generate 3 specific ownership questions from the FOUND item without hinting at answers."""
    _ = lost_item
    fallback_qs = _fallback_verification_questions(found_item)
    hidden_detail = (found_item.get("hidden_detail") or "").strip()

    if not _configure_genai():
        return fallback_qs

    ground_truth = {
        "category": found_item.get("category"),
        "color": found_item.get("color"),
        "brand": found_item.get("brand"),
        "features": found_item.get("features"),
        "caption": found_item.get("caption"),
        "description": found_item.get("description"),
        "location": found_item.get("location"),
        "timestamp": found_item.get("timestamp"),
        "hidden_detail": hidden_detail,
    }
    prompt = (
        "You are an autonomous Lost & Found ownership verification agent. "
        "Using ONLY the FOUND item details below (especially hidden_detail, attributes, and features), "
        "write exactly 3 specific questions that only the true owner could answer.\n"
        "CRITICAL RULES:\n"
        "1. NEVER include, reveal, or hint at the answer in any question.\n"
        "2. Ask open-ended specific questions (not yes/no).\n"
        '3. Return ONLY valid JSON in this format: {"questions": ["q1", "q2", "q3"]}\n\n'
        f"FOUND ITEM:\n{json.dumps(ground_truth)}"
    )

    for model_name in dict.fromkeys(_VISION_MODELS):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                ),
                request_options={"timeout": GEMINI_TIMEOUT_SECONDS},
            )
            parsed = _parse_json_safely(getattr(response, "text", "") or "")
            raw_qs = parsed.get("questions") if parsed else None
            if isinstance(raw_qs, list) and len(raw_qs) >= 3:
                cleaned: list[str] = []
                for idx, q in enumerate(raw_qs[:3]):
                    q_str = " ".join(str(q).split()).strip()
                    safe_q = _sanitize_question(q_str, hidden_detail) if q_str else None
                    cleaned.append(safe_q or fallback_qs[idx])
                return cleaned
        except Exception:
            continue

    return fallback_qs


def _fallback_evaluate_answers(
    found_item: dict[str, Any],
    questions: list[str],
    answers: list[str],
) -> dict[str, Any]:
    hidden_tokens = _extract_meaningful_tokens(found_item.get("hidden_detail"))
    attr_text = " ".join(
        str(found_item.get(k) or "")
        for k in ("features", "brand", "color", "category", "caption", "description")
    )
    attr_tokens = _extract_meaningful_tokens(attr_text)
    context_text = " ".join(
        str(found_item.get(k) or "")
        for k in ("brand", "color", "location", "category")
    )
    context_tokens = _extract_meaningful_tokens(context_text)

    padded_answers = [(answers[i] if i < len(answers) else "") for i in range(3)]
    combined_answers = " ".join(padded_answers)

    q1_target = hidden_tokens if hidden_tokens else attr_tokens
    # Check both Q1 specifically and combined answers so owners placing detail in another box still get credit,
    # while weighting Q1 highest.
    s1_direct = _token_match_ratio(padded_answers[0], q1_target)
    s1_combined = _token_match_ratio(combined_answers, q1_target)
    s1 = max(s1_direct, 0.85 * s1_combined)

    s2 = max(
        _token_match_ratio(padded_answers[1], attr_tokens),
        0.85 * _token_match_ratio(combined_answers, attr_tokens),
    )
    s3 = max(
        _token_match_ratio(padded_answers[2], context_tokens),
        0.85 * _token_match_ratio(combined_answers, context_tokens),
    )

    if hidden_tokens:
        overall = round(min(1.0, 0.50 * s1 + 0.25 * s2 + 0.25 * s3), 3)
    else:
        overall = round(min(1.0, 0.40 * s1 + 0.35 * s2 + 0.25 * s3), 3)

    scores = [s1, s2, s3]
    per_question = []
    for idx in range(3):
        sc = scores[idx]
        verdict_label = "match" if sc >= 0.65 else ("partial" if sc >= 0.35 else "mismatch")
        q_text = questions[idx] if idx < len(questions) else f"Question {idx + 1}"
        per_question.append(
            {
                "question": q_text,
                "verdict": verdict_label,
                "score": round(sc, 2),
                "note": f"Keyword similarity check: {verdict_label}.",
            }
        )

    passed = overall >= 0.7
    ai_recommendation = "recommended_approve" if passed else "needs_review"
    return {
        "per_question_verdict": per_question,
        "overall_confidence": overall,
        "advisory_pass": passed,
        "pass": passed,
        "ai_recommendation": ai_recommendation,
        "advisory_only": True,
        "verdict": "pending_review",
        "source": "fallback",
    }


def evaluate_verification_answers(
    lost_item: dict[str, Any],
    found_item: dict[str, Any],
    questions: list[str],
    answers: list[str],
) -> dict[str, Any]:
    """Compare claimant answers against found item ground truth; pass if confidence >= 0.7."""
    _ = lost_item
    if not _configure_genai():
        return _fallback_evaluate_answers(found_item, questions, answers)

    ground_truth = {
        "hidden_detail": found_item.get("hidden_detail"),
        "category": found_item.get("category"),
        "color": found_item.get("color"),
        "brand": found_item.get("brand"),
        "features": found_item.get("features"),
        "caption": found_item.get("caption"),
        "description": found_item.get("description"),
        "location": found_item.get("location"),
        "timestamp": found_item.get("timestamp"),
    }
    qa_pairs = [
        {"question": questions[i] if i < len(questions) else f"Q{i + 1}", "answer": answers[i] if i < len(answers) else ""}
        for i in range(max(len(questions), len(answers), 3))
    ][:3]

    prompt = (
        "You are an autonomous Lost & Found ownership judge. "
        "Compare the claimant's answers against the FOUND item ground truth (especially hidden_detail + attributes).\n"
        "NEVER quote or reveal the ground-truth hidden_detail in your notes.\n"
        "Return ONLY valid JSON with these exact keys:\n"
        '- "per_question_verdict": list of 3 objects {"question": str, "verdict": "match"|"partial"|"mismatch", "note": str}\n'
        '- "overall_confidence": float between 0.0 and 1.0\n'
        '- "pass": boolean (true if overall_confidence >= 0.7)\n\n'
        f"GROUND TRUTH:\n{json.dumps(ground_truth)}\n\n"
        f"CLAIMANT Q&A:\n{json.dumps(qa_pairs)}"
    )

    for model_name in dict.fromkeys(_VISION_MODELS):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
                request_options={"timeout": GEMINI_TIMEOUT_SECONDS},
            )
            parsed = _parse_json_safely(getattr(response, "text", "") or "")
            if parsed and "overall_confidence" in parsed:
                conf = max(0.0, min(1.0, float(parsed["overall_confidence"])))
                passed = conf >= 0.7
                per_q = parsed.get("per_question_verdict")
                if not isinstance(per_q, list):
                    per_q = []
                return {
                    "per_question_verdict": per_q,
                    "overall_confidence": round(conf, 3),
                    "advisory_pass": passed,
                    "pass": passed,
                    "ai_recommendation": "recommended_approve" if passed else "needs_review",
                    "advisory_only": True,
                    "verdict": "pending_review",
                    "source": "gemini",
                }
        except Exception:
            continue

    return _fallback_evaluate_answers(found_item, questions, answers)
