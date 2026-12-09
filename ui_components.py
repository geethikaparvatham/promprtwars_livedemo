"""Reusable SaaS UI components for Lost & Found Detective."""

from __future__ import annotations

import html
import os
from typing import Any

import streamlit as st

import db
import seed_data
from ui_theme import COLORS, lucide_svg

NAV_ITEMS: list[tuple[str, str]] = [
    ("Dashboard", "layout-dashboard"),
    ("Report Lost Item", "search-x"),
    ("Report Found Item", "package-check"),
    ("All Reports", "layers"),
    ("AI Matches", "sparkles"),
    ("Location Tracker", "map-pin"),
    ("Ownership Verification", "shield-check"),
    ("Notifications", "bell"),
    ("Recovery History", "history"),
    ("Settings", "settings"),
]

ROUTE_ALIASES: dict[str, str] = {
    "Report Item": "Report Lost Item",
    "Matches": "AI Matches",
    "Verification": "Ownership Verification",
    "Agent Timeline": "Recovery History",
}


def resolve_route(page_name: str | None) -> str:
    """Resolve current or legacy route name to a valid sidebar page."""
    if not page_name:
        return "Dashboard"
    resolved = ROUTE_ALIASES.get(page_name, page_name)
    valid = {name for name, _ in NAV_ITEMS}
    return resolved if resolved in valid else "Dashboard"


def navigate_to(page_name: str, **extra_state: Any) -> None:
    """Set destination route and optional session state values."""
    st.session_state["nav_page"] = resolve_route(page_name)
    for k, v in extra_state.items():
        st.session_state[k] = v


USER_ROLES = [
    "Campus Investigator",
    "Reviewer",
    "Admin",
    "Owner / Claimant",
    "Finder",
    "User",
]


def get_user_profile() -> dict[str, str]:
    """Return active user profile stored in session state."""
    if "user_profile" not in st.session_state:
        st.session_state["user_profile"] = {
            "name": "Alex Mercer",
            "email": "alex.mercer@campus.edu",
            "role": "Campus Investigator",
        }
    return st.session_state["user_profile"]


def clear_transient_session_state() -> None:
    """Clear per-match verification cache and active filters."""
    for key in list(st.session_state.keys()):
        if key.startswith("verif_result_") or key in ("active_match_id", "read_notification_ids"):
            del st.session_state[key]


@st.dialog("Load Demo Dataset?")
def confirm_load_demo_dialog() -> None:
    """Confirmation modal before resetting DB and inserting 12 demo items."""
    st.write(
        "This will replace current database records with **12 curated demo items** "
        "(6 lost, 6 found, 3 matching pairs) and generate placeholder photos in `uploads/`."
    )
    col_cancel, col_ok = st.columns(2)
    with col_cancel:
        if st.button("Cancel", width="stretch"):
            st.rerun()
    with col_ok:
        if st.button("Confirm & Load Demo", type="primary", width="stretch"):
            with st.spinner("Seeding demo dataset..."):
                summary = seed_data.load_demo_data()
                clear_transient_session_state()
            st.toast(
                f"Loaded {summary['items']} demo items and {summary['matches']} matches.",
                icon="✅",
            )
            st.rerun()


@st.dialog("Reset Entire Database?")
def confirm_reset_db_dialog() -> None:
    """Confirmation modal before wiping all SQLite tables."""
    st.warning(
        "This permanently deletes all reported items, AI matches, verification attempts, "
        "notifications, and agent history logs. This action cannot be undone."
    )
    col_cancel, col_ok = st.columns(2)
    with col_cancel:
        if st.button("Cancel", width="stretch"):
            st.rerun()
    with col_ok:
        if st.button("Yes, Reset Database", type="primary", width="stretch"):
            db.reset_db()
            clear_transient_session_state()
            st.toast("Database cleared.", icon="🗑️")
            st.rerun()


def render_sidebar(current_page: str) -> None:
    """Render fixed dark-navy SaaS sidebar with brand, nav, and profile card."""
    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:11px;padding:6px 4px 18px 4px;
                        border-bottom:1px solid #1E293B;margin-bottom:14px;">
              <div style="width:38px;height:38px;border-radius:10px;background:{COLORS['primary']};
                          display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                {lucide_svg("sparkles", 20, "#FFFFFF")}
              </div>
              <div style="min-width:0;">
                <div style="font-size:14px;font-weight:700;color:#FFFFFF;line-height:1.2;
                            white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                  Lost &amp; Found Detective
                </div>
                <div style="font-size:11px;color:{COLORS['sidebar_muted']};margin-top:2px;">
                  AI Recovery Platform
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div style="font-size:11px;font-weight:600;text-transform:uppercase;'
            f'letter-spacing:0.06em;color:{COLORS["sidebar_muted"]};padding:0 6px 6px 6px;">'
            f"Workspace</div>",
            unsafe_allow_html=True,
        )

        # Marker used by CSS nth-of-type selector to render Lucide icons inside each nav button
        st.markdown('<nav aria-label="Primary navigation" class="lfd-nav-marker"></nav>', unsafe_allow_html=True)
        with st.container():
            for page_name, _ in NAV_ITEMS:
                is_active = page_name == current_page
                st.button(
                    page_name,
                    key=f"sidebar_nav_{page_name}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                    on_click=navigate_to,
                    args=(page_name,),
                )

        st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)
        profile = get_user_profile()
        initials = "".join(part[0].upper() for part in profile["name"].split()[:2]) or "LD"
        st.markdown(
            f"""
            <div style="background:{COLORS['sidebar_surface']};border:1px solid #334155;
                        border-radius:12px;padding:11px 12px;margin-top:10px;">
              <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:34px;height:34px;border-radius:999px;background:{COLORS['primary']};
                            color:#FFFFFF;font-weight:700;font-size:13px;display:flex;
                            align-items:center;justify-content:center;flex-shrink:0;">
                  {html.escape(initials)}
                </div>
                <div style="min-width:0;flex:1;">
                  <div style="font-size:13px;font-weight:600;color:#FFFFFF;
                              white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {html.escape(profile["name"])}
                  </div>
                  <div style="font-size:11px;color:{COLORS['sidebar_muted']};
                              white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                    {html.escape(profile["role"])}
                  </div>
                </div>
                <span style="width:8px;height:8px;border-radius:999px;background:#22C55E;flex-shrink:0;"
                      title="Active"></span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _submit_topbar_search() -> None:
    query = (st.session_state.get("topbar_search_input") or "").strip()
    if query:
        navigate_to("All Reports", reports_search_query=query)


def _on_mobile_nav_change() -> None:
    chosen = st.session_state.get("mobile_nav_select")
    if chosen:
        navigate_to(chosen)


def render_topbar(current_page: str, unread_count: int) -> None:
    """Render SaaS top bar with breadcrumb, search, notifications, profile menu, and mobile nav."""
    profile = get_user_profile()
    initials = "".join(part[0].upper() for part in profile["name"].split()[:2]) or "LD"

    # Responsive mobile quick-nav (shown on tablet/mobile via CSS)
    st.markdown('<div class="lfd-mobile-nav">', unsafe_allow_html=True)
    mobile_options = [name for name, _ in NAV_ITEMS]
    st.session_state["mobile_nav_select"] = current_page
    st.selectbox(
        "Navigate",
        options=mobile_options,
        key="mobile_nav_select",
        label_visibility="collapsed",
        on_change=_on_mobile_nav_change,
    )
    st.markdown("</div>", unsafe_allow_html=True)

    with st.container(border=True):
        col_title, col_search, col_bell, col_profile = st.columns([2.6, 2.2, 0.9, 1.3], vertical_alignment="center")
        with col_title:
            st.markdown(
                f"""
                <header role="banner">
                  <div class="lfd-breadcrumb">Lost &amp; Found Detective &nbsp;/&nbsp; {html.escape(current_page)}</div>
                  <h1 class="lfd-page-title">{html.escape(current_page)}</h1>
                </header>
                """,
                unsafe_allow_html=True,
            )
        with col_search:
            st.text_input(
                "Search reports by keyword, brand, or location",
                key="topbar_search_input",
                placeholder="Search items, brands, locations...",
                label_visibility="collapsed",
                on_change=_submit_topbar_search,
            )
        with col_bell:
            bell_label = f"🔔 {unread_count}" if unread_count > 0 else "🔔 0"
            st.button(
                bell_label,
                key="topbar_bell_btn",
                help=f"Open Notifications ({unread_count} unread)",
                width="stretch",
                on_click=navigate_to,
                args=("Notifications",),
            )
            st.markdown(
                f'<span class="lfd-sr-only" role="status" aria-live="polite">'
                f"{unread_count} unread notifications</span>",
                unsafe_allow_html=True,
            )
        with col_profile:
            with st.popover(f"{initials} · Account", width="stretch"):
                st.markdown(f"**{profile['name']}**")
                st.caption(f"{profile['role']} · {profile['email']}")
                st.divider()
                if st.button("Open Settings", key="popover_settings", width="stretch"):
                    navigate_to("Settings")
                    st.rerun()
                if st.button("View Notifications", key="popover_notifs", width="stretch"):
                    navigate_to("Notifications")
                    st.rerun()
                if st.button("Recovery History", key="popover_history", width="stretch"):
                    navigate_to("Recovery History")
                    st.rerun()


def render_kpi_card(
    label: str,
    value: str | int,
    description: str,
    icon_name: str,
    accent_color: str,
    accent_bg: str,
    trend_text: str | None = None,
) -> None:
    """Render a white SaaS KPI stat card with Lucide icon and optional real trend pill."""
    trend_html = ""
    if trend_text:
        trend_html = (
            f'<span class="lfd-badge" style="background:{accent_bg};color:{accent_color};">'
            f"{html.escape(trend_text)}</span>"
        )

    st.markdown(
        f"""
        <div class="lfd-kpi-card">
          <div class="lfd-kpi-header">
            <span class="lfd-kpi-label">{html.escape(label)}</span>
            <div class="lfd-kpi-icon" style="background:{accent_bg};">
              {lucide_svg(icon_name, 19, accent_color)}
            </div>
          </div>
          <div class="lfd-kpi-value">{html.escape(str(value))}</div>
          <div class="lfd-kpi-meta">
            <span>{html.escape(description)}</span>
            {trend_html}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge_html(status: str) -> str:
    """Return an accessible status pill badge pairing text, symbol, and color."""
    norm = (status or "open").strip().lower()
    palette = {
        "open": (COLORS["primary"], COLORS["primary_soft"], "●"),
        "matched": (COLORS["ai_purple"], COLORS["ai_purple_soft"], "✦"),
        "pending": (COLORS["warning"], COLORS["warning_soft"], "⧖"),
        "pending_review": (COLORS["warning"], COLORS["warning_soft"], "⧖"),
        "awaiting_handover": (COLORS["primary"], COLORS["primary_soft"], "⇄"),
        "approved": (COLORS["success"], COLORS["success_soft"], "✓"),
        "recovered": (COLORS["success"], COLORS["success_soft"], "✓"),
        "passed": (COLORS["success"], COLORS["success_soft"], "✓"),
        "pass": (COLORS["success"], COLORS["success_soft"], "✓"),
        "completed": (COLORS["success"], COLORS["success_soft"], "✓"),
        "review": (COLORS["danger"], COLORS["danger_soft"], "⚠"),
        "rejected": (COLORS["danger"], COLORS["danger_soft"], "✕"),
        "fail": (COLORS["danger"], COLORS["danger_soft"], "✕"),
        "failed": (COLORS["warning"], COLORS["warning_soft"], "!"),
        "lost": ("#DC2626", "#FEF2F2", "⚑"),
        "found": ("#0D9488", "#F0FDFA", "◆"),
    }
    fg, bg, symbol = palette.get(norm, (COLORS["text_secondary"], "#F1F5F9", "•"))
    label_text = norm.replace("_", " ").upper()
    return (
        f'<span class="lfd-badge" role="status" aria-label="Status: {html.escape(label_text)}" '
        f'style="background:{bg};color:{fg};border:1px solid {fg}33;">'
        f'<span aria-hidden="true">{symbol}</span> {html.escape(label_text)}</span>'
    )


def render_empty_state(
    icon_name: str,
    title: str,
    description: str,
    cta_label: str | None = None,
    target_page: str | None = None,
    cta_key: str | None = None,
) -> None:
    """Render a helpful empty state card with an optional navigation CTA."""
    st.markdown(
        f"""
        <div class="lfd-empty-state">
          <div style="width:46px;height:46px;border-radius:12px;background:{COLORS['primary_soft']};
                      display:inline-flex;align-items:center;justify-content:center;margin-bottom:10px;">
            {lucide_svg(icon_name, 22, COLORS['primary'])}
          </div>
          <div style="font-size:16px;font-weight:600;color:{COLORS['text_primary']};margin-bottom:4px;">
            {html.escape(title)}
          </div>
          <div style="font-size:13px;color:{COLORS['text_muted']};max-width:440px;margin:0 auto;">
            {html.escape(description)}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if cta_label and target_page:
        c1, c2, c3 = st.columns([1.5, 1, 1.5])
        with c2:
            st.button(
                cta_label,
                key=cta_key or f"empty_cta_{target_page}",
                type="primary",
                width="stretch",
                on_click=navigate_to,
                args=(target_page,),
            )


def render_skeleton_block(cards: int = 3) -> None:
    """Render clean shimmer skeleton placeholders while loading."""
    cols = st.columns(cards)
    for col in cols:
        with col:
            st.markdown(
                """
                <div class="lfd-kpi-card">
                  <div class="lfd-skeleton" style="height:14px;width:55%;margin-bottom:14px;"></div>
                  <div class="lfd-skeleton" style="height:28px;width:40%;margin-bottom:12px;"></div>
                  <div class="lfd-skeleton" style="height:12px;width:80%;"></div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_item_card(item: dict[str, Any], *, show_actions: bool = False) -> None:
    """Render a reusable SaaS item card (never exposes hidden_detail)."""
    with st.container(border=True):
        top_l, top_r = st.columns([2, 1])
        with top_l:
            st.markdown(
                f"{status_badge_html(item.get('type', 'lost'))} "
                f"{status_badge_html(item.get('status', 'open'))}",
                unsafe_allow_html=True,
            )
        with top_r:
            st.markdown(
                f'<div style="text-align:right;font-size:12px;color:{COLORS["text_muted"]};font-weight:600;">'
                f"#{item['id']}</div>",
                unsafe_allow_html=True,
            )

        img_path = item.get("image_path")
        alt_caption = f"{(item.get('type') or 'item').title()} {(item.get('category') or 'item').title()} photo"
        if img_path and os.path.exists(img_path):
            st.image(img_path, caption=alt_caption, width="stretch")
        else:
            st.markdown(
                f"""
                <div style="height:130px;border-radius:10px;background:#F1F5F9;border:1px solid {COLORS['border']};
                            display:flex;flex-direction:column;align-items:center;justify-content:center;
                            color:{COLORS['text_muted']};font-size:12px;margin:6px 0;">
                  {lucide_svg("inbox", 22, COLORS["text_muted"])}
                  <span style="margin-top:6px;">No image uploaded</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        cat = (item.get("category") or "Item").title()
        brand = item.get("brand") or "Unknown"
        color = (item.get("color") or "Unknown").title()
        st.markdown(f"**{cat}** · {brand} ({color})")
        st.caption(f"📍 {item.get('location') or '-'}  ·  🕒 {item.get('timestamp') or '-'}")
        desc = (item.get("description") or "").strip()
        st.markdown(
            f'<div style="font-size:13px;color:{COLORS["text_secondary"]};min-height:38px;">'
            f"{html.escape(desc[:110])}{'...' if len(desc) > 110 else ''}</div>",
            unsafe_allow_html=True,
        )
        st.caption(f"Reported by {item.get('reporter_name') or 'Unknown'}")

        if show_actions:
            matches = (
                db.get_matches(lost_id=item["id"])
                if item.get("type") == "lost"
                else db.get_matches(found_id=item["id"])
            )
            if matches:
                top_m = matches[0]
                st.button(
                    f"View Match ({float(top_m['score']):.0f}%)",
                    key=f"card_match_{item['id']}",
                    width="stretch",
                    on_click=navigate_to,
                    args=("AI Matches",),
                )
