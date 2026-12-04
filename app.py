"""DeutschFlow — Minimalist personal German translation trainer."""

from __future__ import annotations

import html
import json
import os
import random

import streamlit as st
import streamlit.components.v1 as components

from ai_service import (
    AIServiceError,
    DEFAULT_AI_PROVIDER,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    ENV_PATH,
    get_ai_service,
    save_api_settings,
)
from db import (
    PERSONAL_SENTENCE_LEVELS,
    PERSONAL_SENTENCE_SOURCES,
    VALID_LEVELS,
    add_personal_sentence,
    add_vocabulary,
    create_sentence,
    delete_personal_sentence,
    delete_vocab_link,
    delete_vocabulary,
    get_learning_stats,
    get_personal_sentence,
    get_recent_sentences_for_vocab,
    get_sentence,
    get_vocab_graph,
    get_vocabulary,
    init_db,
    list_favorite_sentences,
    list_personal_sentences,
    list_vocabulary,
    mark_personal_sentence_reviewed,
    recognize_local_vocab_links,
    save_attempt,
    set_personal_sentence_favorite,
    set_sentence_favorite,
    update_personal_sentence,
    update_vocabulary,
    upsert_vocab_link,
)
from tts_service import TTSServiceError, synthesize_sync

# ---------------------------------------------------------------------------
# Page setup & minimalist dark styling
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="DeutschFlow — Personal German Studio",
    page_icon="🇩🇪",
    layout="wide",
    initial_sidebar_state="expanded",
)

def _inject_theme_css(theme: str = "light") -> None:
    if theme == "dark":
        tokens = """
        --df-bg: #161916;
        --df-surface: #202420;
        --df-surface-muted: #2A2F2A;
        --df-border: #313731;
        --df-border-strong: #434B43;
        --df-text: #F2F0EA;
        --df-text-secondary: #A2A8A1;
        --df-accent: #529978;
        --df-accent-hover: #63AC8A;
        --df-accent-soft: rgba(82, 153, 120, 0.16);
        --df-accent-fg: #0F1713;
        """
    else:
        tokens = """
        --df-bg: #F8F7F3;
        --df-surface: #FFFFFF;
        --df-surface-muted: #EFECE4;
        --df-border: #E5E2D9;
        --df-border-strong: #D0CBC0;
        --df-text: #242824;
        --df-text-secondary: #686E68;
        --df-accent: #285943;
        --df-accent-hover: #1E4634;
        --df-accent-soft: #E5EFEA;
        --df-accent-fg: #FFFFFF;
        """

    css = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {{
    {tokens}
    --df-sans: "Inter", -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
}}

html, body, [data-testid="stAppViewContainer"], .stApp {{
    background-color: var(--df-bg) !important;
    color: var(--df-text) !important;
    font-family: var(--df-sans) !important;
    -webkit-font-smoothing: antialiased;
}}

[data-testid="stSidebar"] {{
    background-color: var(--df-surface) !important;
    border-right: 1px solid var(--df-border) !important;
}}

#MainMenu, footer {{
    visibility: hidden;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
}}

.block-container {{
    max-width: 920px;
    padding-top: 1.6rem;
    padding-bottom: 3.5rem;
}}

.df-title {{
    font-family: var(--df-sans) !important;
    font-size: 1.75rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    color: var(--df-text);
    margin: 0;
    line-height: 1.2;
}}

.df-subtitle {{
    font-family: var(--df-sans);
    font-size: 0.92rem;
    color: var(--df-text-secondary);
    margin: 0.25rem 0 1.2rem 0;
}}

.df-card {{
    background: var(--df-surface);
    border: 1px solid var(--df-border);
    border-radius: 16px;
    padding: 1.1rem 1.3rem;
    margin: 0.65rem 0;
    box-shadow: 0 1px 3px rgba(36, 40, 36, 0.04);
}}

.df-prompt-card {{
    background: var(--df-surface);
    border: 1px solid var(--df-border);
    border-left: 4px solid var(--df-accent);
    border-radius: 16px;
    padding: 1.3rem 1.5rem;
    margin: 0.85rem 0 1rem 0;
    box-shadow: 0 4px 16px rgba(36, 40, 36, 0.05);
}}

.df-prompt-text {{
    font-family: var(--df-sans);
    font-size: 1.25rem;
    line-height: 1.5;
    font-weight: 500;
    color: var(--df-text);
    margin: 0.45rem 0 0 0;
    letter-spacing: -0.012em;
}}

.df-meta {{
    font-size: 0.8rem;
    color: var(--df-text-secondary);
    font-weight: 500;
}}

.df-badge {{
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 700;
    background: var(--df-accent-soft);
    color: var(--df-accent);
    border: 1px solid transparent;
    margin-right: 0.4rem;
}}

.df-badge-green {{ background: #E3F0E7; color: #1F5134; }}
.df-badge-amber {{ background: #F8EED8; color: #7D5210; }}
.df-badge-red {{ background: #F9E4E2; color: #8E2A23; }}

.df-vocab-target {{
    font-size: 1.08rem;
    font-weight: 700;
    color: var(--df-text);
}}

.df-vocab-meaning {{
    color: var(--df-text-secondary);
    font-size: 0.92rem;
    line-height: 1.45;
}}

.df-corrected {{
    background: var(--df-bg);
    border: 1px solid var(--df-border-strong);
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
    font-size: 1.08rem;
    line-height: 1.48;
    font-weight: 600;
    color: var(--df-text);
    margin: 0.4rem 0 0.9rem 0;
}}

.df-section-label {{
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--df-text-secondary);
    margin-bottom: 0.25rem;
}}

.df-stat-box {{
    background: var(--df-surface);
    border: 1px solid var(--df-border);
    border-radius: 14px;
    padding: 0.95rem 1.1rem;
}}

.df-stat-val {{
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--df-text);
    line-height: 1.2;
    margin: 0.15rem 0;
}}

.df-progress-track {{
    width: 100%;
    height: 10px;
    border-radius: 999px;
    background: var(--df-surface-muted);
    overflow: hidden;
    margin-top: 0.45rem;
}}

.df-progress-fill {{
    height: 100%;
    border-radius: 999px;
    background: var(--df-accent);
}}

div.stButton > button,
div.stFormSubmitButton > button {{
    border-radius: 10px !important;
    font-family: var(--df-sans) !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.45rem 1rem !important;
    transition: transform 0.1s ease, background-color 0.15s ease !important;
}}

div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {{
    background-color: var(--df-accent) !important;
    border: 1px solid var(--df-accent) !important;
    color: var(--df-accent-fg) !important;
}}

div.stButton > button[kind="primary"]:hover,
div.stFormSubmitButton > button[kind="primary"]:hover {{
    background-color: var(--df-accent-hover) !important;
    border-color: var(--df-accent-hover) !important;
}}

div.stButton > button[kind="secondary"],
div.stFormSubmitButton > button[kind="secondary"] {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    color: var(--df-text) !important;
}}

div.stButton > button[kind="secondary"]:hover,
div.stFormSubmitButton > button[kind="secondary"]:hover {{
    background-color: var(--df-surface-muted) !important;
}}

[data-testid="stTextInput"] input,
[data-baseweb="select"] > div {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: 10px !important;
    color: var(--df-text) !important;
}}

[data-testid="stTextArea"] textarea {{
    background-color: var(--df-surface) !important;
    border: 1px solid var(--df-border) !important;
    border-radius: 12px !important;
    color: var(--df-text) !important;
}}

[data-testid="stExpander"],
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stForm"] {{
    border-radius: 16px !important;
    border-color: var(--df-border) !important;
    background-color: var(--df-surface) !important;
}}

hr {{
    border-color: var(--df-border) !important;
}}
</style>
"""
    st.markdown(css, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers & session state
# ---------------------------------------------------------------------------

def _init_session_state() -> None:
    defaults = {
        "nav_page": "Dashboard",
        "pending_nav": None,
        "df_theme": "light",
        "df_daily_goal": 10,
        "selected_vocab_id": None,
        "pending_vocab_id": None,
        "active_sentence_id": None,
        "latest_evaluation": None,
        "latest_user_translation": "",
        "practice_nonce": 0,
        "editing_vocab_id": None,
        "session_api_key": "",
        "session_model": DEFAULT_GEMINI_MODEL,
        "session_groq_key": "",
        "session_groq_model": DEFAULT_GROQ_MODEL,
        "session_provider": DEFAULT_AI_PROVIDER,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _apply_pending_navigation() -> None:
    if st.session_state["pending_nav"]:
        st.session_state["nav_page"] = st.session_state["pending_nav"]
        st.session_state["pending_nav"] = None
    if st.session_state["pending_vocab_id"] is not None:
        st.session_state["selected_vocab_id"] = st.session_state["pending_vocab_id"]
        st.session_state["pending_vocab_id"] = None


def _resolve_gemini_key() -> str:
    placeholder = "your_gemini_api_key_here"
    session_key = (st.session_state.get("session_api_key") or "").strip()
    if session_key and session_key != placeholder:
        return session_key
    env_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if env_key and env_key != placeholder:
        return env_key
    try:
        secret_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        return "" if secret_key == placeholder else secret_key
    except Exception:
        return ""


def _resolve_groq_key() -> str:
    placeholder = "your_groq_api_key_here"
    session_key = (st.session_state.get("session_groq_key") or "").strip()
    if session_key and session_key != placeholder:
        return session_key
    env_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if env_key and env_key != placeholder:
        return env_key
    try:
        secret_key = str(st.secrets.get("GROQ_API_KEY", "")).strip()
        return "" if secret_key == placeholder else secret_key
    except Exception:
        return ""


def _build_ai_service():
    return get_ai_service(
        api_key=_resolve_gemini_key(),
        model=st.session_state["session_model"],
        groq_api_key=_resolve_groq_key(),
        groq_model=st.session_state["session_groq_model"],
        provider=st.session_state["session_provider"],
    )


_PROVIDER_LABELS = {
    "groq_first": "Groq primary, Gemini backup (Fastest)",
    "gemini_first": "Gemini primary, Groq backup",
    "groq": "Groq only",
    "gemini": "Gemini only",
}


def _render_api_status_if_needed() -> None:
    gemini_key = _resolve_gemini_key()
    groq_key = _resolve_groq_key()
    has_any_key = bool(gemini_key or groq_key)
    label = "API Settings" if has_any_key else "API Settings (API key required)"

    with st.expander(label, expanded=not has_any_key):
        if has_any_key:
            active_parts = []
            if groq_key:
                active_parts.append("Groq")
            if gemini_key:
                active_parts.append("Gemini")
            st.caption(
                f"Configured: **{' + '.join(active_parts)}** (loaded from `{ENV_PATH.name}` / environment)."
            )
        else:
            st.caption(
                f"Enter a Groq or Gemini API key below and click **Save Settings Locally** so it persists in `{ENV_PATH.name}`."
            )

        provider_options = list(_PROVIDER_LABELS.keys())
        current_provider = st.session_state["session_provider"]
        if current_provider not in provider_options:
            current_provider = "groq_first"

        with st.form("api_settings_form"):
            selected_provider = st.selectbox(
                "AI Provider Mode",
                options=provider_options,
                index=provider_options.index(current_provider),
                format_func=lambda p: _PROVIDER_LABELS[p],
            )
            c_groq1, c_groq2 = st.columns([1.4, 1])
            with c_groq1:
                groq_key_input = st.text_input(
                    "Groq API Key",
                    value=st.session_state["session_groq_key"],
                    type="password",
                    placeholder="gsk_... (saved in .env)" if groq_key else "gsk_...",
                )
            with c_groq2:
                groq_model_input = st.text_input(
                    "Groq Model",
                    value=st.session_state["session_groq_model"],
                    help="e.g. openai/gpt-oss-120b, openai/gpt-oss-20b, qwen/qwen3.8-27b",
                )

            c_gem1, c_gem2 = st.columns([1.4, 1])
            with c_gem1:
                key_input = st.text_input(
                    "Gemini API Key (optional backup)",
                    value=st.session_state["session_api_key"],
                    type="password",
                    placeholder="AIza... (saved in .env)" if gemini_key else "AIza...",
                )
            with c_gem2:
                model_input = st.text_input(
                    "Gemini Model",
                    value=st.session_state["session_model"],
                )

            c1, c2 = st.columns(2)
            with c1:
                save_local = st.form_submit_button("Save Settings Locally", type="primary", use_container_width=True)
            with c2:
                use_session = st.form_submit_button("Use for This Session Only", use_container_width=True)

        if save_local:
            eff_gemini_key = key_input.strip() or gemini_key
            eff_gemini_model = model_input.strip() or DEFAULT_GEMINI_MODEL
            eff_groq_key = groq_key_input.strip() or groq_key
            eff_groq_model = groq_model_input.strip() or DEFAULT_GROQ_MODEL
            if not eff_gemini_key and not eff_groq_key:
                st.warning("Please enter at least one API key (Groq or Gemini) to save.")
            else:
                save_api_settings(
                    api_key=eff_gemini_key,
                    model=eff_gemini_model,
                    groq_api_key=eff_groq_key,
                    groq_model=eff_groq_model,
                    provider=selected_provider,
                )
                st.session_state["session_api_key"] = ""
                st.session_state["session_groq_key"] = ""
                st.session_state["session_model"] = eff_gemini_model
                st.session_state["session_groq_model"] = eff_groq_model
                st.session_state["session_provider"] = selected_provider
                st.success(f"Saved locally to `{ENV_PATH.name}`.")
                st.rerun()

        if use_session:
            if key_input.strip():
                st.session_state["session_api_key"] = key_input.strip()
            if groq_key_input.strip():
                st.session_state["session_groq_key"] = groq_key_input.strip()
            if model_input.strip():
                st.session_state["session_model"] = model_input.strip()
            if groq_model_input.strip():
                st.session_state["session_groq_model"] = groq_model_input.strip()
            st.session_state["session_provider"] = selected_provider
            st.rerun()


def _verdict_badge(verdict: str) -> str:
    if verdict == "correct":
        return '<span class="df-badge df-badge-green">Valid Translation</span>'
    if verdict == "minor_issues":
        return '<span class="df-badge df-badge-amber">Minor Issues</span>'
    return '<span class="df-badge df-badge-red">Needs Work</span>'


def _render_german_reader(text: str, key_prefix: str) -> None:
    """Render Listen / Slow German audio buttons using edge-tts with browser speech fallback."""
    cleaned = (text or "").strip()
    if not cleaned:
        return
    c1, c2, _ = st.columns([1.1, 1.0, 3.9])
    play_normal = c1.button("🔊 Listen", key=f"{key_prefix}_tts_norm", use_container_width=True)
    play_slow = c2.button("🐢 Slow", key=f"{key_prefix}_tts_slow", use_container_width=True)
    if play_normal or play_slow:
        rate = "-20%" if play_slow else "+0%"
        try:
            audio_bytes = synthesize_sync(cleaned, rate=rate)
            if audio_bytes:
                st.audio(audio_bytes, format="audio/mp3", autoplay=True)
                return
        except (TTSServiceError, Exception):
            pass
        js_text = json.dumps(cleaned)
        js_rate = "0.78" if play_slow else "1.0"
        components.html(
            f"""<script>
            if ('speechSynthesis' in window) {{
              window.speechSynthesis.cancel();
              const u = new SpeechSynthesisUtterance({js_text});
              u.lang = 'de-DE';
              u.rate = {js_rate};
              window.speechSynthesis.speak(u);
            }}
            </script>""",
            height=0,
        )


def _render_feedback_block(
    *,
    evaluation: dict,
    reference_german: str,
    user_translation: str,
) -> None:
    """Render structured AI evaluation with separate grammar & semantic status."""
    verdict_html = _verdict_badge(evaluation["verdict"])
    st.markdown(verdict_html, unsafe_allow_html=True)

    col_gram, col_sem = st.columns(2)
    with col_gram:
        gram_ok = bool(evaluation["grammar_correct"])
        gram_badge = (
            '<span class="df-badge df-badge-green">Grammar: Correct</span>'
            if gram_ok
            else '<span class="df-badge df-badge-red">Grammar: Errors found</span>'
        )
        st.markdown(
            f'<div class="df-card">{gram_badge}<div style="margin-top:0.55rem;color:#55524A;font-size:0.93rem;line-height:1.45;">'
            f'{html.escape(evaluation["grammar_summary"])}</div></div>',
            unsafe_allow_html=True,
        )
    with col_sem:
        sem_ok = bool(evaluation["semantic_accurate"])
        sem_badge = (
            '<span class="df-badge df-badge-green">Meaning: Accurate</span>'
            if sem_ok
            else '<span class="df-badge df-badge-amber">Meaning: Check nuance</span>'
        )
        st.markdown(
            f'<div class="df-card">{sem_badge}<div style="margin-top:0.55rem;color:#55524A;font-size:0.93rem;line-height:1.45;">'
            f'{html.escape(evaluation["semantic_summary"])}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="df-section-label">Your submission</div>', unsafe_allow_html=True)
    st.caption(user_translation)

    st.markdown('<div class="df-section-label">Corrected German</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="df-corrected">{html.escape(evaluation["corrected_german"])}</div>',
        unsafe_allow_html=True,
    )
    _render_german_reader(evaluation["corrected_german"], key_prefix=f"corr_{abs(hash(evaluation['corrected_german'])) % 100000}")

    with st.container(border=True):
        st.markdown("**Grammar explanations**")
        st.write(evaluation["grammar_feedback"] or "No grammatical mistakes.")

        st.markdown("**Word order**")
        st.write(evaluation["word_order_feedback"] or "Word order is natural and correct.")

        if evaluation.get("natural_expressions"):
            st.markdown("**Optional stylistic improvements**")
            st.write(evaluation["natural_expressions"])

        alternatives: list[str] = list(evaluation.get("alternatives") or [])
        if reference_german and reference_german not in alternatives and reference_german != evaluation["corrected_german"]:
            alternatives.append(reference_german)

        if alternatives:
            st.markdown("**Alternative valid translations**")
            for idx, alt in enumerate(alternatives):
                st.markdown(f"- {alt}")
                _render_german_reader(alt, key_prefix=f"alt_{idx}_{abs(hash(alt)) % 100000}")


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

def render_practice_view() -> None:
    vocab_items = list_vocabulary()
    if not vocab_items:
        st.info("Your vocabulary collection is empty. Add a few German words or expressions first.")
        if st.button("Go to Vocabulary", type="primary"):
            st.session_state["pending_nav"] = "Vocabulary"
            st.rerun()
        return

    # Selection bar
    col_filter, col_select, col_rand = st.columns([1.1, 3.2, 1.0])
    with col_filter:
        level_filter = st.selectbox("Level", ["All", *VALID_LEVELS], key="practice_level_filter")

    filtered_vocab = [
        item for item in vocab_items if level_filter == "All" or item["level"] == level_filter
    ]
    if not filtered_vocab:
        st.warning(f"No vocabulary items found for level {level_filter}.")
        return

    vocab_by_id = {item["id"]: item for item in filtered_vocab}
    option_ids = list(vocab_by_id.keys())

    current_vocab_id = st.session_state.get("selected_vocab_id")
    if current_vocab_id not in vocab_by_id:
        current_vocab_id = option_ids[0]
        st.session_state["selected_vocab_id"] = current_vocab_id

    with col_select:
        selected_id = st.selectbox(
            "Target expression",
            options=option_ids,
            index=option_ids.index(current_vocab_id),
            format_func=lambda vid: f"{vocab_by_id[vid]['german']} ({vocab_by_id[vid]['level']})",
            key="practice_vocab_select",
        )
        st.session_state["selected_vocab_id"] = selected_id

    with col_rand:
        st.write("")
        st.write("")
        if st.button("Random", use_container_width=True, help="Pick a random vocabulary item"):
            chosen = random.choice(option_ids)
            st.session_state["pending_vocab_id"] = chosen
            st.rerun()

    selected_vocab = vocab_by_id[selected_id]

    # Target vocabulary card (visible by default per user preference)
    grammar_line = (
        f'<div class="df-meta" style="margin-top:0.35rem;">Grammar: {html.escape(selected_vocab["grammar_info"])}</div>'
        if selected_vocab["grammar_info"]
        else ""
    )
    st.markdown(
        f"""
        <div class="df-card">
            <div>
                <span class="df-badge">{html.escape(selected_vocab["level"])}</span>
                <span class="df-vocab-target">{html.escape(selected_vocab["german"])}</span>
            </div>
            <div class="df-vocab-meaning" style="margin-top:0.3rem;">
                {html.escape(selected_vocab["english"])}
            </div>
            {grammar_line}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("Generate English Challenge", type="primary", use_container_width=True):
        try:
            ai = _build_ai_service()
            recent = get_recent_sentences_for_vocab(selected_vocab["id"], limit=8)
            with st.spinner("Generating natural English sentence..."):
                challenge = ai.generate_challenge(
                    german_expression=selected_vocab["german"],
                    english_meaning=selected_vocab["english"],
                    grammar_info=selected_vocab["grammar_info"],
                    level=selected_vocab["level"],
                    recent_sentences=recent,
                )
            sentence_id = create_sentence(
                vocab_id=selected_vocab["id"],
                english_prompt=challenge.english_prompt,
                reference_german=challenge.reference_german,
                level=selected_vocab["level"],
                context_tag=challenge.context_tag,
                structure_tag=challenge.structure_tag,
            )
            st.session_state["active_sentence_id"] = sentence_id
            st.session_state["latest_evaluation"] = None
            st.session_state["latest_user_translation"] = ""
            st.session_state["practice_nonce"] += 1
            st.rerun()
        except AIServiceError as exc:
            st.error(str(exc))

    # Active sentence challenge
    active_sentence_id = st.session_state.get("active_sentence_id")
    if not active_sentence_id:
        st.caption("Click **Generate English Challenge** to start translating.")
        return

    sentence = get_sentence(active_sentence_id)
    if not sentence:
        st.session_state["active_sentence_id"] = None
        return

    meta_parts = [sentence["level"]]
    if sentence["context_tag"]:
        meta_parts.append(sentence["context_tag"])
    if sentence["structure_tag"]:
        meta_parts.append(sentence["structure_tag"])
    if sentence["vocab_id"] != selected_vocab["id"]:
        meta_parts.append(f"Target: {sentence['vocab_german']}")

    st.markdown(
        f"""
        <div class="df-prompt-card">
            <div class="df-meta">{html.escape(" · ".join(meta_parts))}</div>
            <p class="df-prompt-text">{html.escape(sentence["english_prompt"])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    input_key = f"translation_input_{sentence['id']}_{st.session_state['practice_nonce']}"
    with st.form(key=f"translation_form_{sentence['id']}_{st.session_state['practice_nonce']}"):
        user_translation = st.text_area(
            "Your German translation",
            height=115,
            placeholder="Write your German translation here...",
            key=input_key,
        )
        submitted = st.form_submit_button("Check Translation", type="primary", use_container_width=True)

    if submitted:
        cleaned = user_translation.strip()
        if not cleaned:
            st.warning("Please enter a German translation before submitting.")
        else:
            try:
                ai = _build_ai_service()
                with st.spinner("Evaluating grammar and meaning..."):
                    result = ai.evaluate_translation(
                        english_prompt=sentence["english_prompt"],
                        user_translation=cleaned,
                        target_german=sentence["vocab_german"],
                        target_english=sentence["vocab_english"],
                        target_grammar_info=sentence["vocab_grammar_info"],
                        reference_german=sentence["reference_german"],
                        level=sentence["level"],
                    )
                save_attempt(
                    sentence_id=sentence["id"],
                    user_translation=cleaned,
                    verdict=result.verdict,
                    grammar_correct=result.grammar_correct,
                    semantic_accurate=result.semantic_accurate,
                    grammar_summary=result.grammar_summary,
                    semantic_summary=result.semantic_summary,
                    score=result.score,
                    corrected_german=result.corrected_german,
                    grammar_feedback=result.grammar_feedback,
                    word_order_feedback=result.word_order_feedback,
                    natural_expressions=result.natural_expressions,
                    alternatives=result.alternatives,
                )
                st.session_state["latest_evaluation"] = {
                    "verdict": result.verdict,
                    "grammar_correct": result.grammar_correct,
                    "semantic_accurate": result.semantic_accurate,
                    "grammar_summary": result.grammar_summary,
                    "semantic_summary": result.semantic_summary,
                    "score": result.score,
                    "corrected_german": result.corrected_german,
                    "grammar_feedback": result.grammar_feedback,
                    "word_order_feedback": result.word_order_feedback,
                    "natural_expressions": result.natural_expressions,
                    "alternatives": result.alternatives,
                }
                st.session_state["latest_user_translation"] = cleaned
                st.rerun()
            except AIServiceError as exc:
                st.error(str(exc))

    # Show evaluation + Favorite toggle ONLY after submission
    evaluation = st.session_state.get("latest_evaluation")
    if evaluation:
        st.divider()
        header_col, fav_col = st.columns([3, 1.4])
        with header_col:
            st.subheader("Evaluation")
        with fav_col:
            is_fav = bool(sentence["is_favorite"])
            fav_label = "★ Favorited" if is_fav else "☆ Save to Favorites"
            if st.button(fav_label, key=f"fav_btn_{sentence['id']}", use_container_width=True):
                set_sentence_favorite(sentence["id"], not is_fav)
                st.rerun()

        _render_feedback_block(
            evaluation=evaluation,
            reference_german=sentence["reference_german"],
            user_translation=st.session_state.get("latest_user_translation", ""),
        )


def _render_personal_sentence_card(item: dict, key_prefix: str) -> None:
    """Render a saved personal sentence card with favorite, edit, delete, and practice."""
    is_fav = bool(item["is_favorite"])
    meta_parts = [item["level"], item["source_type"]]
    if item.get("created_at"):
        meta_parts.append(f"Added {str(item['created_at'])[:10]}")
    if item.get("last_reviewed_at"):
        meta_parts.append(f"Reviewed {str(item['last_reviewed_at'])[:10]}")

    url_html = ""
    raw_url = (item.get("source_url") or "").strip()
    if raw_url.startswith(("http://", "https://")):
        safe_url = html.escape(raw_url, quote=True)
        url_html = f' · <a href="{safe_url}" target="_blank" rel="noopener noreferrer">Source link ↗</a>'

    english_html = (
        f'<div class="df-vocab-meaning" style="margin-top:0.45rem;">{html.escape(item["english_translation"])}</div>'
        if item.get("english_translation")
        else ""
    )
    notes_html = (
        f'<div class="df-meta" style="margin-top:0.35rem;">Note: {html.escape(item["notes"])}</div>'
        if item.get("notes")
        else ""
    )

    st.markdown(
        f"""
        <div class="df-card">
            <div class="df-meta">
                <span class="df-badge">{html.escape(item["level"])}</span>
                {html.escape(" · ".join(meta_parts[1:]))}{url_html}
            </div>
            <p class="df-prompt-text" style="font-size:1.18rem;margin-top:0.45rem;">{html.escape(item["german_text"])}</p>
            {english_html}
            {notes_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_german_reader(item["german_text"], key_prefix=f"{key_prefix}_tts_{item['id']}")

    c_fav, c_prac, c_edit, c_del = st.columns([1.0, 1.3, 1.0, 1.0])
    with c_fav:
        star_label = "★ Favorited" if is_fav else "☆ Favorite"
        if st.button(star_label, key=f"{key_prefix}_fav_{item['id']}", use_container_width=True):
            set_personal_sentence_favorite(item["id"], not is_fav)
            st.rerun()
    with c_prac:
        if st.button("Practice", key=f"{key_prefix}_prac_{item['id']}", use_container_width=True):
            st.session_state["ps_practice_id"] = item["id"]
            st.session_state["ps_practice_eval"] = None
            st.session_state["ps_practice_user_text"] = ""
            prompt = (item.get("english_translation") or "").strip()
            if prompt:
                st.session_state["ps_practice_prompt"] = prompt
                st.rerun()
            else:
                try:
                    ai = _build_ai_service()
                    with st.spinner("Generating English prompt..."):
                        prompt = ai.generate_english_prompt_from_german(
                            german_sentence=item["german_text"],
                            level=item["level"],
                        )
                    st.session_state["ps_practice_prompt"] = prompt
                    st.rerun()
                except AIServiceError as exc:
                    st.error(str(exc))
    with c_edit:
        if st.button("Edit", key=f"{key_prefix}_edit_{item['id']}", use_container_width=True):
            st.session_state["ps_editing_id"] = (
                None if st.session_state.get("ps_editing_id") == item["id"] else item["id"]
            )
            st.rerun()
    with c_del:
        if st.button("Delete", key=f"{key_prefix}_del_{item['id']}", use_container_width=True):
            st.session_state["ps_confirm_delete_id"] = item["id"]
            st.rerun()

    if st.session_state.get("ps_confirm_delete_id") == item["id"]:
        st.warning(f'Delete "{item["german_text"]}"? This cannot be undone.')
        dc1, dc2, _ = st.columns([1.2, 1.2, 2.6])
        with dc1:
            if st.button("Confirm Delete", key=f"{key_prefix}_cdel_{item['id']}", type="primary", use_container_width=True):
                delete_personal_sentence(item["id"])
                st.session_state["ps_confirm_delete_id"] = None
                if st.session_state.get("ps_practice_id") == item["id"]:
                    st.session_state["ps_practice_id"] = None
                st.toast("Sentence deleted.")
                st.rerun()
        with dc2:
            if st.button("Cancel", key=f"{key_prefix}_ccl_{item['id']}", use_container_width=True):
                st.session_state["ps_confirm_delete_id"] = None
                st.rerun()

    if st.session_state.get("ps_editing_id") == item["id"]:
        with st.form(key=f"{key_prefix}_edit_form_{item['id']}"):
            eg = st.text_area("German sentence *", value=item["german_text"], height=80)
            ee = st.text_input("English translation (optional)", value=item["english_translation"])
            ec1, ec2 = st.columns(2)
            with ec1:
                src_idx = (
                    PERSONAL_SENTENCE_SOURCES.index(item["source_type"])
                    if item["source_type"] in PERSONAL_SENTENCE_SOURCES
                    else PERSONAL_SENTENCE_SOURCES.index("Other")
                )
                esrc = st.selectbox("Source", PERSONAL_SENTENCE_SOURCES, index=src_idx)
            with ec2:
                lvl_idx = (
                    PERSONAL_SENTENCE_LEVELS.index(item["level"])
                    if item["level"] in PERSONAL_SENTENCE_LEVELS
                    else PERSONAL_SENTENCE_LEVELS.index("Unknown")
                )
                elvl = st.selectbox("Level", PERSONAL_SENTENCE_LEVELS, index=lvl_idx)
            eurl = st.text_input("Source URL (optional)", value=item["source_url"])
            enotes = st.text_input("Personal notes (optional)", value=item["notes"])
            efav = st.checkbox("Favorite ★", value=is_fav)
            sc1, sc2 = st.columns(2)
            with sc1:
                save_edit = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
            with sc2:
                cancel_edit = st.form_submit_button("Cancel", use_container_width=True)
            if save_edit:
                try:
                    update_personal_sentence(
                        item["id"],
                        german_text=eg,
                        english_translation=ee,
                        source_type=esrc,
                        source_url=eurl,
                        level=elvl,
                        notes=enotes,
                        is_favorite=efav,
                    )
                    st.session_state["ps_editing_id"] = None
                    st.success("Sentence updated.")
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
            if cancel_edit:
                st.session_state["ps_editing_id"] = None
                st.rerun()


def render_my_sentences_view() -> None:
    with st.expander("Add new sentence", expanded=False):
        with st.form("add_personal_sentence_form", clear_on_submit=True):
            german_text = st.text_area(
                "German sentence *",
                height=85,
                placeholder="e.g. Die Bundesregierung hat neue Maßnahmen angekündigt.",
            )
            english_translation = st.text_input(
                "English translation (optional)",
                placeholder="e.g. The federal government has announced new measures.",
            )
            c1, c2 = st.columns(2)
            with c1:
                source_type = st.selectbox("Source", PERSONAL_SENTENCE_SOURCES, index=PERSONAL_SENTENCE_SOURCES.index("Other"))
            with c2:
                level = st.selectbox("Vocabulary level", PERSONAL_SENTENCE_LEVELS, index=PERSONAL_SENTENCE_LEVELS.index("Unknown"))
            source_url = st.text_input("Source URL (optional)", placeholder="https://...")
            notes = st.text_input("Personal notes (optional)", placeholder="Where you heard it or grammar note")
            is_fav = st.checkbox("Mark as Favorite ★", value=False)
            submitted = st.form_submit_button("Save Sentence", type="primary")
            if submitted:
                try:
                    add_personal_sentence(
                        german_text=german_text,
                        english_translation=english_translation,
                        source_type=source_type,
                        source_url=source_url,
                        level=level,
                        notes=notes,
                        is_favorite=is_fav,
                    )
                    st.success("Sentence saved to My Sentences.")
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))

    # Active Practice Exercise for a personal sentence
    practice_id = st.session_state.get("ps_practice_id")
    if practice_id:
        p_item = get_personal_sentence(practice_id)
        if p_item:
            prompt_text = st.session_state.get("ps_practice_prompt") or p_item["english_translation"]
            st.markdown(
                f"""
                <div class="df-prompt-card">
                    <div class="df-meta">Practice My Sentence · {html.escape(p_item["level"])} · {html.escape(p_item["source_type"])}</div>
                    <p class="df-prompt-text">{html.escape(prompt_text)}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.form(key=f"ps_practice_form_{p_item['id']}"):
                attempt = st.text_area("Your German translation", height=100, placeholder="Write your German translation here...")
                pc1, pc2 = st.columns([3, 1])
                with pc1:
                    check_btn = st.form_submit_button("Check Translation", type="primary", use_container_width=True)
                with pc2:
                    close_btn = st.form_submit_button("Close", use_container_width=True)
            if close_btn:
                st.session_state["ps_practice_id"] = None
                st.session_state["ps_practice_eval"] = None
                st.rerun()
            if check_btn:
                cleaned = attempt.strip()
                if not cleaned:
                    st.warning("Please enter a German translation.")
                else:
                    try:
                        ai = _build_ai_service()
                        eval_level = p_item["level"] if p_item["level"] in VALID_LEVELS else "B1"
                        with st.spinner("Evaluating translation..."):
                            res = ai.evaluate_translation(
                                english_prompt=prompt_text,
                                user_translation=cleaned,
                                target_german=p_item["german_text"],
                                target_english=prompt_text,
                                target_grammar_info=p_item["notes"] or "Personal saved sentence",
                                reference_german=p_item["german_text"],
                                level=eval_level,
                            )
                        mark_personal_sentence_reviewed(p_item["id"])
                        st.session_state["ps_practice_eval"] = {
                            "verdict": res.verdict,
                            "grammar_correct": res.grammar_correct,
                            "semantic_accurate": res.semantic_accurate,
                            "grammar_summary": res.grammar_summary,
                            "semantic_summary": res.semantic_summary,
                            "score": res.score,
                            "corrected_german": res.corrected_german,
                            "grammar_feedback": res.grammar_feedback,
                            "word_order_feedback": res.word_order_feedback,
                            "natural_expressions": res.natural_expressions,
                            "alternatives": res.alternatives,
                        }
                        st.session_state["ps_practice_user_text"] = cleaned
                        st.rerun()
                    except AIServiceError as exc:
                        st.error(str(exc))

            if st.session_state.get("ps_practice_eval"):
                _render_feedback_block(
                    evaluation=st.session_state["ps_practice_eval"],
                    reference_german=p_item["german_text"],
                    user_translation=st.session_state.get("ps_practice_user_text", ""),
                )
            st.divider()

    # Filters & Search
    f1, f2, f3, f4 = st.columns([2.2, 1.1, 1.1, 1.1])
    with f1:
        search = st.text_input("Search sentences", placeholder="Search German or English...", key="ps_search")
    with f2:
        level_filter = st.selectbox("Level", ["All", *PERSONAL_SENTENCE_LEVELS], key="ps_level_filter")
    with f3:
        source_filter = st.selectbox("Source", ["All", *PERSONAL_SENTENCE_SOURCES], key="ps_source_filter")
    with f4:
        sort_choice = st.selectbox("Sort", ["Newest", "Oldest"], key="ps_sort")

    fav_only = st.checkbox("Show Favorites only ★", value=False, key="ps_fav_only")

    items = list_personal_sentences(
        search=search,
        level=level_filter,
        source_type=source_filter,
        favorites_only=fav_only,
        sort_order="oldest" if sort_choice == "Oldest" else "newest",
    )
    st.caption(f"{len(items)} saved sentence{'s' if len(items) != 1 else ''}")

    if not items:
        st.info("No saved sentences found. Use **Add new sentence** above to save a German sentence.")
        return

    for item in items:
        _render_personal_sentence_card(item, key_prefix="ps")


def render_favorites_view() -> None:
    fav_tab = st.segmented_control(
        "Favorites section",
        options=["AI Challenges", "★ My Sentences"],
        default="AI Challenges",
        key="fav_subtab",
        label_visibility="collapsed",
    )
    if fav_tab == "★ My Sentences":
        col_search, col_level = st.columns([3, 1])
        with col_search:
            search = st.text_input("Search favorite sentences", placeholder="Search German or English...", key="fav_ps_search")
        with col_level:
            level_filter = st.selectbox("Level", ["All", *PERSONAL_SENTENCE_LEVELS], key="fav_ps_level")
        fav_items = list_personal_sentences(
            search=search,
            level=level_filter,
            favorites_only=True,
            sort_order="newest",
        )
        st.caption(f"{len(fav_items)} favorite personal sentence{'s' if len(fav_items) != 1 else ''}")
        if not fav_items:
            st.info("No favorite personal sentences yet. Star any sentence in **My Sentences**.")
            return
        for item in fav_items:
            _render_personal_sentence_card(item, key_prefix="fav_ps")
        return

    col_search, col_level = st.columns([3, 1])
    with col_search:
        search = st.text_input("Search favorites", placeholder="Search English, German, or context...", key="fav_search")
    with col_level:
        level_filter = st.selectbox("Level", ["All", *VALID_LEVELS], key="fav_level")

    favorites = list_favorite_sentences(search=search, level=level_filter)
    st.caption(f"{len(favorites)} saved sentence{'s' if len(favorites) != 1 else ''}")

    if not favorites:
        st.info("No favorited sentences yet. After checking a translation in Practice, click **Save to Favorites**.")
        return

    for item in favorites:
        meta_parts = [item["level"]]
        if item["context_tag"]:
            meta_parts.append(item["context_tag"])
        if item["structure_tag"]:
            meta_parts.append(item["structure_tag"])

        st.markdown(
            f"""
            <div class="df-prompt-card" style="margin-bottom:0.5rem;">
                <div class="df-meta">
                    <span class="df-badge">{html.escape(item["vocab_german"])}</span>
                    {html.escape(" · ".join(meta_parts))}
                </div>
                <p class="df-prompt-text" style="font-size:1.12rem;">{html.escape(item["english_prompt"])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        act_col1, act_col2, _ = st.columns([1.3, 1.3, 2.4])
        with act_col1:
            if st.button("Practice Again", key=f"fav_practice_{item['id']}", use_container_width=True):
                st.session_state["pending_vocab_id"] = item["vocab_id"]
                st.session_state["active_sentence_id"] = item["id"]
                st.session_state["latest_evaluation"] = None
                st.session_state["latest_user_translation"] = ""
                st.session_state["practice_nonce"] += 1
                st.session_state["pending_nav"] = "Practice"
                st.rerun()
        with act_col2:
            if st.button("Remove Favorite", key=f"fav_remove_{item['id']}", use_container_width=True):
                set_sentence_favorite(item["id"], False)
                st.rerun()

        latest = item.get("latest_attempt")
        with st.expander("View saved correction & alternatives", expanded=False):
            if latest:
                _render_feedback_block(
                    evaluation=latest,
                    reference_german=item["reference_german"],
                    user_translation=latest["user_translation"],
                )
            else:
                st.markdown("**Reference German**")
                st.write(item["reference_german"])
                _render_german_reader(item["reference_german"], key_prefix=f"fav_ref_{item['id']}")


def render_vocabulary_view() -> None:
    vocab_mode = st.segmented_control(
        "Vocabulary view",
        options=["List", "Word Graph"],
        default="List",
        key="vocab_subview",
        label_visibility="collapsed",
    )
    if vocab_mode == "Word Graph":
        render_graph_view()
        return

    existing_all = list_vocabulary()

    with st.expander("Add new word or expression", expanded=len(existing_all) == 0):
        with st.form("add_vocab_form", clear_on_submit=True):
            c1, c2 = st.columns([2.4, 1])
            with c1:
                german = st.text_input(
                    "German word or expression",
                    placeholder="e.g. sich auf jdn./etw. verlassen",
                )
            with c2:
                level = st.selectbox("Level", VALID_LEVELS, index=1)

            english = st.text_input(
                "English meaning",
                placeholder="e.g. to rely on someone/something",
            )
            grammar_info = st.text_input(
                "Grammatical information",
                placeholder="e.g. reflexive verb + auf (Akk.), inseparable",
            )
            notes = st.text_input(
                "Notes (optional)",
                placeholder="Where you saw it or usage nuance",
            )
            submitted = st.form_submit_button("Add to Vocabulary", type="primary")
            if submitted:
                if not german.strip() or not english.strip():
                    st.warning("Please provide both the German expression and its English meaning.")
                else:
                    new_id = add_vocabulary(
                        german=german,
                        english=english,
                        grammar_info=grammar_info,
                        level=level,
                        notes=notes,
                    )
                    st.session_state["selected_vocab_id"] = new_id
                    st.success(f"Added '{german.strip()}'.")
                    st.rerun()

    st.divider()

    col_search, col_level = st.columns([3, 1])
    with col_search:
        search = st.text_input("Search vocabulary", placeholder="Search German, English, or grammar...", key="vocab_search")
    with col_level:
        level_filter = st.selectbox("Level", ["All", *VALID_LEVELS], key="vocab_level_filter")

    items = list_vocabulary(search=search, level=level_filter)
    st.caption(f"{len(items)} saved entr{'y' if len(items) == 1 else 'ies'}")

    if not items:
        st.info("No vocabulary entries match your filter.")
        return

    editing_id = st.session_state.get("editing_vocab_id")

    for item in items:
        if editing_id == item["id"]:
            with st.container(border=True):
                with st.form(f"edit_vocab_form_{item['id']}"):
                    c1, c2 = st.columns([2.4, 1])
                    with c1:
                        edit_german = st.text_input("German", value=item["german"])
                    with c2:
                        edit_level = st.selectbox(
                            "Level",
                            VALID_LEVELS,
                            index=VALID_LEVELS.index(item["level"]),
                        )
                    edit_english = st.text_input("English meaning", value=item["english"])
                    edit_grammar = st.text_input("Grammatical information", value=item["grammar_info"])
                    edit_notes = st.text_input("Notes", value=item["notes"])

                    save_col, cancel_col = st.columns(2)
                    with save_col:
                        save_clicked = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
                    with cancel_col:
                        cancel_clicked = st.form_submit_button("Cancel", use_container_width=True)

                    if save_clicked:
                        if not edit_german.strip() or not edit_english.strip():
                            st.warning("German expression and English meaning cannot be empty.")
                        else:
                            update_vocabulary(
                                item["id"],
                                german=edit_german,
                                english=edit_english,
                                grammar_info=edit_grammar,
                                level=edit_level,
                                notes=edit_notes,
                            )
                            st.session_state["editing_vocab_id"] = None
                            st.rerun()
                    if cancel_clicked:
                        st.session_state["editing_vocab_id"] = None
                        st.rerun()
            continue

        grammar_html = (
            f'<div class="df-meta" style="margin-top:0.35rem;">{html.escape(item["grammar_info"])}</div>'
            if item["grammar_info"]
            else ""
        )
        notes_html = (
            f'<div class="df-meta" style="margin-top:0.2rem;">Note: {html.escape(item["notes"])}</div>'
            if item["notes"]
            else ""
        )
        st.markdown(
            f"""
            <div class="df-card" style="margin-bottom:0.45rem;">
                <div>
                    <span class="df-badge">{html.escape(item["level"])}</span>
                    <span class="df-vocab-target">{html.escape(item["german"])}</span>
                </div>
                <div class="df-vocab-meaning" style="margin-top:0.28rem;">
                    {html.escape(item["english"])}
                </div>
                {grammar_html}
                {notes_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2, b3, _ = st.columns([1.1, 0.9, 0.9, 2.5])
        with b1:
            if st.button("Practice", key=f"practice_vocab_{item['id']}", use_container_width=True):
                st.session_state["pending_vocab_id"] = item["id"]
                st.session_state["active_sentence_id"] = None
                st.session_state["latest_evaluation"] = None
                st.session_state["pending_nav"] = "Practice"
                st.rerun()
        with b2:
            if st.button("Edit", key=f"edit_vocab_{item['id']}", use_container_width=True):
                st.session_state["editing_vocab_id"] = item["id"]
                st.rerun()
        with b3:
            if st.button("Delete", key=f"del_vocab_{item['id']}", use_container_width=True):
                delete_vocabulary(item["id"])
                if st.session_state.get("selected_vocab_id") == item["id"]:
                    st.session_state["selected_vocab_id"] = None
                if st.session_state.get("active_sentence_id"):
                    if get_sentence(st.session_state["active_sentence_id"]) is None:
                        st.session_state["active_sentence_id"] = None
                        st.session_state["latest_evaluation"] = None
                st.rerun()


def _build_streamlit_graph_html(graph: dict, mode: str, search_query: str) -> str:
    payload = json.dumps(
        {
            "nodes": graph.get("nodes", []),
            "edges": graph.get("edges", []),
            "mode": mode,
            "query": search_query.strip().lower(),
        },
        ensure_ascii=False,
    )
    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; background: #171B16; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; color: #F3EFE6; overflow: hidden; }}
  #wrap {{ position: relative; width: 100%; height: 450px; background: radial-gradient(circle at 50% 45%, #232922 0%, #171B16 100%); border-radius: 16px; border: 1px solid #2E362C; overflow: hidden; }}
  canvas {{ width: 100%; height: 100%; display: block; cursor: grab; }}
  canvas:active {{ cursor: grabbing; }}
  #info {{ position: absolute; top: 12px; left: 12px; max-width: 280px; background: rgba(23, 27, 22, 0.9); border: 1px solid #394436; border-radius: 12px; padding: 10px 12px; font-size: 12px; display: none; backdrop-filter: blur(6px); }}
  #hint {{ position: absolute; bottom: 10px; left: 12px; font-size: 11px; color: rgba(243, 239, 230, 0.55); pointer-events: none; }}
</style>
</head>
<body>
<div id="wrap">
  <canvas id="c"></canvas>
  <div id="info"></div>
  <div id="hint">Drag nodes · Scroll to zoom · Click a word to inspect connections</div>
</div>
<script>
const DATA = {payload};
const REL_COLORS = {{
  word_family: "#7CC47F", shared_root: "#7CC47F", synonym: "#E3B341",
  antonym: "#F47067", theme: "#6CB6FF", collocation: "#D2A8FF",
  grammar: "#FF9E64", context: "#8DDB8C", related: "#9AA396"
}};
const LVL_COLORS = {{ A2: "#7CC47F", B1: "#E3B341", B2: "#6CB6FF" }};
const canvas = document.getElementById("c");
const info = document.getElementById("info");
const ctx = canvas.getContext("2d");

let camX = 0, camY = 0, zoom = 1, hoveredId = null, selectedId = null, dragId = null, panning = false, px = 0, py = 0, downPos = null;
const nodes = DATA.nodes.map((n, i) => {{
  const a = (i / Math.max(1, DATA.nodes.length)) * Math.PI * 2;
  const r = 90 + (i % 3) * 35;
  return {{ ...n, x: Math.cos(a) * r, y: Math.sin(a) * r, vx: 0, vy: 0, tx: null, ty: null, fx: null, fy: null, radius: 6 + Math.min(9, (n.degree || 0) * 1.8) }};
}});
const nodeMap = new Map(nodes.map(n => [n.id, n]));

function computeTree(rootId) {{
  if (!nodes.length) return;
  const adj = new Map(nodes.map(n => [n.id, []]));
  for (const e of DATA.edges) {{
    if (adj.has(e.source) && adj.has(e.target)) {{ adj.get(e.source).push(e.target); adj.get(e.target).push(e.source); }}
  }}
  const root = (rootId && nodeMap.get(rootId)) || [...nodes].sort((a, b) => (b.degree || 0) - (a.degree || 0))[0];
  const depth = new Map([[root.id, 0]]);
  const q = [root.id];
  while (q.length) {{
    const cur = q.shift(), d = depth.get(cur);
    for (const nxt of adj.get(cur) || []) {{
      if (!depth.has(nxt)) {{ depth.set(nxt, d + 1); q.push(nxt); }}
    }}
  }}
  let maxD = 0; for (const d of depth.values()) maxD = Math.max(maxD, d);
  for (const n of nodes) if (!depth.has(n.id)) depth.set(n.id, maxD + 1);
  const tiers = new Map();
  for (const n of nodes) {{
    const d = depth.get(n.id);
    if (!tiers.has(d)) tiers.set(d, []);
    tiers.get(d).push(n);
  }}
  const ts = Math.max(68, Math.min(95, 310 / Math.max(1, tiers.size)));
  const sy = -((tiers.size - 1) * ts) / 2;
  for (const [d, grp] of tiers.entries()) {{
    const y = sy + d * ts;
    const sp = Math.max(85, Math.min(135, 540 / Math.max(1, grp.length)));
    const sx = -((grp.length - 1) * sp) / 2;
    grp.forEach((n, idx) => {{ n.tx = sx + idx * sp; n.ty = y; }});
  }}
}}
if (DATA.mode === "tree") computeTree(null);

function resize() {{
  const dpr = window.devicePixelRatio || 1;
  const r = canvas.parentElement.getBoundingClientRect();
  canvas.width = Math.round(r.width * dpr);
  canvas.height = Math.round(r.height * dpr);
}}
window.addEventListener("resize", resize); resize();

function toWorld(cx, cy) {{
  const r = canvas.getBoundingClientRect();
  return {{ x: (cx - r.left - r.width / 2 - camX) / zoom, y: (cy - r.top - r.height / 2 - camY) / zoom }};
}}
function hitTest(wx, wy) {{
  for (let i = nodes.length - 1; i >= 0; i--) {{
    const n = nodes[i], r = n.radius + 7 / zoom;
    if ((wx - n.x) ** 2 + (wy - n.y) ** 2 <= r * r) return n;
  }}
  return null;
}}
function showInfo(id) {{
  if (id === null) {{ info.style.display = "none"; return; }}
  const n = nodeMap.get(id); if (!n) return;
  const links = DATA.edges.filter(e => e.source === id || e.target === id).map(e => {{
    const other = nodeMap.get(e.source === id ? e.target : e.source);
    return other ? `<li><b>${{other.german}}</b> <span style="opacity:.7">(${{e.relation_type.replace("_"," ")}})</span>${{e.reason ? " — " + e.reason : ""}}</li>` : "";
  }}).join("");
  info.innerHTML = `<div style="font-weight:700;font-size:14px;">${{n.german}} <span style="opacity:.65;font-weight:500;">(${{n.level}})</span></div>
    <div style="opacity:.85;margin:2px 0 6px;">${{n.english}}</div>
    ${{links ? `<ul style="margin:0;padding-left:16px;line-height:1.45;">${{links}}</ul>` : `<div style="opacity:.6;">No connections yet.</div>`}}`;
  info.style.display = "block";
}}

canvas.addEventListener("pointerdown", e => {{
  const w = toWorld(e.clientX, e.clientY), hit = hitTest(w.x, w.y);
  downPos = {{ x: e.clientX, y: e.clientY }};
  if (hit) {{ dragId = hit.id; hit.fx = w.x; hit.fy = w.y; }}
  else {{ panning = true; px = e.clientX - camX; py = e.clientY - camY; }}
}});
canvas.addEventListener("pointermove", e => {{
  const w = toWorld(e.clientX, e.clientY);
  if (dragId !== null) {{ const n = nodeMap.get(dragId); n.x = n.fx = w.x; n.y = n.fy = w.y; return; }}
  if (panning) {{ camX = e.clientX - px; camY = e.clientY - py; return; }}
  const hit = hitTest(w.x, w.y); hoveredId = hit ? hit.id : null; canvas.style.cursor = hit ? "pointer" : "grab";
}});
function endPtr(e) {{
  const moved = downPos ? Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) : 99;
  if (dragId !== null) {{
    const n = nodeMap.get(dragId); n.fx = n.fy = null;
    if (moved < 6) {{ selectedId = dragId; if (DATA.mode === "tree") computeTree(selectedId); showInfo(selectedId); }}
  }} else if (panning && moved < 6) {{ selectedId = null; showInfo(null); }}
  dragId = null; panning = false; downPos = null;
}}
canvas.addEventListener("pointerup", endPtr);
canvas.addEventListener("wheel", e => {{ e.preventDefault(); zoom = Math.max(0.35, Math.min(2.8, zoom * (e.deltaY < 0 ? 1.1 : 0.9))); }}, {{ passive: false }});

function tick() {{
  if (DATA.mode === "tree") {{
    for (const n of nodes) if (n.fx === null && n.tx !== null) {{ n.x += (n.tx - n.x) * 0.14; n.y += (n.ty - n.y) * 0.14; }}
  }} else {{
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {{
      const a = nodes[i], b = nodes[j];
      let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
      if (d2 < 1) {{ dx = 0.5; dy = 0.5; d2 = 0.5; }}
      const d = Math.sqrt(d2), f = 2100 / d2, fx = (dx / d) * f, fy = (dy / d) * f;
      a.vx -= fx; a.vy -= fy; b.vx += fx; b.vy += fy;
    }}
    for (const e of DATA.edges) {{
      const a = nodeMap.get(e.source), b = nodeMap.get(e.target); if (!a || !b) continue;
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.max(1, Math.hypot(dx, dy));
      const s = (d - (115 - (e.strength || 0.7) * 28)) * 0.032, fx = (dx / d) * s, fy = (dy / d) * s;
      a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
    }}
    for (const n of nodes) {{
      if (n.fx !== null) {{ n.vx = n.vy = 0; continue; }}
      n.vx = (n.vx - n.x * 0.008) * 0.82; n.vy = (n.vy - n.y * 0.008) * 0.82;
      n.x += Math.max(-8, Math.min(8, n.vx)); n.y += Math.max(-8, Math.min(8, n.vy));
    }}
  }}
  const dpr = window.devicePixelRatio || 1, w = canvas.width / dpr, h = canvas.height / dpr;
  ctx.save(); ctx.scale(dpr, dpr); ctx.clearRect(0, 0, w, h);
  if (!nodes.length) {{
    ctx.fillStyle = "rgba(243,239,230,0.6)"; ctx.font = "14px sans-serif"; ctx.textAlign = "center";
    ctx.fillText("Add at least 2 vocabulary words to build your word graph.", w / 2, h / 2);
    ctx.restore(); requestAnimationFrame(tick); return;
  }}
  ctx.translate(w / 2 + camX, h / 2 + camY); ctx.scale(zoom, zoom);
  const focus = hoveredId ?? selectedId, conn = new Set();
  if (focus !== null) {{ conn.add(focus); for (const e of DATA.edges) {{ if (e.source === focus) conn.add(e.target); if (e.target === focus) conn.add(e.source); }} }}
  for (const e of DATA.edges) {{
    const a = nodeMap.get(e.source), b = nodeMap.get(e.target); if (!a || !b) continue;
    const hi = focus !== null && (e.source === focus || e.target === focus);
    ctx.beginPath();
    if (DATA.mode === "tree") {{ const my = (a.y + b.y) / 2; ctx.moveTo(a.x, a.y); ctx.bezierCurveTo(a.x, my, b.x, my, b.x, b.y); }}
    else {{ ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); }}
    ctx.strokeStyle = REL_COLORS[e.relation_type] || REL_COLORS.related;
    ctx.globalAlpha = focus !== null && !hi ? 0.12 : hi ? 0.95 : 0.48;
    ctx.lineWidth = hi ? 2.4 : 1.3; ctx.stroke();
  }}
  ctx.globalAlpha = 1;
  for (const n of nodes) {{
    const hitQ = DATA.query && (n.german.toLowerCase().includes(DATA.query) || n.english.toLowerCase().includes(DATA.query));
    const dim = (focus !== null && !conn.has(n.id)) || (DATA.query && !hitQ && n.id !== selectedId);
    ctx.globalAlpha = dim ? 0.22 : 1;
    if (n.id === selectedId || n.id === hoveredId || hitQ) {{
      ctx.beginPath(); ctx.arc(n.x, n.y, n.radius + 5, 0, Math.PI * 2);
      ctx.fillStyle = hitQ ? "rgba(227,179,65,0.32)" : "rgba(124,196,127,0.28)"; ctx.fill();
    }}
    ctx.beginPath(); ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
    ctx.fillStyle = LVL_COLORS[n.level] || "#9AA396"; ctx.fill();
    ctx.lineWidth = n.id === selectedId ? 2.5 : 1.2; ctx.strokeStyle = n.id === selectedId ? "#fff" : "#171B16"; ctx.stroke();
    ctx.font = "500 11.5px sans-serif"; ctx.textAlign = "center"; ctx.fillStyle = "rgba(243,239,230,0.92)";
    ctx.fillText(n.german, n.x, n.y + n.radius + 14);
  }}
  ctx.restore();
  requestAnimationFrame(tick);
}}
requestAnimationFrame(tick);
</script>
</body>
</html>
"""


def render_graph_view() -> None:
    c1, c2, c3, c4 = st.columns([2.2, 1.1, 1.1, 1.4])
    with c1:
        search_q = st.text_input("Find word in graph", placeholder="Search German or English...", key="graph_search")
    with c2:
        level_filter = st.selectbox("Level", ["All", *VALID_LEVELS], key="graph_level")
    with c3:
        layout_mode = st.selectbox("Layout", ["Graph", "Tree"], key="graph_layout")
    with c4:
        st.write("")
        if st.button("Recognize Words", type="primary", use_container_width=True):
            local_n = recognize_local_vocab_links()
            ai_n = 0
            all_vocab = list_vocabulary()
            if len(all_vocab) >= 2:
                try:
                    service = get_ai_service()
                    for rel in service.recognize_word_relationships(all_vocab):
                        upsert_vocab_link(
                            rel.source_id,
                            rel.target_id,
                            relation_type=rel.relation_type,
                            reason=rel.reason,
                            strength=rel.strength,
                            is_auto=True,
                        )
                        ai_n += 1
                except AIServiceError:
                    pass
            st.toast(f"Recognized links ({local_n} local, {ai_n} AI)")
            st.rerun()

    graph = get_vocab_graph(level=level_filter)
    if not graph["edges"] and len(graph["nodes"]) >= 2:
        recognize_local_vocab_links()
        graph = get_vocab_graph(level=level_filter)

    st.caption(f"{len(graph['nodes'])} word(s) · {len(graph['edges'])} connection(s)")
    components.html(_build_streamlit_graph_html(graph, layout_mode.lower(), search_q), height=460)

    if len(graph["nodes"]) >= 2:
        with st.expander("Manage word links manually", expanded=False):
            node_labels = {n["id"]: f"{n['german']} ({n['english']})" for n in graph["nodes"]}
            ids = list(node_labels.keys())
            m1, m2, m3 = st.columns([2, 2, 1.4])
            with m1:
                src_id = st.selectbox("From word", ids, format_func=lambda i: node_labels[i], key="graph_src")
            with m2:
                tgt_id = st.selectbox("To word", ids, index=min(1, len(ids) - 1), format_func=lambda i: node_labels[i], key="graph_tgt")
            with m3:
                rel_type = st.selectbox(
                    "Relation",
                    ["word_family", "synonym", "theme", "collocation", "grammar", "related"],
                    key="graph_rel",
                )
            reason = st.text_input("Reason (optional)", placeholder="e.g. Same root or theme", key="graph_reason")
            if st.button("Add Link", key="graph_add_link_btn"):
                if src_id == tgt_id:
                    st.warning("Pick two different words to link.")
                else:
                    upsert_vocab_link(src_id, tgt_id, relation_type=rel_type, reason=reason or "Manual link", is_auto=False)
                    st.rerun()

            if graph["edges"]:
                st.divider()
                for edge in graph["edges"]:
                    e_col1, e_col2 = st.columns([4, 1])
                    with e_col1:
                        st.caption(
                            f"**{node_labels.get(edge['source'], edge['source'])}** ↔ "
                            f"**{node_labels.get(edge['target'], edge['target'])}** · "
                            f"`{edge['relation_type']}` {('— ' + edge['reason']) if edge['reason'] else ''}"
                        )
                    with e_col2:
                        if st.button("Remove", key=f"del_link_{edge['id']}", use_container_width=True):
                            delete_vocab_link(edge["id"])
                            st.rerun()


def render_dashboard_view() -> None:
    goal = int(st.session_state.get("df_daily_goal", 10))
    stats = get_learning_stats(daily_goal=goal)

    h_col1, h_col2 = st.columns([3.2, 1.3])
    with h_col1:
        st.markdown('<h1 class="df-title">Willkommen zurück</h1>', unsafe_allow_html=True)
        st.markdown('<p class="df-subtitle">Your daily German study workspace.</p>', unsafe_allow_html=True)
    with h_col2:
        st.write("")
        if st.button("Continue Studying", type="primary", use_container_width=True):
            st.session_state["pending_nav"] = "Practice"
            st.rerun()

    pct = min(100, round((stats["today_activity"] / max(1, stats["daily_goal"])) * 100))
    st.markdown(
        f"""
        <div class="df-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
                <div>
                    <div class="df-section-label">Daily Learning Goal</div>
                    <div style="font-size:1.05rem;"><strong>{stats['today_activity']}</strong> / {stats['daily_goal']} reviews today</div>
                </div>
                <span class="df-badge">{stats['streak_days']} day streak</span>
            </div>
            <div class="df-progress-track"><div class="df-progress-fill" style="width:{pct}%;"></div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(
            f'<div class="df-stat-box"><div class="df-meta">Vocabulary</div>'
            f'<div class="df-stat-val">{stats["vocab_total"]}</div><div class="df-meta">saved expressions</div></div>',
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f'<div class="df-stat-box"><div class="df-meta">My Sentences</div>'
            f'<div class="df-stat-val">{stats["personal_total"]}</div><div class="df-meta">from real media</div></div>',
            unsafe_allow_html=True,
        )
    with s3:
        avg_disp = f"{stats['avg_score_all']}%" if stats["attempts_total"] else "—"
        st.markdown(
            f'<div class="df-stat-box"><div class="df-meta">Avg. Score</div>'
            f'<div class="df-stat-val">{avg_disp}</div><div class="df-meta">{stats["attempts_total"]} exercises</div></div>',
            unsafe_allow_html=True,
        )
    with s4:
        fav_total = stats["personal_favorites"] + stats["favorite_challenges"]
        st.markdown(
            f'<div class="df-stat-box"><div class="df-meta">Favorites</div>'
            f'<div class="df-stat-val">{fav_total}</div><div class="df-meta">starred items</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    c_left, c_right = st.columns(2)
    with c_left:
        with st.container(border=True):
            st.markdown("**Recent Vocabulary**")
            if not stats["recent_vocab"]:
                st.caption("No vocabulary added yet.")
            else:
                for v in stats["recent_vocab"]:
                    st.markdown(
                        f'<div class="df-card" style="margin:0.4rem 0;padding:0.75rem 0.9rem;">'
                        f'<span class="df-badge">{html.escape(v["level"])}</span>'
                        f'<strong>{html.escape(v["german"])}</strong>'
                        f'<div class="df-meta" style="margin-top:0.2rem;">{html.escape(v["english"])}</div></div>',
                        unsafe_allow_html=True,
                    )
    with c_right:
        with st.container(border=True):
            st.markdown("**Recently Saved Sentences**")
            if not stats["recent_personal"]:
                st.caption("No personal sentences saved yet.")
            else:
                for s in stats["recent_personal"]:
                    eng = f'<div class="df-meta" style="margin-top:0.2rem;">{html.escape(s["english_translation"])}</div>' if s["english_translation"] else ""
                    st.markdown(
                        f'<div class="df-card" style="margin:0.4rem 0;padding:0.75rem 0.9rem;">'
                        f'<span class="df-badge">{html.escape(s["level"])}</span>'
                        f'<span class="df-meta">{html.escape(s["source_type"])}</span>'
                        f'<div style="font-weight:600;margin-top:0.25rem;">{html.escape(s["german_text"])}</div>{eng}</div>',
                        unsafe_allow_html=True,
                    )

    with st.container(border=True):
        st.markdown("**Favorite Sentences**")
        if not stats["recent_favorites"]:
            st.caption("Star sentences in My Sentences to pin them here.")
        else:
            for s in stats["recent_favorites"]:
                st.markdown(
                    f'<div class="df-card" style="margin:0.4rem 0;padding:0.75rem 0.9rem;">'
                    f'<strong>★ {html.escape(s["german_text"])}</strong>'
                    + (f'<div class="df-meta">{html.escape(s["english_translation"])}</div>' if s["english_translation"] else "")
                    + "</div>",
                    unsafe_allow_html=True,
                )


def render_progress_view() -> None:
    goal = int(st.session_state.get("df_daily_goal", 10))
    stats = get_learning_stats(daily_goal=goal)

    st.markdown('<h1 class="df-title">Learning Progress</h1>', unsafe_allow_html=True)
    st.markdown('<p class="df-subtitle">Track consistency, translation accuracy, and CEFR coverage.</p>', unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Study Streak", f"{stats['streak_days']}d")
    with c2:
        st.metric("Accuracy Rate", f"{stats['correct_rate']}%")
    with c3:
        st.metric("Average Score", f"{stats['avg_score_all']}%" if stats["attempts_total"] else "—")
    with c4:
        st.metric("Today's Reviews", f"{stats['today_activity']} / {stats['daily_goal']}")

    st.write("")
    col_v, col_p = st.columns(2)
    with col_v:
        with st.container(border=True):
            st.markdown("**Vocabulary by CEFR Level**")
            total_v = sum(stats["vocab_by_level"].values())
            if not total_v:
                st.caption("No vocabulary items yet.")
            else:
                for lvl in ("A2", "B1", "B2"):
                    cnt = stats["vocab_by_level"].get(lvl, 0)
                    pct = round((cnt / total_v) * 100)
                    st.caption(f"{lvl} — {cnt} ({pct}%)")
                    st.progress(pct / 100)
    with col_p:
        with st.container(border=True):
            st.markdown("**My Sentences by CEFR Level**")
            total_p = sum(stats["personal_by_level"].values())
            if not total_p:
                st.caption("No personal sentences yet.")
            else:
                for lvl in PERSONAL_SENTENCE_LEVELS:
                    cnt = stats["personal_by_level"].get(lvl, 0)
                    pct = round((cnt / total_p) * 100)
                    st.caption(f"{lvl} — {cnt} ({pct}%)")
                    st.progress(pct / 100)


def render_settings_view() -> None:
    st.markdown('<h1 class="df-title">Settings</h1>', unsafe_allow_html=True)
    st.markdown('<p class="df-subtitle">Configure AI evaluation providers, daily study goal, and appearance.</p>', unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("**Study & Appearance**")
        c1, c2 = st.columns(2)
        with c1:
            new_goal = st.number_input("Daily review goal", min_value=1, max_value=100, value=int(st.session_state.get("df_daily_goal", 10)))
            if new_goal != st.session_state.get("df_daily_goal"):
                st.session_state["df_daily_goal"] = int(new_goal)
        with c2:
            theme_choice = st.selectbox(
                "Color Theme",
                ["light", "dark"],
                index=0 if st.session_state.get("df_theme", "light") == "light" else 1,
                format_func=lambda t: "Light (Warm Off-White)" if t == "light" else "Dark (Deep Charcoal)",
            )
            if theme_choice != st.session_state.get("df_theme"):
                st.session_state["df_theme"] = theme_choice
                st.rerun()

    st.write("")
    _render_api_status_if_needed()


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

_NAV_ITEMS = [
    ("Dashboard", "⌂  Dashboard"),
    ("Practice", "✎  Practice"),
    ("Vocabulary", "▤  Vocabulary"),
    ("My Sentences", "❝  My Sentences"),
    ("Favorites", "★  Favorites"),
    ("Progress", "◔  Progress"),
    ("Settings", "⚙  Settings"),
]


def main() -> None:
    init_db()
    _init_session_state()
    _apply_pending_navigation()
    _inject_theme_css(st.session_state.get("df_theme", "light"))

    with st.sidebar:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:10px;padding-bottom:14px;border-bottom:1px solid var(--df-border);margin-bottom:14px;">
                <div style="width:36px;height:36px;border-radius:10px;background:var(--df-accent);color:var(--df-accent-fg);font-weight:700;display:flex;align-items:center;justify-content:center;">DF</div>
                <div>
                    <div style="font-weight:700;font-size:1.05rem;line-height:1.1;">DeutschFlow</div>
                    <div style="font-size:0.75rem;color:var(--df-text-secondary);">German Studio</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        nav_keys = [k for k, _ in _NAV_ITEMS]
        nav_labels = {k: lbl for k, lbl in _NAV_ITEMS}
        nav = st.radio(
            "Navigation",
            options=nav_keys,
            format_func=lambda k: nav_labels[k],
            key="nav_page",
            label_visibility="collapsed",
        )

        st.divider()
        is_dark = st.session_state.get("df_theme", "light") == "dark"
        if st.button("☀  Light Mode" if is_dark else "☾  Dark Mode", use_container_width=True):
            st.session_state["df_theme"] = "light" if is_dark else "dark"
            st.rerun()

    if not _resolve_gemini_key() and not _resolve_groq_key() and nav != "Settings":
        st.info("Add a Groq or Gemini API key in **Settings** to enable AI translation exercises and feedback.")

    if nav == "Dashboard":
        render_dashboard_view()
    elif nav == "Practice":
        render_practice_view()
    elif nav == "Vocabulary":
        render_vocabulary_view()
    elif nav == "My Sentences":
        render_my_sentences_view()
    elif nav == "Favorites":
        render_favorites_view()
    elif nav == "Progress":
        render_progress_view()
    else:
        render_settings_view()


if __name__ == "__main__":
    main()
