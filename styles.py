"""Codecademy-inspired UI design tokens and component stylesheet for DeutschFlow."""

from __future__ import annotations

import streamlit as st

# Change the accent color in this single place to re-theme the app.
DEFAULT_ACCENT_LIGHT = "#3A10E5"
DEFAULT_ACCENT_DARK = "#6B4CFF"

_LIGHT_TOKENS = f"""
    --df-bg: #FFF0E5;
    --df-surface: #FFFFFF;
    --df-elevated: #FFFFFF;
    --df-fill: #F5F5F5;
    --df-fill-hover: #EAEAF0;
    --df-border: #10162F;
    --df-separator: rgba(16, 22, 47, 0.16);
    --df-label: #10162F;
    --df-secondary: #5C6178;
    --df-accent: {DEFAULT_ACCENT_LIGHT};
    --df-accent-hover: #2B0BC4;
    --df-accent-tint: rgba(58, 16, 229, 0.10);
    --df-accent-fg: #FFFFFF;
    --df-highlight: #FFD300;
    --df-highlight-fg: #10162F;
    --df-sidebar-bg: #FFFFFF;
    --df-card-shadow: -4px 4px 0px #10162F;
    --df-card-shadow-sm: -2px 2px 0px #10162F;
    --df-green: #008A5E;
    --df-green-tint: #EAFBF4;
    --df-red: #D92D20;
    --df-red-tint: #FEF3F2;
    --df-orange: #B54708;
    --df-orange-tint: #FEF0C7;
"""

_DARK_TOKENS = f"""
    --df-bg: #10162F;
    --df-surface: #181F3D;
    --df-elevated: #222B52;
    --df-fill: #222B52;
    --df-fill-hover: #2C3766;
    --df-border: #46538A;
    --df-separator: rgba(255, 255, 255, 0.14);
    --df-label: #FFFFFF;
    --df-secondary: #B0B7D1;
    --df-accent: {DEFAULT_ACCENT_DARK};
    --df-accent-hover: #7F63FF;
    --df-accent-tint: rgba(107, 76, 255, 0.22);
    --df-accent-fg: #FFFFFF;
    --df-highlight: #FFD300;
    --df-highlight-fg: #10162F;
    --df-sidebar-bg: #141A35;
    --df-card-shadow: -4px 4px 0px #070A17;
    --df-card-shadow-sm: -2px 2px 0px #070A17;
    --df-green: #3DD69E;
    --df-green-tint: rgba(61, 214, 158, 0.16);
    --df-red: #FF6B63;
    --df-red-tint: rgba(255, 107, 99, 0.16);
    --df-orange: #FFB020;
    --df-orange-tint: rgba(255, 176, 32, 0.16);
"""


def inject_apple_theme(theme_mode: str = "system") -> None:
    """Inject Codecademy-inspired CSS variables and component styling into Streamlit."""
    mode = (theme_mode or "system").strip().lower()
    if mode == "dark":
        root_vars = f":root {{\n{_DARK_TOKENS}\n}}"
        color_scheme = "dark"
    elif mode == "light":
        root_vars = f":root {{\n{_LIGHT_TOKENS}\n}}"
        color_scheme = "light"
    else:
        root_vars = (
            f":root {{\n{_LIGHT_TOKENS}\n}}\n"
            f"@media (prefers-color-scheme: dark) {{\n  :root {{\n{_DARK_TOKENS}\n  }}\n}}"
        )
        color_scheme = "light dark"

    css = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

{root_vars}

:root {{
    color-scheme: {color_scheme};
    --df-font: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    --df-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
    --df-radius-card: 8px;
    --df-radius-control: 6px;
    --df-radius-pill: 4px;
    --df-ease: 160ms ease-out;
}}

/* Base Canvas */
html, body, [data-testid="stAppViewContainer"], .stApp {{
    background-color: var(--df-bg) !important;
    color: var(--df-label) !important;
    font-family: var(--df-font) !important;
    -webkit-font-smoothing: antialiased;
}}

/* Hide Streamlit Chrome */
#MainMenu,
footer,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{
    display: none !important;
    visibility: hidden !important;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
    border-bottom: none !important;
}}

.block-container {{
    max-width: 920px;
    padding: 1.75rem 2rem 3.5rem !important;
}}

/* Codecademy-style Type Scale */
.df-large-title,
.df-title {{
    font-family: var(--df-font) !important;
    font-size: 32px !important;
    font-weight: 800 !important;
    letter-spacing: -0.025em !important;
    line-height: 1.18 !important;
    color: var(--df-label) !important;
    margin: 0 0 0.25rem 0 !important;
}}

.df-headline {{
    font-family: var(--df-font) !important;
    font-size: 18px !important;
    font-weight: 700 !important;
    line-height: 1.35 !important;
    color: var(--df-label) !important;
}}

.df-german-body,
.df-prompt-text {{
    font-family: var(--df-font) !important;
    font-size: 17px !important;
    line-height: 1.55 !important;
    font-weight: 500 !important;
    color: var(--df-label) !important;
    margin: 0;
}}

.df-caption,
.df-subtitle,
.df-meta {{
    font-family: var(--df-font) !important;
    font-size: 13.5px !important;
    line-height: 1.45 !important;
    color: var(--df-secondary) !important;
}}

.df-section-label {{
    font-family: var(--df-mono) !important;
    font-size: 11.5px !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--df-secondary) !important;
    margin: 0 0 0.45rem 0 !important;
}}

/* Sidebar (Clean Codecademy Left Rail) */
[data-testid="stSidebar"] {{
    background-color: var(--df-sidebar-bg) !important;
    border-right: 1px solid var(--df-border) !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label {{
    padding: 9px 12px !important;
    border-radius: var(--df-radius-control) !important;
    margin-bottom: 3px !important;
    color: var(--df-label) !important;
    font-weight: 500 !important;
    border-left: 3px solid transparent !important;
    transition: background-color var(--df-ease), border-color var(--df-ease) !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
    background-color: var(--df-accent-tint) !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
    background-color: var(--df-accent-tint) !important;
    color: var(--df-accent) !important;
    font-weight: 700 !important;
    border-left: 3px solid var(--df-accent) !important;
}}

/* Codecademy Crisp Bordered Cards with Offset Shadow */
.df-grouped-card,
.df-card,
.df-prompt-card,
.df-stat-box {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-card) !important;
    box-shadow: var(--df-card-shadow-sm) !important;
    color: var(--df-label) !important;
    transition: transform var(--df-ease), box-shadow var(--df-ease) !important;
}}

.df-card:hover,
.df-stat-box:hover {{
    transform: translate(1px, -1px);
    box-shadow: var(--df-card-shadow) !important;
}}

.df-card,
.df-prompt-card {{
    padding: 16px 20px;
    margin: 0.7rem 0;
}}

.df-prompt-card {{
    border-left: 4px solid var(--df-accent) !important;
    box-shadow: var(--df-card-shadow) !important;
}}

.df-grouped-card {{
    overflow: hidden;
    margin: 0.75rem 0 1.1rem 0;
}}

.df-grouped-row {{
    padding: 14px 18px;
    border-bottom: 1px solid var(--df-separator);
}}

.df-grouped-row:last-child {{
    border-bottom: none;
}}

.df-stat-box {{
    padding: 14px 16px;
}}

.df-stat-val {{
    font-size: 28px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--df-label);
    line-height: 1.15;
    margin: 2px 0;
}}

/* Codecademy Tag Badges & Progress Bar */
.df-badge {{
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    border-radius: var(--df-radius-pill);
    font-family: var(--df-mono);
    font-size: 11.5px;
    font-weight: 600;
    background-color: var(--df-highlight);
    color: var(--df-highlight-fg);
    border: 1px solid var(--df-border);
    margin-right: 6px;
}}

.df-badge-green {{ background-color: var(--df-green-tint); color: var(--df-green); border-color: var(--df-green); }}
.df-badge-amber {{ background-color: var(--df-orange-tint); color: var(--df-orange); border-color: var(--df-orange); }}
.df-badge-red {{ background-color: var(--df-red-tint); color: var(--df-red); border-color: var(--df-red); }}

.df-progress-track {{
    width: 100%;
    height: 10px;
    border-radius: 999px;
    background: var(--df-fill);
    border: 1px solid var(--df-border);
    overflow: hidden;
    margin-top: 8px;
}}

.df-progress-fill {{
    height: 100%;
    background: var(--df-accent);
}}

.df-corrected {{
    background-color: var(--df-fill);
    border: 1px solid var(--df-border);
    border-radius: var(--df-radius-card);
    padding: 14px 16px;
    font-size: 17px;
    line-height: 1.5;
    font-weight: 500;
    color: var(--df-label);
    margin: 6px 0 12px 0;
}}

/* Codecademy Buttons */
div.stButton > button,
div.stFormSubmitButton > button {{
    border-radius: var(--df-radius-control) !important;
    font-family: var(--df-font) !important;
    font-size: 14.5px !important;
    font-weight: 700 !important;
    min-height: 40px !important;
    padding: 0.45rem 1.1rem !important;
    transition: background-color var(--df-ease), transform var(--df-ease), box-shadow var(--df-ease) !important;
}}

div.stButton > button:focus-visible,
div.stFormSubmitButton > button:focus-visible {{
    outline: 2px solid var(--df-accent) !important;
    outline-offset: 2px !important;
}}

div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {{
    background-color: var(--df-accent) !important;
    border: 1px solid var(--df-accent) !important;
    color: var(--df-accent-fg) !important;
}}

div.stButton > button[kind="primary"]:hover:not(:disabled),
div.stFormSubmitButton > button[kind="primary"]:hover:not(:disabled) {{
    background-color: var(--df-accent-hover) !important;
    border-color: var(--df-accent-hover) !important;
}}

div.stButton > button[kind="secondary"],
div.stFormSubmitButton > button[kind="secondary"] {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    color: var(--df-label) !important;
}}

div.stButton > button[kind="secondary"]:hover:not(:disabled),
div.stFormSubmitButton > button[kind="secondary"]:hover:not(:disabled) {{
    background-color: var(--df-accent-tint) !important;
    border-color: var(--df-accent) !important;
    color: var(--df-accent) !important;
}}

[class*="st-key-destr_"] div.stButton > button {{
    background-color: var(--df-red-tint) !important;
    color: var(--df-red) !important;
    border: 1px solid var(--df-red) !important;
}}

[class*="st-key-plain_"] div.stButton > button {{
    background-color: transparent !important;
    color: var(--df-accent) !important;
    border: none !important;
}}

/* Inputs, Textareas, Selectboxes, Segmented Controls */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-control) !important;
    color: var(--df-label) !important;
    font-family: var(--df-font) !important;
    font-size: 15.5px !important;
}}

[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {{
    border-color: var(--df-accent) !important;
    box-shadow: 0 0 0 3px var(--df-accent-tint) !important;
}}

[data-testid="stTextArea"] textarea {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-card) !important;
    color: var(--df-label) !important;
    font-family: var(--df-font) !important;
    font-size: 16.5px !important;
    line-height: 1.55 !important;
    padding: 12px 14px !important;
}}

[data-baseweb="select"] > div {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-control) !important;
    color: var(--df-label) !important;
    font-family: var(--df-font) !important;
}}

[data-testid="stSegmentedControl"] > div {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-control) !important;
    padding: 3px !important;
}}

[data-testid="stSegmentedControl"] button {{
    border-radius: 4px !important;
    color: var(--df-label) !important;
    font-family: var(--df-font) !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
}}

[data-testid="stSegmentedControl"] button[aria-checked="true"],
[data-testid="stSegmentedControl"] button[data-selected="true"] {{
    background-color: var(--df-accent) !important;
    color: var(--df-accent-fg) !important;
}}

[data-testid="stExpander"],
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stForm"],
[data-testid="stDialog"] > div {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-card) !important;
    color: var(--df-label) !important;
}}

[data-testid="stMetricValue"],
[data-testid="stMetricLabel"] {{
    color: var(--df-label) !important;
}}

[data-testid="stToast"] {{
    background-color: var(--df-surface) !important;
    color: var(--df-label) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: var(--df-radius-card) !important;
    box-shadow: var(--df-card-shadow-sm) !important;
}}

hr {{
    border-color: var(--df-separator) !important;
}}

/* Mobile top segmented nav: hidden on desktop (>= 768px), visible below 768px */
.st-key-mobile_nav {{
    display: none !important;
}}

@media (max-width: 767px) {{
    .block-container {{
        padding: 1rem 16px 3rem !important;
    }}

    .st-key-mobile_nav {{
        display: block !important;
        margin-bottom: 0.75rem !important;
    }}

    div.stButton > button,
    div.stFormSubmitButton > button,
    [data-testid="stTextInput"] input,
    [data-baseweb="select"] > div {{
        min-height: 44px !important;
    }}
}}
</style>
"""
    st.markdown(css, unsafe_allow_html=True)
