"""Patch pwa/app.js to add audio buttons and Reader logic."""
import pathlib

APP_JS = pathlib.Path("d:/DFPT/pwa/app.js")
content = APP_JS.read_text(encoding="utf-8")

# 1. Add audio button on corrected_german in buildFeedbackHtml
OLD1 = '    <div class="corrected-box">${escapeHtml(ev.corrected_german)}</div>'
NEW1 = ('    <div class="corrected-box">${escapeHtml(ev.corrected_german)}'
        ' <button class="audio-inline-btn" data-audio-text="${ev.corrected_german}"'
        ' title="Listen">🔊</button></div>')
assert OLD1 in content, f"Pattern 1 not found:\n{OLD1}"
content = content.replace(OLD1, NEW1, 1)

# 2. After renderEvaluation function add audio button click delegation
OLD2 = "  $(\"btn-toggle-fav\").addEventListener(\"click\", async () => {"
NEW2 = """  // Wire audio-inline-btn clicks inside eval section
  el.querySelectorAll(".audio-inline-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const text = btn.dataset.audioText;
      if (text) await playAudio(text, state.readerVoice || "female");
    });
  });

  $("btn-toggle-fav").addEventListener("click", async () => {"""
assert OLD2 in content, f"Pattern 2 not found"
content = content.replace(OLD2, NEW2, 1)

# 3. Reader section — insert before init()
OLD3 = '// ---------------------------------------------------------------------------\n// Init\n// ---------------------------------------------------------------------------'
READER_CODE = '''// ---------------------------------------------------------------------------
// Audio / TTS helper
// ---------------------------------------------------------------------------

async function playAudio(text, voice = "female", slow = false) {
  if (!text || !text.trim()) return;
  try {
    const resp = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, voice, slow }),
    });
    if (!resp.ok) {
      showToast("Audio unavailable (" + resp.status + ")");
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    audio.onended = () => URL.revokeObjectURL(url);
    audio.play().catch(() => showToast("Could not play audio"));
  } catch (e) {
    showToast("TTS error: " + e.message);
  }
}

// ---------------------------------------------------------------------------
// Reader View
// ---------------------------------------------------------------------------

function renderReader() {
  // Nothing dynamic to re-render at tab switch; words stay in DOM.
}

async function handleAnalyzeText() {
  const text = $("reader-input").value.trim();
  if (!text) {
    showToast("Paste some German text first.");
    return;
  }
  const btn = $("btn-analyze-text");
  const statusEl = $("reader-status");
  btn.disabled = true;
  btn.textContent = "Analysing...";
  statusEl.textContent = "⏳ Calling AI — this may take 10–20 seconds…";
  statusEl.classList.remove("hidden");
  $("reader-rendered").innerHTML = "";

  const level = $("reader-level").value;
  try {
    const data = await api("/api/reader/analyze", {
      method: "POST",
      body: JSON.stringify({ text, level }),
    });
    state.readerWords = data.words || [];
    renderReaderWords();
    statusEl.classList.add("hidden");
  } catch (err) {
    statusEl.textContent = "Error: " + err.message;
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyse Text";
  }
}

function renderReaderWords() {
  const container = $("reader-rendered");
  if (!state.readerWords.length) {
    container.innerHTML = '<p class="muted" style="margin:12px 0;">No words returned.</p>';
    return;
  }
  const spans = state.readerWords.map((w, i) => {
    if (!w.english && !w.grammar_info) {
      // punctuation / space token
      return `<span class="word-token punct">${escapeHtml(w.word)}</span>`;
    }
    const cls = ["word-token", w.is_new ? "word-new" : "word-known"].join(" ");
    return `<span class="${cls}" data-word-idx="${i}">${escapeHtml(w.word)}</span>`;
  });
  container.innerHTML = '<div class="reader-text-wrap">' + spans.join(" ") + "</div>";

  container.querySelectorAll(".word-token[data-word-idx]").forEach((span) => {
    span.addEventListener("click", () => {
      const idx = Number(span.dataset.wordIdx);
      openWordPopup(state.readerWords[idx]);
    });
  });
}

function openWordPopup(w) {
  state.currentWordData = w;
  $("word-popup-title").textContent = w.word;
  $("word-popup-base").textContent = w.base_form && w.base_form !== w.word ? `Base form: ${w.base_form}` : "";
  $("word-popup-english").textContent = w.english || "";
  $("word-popup-grammar").textContent = w.grammar_info || "";
  const diff = $("word-popup-difficulty");
  diff.textContent = w.difficulty || "";
  diff.className = "badge " + difficultyBadgeClass(w.difficulty);

  const savedMsg = $("word-popup-saved-msg");
  const saveBtn = $("btn-word-save");
  if (!w.is_new) {
    savedMsg.classList.remove("hidden");
    saveBtn.disabled = true;
    saveBtn.textContent = "✓ Already saved";
  } else {
    savedMsg.classList.add("hidden");
    saveBtn.disabled = false;
    saveBtn.textContent = "+ Save to Vocabulary";
  }

  $("word-modal").classList.remove("hidden");
}

function difficultyBadgeClass(lvl) {
  if (lvl === "A1" || lvl === "A2") return "badge-green";
  if (lvl === "B1" || lvl === "B2") return "badge-amber";
  return "badge-red";
}

async function handleSaveWordToVocab() {
  const w = state.currentWordData;
  if (!w) return;
  const payload = {
    german: w.base_form || w.word,
    english: w.english || "",
    level: w.difficulty || "B1",
    grammar_info: w.grammar_info || "",
    notes: "",
  };
  try {
    await api("/api/vocab", { method: "POST", body: JSON.stringify(payload) });
    // Mark as known in state
    state.readerWords = state.readerWords.map((rw) =>
      rw.word === w.word ? { ...rw, is_new: false } : rw
    );
    renderReaderWords();
    $("word-modal").classList.add("hidden");
    // Refresh vocab cache
    const allData = await api("/api/vocab");
    state.vocab = allData.items || [];
    showToast(`Saved "${w.base_form || w.word}" to Vocabulary`);
  } catch (err) {
    showToast(err.message);
  }
}

'''
NEW3 = READER_CODE + OLD3
assert OLD3 in content, f"Pattern 3 not found"
content = content.replace(OLD3, NEW3, 1)

# 4. Wire up reader in init()
OLD4 = '  await refreshAllVocab();\n}\n\ninit();'
NEW4 = '''  await refreshAllVocab();

  // Reader bindings
  if ($("btn-analyze-text")) {
    $("btn-analyze-text").addEventListener("click", handleAnalyzeText);
  }
  if ($("btn-close-word-modal")) {
    $("btn-close-word-modal").addEventListener("click", () => $("word-modal").classList.add("hidden"));
  }
  if ($("btn-word-listen")) {
    $("btn-word-listen").addEventListener("click", async () => {
      if (state.currentWordData) {
        const v = $("reader-voice") ? $("reader-voice").value : (state.readerVoice || "female");
        await playAudio(state.currentWordData.word, v);
      }
    });
  }
  if ($("btn-word-listen-slow")) {
    $("btn-word-listen-slow").addEventListener("click", async () => {
      if (state.currentWordData) {
        const v = $("reader-voice") ? $("reader-voice").value : (state.readerVoice || "female");
        await playAudio(state.currentWordData.word, v, true);
      }
    });
  }
  if ($("btn-word-save")) {
    $("btn-word-save").addEventListener("click", handleSaveWordToVocab);
  }
  if ($("reader-voice")) {
    $("reader-voice").addEventListener("change", (e) => {
      state.readerVoice = e.target.value;
    });
  }
}

init();'''
assert OLD4 in content, f"Pattern 4 not found"
content = content.replace(OLD4, NEW4, 1)

APP_JS.write_text(content, encoding="utf-8")
print("app.js patched successfully!")
print(f"New line count: {len(content.splitlines())}")
