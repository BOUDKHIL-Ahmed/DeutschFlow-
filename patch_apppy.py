"""Patch app.py to add TTS voice playback after evaluation."""
import pathlib

APP = pathlib.Path("d:/DFPT/app.py")
content = APP.read_text(encoding="utf-8")

# 1. Add tts_service import at top (after existing imports)
OLD_IMPORT = "from ai_service import ("
NEW_IMPORT = "import tts_service\nfrom ai_service import ("
assert OLD_IMPORT in content, "import pattern not found"
# Only replace the first occurrence
content = content.replace(OLD_IMPORT, NEW_IMPORT, 1)

# 2. After _render_feedback_block call in render_practice_view, add TTS
OLD_EVAL_BLOCK = '''        _render_feedback_block(
            evaluation=evaluation,
            reference_german=sentence["reference_german"],
            user_translation=st.session_state.get("latest_user_translation", ""),
        )'''

NEW_EVAL_BLOCK = '''        _render_feedback_block(
            evaluation=evaluation,
            reference_german=sentence["reference_german"],
            user_translation=st.session_state.get("latest_user_translation", ""),
        )

        # --- German Voice (TTS) — only shown AFTER submission ---
        st.divider()
        voice_col, rate_col = st.columns([1.5, 1])
        with voice_col:
            voice_gender = st.radio(
                "Voice",
                ["Female — Katja", "Male — Conrad"],
                horizontal=True,
                key="tts_voice_gender",
                label_visibility="collapsed",
            )
        voice_key = "female" if "Female" in voice_gender else "male"
        voice_name = tts_service.VOICES[voice_key]

        with rate_col:
            slow_mode = st.toggle("Slow pace", key="tts_slow")

        corrected = evaluation.get("corrected_german", "")
        if corrected:
            if st.button("🔊 Listen to corrected German", use_container_width=True):
                with st.spinner("Generating audio..."):
                    mp3 = tts_service.synthesize_sync(corrected, voice=voice_name, rate="-20%" if slow_mode else "+0%")
                if mp3:
                    st.audio(mp3, format="audio/mp3")
                else:
                    st.warning("TTS returned no audio. Check network connectivity.")'''

assert OLD_EVAL_BLOCK in content, "eval block pattern not found"
content = content.replace(OLD_EVAL_BLOCK, NEW_EVAL_BLOCK, 1)

APP.write_text(content, encoding="utf-8")
print("app.py patched ok")
