"""Security validation, sanitization, upload hardening, rate limiting, and authorization."""

from __future__ import annotations

import html
import io
import os
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime
from typing import Any

from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_DIMENSION = 1200
ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP"}
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")

# In-memory sliding-window rate limiter: {(action, actor_key): deque[timestamps]}
_RATE_LIMIT_BUCKETS: dict[tuple[str, str], deque[float]] = defaultdict(deque)


class ValidationError(ValueError):
    """Raised when user-supplied input fails validation."""


class AuthorizationError(PermissionError):
    """Raised when an actor attempts an unauthorized workflow action."""


class RateLimitError(RuntimeError):
    """Raised when an actor exceeds allowed request frequency."""


def sanitize_text(value: Any, *, max_length: int = 1000, strip_html: bool = True) -> str:
    """Clean control characters, optional HTML tags, and trim to max_length."""
    if value is None:
        return ""
    text = str(value)
    text = _CONTROL_CHARS_RE.sub("", text)
    if strip_html:
        text = _HTML_TAG_RE.sub("", text)
    text = " ".join(text.split()) if "\n" not in text else "\n".join(" ".join(line.split()) for line in text.splitlines())
    return text.strip()[:max_length]


def safe_html_text(value: Any) -> str:
    """Escape text for safe insertion into HTML templates (XSS prevention)."""
    return html.escape(str(value or ""), quote=True)


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    cleaned = sanitize_text(email, max_length=160).lower()
    if not cleaned or not _EMAIL_RE.match(cleaned):
        raise ValidationError("Please provide a valid email address.")
    return cleaned


def validate_item_payload(
    *,
    item_type: str,
    reporter_name: str,
    contact_email: str,
    description: str,
    location: str | None,
    allowed_locations: tuple[str, ...] | list[str],
    hidden_detail: str | None = None,
) -> dict[str, Any]:
    """Validate and sanitize all fields for a Lost or Found report."""
    norm_type = (item_type or "").strip().lower()
    if norm_type not in ("lost", "found"):
        raise ValidationError("Item type must be 'lost' or 'found'.")

    clean_name = sanitize_text(reporter_name, max_length=100)
    if len(clean_name) < 2:
        raise ValidationError("Reporter name must be at least 2 characters.")

    clean_email = validate_email(contact_email)

    clean_desc = sanitize_text(description, max_length=1500)
    if len(clean_desc) < 8:
        raise ValidationError("Description must be at least 8 characters.")

    clean_location = sanitize_text(location, max_length=80) if location else None
    if clean_location and clean_location not in allowed_locations and clean_location != "Unknown":
        raise ValidationError(f"Unsupported campus location: {clean_location}")

    clean_hidden: str | None = None
    if norm_type == "found" and hidden_detail:
        clean_hidden = sanitize_text(hidden_detail, max_length=400) or None

    return {
        "type": norm_type,
        "reporter_name": clean_name,
        "contact_email": clean_email,
        "description": clean_desc,
        "location": clean_location,
        "hidden_detail": clean_hidden,
    }


def validate_verification_answers(answers: list[str]) -> list[str]:
    """Validate and sanitize 3 ownership verification answers."""
    if not isinstance(answers, list) or len(answers) != 3:
        raise ValidationError("Exactly 3 verification answers are required.")
    cleaned: list[str] = []
    for idx, ans in enumerate(answers, start=1):
        txt = sanitize_text(ans, max_length=400)
        if len(txt) < 2:
            raise ValidationError(f"Answer {idx} cannot be empty.")
        cleaned.append(txt)
    return cleaned


def validate_and_save_image(
    file_bytes: bytes,
    original_filename: str,
    uploads_dir: str,
) -> str:
    """Verify image signature/size, strip EXIF via re-encoding, resize, and store safely."""
    if not file_bytes:
        raise ValidationError("Uploaded image file is empty.")
    if len(file_bytes) > MAX_IMAGE_BYTES:
        raise ValidationError("Image exceeds maximum allowed size of 5 MB.")

    ext = os.path.splitext(original_filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Unsupported file extension. Use PNG, JPG, JPEG, or WEBP.")

    try:
        with Image.open(io.BytesIO(file_bytes)) as img_probe:
            img_probe.verify()
        with Image.open(io.BytesIO(file_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError(f"Invalid image content format: {fmt or 'unknown'}.")
            rgb_or_rgba = img.convert("RGB") if fmt == "JPEG" else img.convert("RGBA" if fmt in ("PNG", "WEBP") else "RGB")
            rgb_or_rgba.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION))

            os.makedirs(uploads_dir, exist_ok=True)
            safe_ext = ".jpg" if fmt == "JPEG" else (".webp" if fmt == "WEBP" else ".png")
            safe_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:10]}{safe_ext}"
            dest_path = os.path.join(uploads_dir, safe_name)

            # Re-encode without EXIF metadata for privacy & safety
            save_kwargs: dict[str, Any] = {"optimize": True}
            if safe_ext in (".jpg", ".webp"):
                save_kwargs["quality"] = 85
            rgb_or_rgba.save(dest_path, format=fmt, **save_kwargs)
            return dest_path
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError("Uploaded file is not a valid or readable image.") from exc


def check_rate_limit(
    action: str,
    actor_key: str,
    *,
    max_calls: int = 10,
    window_seconds: int = 60,
) -> None:
    """Enforce sliding-window rate limits on sensitive actions."""
    key = (action, (actor_key or "anonymous").lower())
    now = time.monotonic()
    bucket = _RATE_LIMIT_BUCKETS[key]
    while bucket and (now - bucket[0]) > window_seconds:
        bucket.popleft()
    if len(bucket) >= max_calls:
        raise RateLimitError(
            f"Rate limit exceeded for '{action}'. Please wait before trying again."
        )
    bucket.append(now)


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit buckets (used by automated tests)."""
    _RATE_LIMIT_BUCKETS.clear()


# ---------------------------------------------------------------------------
# Authorization & PII Redaction Helpers
# ---------------------------------------------------------------------------

def mask_email(email: str | None) -> str:
    """Mask an email address for non-privileged views (e.g. al***@campus.edu)."""
    if not email or "@" not in email:
        return "hidden"
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


def redact_item_for_viewer(
    item: dict[str, Any],
    *,
    viewer_role: str = "User",
    viewer_email: str | None = None,
) -> dict[str, Any]:
    """Return a copy of an item with private fields protected based on viewer role."""
    safe = dict(item)
    role_norm = (viewer_role or "User").strip().lower()
    email_norm = (viewer_email or "").strip().lower()
    is_owner_or_finder = bool(email_norm and email_norm == (safe.get("contact_email") or "").strip().lower())
    is_reviewer = role_norm in ("reviewer", "admin", "campus investigator")

    # Never expose hidden_detail in public/claimant responses; only show to finder or reviewer in audit context
    if not (is_owner_or_finder and safe.get("type") == "found") and role_norm not in ("reviewer", "admin"):
        safe["hidden_detail"] = None

    if not (is_owner_or_finder or is_reviewer):
        safe["contact_email"] = mask_email(safe.get("contact_email"))

    safe.pop("embedding_json", None)
    return safe


def require_reviewer(actor_role: str, actor_email: str | None = None) -> None:
    """Authorize human review decisions only for Reviewer/Admin roles."""
    role_norm = (actor_role or "").strip().lower()
    if role_norm not in ("reviewer", "admin", "campus investigator"):
        raise AuthorizationError(
            "Only an authorized Human Reviewer / Investigator can approve or reject claims."
        )
    if actor_email:
        validate_email(actor_email)


def require_match_participant(
    actor_email: str,
    expected_email: str,
    *,
    actor_role: str = "User",
    action_label: str = "action",
) -> None:
    """Verify the actor matches the expected participant (or authorized admin in demo/review)."""
    clean_actor = validate_email(actor_email)
    clean_expected = (expected_email or "").strip().lower()
    if clean_actor != clean_expected:
        raise AuthorizationError(
            f"Unauthorized {action_label}: signed-in email ({clean_actor}) does not match participant."
        )
