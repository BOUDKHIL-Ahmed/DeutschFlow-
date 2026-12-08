"""Codecademy-style design tokens and global stylesheet for DeutschFlow.

Rules:
- All colors are CSS variables defined in one place.
- Style custom containers via stable `.st-key-<name>` classes (no data-testid or generated class selectors).
- Sharp 2-4px corners, 2px borders, hard offset shadows, no blur or glassmorphism.
"""

from __future__ import annotations

import streamlit as st

_DARK_VARS = """
    --df-bg: #10162F;
    --df-surface: #1A2140;
    --df-surface-raised: #232B52;
    --df-border: #3A4373;
    --df-text: #FFFFFF;
    --df-text-secondary: #B8BDD6;
    --df-accent-primary: #FFD300;
    --df-accent-primary-fg: #10162F;
    --df-accent-secondary: #3A10E5;
    --df-link-accent: #FFD300;
    --df-correct: #2EC27E;
    --df-correct-bg: rgba(46, 194, 126, 0.14);
    --df-error: #FF5A4F;
    --df-error-bg: rgba(255, 90, 79, 0.14);
    --df-warning: #FF9F1C;
    --df-warning-bg: rgba(255, 159, 28, 0.14);
    --df-shadow: 4px 4px 0px #3A4373;
    --df-shadow-hover: 2px 2px 0px #3A4373;
    --df-shadow-yellow: 4px 4px 0px #FFD300;
"""

_LIGHT_VARS = """
    --df-bg: #FFF0E5;
    --df-surface: #FFFFFF;
    --df-surface-raised: #FFF8F2;
    --df-border: #10162F;
    --df-text: #10162F;
    --df-text-secondary: #4B526E;
    --df-accent-primary: #FFD300;
    --df-accent-primary-fg: #10162F;
    --df-accent-secondary: #3A10E5;
    --df-link-accent: #3A10E5;
    --df-correct: #007A52;
    --df-correct-bg: #EAFBF4;
    --df-error: #C92519;
    --df-error-bg: #FEF3F2;
    --df-warning: #9C3D06;
    --df-warning-bg: #FEF0C7;
    --df-shadow: 4px 4px 0px #10162F;
    --df-shadow-hover: 2px 2px 0px #10162F;
    --df-shadow-yellow: 4px 4px 0px #FFD300;
"""


def inject_theme(theme_mode: str = "dark") -> None:
    """Inject Codecademy-style CSS tokens and global styles once per rerun."""
    is_light = (theme_mode or "dark").strip().lower() == "light"
    vars_block = _LIGHT_VARS if is_light else _DARK_VARS
    color_scheme = "light" if is_light else "dark"

    css = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

:root {{
    {vars_block}
    color-scheme: {color_scheme};
    --df-font-display: "Fraunces", Georgia, serif;
    --df-font-body: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    --df-font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
    --df-radius: 3px;
    --df-ease: 150ms ease-out;
}}

/* Global Canvas & Typography */
html, body, .stApp {{
    background-color: var(--df-bg) !important;
    color: var(--df-text) !important;
    font-family: var(--df-font-body) !important;
    font-size: 16px;
    -webkit-font-smoothing: antialiased;
}}

/* Ensure all native Streamlit labels, paragraphs, captions, and expanders stay high-contrast in both themes */
.stApp label,
.stApp label p,
.stApp label span,
.stApp p,
.stApp li,
.stApp summary,
.stApp [role="radiogroup"] label,
.stApp [role="checkbox"] span {{
    color: var(--df-text) !important;
}}

.stApp small,
.stApp .stCaption,
.stApp .stCaption p {{
    color: var(--df-text-secondary) !important;
}}

#MainMenu, footer {{
    display: none !important;
    visibility: hidden !important;
}}

/* Top Navbar (Streamlit st.navigation position="top") */
header {{
    background-color: var(--df-surface) !important;
    border-bottom: 2px solid var(--df-border) !important;
    color: var(--df-text) !important;
}}

header a,
header button,
header span,
header p,
header div {{
    color: var(--df-text) !important;
}}

header nav a,
header nav button,
header nav a span,
header nav button span {{
    font-family: var(--df-font-body) !important;
    font-weight: 600 !important;
    font-size: 15px !important;
    color: var(--df-text-secondary) !important;
    background-color: transparent !important;
    border-bottom: 3px solid transparent !important;
    border-radius: 0 !important;
    transition: color var(--df-ease), border-color var(--df-ease), background-color var(--df-ease) !important;
}}

header nav a:hover,
header nav button:hover,
header nav a:hover span,
header nav button:hover span {{
    color: var(--df-text) !important;
    background-color: var(--df-surface-raised) !important;
    border-bottom: 3px solid var(--df-accent-primary) !important;
}}

header nav a:focus-visible,
header nav button:focus-visible {{
    color: var(--df-text) !important;
    background-color: var(--df-surface-raised) !important;
    outline: 2px solid var(--df-accent-primary) !important;
    outline-offset: -2px !important;
}}

header nav a[aria-current="page"],
header nav button[aria-current="page"],
header nav a[aria-current="page"] span,
header nav button[aria-current="page"] span {{
    color: var(--df-text) !important;
    background-color: transparent !important;
    border-bottom: 3px solid var(--df-accent-primary) !important;
}}

/* Clear fixed top navbar so brand bar & content sit cleanly below it */
.block-container {{
    max-width: 1180px;
    padding: 4.75rem 2rem 3.5rem !important;
}}

/* Headings, Body & German Text */
h1, h2, h3, .df-title, .df-large-title {{
    font-family: var(--df-font-display) !important;
    color: var(--df-text) !important;
    line-height: 1.15 !important;
    letter-spacing: -0.02em !important;
}}

.df-title, .df-large-title {{
    font-size: 32px !important;
    font-weight: 700 !important;
    margin: 0 0 0.25rem 0 !important;
}}

.df-headline {{
    font-family: var(--df-font-display) !important;
    font-size: 20px !important;
    font-weight: 700 !important;
    color: var(--df-text) !important;
    line-height: 1.25 !important;
}}

.df-german, .df-prompt-text {{
    font-family: var(--df-font-body) !important;
    font-size: 21px !important;
    line-height: 1.6 !important;
    font-weight: 500 !important;
    color: var(--df-text) !important;
    margin: 0;
}}

.df-eyebrow, .df-section-label {{
    font-family: var(--df-font-mono) !important;
    font-size: 11.5px !important;
    font-weight: 700 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
    color: var(--df-text-secondary) !important;
}}

.df-meta, .df-subtitle, .df-caption {{
    font-family: var(--df-font-body) !important;
    font-size: 14px !important;
    color: var(--df-text-secondary) !important;
}}

/* CSS-Only Decorative Pattern Blocks (max 1 per screen) */
.df-pattern-dots {{
    background-image: radial-gradient(var(--df-border) 1.5px, transparent 1.5px);
    background-size: 10px 10px;
}}

.df-pattern-grid {{
    background-image:
        linear-gradient(to right, var(--df-border) 1px, transparent 1px),
        linear-gradient(to bottom, var(--df-border) 1px, transparent 1px);
    background-size: 14px 14px;
}}

.df-pattern-lines {{
    background-image: repeating-linear-gradient(
        -45deg,
        transparent,
        transparent 6px,
        var(--df-border) 6px,
        var(--df-border) 7px
    );
}}

.df-pattern-checker {{
    background-image: conic-gradient(
        var(--df-surface-raised) 90deg,
        transparent 90deg 180deg,
        var(--df-surface-raised) 180deg 270deg,
        transparent 270deg
    );
    background-size: 16px 16px;
}}

/* Global Widget Styling (sharp corners, 2px borders, hard shadows) */
/* Use descendant selectors so buttons wrapped in tooltip containers (e.g. help=...) are styled too */
.stButton button,
.stFormSubmitButton button,
.stDownloadButton button {{
    border-radius: var(--df-radius) !important;
    font-family: var(--df-font-body) !important;
    font-weight: 700 !important;
    font-size: 15px !important;
    min-height: 40px !important;
    padding: 0.45rem 1.1rem !important;
    background-color: var(--df-surface) !important;
    color: var(--df-text) !important;
    border: 2px solid var(--df-border) !important;
    transition: transform var(--df-ease), box-shadow var(--df-ease), background-color var(--df-ease), border-color var(--df-ease), color var(--df-ease) !important;
}}

.stButton button p,
.stButton button span,
.stFormSubmitButton button p,
.stFormSubmitButton button span,
.stDownloadButton button p,
.stDownloadButton button span {{
    color: var(--df-text) !important;
}}

.stButton button:hover:not(:disabled),
.stFormSubmitButton button:hover:not(:disabled),
.stDownloadButton button:hover:not(:disabled) {{
    background-color: var(--df-surface-raised) !important;
    border-color: var(--df-link-accent) !important;
    color: var(--df-link-accent) !important;
}}

.stButton button:hover:not(:disabled) p,
.stButton button:hover:not(:disabled) span,
.stFormSubmitButton button:hover:not(:disabled) p,
.stFormSubmitButton button:hover:not(:disabled) span {{
    color: var(--df-link-accent) !important;
}}

.stButton button:focus-visible,
.stFormSubmitButton button:focus-visible,
.stDownloadButton button:focus-visible,
input:focus-visible,
textarea:focus-visible,
select:focus-visible {{
    outline: 3px solid var(--df-accent-primary) !important;
    outline-offset: 2px !important;
}}

.stButton button:disabled,
.stFormSubmitButton button:disabled,
.stDownloadButton button:disabled {{
    opacity: 0.48 !important;
    cursor: not-allowed !important;
    background-color: var(--df-surface) !important;
    color: var(--df-text-secondary) !important;
    border-color: var(--df-border) !important;
    box-shadow: none !important;
}}

.stButton button:disabled p,
.stButton button:disabled span,
.stFormSubmitButton button:disabled p,
.stFormSubmitButton button:disabled span {{
    color: var(--df-text-secondary) !important;
}}

/* Primary Buttons (yellow fill, navy ink, hard shadow) */
.stButton button[kind="primary"],
.stFormSubmitButton button[kind="primary"] {{
    background-color: var(--df-accent-primary) !important;
    color: var(--df-accent-primary-fg) !important;
    border: 2px solid var(--df-border) !important;
    box-shadow: var(--df-shadow) !important;
}}

.stButton button[kind="primary"] p,
.stButton button[kind="primary"] span,
.stFormSubmitButton button[kind="primary"] p,
.stFormSubmitButton button[kind="primary"] span {{
    background-color: transparent !important;
    color: var(--df-accent-primary-fg) !important;
}}

.stButton button[kind="primary"]:hover:not(:disabled),
.stFormSubmitButton button[kind="primary"]:hover:not(:disabled) {{
    background-color: var(--df-accent-primary) !important;
    border-color: var(--df-border) !important;
    color: var(--df-accent-primary-fg) !important;
    transform: translate(2px, 2px) !important;
    box-shadow: var(--df-shadow-hover) !important;
}}

.stButton button[kind="primary"]:hover:not(:disabled) p,
.stButton button[kind="primary"]:hover:not(:disabled) span,
.stFormSubmitButton button[kind="primary"]:hover:not(:disabled) p,
.stFormSubmitButton button[kind="primary"]:hover:not(:disabled) span {{
    color: var(--df-accent-primary-fg) !important;
}}

.stButton button[kind="primary"]:active:not(:disabled),
.stFormSubmitButton button[kind="primary"]:active:not(:disabled) {{
    transform: translate(4px, 4px) !important;
    box-shadow: none !important;
}}

/* Inputs, Placeholders, Textareas, Selectboxes */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea {{
    background-color: var(--df-surface-raised) !important;
    color: var(--df-text) !important;
    border: 2px solid var(--df-border) !important;
    border-radius: var(--df-radius) !important;
    font-family: var(--df-font-body) !important;
}}

.stTextInput input::placeholder,
.stNumberInput input::placeholder,
.stTextArea textarea::placeholder {{
    color: var(--df-text-secondary) !important;
    opacity: 0.9 !important;
}}

.stTextArea textarea {{
    font-size: 20px !important;
    line-height: 1.6 !important;
    padding: 14px 16px !important;
}}

.stSelectbox [role="combobox"],
.stSelectbox [role="combobox"] span,
.stSelectbox [role="combobox"] div,
[role="listbox"],
[role="listbox"] li,
[role="option"] {{
    background-color: var(--df-surface-raised) !important;
    color: var(--df-text) !important;
    border-color: var(--df-border) !important;
}}

.stSelectbox > div > div {{
    background-color: var(--df-surface-raised) !important;
    border: 2px solid var(--df-border) !important;
    border-radius: var(--df-radius) !important;
    color: var(--df-text) !important;
}}

/* Segmented Controls & Expanders */
.stSegmentedControl > div {{
    background-color: var(--df-surface) !important;
    border: 2px solid var(--df-border) !important;
    border-radius: var(--df-radius) !important;
}}

.stSegmentedControl button,
.stSegmentedControl button p,
.stSegmentedControl button span {{
    color: var(--df-text) !important;
}}

.stSegmentedControl button[aria-checked="true"],
.stSegmentedControl button[aria-checked="true"] p,
.stSegmentedControl button[aria-checked="true"] span {{
    background-color: var(--df-accent-primary) !important;
    color: var(--df-accent-primary-fg) !important;
}}

.stExpander {{
    background-color: var(--df-surface) !important;
    border: 2px solid var(--df-border) !important;
    border-radius: var(--df-radius) !important;
}}

/* Stable .st-key-* Containers */
.st-key-brand_bar {{
    border-bottom: 2px solid var(--df-border);
    padding-bottom: 0.75rem;
    margin-top: 0.25rem;
    margin-bottom: 1.25rem;
}}

.st-key-df_card_box,
.st-key-df_editor_panel,
.st-key-df_instructions_panel,
.st-key-df_output_panel,
[class*="st-key-df_panel_"] {{
    background-color: var(--df-surface) !important;
    border: 2px solid var(--df-border) !important;
    border-radius: var(--df-radius) !important;
    padding: 18px 20px !important;
    box-shadow: var(--df-shadow) !important;
}}

.st-key-df_btn_ghost button {{
    background-color: transparent !important;
    border: none !important;
    color: var(--df-text-secondary) !important;
    box-shadow: none !important;
}}

.st-key-df_btn_ghost button p,
.st-key-df_btn_ghost button span {{
    color: var(--df-text-secondary) !important;
}}

.st-key-df_btn_ghost button:hover:not(:disabled),
.st-key-df_btn_ghost button:hover:not(:disabled) p,
.st-key-df_btn_ghost button:hover:not(:disabled) span {{
    background-color: transparent !important;
    color: var(--df-text) !important;
    text-decoration: underline !important;
}}

.st-key-df_btn_destructive button,
.st-key-df_btn_destructive button p,
.st-key-df_btn_destructive button span {{
    background-color: var(--df-error-bg) !important;
    color: var(--df-error) !important;
    border-color: var(--df-error) !important;
    box-shadow: none !important;
}}

/* Cards & Badges rendered in HTML */
.df-card {{
    background-color: var(--df-surface);
    border: 2px solid var(--df-border);
    border-radius: var(--df-radius);
    padding: 16px 18px;
    margin: 0.65rem 0;
    box-shadow: var(--df-shadow);
    transition: border-color var(--df-ease), box-shadow var(--df-ease), transform var(--df-ease);
}}

.df-card:hover {{
    border-color: var(--df-accent-primary);
    box-shadow: var(--df-shadow-yellow);
    transform: translate(-1px, -1px);
}}

.df-prompt-card {{
    background-color: var(--df-surface);
    border: 2px solid var(--df-border);
    border-left: 5px solid var(--df-accent-primary);
    border-radius: var(--df-radius);
    padding: 18px 20px;
    margin: 0.75rem 0;
    box-shadow: var(--df-shadow);
}}

.df-badge {{
    display: inline-block;
    font-family: var(--df-font-mono);
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: 2px;
    border: 2px solid var(--df-border);
    background-color: var(--df-surface-raised);
    color: var(--df-text);
    margin-right: 6px;
}}

.df-badge-yellow {{
    background-color: var(--df-accent-primary);
    color: var(--df-accent-primary-fg);
    border-color: var(--df-accent-primary);
}}

.df-badge-green {{ background-color: var(--df-correct-bg); color: var(--df-correct); border-color: var(--df-correct); }}
.df-badge-amber {{ background-color: var(--df-warning-bg); color: var(--df-warning); border-color: var(--df-warning); }}
.df-badge-red {{ background-color: var(--df-error-bg); color: var(--df-error); border-color: var(--df-error); }}

.df-stat-box {{
    background-color: var(--df-surface);
    border: 2px solid var(--df-border);
    border-radius: var(--df-radius);
    padding: 14px 16px;
    box-shadow: var(--df-shadow);
}}

.df-stat-val {{
    font-family: var(--df-font-display);
    font-size: 30px;
    font-weight: 700;
    color: var(--df-text);
    line-height: 1.15;
    margin: 4px 0;
}}

.df-progress-track {{
    width: 100%;
    height: 8px;
    background-color: var(--df-surface-raised);
    border: 1px solid var(--df-border);
    border-radius: 2px;
    overflow: hidden;
    margin-top: 8px;
}}

.df-progress-fill {{
    height: 100%;
    background-color: var(--df-accent-primary);
}}

.df-corrected {{
    background-color: var(--df-surface-raised);
    border: 2px solid var(--df-border);
    border-radius: var(--df-radius);
    padding: 14px 16px;
    font-size: 20px;
    line-height: 1.6;
    color: var(--df-text);
}}

hr {{
    border: none !important;
    border-top: 2px solid var(--df-border) !important;
}}

/* Mobile (<768px) */
@media (max-width: 767px) {{
    .block-container {{
        padding: 4.5rem 16px 3rem !important;
    }}

    .stButton > button,
    .stFormSubmitButton > button,
    .stTextInput input,
    .stSelectbox [role="combobox"] {{
        min-height: 44px !important;
    }}
}}
</style>
"""
    st.markdown(css, unsafe_allow_html=True)
