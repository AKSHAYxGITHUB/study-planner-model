"""Design system for the app: tokens, stylesheet and components.

Every page is assembled from the pieces here, so the product reads as one system
rather than four scripts. The look is warm graphite with ivory ink: colour is
reserved for data and status, structure comes from hairlines and type. Page and
section titles are set in Instrument Serif, everything else in Geist. The chart
palette in `config.py` was validated against the panel surface defined here.
"""
from __future__ import annotations

from contextlib import contextmanager

import streamlit as st

from .config import (C_AQUA, C_BLUE, C_MAGENTA, C_ORANGE, C_YELLOW, S_CRITICAL,
                     S_GOOD, S_WARNING)

# ----------------------------------------------------------------- tokens
CANVAS = "#111110"
SURFACE = "#181816"
SURFACE_2 = "#1f1e1c"
BORDER = "#272624"
BORDER_2 = "#353431"
BORDER_3 = "#4a4843"
INK = "#edebe7"
INK_2 = "#adaba5"
INK_3 = "#85837d"
RAIL = "#0d0d0c"
RAIL_INK = "#c9c7c1"
RAIL_INK_2 = "#85837d"
ACCENT = INK                      # interactive accent is ivory, never a hue

# film grain: a tiny tiling SVG noise, white at a few percent alpha
GRAIN = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' "
         "width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' "
         "baseFrequency='.8' numOctaves='3' stitchTiles='stitch'/><feColorMatrix "
         "values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .07 0'/></filter><rect "
         "width='240' height='240' filter='url(%23n)'/></svg>\")")

SERIF = "'Instrument Serif', 'Iowan Old Style', Georgia, serif"
SANS = "'Geist', 'Segoe UI', system-ui, -apple-system, sans-serif"

ACCENTS = {"blue": C_BLUE, "orange": C_ORANGE, "aqua": C_AQUA, "yellow": C_YELLOW,
           "magenta": C_MAGENTA, "good": S_GOOD, "warning": S_WARNING,
           "critical": S_CRITICAL, "ink": INK}

# status dot per kind - the text beside it always stays in ink
PILLS = {
    "good": S_GOOD,
    "warning": S_WARNING,
    "critical": S_CRITICAL,
    "info": "#7ea6e0",
    "neutral": INK_3,
}

NAV = [
    ("profile", "Profile", "Home.py", "person"),
    ("plan", "Study plan", "pages/1_Study_Plan.py", "calendar_month"),
    ("progress", "Progress", "pages/2_Progress_Analyzer.py", "trending_up"),
    ("model", "Model report", "pages/3_Model_Report.py", "analytics"),
]

STEPS = [("Profile", "Enter your marks"), ("Assessment", "See where you stand"),
         ("Study plan", "Get your schedule"), ("Progress", "Track and adjust")]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;450;500;600&family=Instrument+Serif&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200');

html, body, .stApp, .stApp button, .stApp input, .stApp select, .stApp textarea,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] {{
    font-family: {SANS};
    -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;
}}
/* Icon fonts are ligature fonts - overriding them prints the icon's name. */
[data-testid="stIconMaterial"], .material-symbols-rounded, .mi,
span[class*="material-symbols"], .stApp [data-testid="stIconMaterial"] {{
    font-family: 'Material Symbols Rounded' !important;
    font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
    font-weight: normal !important; font-style: normal; line-height: 1;
    letter-spacing: normal; text-transform: none; white-space: nowrap;
    direction: ltr; -webkit-font-feature-settings: 'liga'; font-feature-settings: 'liga';
}}
.mi {{ font-size: 15px; vertical-align: -3px; }}
/* ============================================================ background */
/* .stApp never scrolls (stMain does), so the grain stays put under the page */
.stApp {{
    background-color: {CANVAS}; background-image: {GRAIN};
    background-size: 240px 240px; color: {INK};
}}
/* a soft overhead light and a dot matrix that fade out below the page header;
   they live inside the scroller, so they scroll away with the header */
[data-testid="stMain"] {{ position: relative; }}
[data-testid="stMain"]::before {{
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 820px;
    pointer-events: none; z-index: 0;
    background:
        radial-gradient(ellipse 58% 72% at 50% -14%, rgba(237,235,231,.12), transparent 72%),
        radial-gradient(rgba(237,235,231,.17) 1px, transparent 1.3px) 0 0 / 24px 24px;
    -webkit-mask-image: radial-gradient(ellipse 82% 100% at 50% 0%, #000 34%, transparent 80%);
    mask-image: radial-gradient(ellipse 82% 100% at 50% 0%, #000 34%, transparent 80%);
    animation: sp-breathe 9s ease-in-out infinite alternate;
}}
/* a soft light that drifts across the dot matrix; transform-only, so it stays
   on the compositor and costs no repaints */
[data-testid="stMain"]::after {{
    content: ''; position: absolute; top: -300px; left: 0; width: 860px; height: 700px;
    pointer-events: none; z-index: 0; border-radius: 50%;
    background: radial-gradient(closest-side, rgba(237,235,231,.11),
                rgba(237,235,231,.04) 55%, transparent 100%);
    animation: sp-drift 26s ease-in-out infinite alternate;
    will-change: transform;
}}
@keyframes sp-drift {{
    0%   {{ transform: translate3d(-300px, 0, 0); }}
    50%  {{ transform: translate3d(calc(50vw - 560px), 70px, 0); }}
    100% {{ transform: translate3d(calc(100vw - 820px), -10px, 0); }}
}}
@keyframes sp-breathe {{
    from {{ opacity: .72; }}
    to   {{ opacity: 1; }}
}}
@media (prefers-reduced-motion: reduce) {{
    [data-testid="stMain"]::before, [data-testid="stMain"]::after {{ animation: none; }}
}}
.block-container {{ position: relative; z-index: 1; }}
::selection {{ background: rgba(237,235,231,.22); }}
::-webkit-scrollbar {{ width: 10px; height: 10px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{
    background: #2c2b28; border-radius: 10px; border: 2px solid {CANVAS};
}}
::-webkit-scrollbar-thumb:hover {{ background: #3a3935; }}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; z-index: 99; }}
[data-testid="stSidebarNav"] {{ display: none; }}
.block-container {{ padding: 2.75rem 3rem 5rem; max-width: 1480px; }}
[data-testid="stVerticalBlock"] {{ gap: 1rem; }}
.num, .ledger .val, .meter .vl {{ font-variant-numeric: tabular-nums; }}

/* =============================================================== nav rail */
section[data-testid="stSidebar"] {{
    background-color: {RAIL}; background-image: {GRAIN}; background-size: 240px 240px;
    border-right: 1px solid {BORDER};
    /* pinned open: collapsing it hides the only navigation in the app */
    width: 260px !important; min-width: 260px !important; max-width: 260px !important;
    transform: none !important; visibility: visible !important; margin-left: 0 !important;
}}
section[data-testid="stSidebar"][aria-expanded="false"] {{
    transform: none !important; margin-left: 0 !important;
}}
[data-testid="stSidebarCollapseButton"] {{ display: none; }}
section[data-testid="stSidebar"] > div {{ padding-top: 1.5rem; }}
section[data-testid="stSidebar"] * {{ color: {RAIL_INK}; }}
section[data-testid="stSidebar"] hr {{
    border-color: {BORDER}; margin: 1.1rem 0;
}}
.brand {{ display: flex; align-items: center; gap: 11px; padding: 0 8px 2px; }}
.brand .logo {{
    width: 30px; height: 30px; border-radius: 8px; flex: none; display: flex;
    align-items: center; justify-content: center; font-family: {SERIF};
    font-size: 18px; line-height: 1; color: {INK} !important; padding-bottom: 1px;
    border: 1px solid {BORDER_2}; background: {SURFACE};
}}
.brand .nm {{
    font-size: 14px; font-weight: 600; color: {INK} !important; line-height: 1.25;
    letter-spacing: -.005em;
}}
.brand .sb {{ font-size: 12px; color: {RAIL_INK_2} !important; margin-top: 1px; }}
.railcap {{
    font-size: 11.5px; font-weight: 500; color: {RAIL_INK_2} !important;
    margin: 4px 10px 6px;
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {{
    border-radius: 7px; padding: 6px 10px; margin-bottom: 1px;
    transition: background .12s ease;
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] p {{
    font-size: 13.5px; font-weight: 450; color: {RAIL_INK_2} !important;
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] [data-testid="stIconMaterial"] {{
    color: {RAIL_INK_2} !important; font-size: 18px;
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {{
    background: rgba(255,255,255,.04);
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover p,
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover [data-testid="stIconMaterial"] {{
    color: {INK} !important;
}}
[class*="st-key-nav-"] a[data-testid="stPageLink-NavLink"] {{
    border-radius: 7px; padding: 6px 10px;
}}
[class*="st-key-nav-"][class*="-on"] a[data-testid="stPageLink-NavLink"] {{
    background: rgba(255,255,255,.065);
}}
[class*="st-key-nav-"][class*="-on"] a[data-testid="stPageLink-NavLink"] p,
[class*="st-key-nav-"][class*="-on"] a[data-testid="stPageLink-NavLink"] [data-testid="stIconMaterial"] {{
    color: {INK} !important; font-weight: 550;
}}
[class*="st-key-nav-"] [data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
/* sidebar open / close controls - never hide these, they are the only way back */
[data-testid="stSidebarCollapseButton"] button {{
    color: {RAIL_INK_2} !important; background: rgba(255,255,255,.05);
    border-radius: 7px;
}}
[data-testid="stSidebarCollapseButton"] button:hover {{ background: rgba(255,255,255,.1); }}
[data-testid="stSidebarCollapsedControl"] {{
    top: 12px !important; left: 12px !important; z-index: 1000;
}}
[data-testid="stSidebarCollapsedControl"] button {{
    background: {SURFACE} !important; border: 1px solid {BORDER_2} !important;
    border-radius: 8px; color: {INK_2} !important;
}}
section[data-testid="stSidebar"] .stButton > button {{
    background: transparent; border: 1px solid {BORDER_2}; color: {RAIL_INK};
    font-size: 13px; font-weight: 450; border-radius: 7px; min-height: 0;
    padding: .4rem .8rem; justify-content: flex-start; text-align: left;
    box-shadow: none; transition: background .12s ease, border-color .12s ease;
}}
section[data-testid="stSidebar"] .stButton > button p {{ font-size: 13px; }}
section[data-testid="stSidebar"] .stButton > button:hover {{
    background: rgba(255,255,255,.04); border-color: {BORDER_3};
}}
section[data-testid="stSidebar"] .stButton > button:hover p {{ color: {INK} !important; }}
.railnote {{ padding: 0 10px 2px; margin: 0 0 2px; }}
.railnote .k {{ font-size: 11.5px; color: {RAIL_INK_2} !important; font-weight: 450; }}
.railnote .v {{
    font-size: 13px; color: {INK} !important; font-weight: 500; margin-top: 3px;
}}

/* ============================================================= page header */
.pghead {{ margin: 2px 0 34px; }}
.pghead .eyebrow {{
    font-size: 12.5px; font-weight: 450; color: {INK_3}; margin-bottom: 14px;
    letter-spacing: .005em;
}}
.stApp .pghead h1 {{
    font-family: {SERIF} !important; font-size: 46px; font-weight: 400;
    color: {INK}; margin: 0 0 12px; padding: 0; letter-spacing: -.012em;
    line-height: 1.04;
}}
.pghead p {{
    font-size: 14.5px; color: {INK_2}; margin: 0; max-width: 72ch; line-height: 1.6;
}}

/* ================================================================ stepper */
.stepper {{
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px;
    margin: -6px 0 38px;
}}
.stp {{ border-top: 1.5px solid {BORDER_2}; padding-top: 12px; }}
.stp .row {{ display: flex; align-items: baseline; gap: 10px; }}
.stp .num {{ width: 16px; flex: none; font-size: 12px; color: {INK_3}; }}
.stp .num .mi {{ font-size: 14px; vertical-align: -2px; color: {INK_2}; }}
.stp .ttl {{ font-size: 13.5px; font-weight: 500; color: {INK_3}; }}
.stp .sub {{ font-size: 12px; color: {INK_3}; margin: 3px 0 0 26px; opacity: .8; }}
.stp.done {{ border-top-color: {INK_3}; }}
.stp.done .ttl {{ color: {INK_2}; }}
.stp.on {{ border-top-color: {INK}; }}
.stp.on .num, .stp.on .ttl {{ color: {INK}; }}
.stp.on .sub {{ color: {INK_2}; opacity: 1; }}
@media (max-width: 900px) {{
    .stepper {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}

/* ========================================================== ledger (stats) */
.ledger {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(172px, 1fr));
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
    overflow: hidden;
}}
/* hairlines drawn as outward shadows, so the ones on the outer edge are clipped */
.ledger .cell {{
    padding: 18px 20px 17px; min-width: 0;
    box-shadow: -1px 0 0 0 {BORDER}, 0 -1px 0 0 {BORDER};
    transition: background .2s ease;
}}
.ledger .cell:hover {{ background: rgba(255,255,255,.018); }}
.ledger .lbl {{ font-size: 12.5px; font-weight: 450; color: {INK_2}; margin-bottom: 12px; }}
.ledger .val {{
    font-size: 32px; font-weight: 500; color: {INK}; line-height: 1;
    letter-spacing: -.025em;
}}
.ledger .val.sm {{ font-size: 22px; letter-spacing: -.015em; line-height: 1.2; }}
.ledger .val small {{
    font-size: 14px; font-weight: 400; color: {INK_3}; margin-left: 2px;
    letter-spacing: 0;
}}
.ledger .tag {{
    display: flex; align-items: center; gap: 7px; font-size: 12px;
    color: {INK_2}; margin-top: 11px; font-weight: 450;
}}
.ledger .tag i, .pill i {{
    width: 6px; height: 6px; border-radius: 50%; flex: none; display: inline-block;
}}
.ledger .cap {{ font-size: 12px; color: {INK_3}; margin-top: 7px; line-height: 1.45; }}

/* ================================================================= panels */
/* st.container(border=True) has no testid of its own, so panel() drops a
   marker in as its first child and the block is found through :has() */
div[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] :is(.ph, .ph-mark)) {{
    background: {SURFACE}; border-radius: 12px; border-color: {BORDER} !important;
    box-shadow: none; transition: border-color .2s ease;
}}
div[data-testid="stVerticalBlockBorderWrapper"]:hover,
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] :is(.ph, .ph-mark)):hover {{
    border-color: {BORDER_2} !important;
}}
[data-testid="stElementContainer"]:has(.ph-mark) {{ display: none; }}
.ph {{ margin: 0 0 12px; }}
.ph .t {{ font-size: 13.5px; font-weight: 550; color: {INK}; letter-spacing: -.003em; }}
.ph .c {{ font-size: 12px; color: {INK_3}; margin-top: 3px; line-height: 1.45; }}

/* ================================================================ section */
.sec {{ margin: 46px 0 14px; padding-top: 20px; border-top: 1px solid {BORDER}; }}
.sec .k {{ font-size: 12px; font-weight: 450; color: {INK_3}; margin-bottom: 8px; }}
.stApp .sec h3 {{
    font-family: {SERIF} !important; font-size: 28px; font-weight: 400;
    color: {INK}; margin: 0; padding: 0; letter-spacing: -.008em; line-height: 1.15;
}}
.sec p {{
    font-size: 13.5px; color: {INK_2}; margin: 6px 0 0; max-width: 84ch;
    line-height: 1.6;
}}

/* =============================================================== callouts */
.callout {{
    position: relative; background: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 12px 16px 12px 36px; font-size: 13.5px;
    color: {INK_2}; line-height: 1.6;
}}
.callout:before {{
    content: ''; position: absolute; left: 16px; top: 19px; width: 7px; height: 7px;
    border-radius: 50%; background: {INK_3};
}}
.callout.warning {{ background: #1b1913; border-color: #3a3220; }}
.callout.warning:before {{ background: {S_WARNING}; }}
.callout.critical {{ background: #1c1514; border-color: #43241f; }}
.callout.critical:before {{ background: {S_CRITICAL}; }}
.callout.good {{ background: #141a14; border-color: #22361f; }}
.callout.good:before {{ background: {S_GOOD}; }}
.callout b {{ color: {INK}; font-weight: 550; }}

/* ==================================================================== pill */
.pills {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 6px 0 2px; }}
.pill {{
    display: inline-flex; align-items: center; gap: 7px; border-radius: 6px;
    padding: 4px 10px; font-size: 12.5px; font-weight: 450; line-height: 1.5;
    color: {INK_2}; border: 1px solid {BORDER_2}; background: transparent;
}}

/* =================================================================== meter */
.meter {{ margin: 12px 0 4px; }}
.meter .top {{ display: flex; justify-content: space-between; margin-bottom: 7px; }}
.meter .nm {{ font-size: 12.5px; font-weight: 450; color: {INK_2}; }}
.meter .vl {{ font-size: 12.5px; font-weight: 500; color: {INK}; }}
.meter .track {{ height: 4px; background: {BORDER_2}; border-radius: 99px; overflow: hidden; }}
.meter .fill {{ height: 100%; border-radius: 99px; transition: width .4s ease; }}

/* ============================================================ empty state */
.empty {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 46px 30px; text-align: center;
}}
.empty .ic {{
    width: 40px; height: 40px; border-radius: 50%; border: 1px solid {BORDER_2};
    display: flex; align-items: center; justify-content: center;
    margin: 0 auto 16px; font-size: 15px; color: {INK_3};
}}
.stApp .empty h4 {{
    font-family: {SERIF} !important; font-size: 24px; font-weight: 400; color: {INK};
    margin: 0 0 6px; padding: 0;
}}
.empty p {{
    font-size: 13.5px; color: {INK_2}; margin: 0 auto; max-width: 54ch; line-height: 1.6;
}}

/* ====================================================== streamlit widgets */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
    border-radius: 8px; font-weight: 500; font-size: 13.5px; padding: .5rem 1.1rem;
    border: 1px solid {BORDER_2}; background: transparent; color: {INK};
    box-shadow: none; transition: background .12s ease, border-color .12s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover,
.stFormSubmitButton > button:hover {{
    border-color: {BORDER_3}; background: rgba(255,255,255,.035); color: {INK};
}}
.stFormSubmitButton > button[kind^="primary"],
.stButton > button[kind^="primary"], .stDownloadButton > button[kind^="primary"] {{
    background: {INK}; border-color: {INK}; color: {CANVAS};
}}
.stFormSubmitButton > button[kind^="primary"] *,
.stButton > button[kind^="primary"] *, .stDownloadButton > button[kind^="primary"] * {{
    color: {CANVAS} !important; font-weight: 550;
}}
.stFormSubmitButton > button[kind^="primary"]:hover,
.stButton > button[kind^="primary"]:hover,
.stDownloadButton > button[kind^="primary"]:hover {{
    background: #ffffff; border-color: #ffffff;
}}
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {{
    font-size: 12.5px !important; font-weight: 450 !important; color: {INK_2} !important;
}}
div[data-testid="stNumberInput"] input, div[data-testid="stTextInput"] input {{
    border-radius: 8px; font-size: 13.5px; font-variant-numeric: tabular-nums;
}}
[data-testid="stSliderThumbValue"], [data-testid="stSliderTickBarMin"],
[data-testid="stSliderTickBarMax"] {{
    font-family: {SANS}; font-variant-numeric: tabular-nums; font-size: 12px;
}}
[data-testid="stSliderThumbValue"] {{ color: {INK} !important; }}
/* selected options would otherwise be white text on the ivory primary colour */
[data-testid="stMultiSelect"] [data-tag], [data-testid="stMultiSelect"] [data-baseweb="tag"] {{
    background: #2a2927 !important; border: 1px solid {BORDER_2} !important;
    border-radius: 6px !important;
}}
[data-testid="stMultiSelect"] [data-tag] *, [data-testid="stMultiSelect"] [data-baseweb="tag"] * {{
    color: {INK} !important; font-size: 12.5px;
}}
[data-testid="stMultiSelect"] [data-tag] svg, [data-testid="stMultiSelect"] [data-tag] svg * {{
    fill: {INK_3} !important; color: {INK_3} !important;
}}
div[data-testid="stColumn"] > div,
div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlock"] {{ height: 100%; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 22px; border-bottom: 1px solid {BORDER}; }}
.stTabs [data-baseweb="tab"] {{
    font-size: 13.5px; font-weight: 450; color: {INK_3}; padding: 10px 0;
    background: transparent;
}}
.stTabs [data-baseweb="tab"] p {{ font-size: 13.5px; }}
.stTabs [data-baseweb="tab"]:hover {{ color: {INK_2}; }}
.stTabs [aria-selected="true"] {{ color: {INK}; background: transparent; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {INK}; height: 1.5px; }}
.stTabs [data-baseweb="tab-border"] {{ background: transparent; }}
div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {{
    border: 1px solid {BORDER}; border-radius: 10px; overflow: hidden;
}}
details[data-testid="stExpander"], [data-testid="stExpander"] details {{
    border: 1px solid {BORDER}; border-radius: 10px; background: {SURFACE};
    box-shadow: none;
}}
details[data-testid="stExpander"] summary, [data-testid="stExpander"] summary {{
    font-size: 13.5px; font-weight: 450; color: {INK_2};
}}
[data-testid="stExpander"] summary:hover, [data-testid="stExpander"] summary:hover * {{
    color: {INK};
}}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
    color: {INK_3}; font-size: 12px;
}}
[data-testid="stAlert"] {{ border-radius: 10px; }}
/* in-page links read as a quiet "next step" button */
[data-testid="stMain"] a[data-testid="stPageLink-NavLink"],
.stMain a[data-testid="stPageLink-NavLink"] {{
    display: inline-flex; width: auto; border: 1px solid {BORDER_2};
    border-radius: 8px; padding: 8px 14px 8px 12px; background: transparent;
    transition: background .12s ease, border-color .12s ease;
}}
[data-testid="stMain"] a[data-testid="stPageLink-NavLink"]:hover,
.stMain a[data-testid="stPageLink-NavLink"]:hover {{
    border-color: {BORDER_3}; background: rgba(255,255,255,.035);
}}
[data-testid="stMain"] a[data-testid="stPageLink-NavLink"] p,
.stMain a[data-testid="stPageLink-NavLink"] p {{
    font-size: 13.5px; font-weight: 500; color: {INK};
}}
hr {{ border-color: {BORDER}; margin: 1.8rem 0; }}
/* a section already opens with its own rule - drop a divider placed right before it */
[data-testid="stElementContainer"]:has(hr):has(+ [data-testid="stElementContainer"] .sec) {{
    display: none;
}}

/* chart tooltips follow the app, not vega's light default */
#vg-tooltip-element, .vg-tooltip {{
    background: {SURFACE_2} !important; color: {INK} !important;
    border: 1px solid {BORDER_2} !important; border-radius: 8px !important;
    font-family: {SANS} !important; font-size: 12px !important;
    box-shadow: 0 10px 28px -8px rgba(0,0,0,.6) !important; padding: 8px 10px !important;
}}
#vg-tooltip-element td.key, .vg-tooltip td.key {{ color: {INK_3} !important; }}
#vg-tooltip-element td.value, .vg-tooltip td.value {{ color: {INK} !important; }}
</style>
"""


# ------------------------------------------------------------------ chrome
def setup(title: str, icon: str = ":material/school:") -> None:
    st.set_page_config(page_title=f"{title} · Study Planner", page_icon=icon,
                       layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)


def nav_link(target: str, label: str, icon: str = ":material/arrow_forward:") -> None:
    """st.page_link where it works, a plain caption where it does not."""
    try:
        st.page_link(target, label=label, icon=icon)
    except Exception:
        st.caption(label)


def nav(active: str) -> None:
    """Navigation rail with the current page marked."""
    with st.sidebar:
        st.markdown(
            "<div class='brand'><div class='logo'>S</div>"
            "<div><div class='nm'>Study Planner</div>"
            "<div class='sb'>Progress analyzer</div></div></div>",
            unsafe_allow_html=True)
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
        for key, label, target, icon in NAV:
            state = "on" if key == active else "off"
            with st.container(key=f"nav-{key}-{state}"):
                nav_link(target, label, f":material/{icon}:")
        st.divider()


def page_header(eyebrow: str, title: str, subtitle: str = "") -> None:
    st.markdown(f"<div class='pghead'><div class='eyebrow'>{eyebrow}</div>"
                f"<h1>{title}</h1>{f'<p>{subtitle}</p>' if subtitle else ''}</div>",
                unsafe_allow_html=True)


def stepper(active: int, completed: int = -1) -> None:
    html = ["<div class='stepper'>"]
    for i, (title, sub) in enumerate(STEPS):
        cls = "stp on" if i == active else ("stp done" if i <= completed else "stp")
        mark = ("<span class='mi'>check</span>" if (i <= completed and i != active)
                else f"{i + 1:02d}")
        html.append(f"<div class='{cls}'><div class='row'><span class='num'>{mark}"
                    f"</span><span class='ttl'>{title}</span></div>"
                    f"<div class='sub'>{sub}</div></div>")
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def section(title: str, caption: str = "", eyebrow: str = "") -> None:
    st.markdown(
        f"<div class='sec'>{f'<div class=k>{eyebrow}</div>' if eyebrow else ''}"
        f"<h3>{title}</h3>{f'<p>{caption}</p>' if caption else ''}</div>",
        unsafe_allow_html=True)


# --------------------------------------------------------------- components
def stat_row(items: list[dict]) -> None:
    """items: {label, value, caption, accent, unit, chip, chip_kind, small}

    Rendered as one ruled ledger rather than a row of cards. `accent` is
    accepted for compatibility; colour here is reserved for the status dot.
    """
    cells = []
    for it in items:
        unit = f"<small>{it['unit']}</small>" if it.get("unit") else ""
        small = " sm" if it.get("small") else ""
        chip = ""
        if it.get("chip"):
            dot = PILLS.get(it.get("chip_kind", "neutral"), PILLS["neutral"])
            chip = f"<div class='tag'><i style='background:{dot}'></i>{it['chip']}</div>"
        cap = f"<div class='cap'>{it['caption']}</div>" if it.get("caption") else ""
        cells.append(f"<div class='cell'><div class='lbl'>{it['label']}</div>"
                     f"<div class='val{small}'>{it['value']}{unit}</div>{chip}{cap}</div>")
    st.markdown(f"<div class='ledger'>{''.join(cells)}</div>", unsafe_allow_html=True)


@contextmanager
def panel(title: str = "", caption: str = ""):
    """A bordered card with a consistent header. Charts inside carry no title."""
    box = st.container(border=True)
    with box:
        if title:
            st.markdown(f"<div class='ph'><div class='t'>{title}</div>"
                        f"{f'<div class=c>{caption}</div>' if caption else ''}</div>",
                        unsafe_allow_html=True)
        else:
            st.markdown("<div class='ph-mark'></div>", unsafe_allow_html=True)
        yield box


def callout(text: str, kind: str = "info") -> None:
    cls = {"info": "", "warning": " warning", "critical": " critical",
           "good": " good"}.get(kind, "")
    st.markdown(f"<div class='callout{cls}'>{text}</div>", unsafe_allow_html=True)


def pill(text: str, kind: str = "neutral") -> str:
    dot = PILLS.get(kind, PILLS["neutral"])
    return f"<span class='pill'><i style='background:{dot}'></i>{text}</span>"


def pill_row(pills: list[tuple[str, str]]) -> None:
    html = "".join(pill(t, k) for t, k in pills)
    st.markdown(f"<div class='pills'>{html}</div>", unsafe_allow_html=True)


def meter(label: str, value: float, maximum: float = 100.0,
          accent: str = "blue", suffix: str = "") -> None:
    pct = max(0.0, min(100.0, value / maximum * 100 if maximum else 0))
    color = ACCENTS.get(accent, ACCENT)
    st.markdown(
        f"<div class='meter'><div class='top'><span class='nm'>{label}</span>"
        f"<span class='vl'>{value:g}{suffix}</span></div>"
        f"<div class='track'><div class='fill' style='width:{pct:.1f}%;"
        f"background:{color}'></div></div></div>", unsafe_allow_html=True)


def rail_note(key: str, value: str) -> None:
    st.markdown(f"<div class='railnote'><div class='k'>{key}</div>"
                f"<div class='v'>{value}</div></div>", unsafe_allow_html=True)


def rail_caption(text: str) -> None:
    st.markdown(f"<div class='railcap'>{text}</div>", unsafe_allow_html=True)


def empty_state(title: str, text: str, icon: str = "◎") -> None:
    st.markdown(f"<div class='empty'><div class='ic'>{icon}</div><h4>{title}</h4>"
                f"<p>{text}</p></div>", unsafe_allow_html=True)


def require_profile() -> dict:
    """Guard for every page after the intake form."""
    profile = st.session_state.get("profile")
    if not profile:
        page_header("Study Planner", "No profile yet",
                    "This page fills in once you have entered your marks.")
        empty_state("Start with your marks",
                    "Open the Profile page, enter your subject marks and study "
                    "habits, and every page here will populate.")
        st.write("")
        nav_link("Home.py", "Go to the Profile page")
        st.stop()
    return profile
