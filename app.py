"""Lost & Found Detective — Accessible Production SaaS Streamlit Frontend."""

from __future__ import annotations

import base64
import html
import io
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import streamlit as st
from PIL import Image

import agent
import ai_utils
import db
import matching
import security
import services
from ui_components import (
    NAV_ITEMS,
    USER_ROLES,
    confirm_load_demo_dialog,
    confirm_reset_db_dialog,
    get_user_profile,
    navigate_to,
    render_empty_state,
    render_item_card,
    render_kpi_card,
    render_sidebar,
    render_skeleton_block,
    render_topbar,
    resolve_route,
    status_badge_html,
)
from ui_theme import COLORS, inject_saas_css, lucide_svg

LOCATIONS = list(matching.LOCATIONS)

_CAMPUS_MAP_COORDS: dict[str, tuple[int, int]] = {
    "Hostel A": (130, 80),
    "Hostel B": (290, 75),
    "Sports Complex": (480, 70),
    "Library": (220, 180),
    "Cafeteria": (410, 175),
    "Lab Block": (600, 170),
    "Parking": (160, 280),
    "Main Gate": (380, 285),
}

_STEP_ICONS = {
    "INTAKE_ANALYZED": "search",
    "MATCH_SEARCH": "layers",
    "MATCH_FOUND": "sparkles",
    "VERIFICATION_STARTED": "shield-check",
    "ANSWERS_EVALUATED": "check-circle",
    "HUMAN_REVIEW_PENDING": "clock",
    "HUMAN_REVIEWED": "user",
    "RECOVERY_REQUESTED": "package-check",
    "FINDER_CONFIRMED": "check-circle",
    "OWNER_CONFIRMED": "check-circle",
    "NOTIFIED": "bell",
    "RECOVERED": "package-check",
}


def _image_to_thumbnail_data_uri(image_path: str | None) -> str | None:
    if not image_path or not os.path.exists(image_path):
        return None
    try:
        with Image.open(image_path) as img:
            thumb = img.convert("RGB")
            thumb.thumbnail((72, 72))
            buf = io.BytesIO()
            thumb.save(buf, format="PNG")
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/png;base64,{encoded}"
    except Exception:
        return None


def _parse_breakdown(raw_breakdown: Any) -> dict[str, float]:
    if isinstance(raw_breakdown, dict):
        return {k: float(v) for k, v in raw_breakdown.items()}
    if isinstance(raw_breakdown, str) and raw_breakdown.strip():
        try:
            parsed = json.loads(raw_breakdown)
            if isinstance(parsed, dict):
                return {k: float(v) for k, v in parsed.items()}
        except json.JSONDecodeError:
            pass
    return {"image": 0.0, "text": 0.0, "time": 0.0, "location": 0.0}


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _compute_historical_trend(records: list[dict[str, Any]], ts_key: str = "created_at") -> str | None:
    """Return a trend pill ONLY when records span beyond the last 24h (real historical data)."""
    if not records:
        return None
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = 0
    older = 0
    for rec in records:
        dt = _parse_iso_dt(rec.get(ts_key))
        if dt is None:
            continue
        if dt >= cutoff:
            recent += 1
        else:
            older += 1
    if older == 0:
        return None
    return f"+{recent} last 24h"


def _unread_notifications_count() -> int:
    profile = get_user_profile()
    notifications = services.get_visible_notifications(
        viewer_role=profile["role"],
        viewer_email=profile["email"],
    )
    read_ids: set[int] = st.session_state.get("read_notification_ids", set())
    return sum(1 for n in notifications if n["id"] not in read_ids)


# ---------------------------------------------------------------------------
# 1. Dashboard Overview
# ---------------------------------------------------------------------------

def render_dashboard_page() -> None:
    """Render SaaS dashboard overview with real KPIs, activity, matches, stats, and quick actions."""
    items = db.get_items_summary(limit=200)
    total_lost = db.get_items_count(item_type="lost")
    total_found = db.get_items_count(item_type="found")
    open_lost = db.get_items_count(item_type="lost", status="open")
    open_found = db.get_items_count(item_type="found", status="open")
    total_recovered = db.get_items_count(status="recovered")
    total_all = total_lost + total_found

    matches = db.get_matches(limit=50)
    logs = db.get_agent_logs()
    high_matches = [m for m in matches if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD]

    lost_items = [i for i in items if i["type"] == "lost"]
    found_items = [i for i in items if i["type"] == "found"]

    st.markdown('<section aria-label="Key metrics overview">', unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            label="Total Lost Items",
            value=total_lost,
            description=f"{open_lost} currently open",
            icon_name="search-x",
            accent_color="#DC2626",
            accent_bg="#FEF2F2",
            trend_text=_compute_historical_trend(lost_items),
        )
    with k2:
        render_kpi_card(
            label="Total Found Items",
            value=total_found,
            description=f"{open_found} awaiting claim",
            icon_name="package-check",
            accent_color=COLORS["primary"],
            accent_bg=COLORS["primary_soft"],
            trend_text=_compute_historical_trend(found_items),
        )
    with k3:
        avg_conf = (
            f"Avg {sum(float(m['score']) for m in high_matches) / len(high_matches):.0f}% heuristic"
            if high_matches
            else None
        )
        render_kpi_card(
            label="Potential AI Matches",
            value=len(high_matches),
            description="Pairs scoring >= 60% threshold",
            icon_name="sparkles",
            accent_color=COLORS["ai_purple"],
            accent_bg=COLORS["ai_purple_soft"],
            trend_text=avg_conf,
        )
    with k4:
        rec_rate = f"{(total_recovered / total_all * 100):.0f}% rate" if total_all and total_recovered else None
        render_kpi_card(
            label="Successfully Recovered",
            value=total_recovered,
            description="Human-approved & dual-confirmed",
            icon_name="check-circle",
            accent_color=COLORS["success"],
            accent_bg=COLORS["success_soft"],
            trend_text=rec_rate,
        )
    st.markdown("</section>", unsafe_allow_html=True)

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # E. Quick Actions Bar
    with st.container(border=True):
        qa_left, qa_btn1, qa_btn2, qa_btn3 = st.columns([2.2, 1.2, 1.2, 1.2], vertical_alignment="center")
        with qa_left:
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;gap:10px;">
                  <div style="width:34px;height:34px;border-radius:10px;background:{COLORS['ai_purple_soft']};
                              display:flex;align-items:center;justify-content:center;" aria-hidden="true">
                    {lucide_svg("sparkles", 18, COLORS["ai_purple"])}
                  </div>
                  <div>
                    <div style="font-size:14px;font-weight:700;color:{COLORS['text_primary']};">Quick Actions</div>
                    <div style="font-size:12px;color:{COLORS['text_muted']};">Start a new intake or inspect AI-scored matches</div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with qa_btn1:
            st.button(
                "Report Lost Item",
                key="qa_report_lost",
                type="primary",
                width="stretch",
                on_click=navigate_to,
                args=("Report Lost Item",),
            )
        with qa_btn2:
            st.button(
                "Report Found Item",
                key="qa_report_found",
                width="stretch",
                on_click=navigate_to,
                args=("Report Found Item",),
            )
        with qa_btn3:
            st.button(
                "View AI Matches",
                key="qa_view_matches",
                width="stretch",
                on_click=navigate_to,
                args=("AI Matches",),
            )

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    col_main, col_side = st.columns([1.65, 1.0], gap="medium")

    with col_main:
        # B. Recently Reported Items
        with st.container(border=True):
            hdr_l, hdr_r = st.columns([3, 1], vertical_alignment="center")
            with hdr_l:
                st.markdown("#### Recently Reported Items")
            with hdr_r:
                st.button(
                    "View All",
                    key="dash_all_reports",
                    width="stretch",
                    on_click=navigate_to,
                    args=("All Reports",),
                )

            if not items:
                render_empty_state(
                    "inbox",
                    "No items reported yet",
                    "Submit a lost or found report, or load the demo dataset in Settings.",
                    cta_label="Report Lost Item",
                    target_page="Report Lost Item",
                    cta_key="dash_empty_items",
                )
            else:
                table_rows = [
                    {
                        "ID": item["id"],
                        "Photo": _image_to_thumbnail_data_uri(item.get("image_path")),
                        "Type": item["type"].upper(),
                        "Category": (item.get("category") or "-").title(),
                        "Brand": item.get("brand") or "-",
                        "Location": item.get("location") or "-",
                        "Status": item.get("status", "open").capitalize(),
                        "Description": (item.get("description") or "")[:75],
                    }
                    for item in items[:8]
                ]
                st.dataframe(
                    table_rows,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Photo": st.column_config.ImageColumn("Photo", width="small"),
                        "ID": st.column_config.NumberColumn("ID", width="small"),
                    },
                )

        # C. AI Match Overview
        with st.container(border=True):
            m_hdr_l, m_hdr_r = st.columns([3, 1], vertical_alignment="center")
            with m_hdr_l:
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:4px;">'
                    f'{lucide_svg("sparkles", 18, COLORS["ai_purple"])}'
                    f'<span style="font-size:16px;font-weight:700;color:{COLORS["text_primary"]};">AI Match Overview</span>'
                    f'<span class="lfd-badge" style="background:{COLORS["ai_purple_soft"]};color:{COLORS["ai_purple"]};">Heuristic Index</span>'
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with m_hdr_r:
                st.button(
                    "Open Matches",
                    key="dash_open_matches",
                    width="stretch",
                    on_click=navigate_to,
                    args=("AI Matches",),
                )

            if not matches:
                render_empty_state(
                    "sparkles",
                    "No AI matches computed yet",
                    "Matches appear automatically once both lost and found items exist.",
                    cta_label="Report Found Item",
                    target_page="Report Found Item",
                    cta_key="dash_empty_matches",
                )
            else:
                for m in matches[:3]:
                    lost = db.get_item(m["lost_id"]) or {}
                    found = db.get_item(m["found_id"]) or {}
                    sc = float(m.get("score") or 0.0)
                    c_left, c_right = st.columns([3.4, 1], vertical_alignment="center")
                    with c_left:
                        st.markdown(
                            f"**Match #{m['id']}** · {(lost.get('category') or 'item').title()} "
                            f"({lost.get('location') or '-'} ↔ {found.get('location') or '-'}) "
                            f"{status_badge_html(m.get('status', 'pending'))}",
                            unsafe_allow_html=True,
                        )
                        st.progress(min(max(int(round(sc)), 0), 100), text=f"Heuristic Match Score: {sc:.1f}%")
                        st.caption(m.get("reason") or "Scored by multimodal & zone engine.")
                    with c_right:
                        st.button(
                            "Inspect",
                            key=f"dash_inspect_{m['id']}",
                            width="stretch",
                            on_click=navigate_to,
                            args=("AI Matches",),
                        )

    with col_side:
        # A. Recent Activity
        with st.container(border=True):
            st.markdown("#### Recent Activity")
            if logs:
                for log in reversed(logs[-6:]):
                    icon_name = _STEP_ICONS.get(log.get("step", ""), "clock")
                    st.markdown(
                        f"""
                        <div style="display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #F1F5F9;">
                          <div style="width:28px;height:28px;border-radius:8px;background:{COLORS['primary_soft']};
                                      display:flex;align-items:center;justify-content:center;flex-shrink:0;" aria-hidden="true">
                            {lucide_svg(icon_name, 14, COLORS['primary'])}
                          </div>
                          <div style="min-width:0;">
                            <div style="font-size:13px;font-weight:600;color:{COLORS['text_primary']};">
                              {html.escape(log.get('step', 'EVENT'))}
                            </div>
                            <div style="font-size:12px;color:{COLORS['text_secondary']};">
                              {html.escape((log.get('detail') or '')[:95])}
                            </div>
                            <div style="font-size:11px;color:{COLORS['text_muted']};margin-top:2px;">
                              {html.escape(log.get('created_at') or '')}
                            </div>
                          </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            elif items:
                for item in items[:5]:
                    st.markdown(
                        f"""
                        <div style="display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #F1F5F9;">
                          <div style="width:28px;height:28px;border-radius:8px;background:{COLORS['primary_soft']};
                                      display:flex;align-items:center;justify-content:center;flex-shrink:0;" aria-hidden="true">
                            {lucide_svg("layers", 14, COLORS['primary'])}
                          </div>
                          <div>
                            <div style="font-size:13px;font-weight:600;color:{COLORS['text_primary']};">
                              {html.escape(item['type'].upper())} #{item['id']} · {html.escape((item.get('category') or 'item').title())}
                            </div>
                            <div style="font-size:12px;color:{COLORS['text_secondary']};">
                              Reported at {html.escape(item.get('location') or '-')} by {html.escape(item.get('reporter_name') or '-')}
                            </div>
                          </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                render_empty_state(
                    "clock",
                    "No activity yet",
                    "Agent actions and item reports will stream here in real time.",
                )

        # D. Recovery Statistics
        with st.container(border=True):
            st.markdown("#### Recovery Statistics")
            if not items:
                render_empty_state(
                    "trending-up",
                    "No statistics available",
                    "Recovery breakdowns populate automatically as items are reported.",
                )
            else:
                total = total_all or len(items)
                status_counts = [
                    ("Open", db.get_items_count(status="open"), COLORS["primary"]),
                    ("Matched", db.get_items_count(status="matched"), COLORS["ai_purple"]),
                    ("Recovered", total_recovered, COLORS["success"]),
                    ("Review", db.get_items_count(status="review"), COLORS["danger"]),
                ]
                for label, cnt, bar_color in status_counts:
                    pct = (cnt / total * 100.0) if total else 0.0
                    st.markdown(
                        f"""
                        <div style="margin-bottom:10px;" aria-label="{label}: {cnt} items ({pct:.0f}%)">
                          <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px;">
                            <span style="font-weight:600;color:{COLORS['text_secondary']};">{label}</span>
                            <span style="color:{COLORS['text_muted']};">{cnt} ({pct:.0f}%)</span>
                          </div>
                          <div style="height:8px;background:#EEF2F7;border-radius:999px;overflow:hidden;">
                            <div style="height:100%;width:{pct:.1f}%;background:{bar_color};border-radius:999px;"></div>
                          </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                loc_counts: dict[str, int] = {}
                for it in items:
                    loc = it.get("location") or "Unknown"
                    loc_counts[loc] = loc_counts.get(loc, 0) + 1
                top_locs = sorted(loc_counts.items(), key=lambda x: x[1], reverse=True)[:4]
                st.divider()
                st.caption("Top Reported Locations")
                for loc_name, l_cnt in top_locs:
                    st.markdown(f"- **{loc_name}**: {l_cnt} report(s)")


# ---------------------------------------------------------------------------
# 2 & 3. Report Lost / Report Found Item
# ---------------------------------------------------------------------------

def _render_extracted_card(
    item_id: int,
    item_type: str,
    attrs: dict[str, str],
    image_path: str | None,
) -> None:
    source_label = "Gemini Vision" if attrs.get("source") == "gemini" else "Keyword Fallback"
    with st.container(border=True):
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
              <div style="display:flex;align-items:center;gap:8px;">
                {lucide_svg("sparkles", 18, COLORS["ai_purple"])}
                <span style="font-size:16px;font-weight:700;color:{COLORS['text_primary']};">
                  AI Extraction Complete · Item #{item_id}
                </span>
                {status_badge_html(item_type)}
              </div>
              <span class="lfd-badge" style="background:{COLORS['ai_purple_soft']};color:{COLORS['ai_purple']};">
                {html.escape(source_label)}
              </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_img, col_details = st.columns([1, 2])
        with col_img:
            if image_path and os.path.exists(image_path):
                st.image(image_path, caption=f"Uploaded photo for item #{item_id}", width="stretch")
            else:
                st.info("No photo uploaded (text attributes used for matching).")

        with col_details:
            m1, m2, m3 = st.columns(3)
            m1.metric("Category", attrs.get("category", "other").title())
            m2.metric("Color", attrs.get("color", "unknown").title())
            m3.metric("Brand", attrs.get("brand", "unknown"))
            st.markdown(f"**Distinguishing Features:** {attrs.get('distinguishing_features', 'none noted')}")
            st.markdown(f"**AI Caption:** {attrs.get('caption', '')}")


def render_report_item_page(item_type: str) -> None:
    """Render structured multi-section Report Lost or Report Found form with validation & preview."""
    is_found = item_type == "found"
    subtitle = (
        "Log an item discovered on campus. Add a secret detail so only the true owner can claim it."
        if is_found
        else "Report a missing item. Our AI extracts attributes and searches for candidate matches."
    )
    st.caption(subtitle)

    profile = get_user_profile()
    with st.form(f"report_{item_type}_form", clear_on_submit=False):
        with st.container(border=True):
            st.markdown("##### 1. Reporter & Incident Details")
            c1, c2 = st.columns(2)
            with c1:
                reporter_name = st.text_input(
                    "Reporter Name *",
                    placeholder="e.g. Alex Johnson",
                    help="Full name used for recovery coordination.",
                )
                contact_email = st.text_input(
                    "Contact Email *",
                    placeholder=f"e.g. {profile['email']}",
                    help="Match alerts and handover instructions are sent here.",
                )
                location = st.selectbox("Campus Location *", ["Unknown", *LOCATIONS], index=1)
            with c2:
                incident_date = st.date_input("Date *", value=datetime.now().date())
                incident_time = st.time_input(
                    "Time *",
                    value=datetime.now().time().replace(second=0, microsecond=0),
                )
                uploaded_photo = st.file_uploader(
                    "Item Photo (PNG/JPG/WEBP, max 5 MB)",
                    type=["png", "jpg", "jpeg", "webp"],
                    help="Validated for format & size; EXIF metadata is stripped automatically.",
                )

        with st.container(border=True):
            st.markdown("##### 2. Description & Photo Preview")
            d_col, p_col = st.columns([1.7, 1])
            with d_col:
                description = st.text_area(
                    "Detailed Description *",
                    placeholder="Describe color, brand, model, stickers, scratches, or exact spot (min 8 chars)...",
                    height=135,
                )
            with p_col:
                if uploaded_photo is not None:
                    st.image(uploaded_photo, caption="Uploaded item preview", width="stretch")
                else:
                    st.markdown(
                        f"""
                        <div style="height:135px;border-radius:10px;border:1px dashed #CBD5E1;background:#F8FAFC;
                                    display:flex;flex-direction:column;align-items:center;justify-content:center;
                                    color:{COLORS['text_muted']};font-size:12px;text-align:center;padding:10px;">
                          {lucide_svg("inbox", 22, COLORS["text_muted"])}
                          <span style="margin-top:6px;">Photo preview appears here once selected</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        hidden_detail = ""
        if is_found:
            with st.container(border=True):
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">'
                    f'{lucide_svg("lock", 16, COLORS["ai_purple"])}'
                    f'<span style="font-size:15px;font-weight:600;color:{COLORS["text_primary"]};">'
                    f"3. Ownership Verification Secret</span></div>",
                    unsafe_allow_html=True,
                )
                hidden_detail = st.text_input(
                    "Secret detail only the owner would know (never shown to claimants)",
                    placeholder="e.g. Student ID name inside, lockscreen wallpaper, specific engraving...",
                )

        submit_label = "Submit Found Report" if is_found else "Submit Lost Report"
        submitted = st.form_submit_button(submit_label, type="primary", width="stretch")

    if not submitted:
        return

    skeleton_placeholder = st.empty()
    with skeleton_placeholder.container():
        render_skeleton_block(3)
    with st.spinner("Validating input, analyzing item with AI, and searching for matches..."):
        incident_dt = datetime.combine(incident_date, incident_time)
        result = services.create_item_report(
            item_type=item_type,
            reporter_name=reporter_name,
            contact_email=contact_email,
            description=description,
            location=None if location == "Unknown" else location,
            incident_dt=incident_dt,
            image_bytes=uploaded_photo.getvalue() if uploaded_photo is not None else None,
            image_filename=uploaded_photo.name if uploaded_photo is not None else None,
            hidden_detail=hidden_detail if is_found else None,
        )
    skeleton_placeholder.empty()

    if not result.get("ok"):
        st.error(result.get("error") or "Submission failed.")
        st.toast(result.get("error") or "Validation failed.", icon="⚠️")
        return

    item_id = result["item_id"]
    attrs = result["attributes"]
    image_path = result["image_path"]
    matches = result["matches"]
    high_conf = result["high_confidence_matches"]

    st.toast(f"Item #{item_id} saved and indexed!", icon="✅")
    st.success(f"Report submitted! Item ID #{item_id} has been indexed.")
    _render_extracted_card(item_id, item_type, attrs, image_path)
    st.info(f"{len(matches)} potential matches found")

    if high_conf:
        st.success(
            f"Verification initiated for {len(high_conf)} high-confidence match(es) "
            "(heuristic score >= 60%). Owner notified."
        )
        b1, b2 = st.columns(2)
        with b1:
            st.button(
                "Review AI Matches",
                key=f"post_submit_matches_{item_id}",
                type="primary",
                width="stretch",
                on_click=navigate_to,
                args=("AI Matches",),
            )
        with b2:
            st.button(
                "Go to Ownership Verification",
                key=f"post_submit_verif_{item_id}",
                width="stretch",
                on_click=navigate_to,
                args=("Ownership Verification",),
                kwargs={"active_match_id": high_conf[0]["id"]},
            )


# ---------------------------------------------------------------------------
# 4. All Reports (Paginated & Redacted)
# ---------------------------------------------------------------------------

def render_all_reports_page() -> None:
    """Render searchable, paginated, redacted directory of Lost & Found reports."""
    profile = get_user_profile()
    total_any = db.get_items_count()
    if total_any == 0:
        render_empty_state(
            "layers",
            "No reports in the directory",
            "Create your first Lost or Found item report to populate the catalog.",
            cta_label="Report Lost Item",
            target_page="Report Lost Item",
        )
        return

    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([2.2, 1, 1, 1.2, 0.9])
        with f1:
            default_q = st.session_state.pop("reports_search_query", "")
            if default_q:
                st.session_state["reports_filter_q"] = default_q
            search_q = st.text_input(
                "Search Reports",
                key="reports_filter_q",
                placeholder="Search category, brand, color, description...",
            )
        with f2:
            type_filter = st.selectbox("Type", ["All", "Lost", "Found"])
        with f3:
            status_filter = st.selectbox("Status", ["All", "Open", "Matched", "Recovered", "Review"])
        with f4:
            loc_filter = st.selectbox("Location", ["All", *LOCATIONS])
        with f5:
            view_mode = st.radio("View", ["Cards", "Table"], horizontal=True)

    current_page_num = int(st.session_state.get("reports_page_num", 1))
    paged = services.list_reports_paginated(
        item_type=None if type_filter == "All" else type_filter.lower(),
        status=None if status_filter == "All" else status_filter.lower(),
        location=None if loc_filter == "All" else loc_filter,
        search_query=search_q,
        page=current_page_num,
        page_size=12,
        viewer_role=profile["role"],
        viewer_email=profile["email"],
    )
    filtered = paged["items"]
    total_filtered = paged["total"]
    total_pages = paged["total_pages"]
    active_p = paged["page"]
    st.session_state["reports_page_num"] = active_p

    st.caption(
        f"Showing {len(filtered)} of {total_filtered} matching report(s) (Page {active_p}/{total_pages}) · "
        "Secret details and non-owned contact emails are protected."
    )
    if not filtered:
        render_empty_state(
            "search",
            "No reports match your filters",
            "Try clearing the search query or switching type/status filters.",
        )
        return

    if view_mode == "Table":
        rows = [
            {
                "ID": it["id"],
                "Photo": _image_to_thumbnail_data_uri(it.get("image_path")),
                "Type": it["type"].upper(),
                "Status": it.get("status", "open").capitalize(),
                "Category": (it.get("category") or "-").title(),
                "Color": (it.get("color") or "-").title(),
                "Brand": it.get("brand") or "-",
                "Location": it.get("location") or "-",
                "Timestamp": it.get("timestamp") or "-",
                "Reporter": it.get("reporter_name") or "-",
                "Description": (it.get("description") or "")[:90],
            }
            for it in filtered
        ]
        st.dataframe(
            rows,
            width="stretch",
            hide_index=True,
            column_config={
                "Photo": st.column_config.ImageColumn("Photo", width="small"),
                "ID": st.column_config.NumberColumn("ID", width="small"),
            },
        )
    else:
        for idx in range(0, len(filtered), 3):
            cols = st.columns(3)
            for col_idx, item in enumerate(filtered[idx : idx + 3]):
                with cols[col_idx]:
                    render_item_card(item, show_actions=True)

    if total_pages > 1:
        p_prev, p_info, p_next = st.columns([1, 2, 1], vertical_alignment="center")
        with p_prev:
            if st.button("← Previous", disabled=active_p <= 1, width="stretch"):
                st.session_state["reports_page_num"] = active_p - 1
                st.rerun()
        with p_info:
            st.markdown(
                f'<div style="text-align:center;font-size:13px;color:{COLORS["text_muted"]};">'
                f"Page {active_p} of {total_pages}</div>",
                unsafe_allow_html=True,
            )
        with p_next:
            if st.button("Next →", disabled=active_p >= total_pages, width="stretch"):
                st.session_state["reports_page_num"] = active_p + 1
                st.rerun()


# ---------------------------------------------------------------------------
# 5. AI Matches
# ---------------------------------------------------------------------------

def _start_verification_callback(match_id: int) -> None:
    if db.get_verification_by_match(match_id) is None:
        agent.run_agent(match_id, "MATCH_FOUND")
    navigate_to("Ownership Verification", active_match_id=match_id)


def _render_match_item_panel(title: str, item: dict[str, Any] | None) -> None:
    profile = get_user_profile()
    st.markdown(f"**{title}**")
    if item is None:
        st.warning("Item record no longer available.")
        return
    redacted = security.redact_item_for_viewer(
        item,
        viewer_role=profile["role"],
        viewer_email=profile["email"],
    )
    p_col, d_col = st.columns([1, 1.5])
    with p_col:
        img_path = redacted.get("image_path")
        if img_path and os.path.exists(img_path):
            st.image(
                img_path,
                caption=f"{(redacted.get('type') or '').title()} {(redacted.get('category') or 'item').title()}",
                width="stretch",
            )
        else:
            st.caption("No photo provided (scored on attributes & description)")
    with d_col:
        st.markdown(
            f"{status_badge_html(redacted.get('type', 'lost'))} "
            f"{status_badge_html(redacted.get('status', 'open'))}",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"- **Item #{redacted['id']}:** {(redacted.get('category') or '-').title()} · "
            f"{redacted.get('brand') or '-'} ({redacted.get('color') or '-'})\n"
            f"- **Location:** {redacted.get('location') or 'Unknown'}\n"
            f"- **Time:** {redacted.get('timestamp') or '-'}\n"
            f"- **Reporter:** {redacted.get('reporter_name') or '-'}\n"
            f"- **Description:** {redacted.get('description') or '-'}"
        )


def render_matches_page() -> None:
    """Render AI Matches with heuristic score breakdown, explanation, and verification trigger."""
    matches = db.get_matches()
    if not matches:
        render_empty_state(
            "sparkles",
            "No AI matches yet",
            "Submit both Lost and Found items to trigger multimodal similarity scoring.",
            cta_label="Report Lost Item",
            target_page="Report Lost Item",
        )
        return

    with st.container(border=True):
        f1, f2 = st.columns([1.4, 1])
        with f1:
            filter_opt = st.selectbox(
                "Filter Matches",
                ["All Matches", "Eligible (>= 60%)", "Recovered", "Under Review"],
            )
        with f2:
            sort_opt = st.selectbox("Sort By", ["Highest Heuristic Score", "Newest Match ID"])

    filtered = list(matches)
    if filter_opt == "Eligible (>= 60%)":
        filtered = [m for m in filtered if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD]
    elif filter_opt == "Recovered":
        filtered = [m for m in filtered if m.get("status") == "recovered"]
    elif filter_opt == "Under Review":
        filtered = [m for m in filtered if m.get("status") == "review"]

    if sort_opt == "Newest Match ID":
        filtered.sort(key=lambda m: m["id"], reverse=True)
    else:
        filtered.sort(key=lambda m: float(m.get("score") or 0.0), reverse=True)

    st.caption(
        f"Showing {len(filtered)} match(es) · Scores are heuristic indices "
        "(35% image attributes, 30% text, 20% location, 15% time), not guaranteed probabilities."
    )
    if not filtered:
        render_empty_state("sparkles", "No matches in this filter", "Select 'All Matches' to view everything.")
        return

    for match in filtered:
        lost_item = db.get_item(match["lost_id"])
        found_item = db.get_item(match["found_id"])
        score = float(match.get("score") or 0.0)
        breakdown = _parse_breakdown(match.get("breakdown_json"))

        with st.container(border=True):
            h_left, h_right = st.columns([3, 1], vertical_alignment="center")
            with h_left:
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">'
                    f'{lucide_svg("sparkles", 18, COLORS["ai_purple"])}'
                    f'<span style="font-size:17px;font-weight:700;color:{COLORS["text_primary"]};">'
                    f"Match #{match['id']}: Lost #{match['lost_id']} ↔ Found #{match['found_id']}</span>"
                    f'<span class="lfd-badge" style="background:{COLORS["ai_purple_soft"]};color:{COLORS["ai_purple"]};">'
                    f"Heuristic Index {score:.1f}%</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with h_right:
                st.markdown(
                    f'<div style="text-align:right;">{status_badge_html(match.get("status", "pending"))}</div>',
                    unsafe_allow_html=True,
                )

            st.progress(min(max(int(round(score)), 0), 100), text=f"Heuristic Similarity Index: {score:.1f}%")

            col_lost, col_found = st.columns(2, gap="medium")
            with col_lost:
                _render_match_item_panel("Lost Report", lost_item)
            with col_found:
                _render_match_item_panel("Found Report", found_item)

            b1, b2, b3, b4 = st.columns(4)
            b1.metric("Image Attributes (35%)", f"{breakdown.get('image', 0.0):.1f} / 35")
            b2.metric("Text Similarity (30%)", f"{breakdown.get('text', 0.0):.1f} / 30")
            b3.metric("Location Similarity (20%)", f"{breakdown.get('location', 0.0):.1f} / 20")
            b4.metric("Time Similarity (15%)", f"{breakdown.get('time', 0.0):.1f} / 15")

            st.info(f"**Match Explanation:** {match.get('reason') or 'No explanation generated.'}")

            eligible = score >= agent.SCORE_THRESHOLD
            btn_col, note_col = st.columns([1.2, 2.8], vertical_alignment="center")
            with btn_col:
                st.button(
                    "Start Verification",
                    key=f"start_verif_{match['id']}",
                    disabled=not eligible,
                    type="primary" if eligible else "secondary",
                    width="stretch",
                    on_click=_start_verification_callback,
                    args=(match["id"],),
                )
            with note_col:
                if not eligible:
                    st.caption("Ownership verification unlocks at 60.0% heuristic index or higher.")
                elif match.get("status") == "recovered":
                    st.caption("Claim approved by human reviewer and confirmed recovered by both parties.")


# ---------------------------------------------------------------------------
# 6. Location Tracker
# ---------------------------------------------------------------------------

def _render_campus_svg_map(selected_zone: str, zone_counts: dict[str, dict[str, int]]) -> str:
    edges_drawn: set[tuple[str, str]] = set()
    lines_svg: list[str] = []
    sel_x, sel_y = _CAMPUS_MAP_COORDS[selected_zone]

    for loc_b, (bx, by) in _CAMPUS_MAP_COORDS.items():
        if loc_b == selected_zone:
            continue
        pair = tuple(sorted((selected_zone, loc_b)))
        if pair in edges_drawn:
            continue
        edges_drawn.add(pair)
        dist = int(round(matching.get_zone_distance(selected_zone, loc_b)))
        mx, my = (sel_x + bx) / 2, (sel_y + by) / 2
        lines_svg.append(
            f'<line x1="{sel_x}" y1="{sel_y}" x2="{bx}" y2="{by}" '
            f'stroke="#CBD5E1" stroke-width="1.6" stroke-dasharray="5,4"/>'
            f'<rect x="{mx - 20}" y="{my - 9}" width="40" height="18" rx="6" fill="#FFFFFF" stroke="#E2E8F0"/>'
            f'<text x="{mx}" y="{my + 4}" text-anchor="middle" font-size="10" '
            f'font-family="Inter, sans-serif" fill="#475569" font-weight="600">{dist}m</text>'
        )

    nodes_svg: list[str] = []
    for loc, (x, y) in _CAMPUS_MAP_COORDS.items():
        is_sel = loc == selected_zone
        counts = zone_counts.get(loc, {"lost": 0, "found": 0})
        total_here = counts["lost"] + counts["found"]
        fill = COLORS["primary"] if is_sel else "#FFFFFF"
        stroke = COLORS["primary"] if is_sel else "#94A3B8"
        text_col = "#FFFFFF" if is_sel else COLORS["text_primary"]
        sub_col = "#DBEAFE" if is_sel else COLORS["text_muted"]
        nodes_svg.append(
            f"<g>"
            f'<rect x="{x - 62}" y="{y - 24}" width="124" height="48" rx="12" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            f'<text x="{x}" y="{y - 3}" text-anchor="middle" font-size="12" '
            f'font-family="Inter, sans-serif" font-weight="700" fill="{text_col}">{html.escape(loc)}</text>'
            f'<text x="{x}" y="{y + 14}" text-anchor="middle" font-size="10" '
            f'font-family="Inter, sans-serif" fill="{sub_col}">{total_here} report(s)</text>'
            f"</g>"
        )

    return (
        f'<svg role="img" aria-label="Campus zone proximity map centered on {html.escape(selected_zone)}" '
        f'viewBox="0 0 760 340" style="width:100%;height:auto;background:#F8FAFC;'
        'border:1px solid #E2E8F0;border-radius:12px;">'
        f"<title>Campus Lost and Found Zone Proximity Map</title>"
        f'{"".join(lines_svg)}{"".join(nodes_svg)}</svg>'
    )


def render_location_tracker_page() -> None:
    """Render accessible campus zone map, walking distances, and items per zone."""
    items = db.get_items_summary(limit=300)
    zone_counts: dict[str, dict[str, int]] = {loc: {"lost": 0, "found": 0} for loc in LOCATIONS}
    for it in items:
        loc = it.get("location")
        if loc in zone_counts and it.get("type") in ("lost", "found"):
            zone_counts[loc][it["type"]] += 1

    with st.container(border=True):
        h_l, h_r = st.columns([2, 1], vertical_alignment="center")
        with h_l:
            st.markdown("#### Campus Zone Map & Proximity Matrix")
            st.caption("Select a campus zone to inspect active reports and walking distances to nearby zones.")
        with h_r:
            selected_zone = st.selectbox("Selected Zone", LOCATIONS, key="tracker_selected_zone")

        st.markdown(_render_campus_svg_map(selected_zone, zone_counts), unsafe_allow_html=True)

    col_items, col_dist = st.columns([1.6, 1], gap="medium")
    with col_items:
        with st.container(border=True):
            st.markdown(f"#### Reports at {selected_zone}")
            zone_items = [it for it in items if it.get("location") == selected_zone]
            if not zone_items:
                render_empty_state(
                    "map-pin",
                    f"No reports at {selected_zone}",
                    "Items reported at this campus zone will appear here.",
                )
            else:
                for it in zone_items[:6]:
                    c_img, c_txt = st.columns([0.8, 3], vertical_alignment="center")
                    with c_img:
                        if it.get("image_path") and os.path.exists(it["image_path"]):
                            st.image(
                                it["image_path"],
                                caption=f"{it['type'].title()} item #{it['id']}",
                                width="stretch",
                            )
                        else:
                            st.caption("No photo")
                    with c_txt:
                        st.markdown(
                            f"{status_badge_html(it['type'])} {status_badge_html(it['status'])} "
                            f"**#{it['id']} {(it.get('category') or 'item').title()}**",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"{it.get('description') or '-'} · {it.get('timestamp') or '-'}")

    with col_dist:
        with st.container(border=True):
            st.markdown(f"#### Distances from {selected_zone}")
            dist_rows = sorted(
                [
                    {
                        "Zone": other,
                        "Distance (m)": int(round(matching.get_zone_distance(selected_zone, other))),
                        "Lost": zone_counts[other]["lost"],
                        "Found": zone_counts[other]["found"],
                    }
                    for other in LOCATIONS
                    if other != selected_zone
                ],
                key=lambda r: r["Distance (m)"],
            )
            st.dataframe(dist_rows, width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# 7. Ownership Verification, Human Review & Dual-Party Recovery Confirmation
# ---------------------------------------------------------------------------

def _render_verification_stepper(active_step: int) -> None:
    steps = [
        ("1. Match Selected", 1),
        ("2. AI Questions", 2),
        ("3. Human Review", 3),
        ("4. Dual Handover", 4),
        ("5. Recovered", 5),
    ]
    cols = st.columns(5)
    for col, (label, step_num) in zip(cols, steps):
        is_done = step_num < active_step
        is_curr = step_num == active_step
        bg = COLORS["primary"] if is_curr else (COLORS["success_soft"] if is_done else "#F1F5F9")
        fg = "#FFFFFF" if is_curr else (COLORS["success"] if is_done else COLORS["text_muted"])
        border = COLORS["primary"] if is_curr else (COLORS["success"] if is_done else COLORS["border"])
        with col:
            st.markdown(
                f'<div role="status" aria-label="{label}" '
                f'style="background:{bg};color:{fg};border:1px solid {border};border-radius:10px;'
                f'padding:8px 8px;text-align:center;font-size:12px;font-weight:600;">{label}</div>',
                unsafe_allow_html=True,
            )


def render_verification_page() -> None:
    """Render 13-step ownership verification, human review, and dual-party handover confirmation."""
    profile = get_user_profile()
    eligible_matches = [
        m for m in db.get_matches() if float(m.get("score") or 0.0) >= agent.SCORE_THRESHOLD
    ]
    if not eligible_matches:
        render_empty_state(
            "shield-check",
            "No matches ready for verification",
            "A match must score at least 60.0% heuristic similarity before ownership verification begins.",
            cta_label="View AI Matches",
            target_page="AI Matches",
        )
        return

    match_ids = [m["id"] for m in eligible_matches]
    default_id = st.session_state.get("active_match_id")
    default_idx = match_ids.index(default_id) if default_id in match_ids else 0

    def _format_match_option(mid: int) -> str:
        m = next(x for x in eligible_matches if x["id"] == mid)
        lost = db.get_item(m["lost_id"]) or {}
        found = db.get_item(m["found_id"]) or {}
        return (
            f"Match #{mid}: {(lost.get('category') or 'item').title()} ↔ "
            f"{(found.get('category') or 'item').title()} "
            f"({float(m.get('score') or 0.0):.1f}% | {m.get('status', 'pending')})"
        )

    selected_match_id = st.selectbox(
        "Select Match to Verify",
        options=match_ids,
        index=default_idx,
        format_func=_format_match_option,
    )
    st.session_state["active_match_id"] = selected_match_id

    match = db.get_match(selected_match_id)
    if match is None:
        st.error("Selected match not found.")
        return

    lost_item = db.get_item(match["lost_id"]) or {}
    found_item = db.get_item(match["found_id"]) or {}
    with st.spinner("Preparing ownership verification questions..."):
        questions = agent.get_questions_for_match(selected_match_id)

    verification = db.get_verification_by_match(selected_match_id) or {}
    recovery_req = db.get_recovery_request_by_match(selected_match_id)
    attempts = int(verification.get("attempts") or 0)
    verdict = (verification.get("verdict") or "pending").lower()
    confidence = verification.get("confidence")
    ai_rec = verification.get("ai_recommendation")

    rec_status = (recovery_req or {}).get("status", "")
    is_recovered = rec_status == "recovered" or match.get("status") == "recovered"
    is_awaiting_handover = rec_status == "awaiting_handover"
    is_rejected = rec_status == "rejected" or verdict == "rejected"
    is_pending_review = (attempts > 0 and not is_awaiting_handover and not is_recovered and not is_rejected)

    active_step = (
        5 if is_recovered
        else (4 if is_awaiting_handover else (3 if is_pending_review or is_rejected else 2))
    )
    _render_verification_stepper(active_step)
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Heuristic Match Score", f"{float(match.get('score') or 0.0):.1f}%")
        c2.metric("Attempts Used", f"{attempts} / {agent.MAX_VERIFICATION_ATTEMPTS}")
        c3.metric(
            "AI Advisory Score",
            f"{float(confidence) * 100:.1f}%" if confidence is not None else "Pending",
        )
        c4.metric("Workflow Status", (rec_status or match.get("status") or verdict).replace("_", " ").upper())

        col_l, col_f = st.columns(2)
        with col_l:
            st.markdown(
                f"**Lost Item #{match['lost_id']}:** "
                f"{lost_item.get('category') or 'item'} — {lost_item.get('location') or '-'}"
            )
        with col_f:
            st.markdown(
                f"**Found Item #{match['found_id']}:** "
                f"{found_item.get('category') or 'item'} — {found_item.get('location') or '-'}"
            )

    last_result = st.session_state.get(f"verif_result_{selected_match_id}")

    # Stage 5: Recovered
    if is_recovered:
        st.success(
            f"Recovery complete for Match #{selected_match_id}! Human review approved the claim, "
            "the finder confirmed handover, and the owner confirmed receipt."
        )
    # Rejected
    elif is_rejected:
        st.error(
            f"This claim was rejected during human review. Notes: "
            f"{(recovery_req or {}).get('review_notes') or 'Insufficient ownership evidence.'}"
        )
    # Stage 4: Dual-Party Handover Confirmation
    elif is_awaiting_handover and recovery_req is not None:
        finder_ok = int(recovery_req.get("finder_confirmed") or 0) == 1
        owner_ok = int(recovery_req.get("owner_confirmed") or 0) == 1
        st.info(
            f"**Human Review Approved — Recovery Request #{recovery_req['id']} Active**\n\n"
            f"- **Pickup Location:** {recovery_req.get('pickup_location') or agent.SUGGESTED_PICKUP_LOCATION}\n"
            f"- **Suggested Slot:** {recovery_req.get('pickup_slot') or agent.tomorrow_pickup_slot()}\n"
            f"- **Finder Confirmation:** {'Confirmed' if finder_ok else 'Awaiting finder'}\n"
            f"- **Owner Confirmation:** {'Confirmed' if owner_ok else 'Awaiting owner'}"
        )

        st.markdown('<section aria-label="Dual party handover confirmation">', unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("##### Dual-Party Recovery Confirmation")
            st.caption(
                "Both the Finder and the Owner must confirm handover/receipt before the item is marked Recovered. "
                f"Active signed-in email (`Settings`): `{profile['email']}`"
            )
            h1, h2 = st.columns(2)
            with h1:
                st.caption(f"Expected Finder email: `{security.mask_email(found_item.get('contact_email'))}`")
                if st.button(
                    "Confirm Finder Handover" if not finder_ok else "Finder Handover Confirmed ✓",
                    key=f"btn_finder_confirm_{selected_match_id}",
                    disabled=finder_ok,
                    type="primary" if not finder_ok else "secondary",
                    width="stretch",
                ):
                    res = agent.run_agent_safe(
                        selected_match_id,
                        "FINDER_CONFIRMED",
                        actor_email=profile["email"],
                        actor_role=profile["role"],
                    )
                    if res.get("ok"):
                        st.toast("Finder handover recorded!", icon="✅")
                        st.rerun()
                    else:
                        st.error(res.get("error"))
                        st.toast(res.get("error"), icon="⚠️")
            with h2:
                st.caption(f"Expected Owner email: `{security.mask_email(lost_item.get('contact_email'))}`")
                if st.button(
                    "Confirm Owner Receipt" if not owner_ok else "Owner Receipt Confirmed ✓",
                    key=f"btn_owner_confirm_{selected_match_id}",
                    disabled=owner_ok,
                    type="primary" if not owner_ok else "secondary",
                    width="stretch",
                ):
                    res = agent.run_agent_safe(
                        selected_match_id,
                        "OWNER_CONFIRMED",
                        actor_email=profile["email"],
                        actor_role=profile["role"],
                    )
                    if res.get("ok"):
                        st.toast("Owner receipt recorded!", icon="✅")
                        st.rerun()
                    else:
                        st.error(res.get("error"))
                        st.toast(res.get("error"), icon="⚠️")
        st.markdown("</section>", unsafe_allow_html=True)
    else:
        # Stage 2: Claimant Question Submission (up to 2 attempts)
        if attempts < agent.MAX_VERIFICATION_ATTEMPTS:
            with st.container(border=True):
                st.markdown("##### Claimant Ownership Questions")
                st.caption(
                    "Answer all 3 questions accurately. Your answers are evaluated as advisory evidence "
                    "and forwarded for authorized human review — AI never auto-approves claims."
                )
                with st.form(f"verification_form_{selected_match_id}"):
                    answer_inputs: list[str] = []
                    for idx, question in enumerate(questions[:3]):
                        st.markdown(f"**Question {idx + 1}:** {question}")
                        ans = st.text_input(
                            f"Answer {idx + 1}",
                            key=f"verif_ans_{selected_match_id}_{idx}",
                            placeholder="Enter specific details only the owner would know...",
                        )
                        answer_inputs.append(ans)

                    submitted = st.form_submit_button(
                        "Submit Answers for Human Review",
                        type="primary",
                        width="stretch",
                    )

                if submitted:
                    with st.spinner("Scoring answers as advisory evidence and queuing human review..."):
                        res = agent.run_agent_safe(
                            selected_match_id,
                            "ANSWERS_EVALUATED",
                            answers=[a.strip() for a in answer_inputs],
                            actor_email=profile["email"],
                        )
                    if not res.get("ok"):
                        st.error(res.get("error"))
                        st.toast(res.get("error"), icon="⚠️")
                    else:
                        st.session_state[f"verif_result_{selected_match_id}"] = res
                        st.toast("Evidence submitted for human review.", icon="✅")
                        st.rerun()
        else:
            st.warning(
                f"Maximum claimant attempts ({agent.MAX_VERIFICATION_ATTEMPTS}) reached. "
                "Awaiting human reviewer decision."
            )

        # Stage 3: Human Review Decision Panel (only authorized Reviewer/Admin/Investigator)
        if verification.get("answers_json"):
            st.markdown('<section aria-label="Human review panel">', unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("##### Human Review & Recovery Initiation")
                st.caption(
                    f"AI Advisory Recommendation: `{ai_rec or 'needs_review'}` "
                    f"(Confidence: {float(confidence or 0.0) * 100:.1f}% — advisory only)."
                )
                submitted_answers = json.loads(verification["answers_json"]) if isinstance(verification["answers_json"], str) else verification["answers_json"]
                is_reviewer = profile["role"].strip().lower() in ("reviewer", "admin", "campus investigator")
                if not is_reviewer:
                    st.info(
                        f"Signed-in role `{profile['role']}` cannot approve or reject claims. "
                        "Switch to `Campus Investigator`, `Reviewer`, or `Admin` in **Settings** to review."
                    )
                else:
                    with st.expander("Reviewer Evidence Inspection (Authorized Reviewers Only)", expanded=True):
                        for i, q in enumerate(questions[:3]):
                            ans_txt = submitted_answers[i] if i < len(submitted_answers) else "-"
                            st.markdown(f"- **Q{i + 1}:** {q}  \n  *Claimant answer:* `{ans_txt}`")
                        if found_item.get("hidden_detail"):
                            st.markdown(f"- **Found Item Secret Reference:** `{found_item['hidden_detail']}`")

                    with st.form(f"human_review_form_{selected_match_id}"):
                        r_loc = st.text_input("Pickup Location", value=agent.SUGGESTED_PICKUP_LOCATION)
                        r_slot = st.text_input("Suggested Pickup Slot", value=agent.tomorrow_pickup_slot())
                        r_notes = st.text_area("Reviewer Notes", placeholder="Document why claim is approved or rejected...")
                        c_app, c_rej = st.columns(2)
                        with c_app:
                            approve_btn = st.form_submit_button("Approve & Initiate Recovery", type="primary", width="stretch")
                        with c_rej:
                            reject_btn = st.form_submit_button("Reject Claim", width="stretch")

                    if approve_btn or reject_btn:
                        decision = "approved" if approve_btn else "rejected"
                        res = agent.run_agent_safe(
                            selected_match_id,
                            "HUMAN_REVIEWED",
                            decision=decision,
                            actor_email=profile["email"],
                            actor_role=profile["role"],
                            review_notes=r_notes,
                            pickup_location=r_loc,
                            pickup_slot=r_slot,
                        )
                        if res.get("ok"):
                            st.toast(f"Claim {decision} by human reviewer.", icon="✅")
                            st.rerun()
                        else:
                            st.error(res.get("error"))
                            st.toast(res.get("error"), icon="⚠️")
            st.markdown("</section>", unsafe_allow_html=True)

    if last_result and last_result.get("per_question_verdict"):
        with st.expander("AI Advisory Evaluation Breakdown", expanded=False):
            for idx, item in enumerate(last_result["per_question_verdict"], start=1):
                if isinstance(item, dict):
                    v_label = item.get("verdict", "-")
                    note = item.get("note", "")
                    st.markdown(f"- **Q{idx}:** `{v_label}` — {note}")


# ---------------------------------------------------------------------------
# 8. Notifications (Role-Scoped & Accessible)
# ---------------------------------------------------------------------------

def render_notifications_page() -> None:
    """Render accessible, role-scoped inbox-style notification center."""
    profile = get_user_profile()
    notifications = services.get_visible_notifications(
        viewer_role=profile["role"],
        viewer_email=profile["email"],
    )
    if not notifications:
        render_empty_state(
            "bell",
            "Your inbox is empty",
            "Notifications addressed to your active account (or all accounts for Reviewers) appear here.",
            cta_label="View AI Matches",
            target_page="AI Matches",
        )
        return

    read_ids: set[int] = st.session_state.setdefault("read_notification_ids", set())
    unread = sum(1 for n in notifications if n["id"] not in read_ids)

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([2, 1.5, 1, 1], vertical_alignment="center")
        with c1:
            search_txt = st.text_input("Search Notifications", placeholder="Filter by subject, recipient, message...")
        with c2:
            recipients = sorted({n["to_email"] for n in notifications if n.get("to_email")})
            selected_recipient = st.selectbox("Recipient", ["All recipients", *recipients])
        with c3:
            st.metric("Unread", unread)
        with c4:
            if st.button("Mark all read", width="stretch", disabled=unread == 0):
                st.session_state["read_notification_ids"] = {n["id"] for n in notifications}
                st.toast("All notifications marked as read.", icon="✅")
                st.rerun()

    q = search_txt.strip().lower()
    filtered = [
        n
        for n in notifications
        if (selected_recipient == "All recipients" or n.get("to_email") == selected_recipient)
        and (
            not q
            or q in (n.get("subject") or "").lower()
            or q in (n.get("body") or "").lower()
            or q in (n.get("to_email") or "").lower()
        )
    ]

    st.markdown(
        f'<div role="status" aria-live="polite" style="font-size:12px;color:{COLORS["text_muted"]};margin-bottom:8px;">'
        f"Showing {len(filtered)} notification(s) (newest first) · Signed in as {html.escape(profile['role'])}</div>",
        unsafe_allow_html=True,
    )
    if not filtered:
        render_empty_state("bell", "No matching notifications", "Try clearing your notification search filter.")
        return

    for notif in filtered:
        is_unread = notif["id"] not in read_ids
        with st.container(border=True):
            hdr_l, hdr_r = st.columns([3, 1], vertical_alignment="center")
            with hdr_l:
                badge = (
                    f'<span class="lfd-badge" style="background:{COLORS["primary_soft"]};color:{COLORS["primary"]};">● NEW</span> '
                    if is_unread
                    else ""
                )
                st.markdown(f"#### {badge} {html.escape(notif['subject'])}", unsafe_allow_html=True)
                st.markdown(f"**To:** `{notif['to_email']}`")
            with hdr_r:
                st.caption(f"🕒 {notif['created_at']}")
            st.divider()
            st.text(notif["body"])


# ---------------------------------------------------------------------------
# 9. Recovery History (Recovery Requests + Agent Execution Timeline)
# ---------------------------------------------------------------------------

def render_recovery_history_page() -> None:
    """Render recovery requests table, review history, and vertical agent timeline."""
    matches = db.get_matches()
    verifications = db.get_verifications()
    recovery_requests = db.get_recovery_requests()
    all_logs = db.get_agent_logs()

    recovered_count = sum(1 for r in recovery_requests if r.get("status") == "recovered")
    awaiting_count = sum(1 for r in recovery_requests if r.get("status") == "awaiting_handover")
    pending_rev_count = sum(1 for r in recovery_requests if r.get("status") == "pending_review")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Recovered Cases", recovered_count)
    m2.metric("Awaiting Handover", awaiting_count)
    m3.metric("Pending Human Review", pending_rev_count)
    m4.metric("Agent Steps Logged", len(all_logs))

    tab_history, tab_timeline = st.tabs(["Recovery & Case History", "Agent Execution Timeline"])

    with tab_history:
        if not recovery_requests and not [m for m in matches if m.get("status") in ("recovered", "review")]:
            render_empty_state(
                "history",
                "No recovery history yet",
                "Submitted verification evidence, human reviews, and dual-confirmed recoveries appear here.",
                cta_label="Go to Ownership Verification",
                target_page="Ownership Verification",
            )
        else:
            verif_by_match = {v["match_id"]: v for v in verifications}
            req_by_match = {r["match_id"]: r for r in recovery_requests}
            rows = []
            for m in matches:
                req = req_by_match.get(m["id"])
                if not req and m.get("status") not in ("recovered", "review"):
                    continue
                lost = db.get_item(m["lost_id"]) or {}
                found = db.get_item(m["found_id"]) or {}
                v = verif_by_match.get(m["id"]) or {}
                conf = v.get("confidence")
                rows.append(
                    {
                        "Match ID": m["id"],
                        "Item": (lost.get("category") or found.get("category") or "item").title(),
                        "Location": found.get("location") or "-",
                        "Heuristic %": round(float(m.get("score") or 0.0), 1),
                        "AI Advisory": f"{float(conf) * 100:.0f}%" if conf is not None else "-",
                        "Human Review": ((req or {}).get("review_status") or "-").replace("_", " ").upper(),
                        "Finder Confirmed": "Yes" if int((req or {}).get("finder_confirmed") or 0) == 1 else "No",
                        "Owner Confirmed": "Yes" if int((req or {}).get("owner_confirmed") or 0) == 1 else "No",
                        "Status": ((req or {}).get("status") or m.get("status") or "-").replace("_", " ").upper(),
                    }
                )
            st.dataframe(rows, width="stretch", hide_index=True)

    with tab_timeline:
        if not matches and not all_logs:
            render_empty_state(
                "clock",
                "No agent logs recorded",
                "Submit an item or verify a match to trace every autonomous agent decision.",
            )
            return

        matches_with_logs = {log["match_id"] for log in all_logs if log.get("match_id") is not None}
        ordered_matches = sorted(
            matches,
            key=lambda m: (m["id"] in matches_with_logs, m["id"]),
            reverse=True,
        )
        match_options: list[int | str] = [m["id"] for m in ordered_matches]
        if any(log.get("match_id") is None for log in all_logs):
            match_options.append("INTAKE")

        def _format_timeline_option(opt: int | str) -> str:
            if opt == "INTAKE":
                return "Global Intake & Search Logs"
            m = next(x for x in matches if x["id"] == opt)
            lost = db.get_item(m["lost_id"]) or {}
            found = db.get_item(m["found_id"]) or {}
            return (
                f"Match #{opt}: {(lost.get('category') or 'item').title()} ↔ "
                f"{(found.get('category') or 'item').title()} "
                f"({float(m.get('score') or 0.0):.1f}% | {m.get('status', 'pending')})"
            )

        selected_opt = st.selectbox(
            "Select Match Timeline",
            options=match_options,
            format_func=_format_timeline_option,
        )

        logs = (
            [log for log in all_logs if log.get("match_id") is None]
            if selected_opt == "INTAKE"
            else db.get_agent_logs(match_id=int(selected_opt))
        )
        if not logs:
            st.info(
                f"No verification steps logged yet for Match #{selected_opt}. "
                "Start verification on the AI Matches page to trace agent steps."
            )
            return

        timeline_html = ['<div style="border-left: 3px solid #CBD5E0; margin-left: 12px; padding-left: 20px;">']
        for log in logs:
            step = log.get("step", "STEP")
            status = log.get("status", "pending")
            detail = html.escape(str(log.get("detail") or ""))
            ts = html.escape(str(log.get("created_at") or ""))
            icon_name = _STEP_ICONS.get(step, "sparkles")
            norm = (status or "").strip().lower()
            if norm in ("completed", "passed"):
                accent, badge_bg = COLORS["success"], COLORS["success_soft"]
            elif norm in ("review", "error", "blocked"):
                accent, badge_bg = COLORS["danger"], COLORS["danger_soft"]
            else:
                accent, badge_bg = COLORS["warning"], COLORS["warning_soft"]

            timeline_html.append(
                f"""
                <div style="position:relative;margin-bottom:16px;padding:13px 16px;
                            border:1px solid {COLORS['border']};border-left:4px solid {accent};
                            border-radius:10px;background-color:#FFFFFF;">
                  <div style="display:flex;justify-content:space-between;align-items:center;
                              flex-wrap:wrap;gap:8px;margin-bottom:6px;">
                    <span style="font-weight:700;font-size:14px;color:{COLORS['text_primary']};
                                 display:inline-flex;align-items:center;gap:7px;">
                      {lucide_svg(icon_name, 16, accent)} {html.escape(step)}
                    </span>
                    <span class="lfd-badge" style="background:{badge_bg};color:{accent};border:1px solid {accent}33;">
                      {html.escape(status.upper())}
                    </span>
                  </div>
                  <div style="color:{COLORS['text_secondary']};font-size:13px;margin-bottom:6px;">{detail}</div>
                  <div style="color:{COLORS['text_muted']};font-size:11px;">🕒 {ts}</div>
                </div>
                """
            )
        timeline_html.append("</div>")
        st.markdown("\n".join(timeline_html), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 10. Settings
# ---------------------------------------------------------------------------

def render_settings_page() -> None:
    """Render user profile/role switcher, AI status, and confirmed destructive actions."""
    profile = get_user_profile()

    c_left, c_right = st.columns(2, gap="medium")
    with c_left:
        with st.container(border=True):
            st.markdown("#### User Profile & Active Role")
            with st.form("profile_settings_form"):
                name = st.text_input("Display Name", value=profile["name"])
                email = st.text_input("Email Address", value=profile["email"])
                role_idx = USER_ROLES.index(profile["role"]) if profile["role"] in USER_ROLES else 0
                role = st.selectbox("Active Role", options=USER_ROLES, index=role_idx)
                if st.form_submit_button("Save Profile", type="primary", width="stretch"):
                    try:
                        clean_email = security.validate_email(email)
                        clean_name = security.sanitize_text(name, max_length=80) or "Alex Mercer"
                    except security.ValidationError as exc:
                        st.error(str(exc))
                        st.toast(str(exc), icon="⚠️")
                    else:
                        st.session_state["user_profile"] = {
                            "name": clean_name,
                            "email": clean_email,
                            "role": role,
                        }
                        st.toast("Profile updated.", icon="✅")
                        st.rerun()

    with c_right:
        with st.container(border=True):
            st.markdown("#### AI & Matching Engine")
            api_configured = ai_utils.is_gemini_configured()
            mode_badge = (
                f'<span class="lfd-badge" style="background:{COLORS["success_soft"]};color:{COLORS["success"]};">✓ Gemini API Connected</span>'
                if api_configured
                else f'<span class="lfd-badge" style="background:{COLORS["warning_soft"]};color:{COLORS["warning"]};">! Local Deterministic Fallback</span>'
            )
            st.markdown(f"**Model Mode:** {mode_badge}", unsafe_allow_html=True)
            st.markdown(
                f"- **Heuristic Match Threshold:** `{agent.SCORE_THRESHOLD:.0f}%`\n"
                f"- **Human Review Required:** `Yes (AI is advisory only)`\n"
                f"- **Dual Handover Confirmation:** `Finder + Owner required`\n"
                f"- **Scoring Weights:** `35% Image · 30% Text · 20% Location · 15% Time`"
            )

    with st.container(border=True):
        st.markdown("#### Data Management & Demo Environment")
        st.caption("Destructive database actions require confirmation before executing.")
        d1, d2 = st.columns(2)
        with d1:
            if st.button("Load Demo Data (12 Items)", type="primary", width="stretch"):
                confirm_load_demo_dialog()
        with d2:
            if st.button("Reset Database", width="stretch"):
                confirm_reset_db_dialog()


# ---------------------------------------------------------------------------
# Entrypoint & Router
# ---------------------------------------------------------------------------

def main() -> None:
    """Configure accessible Streamlit SaaS layout, initialize SQLite DB, and route pages."""
    st.set_page_config(
        page_title="Lost & Found Detective",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    db.init_db()
    inject_saas_css(NAV_ITEMS)

    current_page = resolve_route(st.session_state.get("nav_page", "Dashboard"))
    st.session_state["nav_page"] = current_page

    render_sidebar(current_page)
    render_topbar(current_page, unread_count=_unread_notifications_count())

    st.markdown('<main role="main">', unsafe_allow_html=True)
    if current_page == "Dashboard":
        render_dashboard_page()
    elif current_page == "Report Lost Item":
        render_report_item_page("lost")
    elif current_page == "Report Found Item":
        render_report_item_page("found")
    elif current_page == "All Reports":
        render_all_reports_page()
    elif current_page == "AI Matches":
        render_matches_page()
    elif current_page == "Location Tracker":
        render_location_tracker_page()
    elif current_page == "Ownership Verification":
        render_verification_page()
    elif current_page == "Notifications":
        render_notifications_page()
    elif current_page == "Recovery History":
        render_recovery_history_page()
    elif current_page == "Settings":
        render_settings_page()
    st.markdown("</main>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
