"""Design system tokens, Lucide SVG icons, and SaaS CSS for Lost & Found Detective."""

from __future__ import annotations

import urllib.parse

import streamlit as st

COLORS = {
    "sidebar_bg": "#0F172A",
    "sidebar_surface": "#1E293B",
    "sidebar_text": "#CBD5E1",
    "sidebar_muted": "#94A3B8",
    "page_bg": "#F5F7FB",
    "card_bg": "#FFFFFF",
    "border": "#E2E8F0",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "primary": "#3867E8",
    "primary_hover": "#2B54C7",
    "primary_soft": "#EEF3FD",
    "ai_purple": "#6D5DF6",
    "ai_purple_soft": "#F3F1FF",
    "success": "#16A34A",
    "success_soft": "#ECFDF5",
    "warning": "#D97706",
    "warning_soft": "#FFFBEB",
    "danger": "#DC2626",
    "danger_soft": "#FEF2F2",
}

# Crisp 24x24 Lucide icon inner SVG paths
_LUCIDE_PATHS: dict[str, str] = {
    "layout-dashboard": (
        '<rect width="7" height="9" x="3" y="3" rx="1"/>'
        '<rect width="7" height="5" x="14" y="3" rx="1"/>'
        '<rect width="7" height="9" x="14" y="12" rx="1"/>'
        '<rect width="7" height="5" x="3" y="16" rx="1"/>'
    ),
    "search-x": (
        '<path d="m13.5 8.5-5 5"/><path d="m8.5 8.5 5 5"/>'
        '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>'
    ),
    "package-check": (
        '<path d="m16 16 2 2 4-4"/>'
        '<path d="M21 10V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l2-1.14"/>'
        '<path d="m7.5 4.27 9 5.15"/><polyline points="3.29 7 12 12 20.71 7"/><line x1="12" x2="12" y1="22" y2="12"/>'
    ),
    "layers": (
        '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/>'
        '<path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/>'
        '<path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>'
    ),
    "sparkles": (
        '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>'
        '<path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/>'
    ),
    "map-pin": (
        '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/>'
        '<circle cx="12" cy="10" r="3"/>'
    ),
    "shield-check": (
        '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
        '<path d="m9 12 2 2 4-4"/>'
    ),
    "bell": (
        '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/>'
        '<path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>'
    ),
    "history": (
        '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>'
        '<path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>'
    ),
    "settings": (
        '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "check-circle": (
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>'
        '<path d="m9 11 3 3L22 4"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>'
    ),
    "alert-triangle": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/>'
    ),
    "inbox": (
        '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
        '<path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>'
    ),
    "lock": (
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/>'
    ),
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "database": (
        '<ellipse cx="12" cy="5" rx="9" ry="3"/>'
        '<path d="M3 5V19A9 3 0 0 0 21 19V5"/>'
        '<path d="M3 12A9 3 0 0 0 21 12"/>'
    ),
    "user": (
        '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
        '<circle cx="12" cy="7" r="4"/>'
    ),
    "trending-up": (
        '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/>'
        '<polyline points="16 7 22 7 22 13"/>'
    ),
}


def lucide_svg(name: str, size: int = 18, color: str = "currentColor") -> str:
    """Return an inline Lucide SVG icon string."""
    paths = _LUCIDE_PATHS.get(name, _LUCIDE_PATHS["sparkles"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" '
        f'style="display:inline-block;vertical-align:middle;flex-shrink:0;">{paths}</svg>'
    )


def _lucide_data_uri(name: str) -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        'viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{_LUCIDE_PATHS[name]}</svg>'
    )
    return f"data:image/svg+xml;utf8,{urllib.parse.quote(svg)}"


def inject_saas_css(nav_items: list[tuple[str, str]]) -> None:
    """Inject global SaaS theme CSS, typography, and sidebar Lucide icon masks."""
    icon_rules: list[str] = []
    for label, icon_name in nav_items:
        uri = _lucide_data_uri(icon_name)
        safe_label = label.replace('"', '\\"')
        icon_rules.append(
            f"""
            section[data-testid="stSidebar"] button[aria-label="{safe_label}"]::before,
            section[data-testid="stSidebar"] div:has(> button) button:has(p)::before {{
                transition: background-color 0.15s ease;
            }}
            """
        )

    # Reliable attribute-independent icon mapping using nth-of-type inside sidebar nav block
    nav_icon_css = "\n".join(
        f"""
        section[data-testid="stSidebar"] .lfd-nav-marker + div [data-testid="stVerticalBlock"] > div:nth-of-type({idx + 1}) button::before {{
            content: "";
            display: inline-block;
            width: 17px;
            height: 17px;
            margin-right: 10px;
            flex-shrink: 0;
            background-color: currentColor;
            -webkit-mask: url("{_lucide_data_uri(icon_name)}") no-repeat center / contain;
            mask: url("{_lucide_data_uri(icon_name)}") no-repeat center / contain;
        }}
        """
        for idx, (_, icon_name) in enumerate(nav_items)
    )

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }}

    /* Main light grey canvas */
    .stApp {{
        background-color: {COLORS["page_bg"]};
        color: {COLORS["text_primary"]};
    }}

    /* Prevent horizontal overflow across viewports */
    .main .block-container {{
        max-width: 1400px;
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
        padding-left: 2rem;
        padding-right: 2rem;
        overflow-x: hidden;
    }}

    /* Clean top Streamlit header bar */
    header[data-testid="stHeader"] {{
        background: transparent;
    }}

    /* Dark Navy Sidebar */
    section[data-testid="stSidebar"] {{
        background-color: {COLORS["sidebar_bg"]};
        border-right: 1px solid #1E293B;
    }}
    section[data-testid="stSidebar"] * {{
        color: {COLORS["sidebar_text"]};
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg,
    button[data-testid="stBaseButton-headerNoPadding"] svg {{
        fill: currentColor;
    }}

    /* Sidebar Navigation Buttons */
    section[data-testid="stSidebar"] .stButton > button {{
        width: 100%;
        justify-content: flex-start !important;
        text-align: left !important;
        border-radius: 10px !important;
        padding: 0.55rem 0.85rem !important;
        font-size: 0.88rem !important;
        font-weight: 500 !important;
        border: 1px solid transparent !important;
        transition: all 0.16s ease !important;
        margin-bottom: 2px !important;
        min-height: 38px !important;
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
        background-color: transparent !important;
        color: {COLORS["sidebar_text"]} !important;
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {{
        background-color: {COLORS["sidebar_surface"]} !important;
        color: #FFFFFF !important;
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
        background-color: {COLORS["primary"]} !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 8px rgba(56, 103, 232, 0.35) !important;
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] p,
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] span {{
        color: #FFFFFF !important;
    }}

    {nav_icon_css}

    /* White SaaS Cards for bordered containers */
    div[data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: {COLORS["card_bg"]} !important;
        border: 1px solid {COLORS["border"]} !important;
        border-radius: 12px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 4px 12px rgba(15, 23, 42, 0.03) !important;
        padding: 0.35rem 0.5rem !important;
        transition: box-shadow 0.18s ease, border-color 0.18s ease !important;
    }}

    /* Primary & Secondary Buttons in main canvas */
    .main .stButton > button[kind="primary"],
    .main .stFormSubmitButton > button[kind="primary"] {{
        background-color: {COLORS["primary"]} !important;
        border-color: {COLORS["primary"]} !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.1rem !important;
        transition: all 0.16s ease !important;
    }}
    .main .stButton > button[kind="primary"]:hover,
    .main .stFormSubmitButton > button[kind="primary"]:hover {{
        background-color: {COLORS["primary_hover"]} !important;
        border-color: {COLORS["primary_hover"]} !important;
        box-shadow: 0 4px 10px rgba(56, 103, 232, 0.25) !important;
    }}
    .main .stButton > button[kind="secondary"] {{
        background-color: #FFFFFF !important;
        border: 1px solid {COLORS["border"]} !important;
        color: {COLORS["text_primary"]} !important;
        border-radius: 10px !important;
        font-weight: 500 !important;
        transition: all 0.16s ease !important;
    }}
    .main .stButton > button[kind="secondary"]:hover {{
        border-color: {COLORS["primary"]} !important;
        color: {COLORS["primary"]} !important;
        background-color: {COLORS["primary_soft"]} !important;
    }}

    /* Inputs & Selectboxes */
    .main input, .main textarea, .main [data-baseweb="select"] > div {{
        border-radius: 10px !important;
    }}

    /* Top Header & Reusable SaaS Classes */
    .lfd-topbar {{
        background: #FFFFFF;
        border: 1px solid {COLORS["border"]};
        border-radius: 14px;
        padding: 14px 20px;
        margin-bottom: 18px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }}
    .lfd-breadcrumb {{
        font-size: 12px;
        font-weight: 500;
        color: {COLORS["text_muted"]};
        margin-bottom: 2px;
    }}
    .lfd-page-title {{
        font-size: 22px;
        font-weight: 700;
        color: {COLORS["text_primary"]};
        margin: 0;
        line-height: 1.25;
    }}
    .lfd-kpi-card {{
        background: #FFFFFF;
        border: 1px solid {COLORS["border"]};
        border-radius: 12px;
        padding: 18px 20px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        transition: transform 0.16s ease, box-shadow 0.16s ease;
        height: 100%;
    }}
    .lfd-kpi-card:hover {{
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.07);
    }}
    .lfd-kpi-header {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
    }}
    .lfd-kpi-label {{
        font-size: 13px;
        font-weight: 600;
        color: {COLORS["text_secondary"]};
    }}
    .lfd-kpi-icon {{
        width: 36px;
        height: 36px;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    .lfd-kpi-value {{
        font-size: 30px;
        font-weight: 700;
        color: {COLORS["text_primary"]};
        line-height: 1.15;
        margin-bottom: 6px;
    }}
    .lfd-kpi-meta {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        font-size: 12px;
        color: {COLORS["text_muted"]};
    }}
    .lfd-badge {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        white-space: nowrap;
    }}
    .lfd-empty-state {{
        background: #FFFFFF;
        border: 1px dashed #CBD5E1;
        border-radius: 12px;
        padding: 32px 20px;
        text-align: center;
        margin: 8px 0;
    }}
    .lfd-skeleton {{
        background: linear-gradient(90deg, #EEF2F7 25%, #E2E8F0 50%, #EEF2F7 75%);
        background-size: 200% 100%;
        border-radius: 8px;
        animation: lfdShimmer 1.4s infinite linear;
    }}
    @keyframes lfdShimmer {{
        0% {{ background-position: 200% 0; }}
        100% {{ background-position: -200% 0; }}
    }}

    /* Keyboard Accessibility Focus Indicators */
    *:focus-visible {{
        outline: 2px solid {COLORS["primary"]} !important;
        outline-offset: 2px !important;
    }}

    /* Respect Reduced Motion Preferences */
    @media (prefers-reduced-motion: reduce) {{
        *, *::before, *::after {{
            animation: none !important;
            transition: none !important;
            scroll-behavior: auto !important;
        }}
    }}

    .lfd-sr-only {{
        position: absolute;
        width: 1px;
        height: 1px;
        padding: 0;
        margin: -1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
        white-space: nowrap;
        border: 0;
    }}

    /* Mobile & Tablet Responsiveness */
    .lfd-mobile-nav {{
        display: none;
    }}
    @media (max-width: 992px) {{
        .main .block-container {{
            padding-left: 1rem;
            padding-right: 1rem;
        }}
        .lfd-mobile-nav {{
            display: block;
            margin-bottom: 12px;
        }}
    }}
    @media (max-width: 640px) {{
        .lfd-page-title {{
            font-size: 18px;
        }}
        .lfd-kpi-value {{
            font-size: 24px;
        }}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
