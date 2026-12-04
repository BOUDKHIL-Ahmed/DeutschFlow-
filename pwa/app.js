"use strict";

const state = {
  tab: "dashboard",
  vocab: [],
  vocabSubView: "list",
  practiceLevel: "All",
  selectedVocabId: null,
  activeSentence: null,
  lastEvaluation: null,
  lastUserTranslation: "",
  lastReferenceGerman: "",
  vocabSearch: "",
  vocabLevel: "All",
  favSearch: "",
  favLevel: "All",
  favMode: "personal",
  favorites: [],
  personalSentences: [],
  psSearch: "",
  psLevel: "All",
  psSource: "All",
  psFavoritesOnly: false,
  psSort: "newest",
  psDeleteTargetId: null,
  psPracticeState: null,
  graphLevel: "All",
  graphSearch: "",
  graphMode: "graph",
  graphData: { nodes: [], edges: [] },
  selectedGraphNodeId: null,
  dailyGoal: Number(localStorage.getItem("df_daily_goal") || "10") || 10,
  theme: localStorage.getItem("df_theme") || "light",
};

const $ = (id) => document.getElementById(id);

function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

let toastTimer = null;
function showToast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
}

let activeAudio = null;
let activeAudioUrl = null;

function ttsButtonsHtml(text) {
  const safe = escapeHtml(text || "");
  return `
    <span class="tts-inline">
      <button type="button" class="tts-btn" data-tts-text="${safe}" title="Listen in German">🔊</button>
      <button type="button" class="tts-btn" data-tts-text="${safe}" data-tts-slow="1" title="Listen slowly">🐢</button>
    </span>
  `;
}

function speakWithBrowserFallback(text, slow, btn) {
  if (!("speechSynthesis" in window)) {
    showToast("German audio is unavailable on this device.");
    return;
  }
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "de-DE";
  utter.rate = slow ? 0.78 : 1.0;
  const deVoice = window.speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith("de"));
  if (deVoice) utter.voice = deVoice;
  if (btn) btn.classList.add("playing");
  utter.onend = () => { if (btn) btn.classList.remove("playing"); };
  utter.onerror = () => { if (btn) btn.classList.remove("playing"); };
  window.speechSynthesis.speak(utter);
}

async function speakGerman(text, slow = false, btn = null) {
  const cleaned = (text || "").trim();
  if (!cleaned) return;

  if (activeAudio) {
    activeAudio.pause();
    activeAudio = null;
  }
  if (activeAudioUrl) {
    URL.revokeObjectURL(activeAudioUrl);
    activeAudioUrl = null;
  }
  document.querySelectorAll(".tts-btn.playing").forEach((el) => el.classList.remove("playing"));
  if (btn) btn.classList.add("playing");

  try {
    const res = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: cleaned, slow }),
    });
    if (!res.ok) throw new Error("Server TTS unavailable");
    const blob = await res.blob();
    activeAudioUrl = URL.createObjectURL(blob);
    activeAudio = new Audio(activeAudioUrl);
    activeAudio.onended = () => { if (btn) btn.classList.remove("playing"); };
    activeAudio.onerror = () => {
      if (btn) btn.classList.remove("playing");
      speakWithBrowserFallback(cleaned, slow, btn);
    };
    await activeAudio.play();
  } catch {
    if (btn) btn.classList.remove("playing");
    speakWithBrowserFallback(cleaned, slow, btn);
  }
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

// ---------------------------------------------------------------------------
// Theme & Navigation
// ---------------------------------------------------------------------------

function applyTheme(theme) {
  const resolved = theme === "dark" ? "dark" : "light";
  state.theme = resolved;
  document.documentElement.setAttribute("data-theme", resolved);
  localStorage.setItem("df_theme", resolved);
  const metaTheme = document.querySelector('meta[name="theme-color"]');
  if (metaTheme) metaTheme.setAttribute("content", resolved === "dark" ? "#161916" : "#F8F7F3");

  document.querySelectorAll(".theme-toggle-btn").forEach((btn) => {
    const icon = btn.querySelector(".theme-icon");
    const label = btn.querySelector(".theme-label");
    if (icon) icon.textContent = resolved === "dark" ? "☀" : "☾";
    if (label) label.textContent = resolved === "dark" ? "Light Mode" : "Dark Mode";
    if (!icon && !label) btn.textContent = resolved === "dark" ? "☀" : "☾";
  });
}

function toggleTheme() {
  applyTheme(state.theme === "dark" ? "light" : "dark");
}

function switchTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".nav-item, .mobile-nav-item").forEach((btn) => {
    const isActive = btn.dataset.tab === tab;
    btn.classList.toggle("active", isActive);
    if (btn.hasAttribute("aria-selected")) {
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
    }
  });
  ["dashboard", "practice", "vocabulary", "sentences", "favorites", "progress", "settings"].forEach((name) => {
    const el = $(`view-${name}`);
    if (!el) return;
    el.classList.toggle("hidden", name !== tab);
    el.classList.toggle("active", name === tab);
  });
  if (tab === "dashboard") loadDashboard();
  if (tab === "practice") renderPractice();
  if (tab === "vocabulary") {
    if (state.vocabSubView === "graph") loadGraph();
    else loadVocabulary();
  }
  if (tab === "sentences") loadPersonalSentences();
  if (tab === "favorites") loadFavorites();
  if (tab === "progress") loadProgress();
  if (tab === "settings") loadSettingsView();
}

// ---------------------------------------------------------------------------
// Dashboard & Progress Views
// ---------------------------------------------------------------------------

async function loadDashboard() {
  try {
    const stats = await api(`/api/dashboard?daily_goal=${state.dailyGoal}`);
    $("dash-today-count").textContent = String(stats.today_activity);
    $("dash-goal-target").textContent = String(stats.daily_goal);
    $("dash-streak-pill").textContent = `${stats.streak_days} day streak`;

    const pct = Math.min(100, Math.round((stats.today_activity / Math.max(1, stats.daily_goal)) * 100));
    $("dash-progress-fill").style.width = `${pct}%`;
    $("dash-progress-track").setAttribute("aria-valuenow", String(pct));

    if (stats.today_activity >= stats.daily_goal) {
      $("dash-goal-hint").textContent = "Daily goal reached. Great consistency today!";
    } else {
      const rem = stats.daily_goal - stats.today_activity;
      $("dash-goal-hint").textContent = `${rem} more review${rem === 1 ? "" : "s"} to reach today's goal.`;
    }

    $("dash-stat-vocab").textContent = String(stats.vocab_total);
    $("dash-stat-sentences").textContent = String(stats.personal_total);
    $("dash-stat-score").textContent = stats.attempts_total ? `${stats.avg_score_all}%` : "—";
    $("dash-stat-attempts").textContent = `${stats.attempts_total} exercise${stats.attempts_total === 1 ? "" : "s"}`;
    $("dash-stat-favs").textContent = String(stats.personal_favorites + stats.favorite_challenges);

    const rv = $("dash-recent-vocab");
    if (!stats.recent_vocab.length) {
      rv.innerHTML = `<p class="muted small-text" style="margin:0;">No vocabulary added yet.</p>`;
    } else {
      rv.innerHTML = stats.recent_vocab
        .map((v) => `
          <div class="mini-row">
            <div style="min-width:0;">
              <div class="mini-row-title"><span class="badge" style="margin-right:6px;">${escapeHtml(v.level)}</span>${escapeHtml(v.german)}</div>
              <div class="mini-row-sub">${escapeHtml(v.english)}</div>
            </div>
            ${ttsButtonsHtml(v.german)}
          </div>
        `)
        .join("");
    }

    const rs = $("dash-recent-sentences");
    if (!stats.recent_personal.length) {
      rs.innerHTML = `<p class="muted small-text" style="margin:0;">No personal sentences saved yet.</p>`;
    } else {
      rs.innerHTML = stats.recent_personal
        .map((s) => `
          <div class="mini-row">
            <div style="min-width:0;">
              <div class="mini-row-title">${escapeHtml(s.german_text)}</div>
              <div class="mini-row-sub">${escapeHtml(s.source_type)} · ${escapeHtml(s.level)}${s.english_translation ? " · " + escapeHtml(s.english_translation) : ""}</div>
            </div>
            ${ttsButtonsHtml(s.german_text)}
          </div>
        `)
        .join("");
    }

    const rf = $("dash-recent-favorites");
    if (!stats.recent_favorites.length) {
      rf.innerHTML = `<p class="muted small-text" style="margin:0;">Star sentences in My Sentences to pin them here for quick review.</p>`;
    } else {
      rf.innerHTML = stats.recent_favorites
        .map((s) => `
          <div class="mini-row">
            <div style="min-width:0;">
              <div class="mini-row-title">★ ${escapeHtml(s.german_text)}</div>
              ${s.english_translation ? `<div class="mini-row-sub">${escapeHtml(s.english_translation)}</div>` : ""}
            </div>
            <button class="btn-secondary small" data-dash-practice-ps="${s.id}" type="button">Practice</button>
          </div>
        `)
        .join("");
      rf.querySelectorAll("[data-dash-practice-ps]").forEach((btn) => {
        btn.addEventListener("click", () => startPersonalSentencePractice(Number(btn.dataset.dashPracticePs), btn));
      });
    }
  } catch (err) {
    showToast(err.message);
  }
}

function renderLevelBars(containerId, countsMap, levels) {
  const el = $(containerId);
  const total = levels.reduce((acc, lvl) => acc + (countsMap[lvl] || 0), 0);
  if (!total) {
    el.innerHTML = `<p class="muted small-text" style="margin:0;">No entries recorded yet.</p>`;
    return;
  }
  el.innerHTML = levels
    .map((lvl) => {
      const count = countsMap[lvl] || 0;
      const pct = Math.round((count / total) * 100);
      return `
        <div class="level-bar-row">
          <div class="level-bar-head">
            <span>${escapeHtml(lvl)}</span>
            <span class="muted">${count} (${pct}%)</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>
        </div>
      `;
    })
    .join("");
}

async function loadProgress() {
  try {
    const stats = await api(`/api/dashboard?daily_goal=${state.dailyGoal}`);
    $("prog-streak").textContent = `${stats.streak_days}d`;
    $("prog-accuracy").textContent = `${stats.correct_rate}%`;
    $("prog-avg-score").textContent = stats.attempts_total ? `${stats.avg_score_all}%` : "—";
    $("prog-total-attempts").textContent = `${stats.attempts_total} total exercise${stats.attempts_total === 1 ? "" : "s"}`;
    $("prog-today").textContent = String(stats.today_activity);
    $("prog-goal-note").textContent = `Goal: ${stats.daily_goal}/day`;

    renderLevelBars("prog-vocab-bars", stats.vocab_by_level || {}, ["A2", "B1", "B2"]);
    renderLevelBars("prog-ps-bars", stats.personal_by_level || {}, ["A2", "B1", "B2", "C1", "Unknown"]);
  } catch (err) {
    showToast(err.message);
  }
}

// ---------------------------------------------------------------------------
// Practice View
// ---------------------------------------------------------------------------

function getFilteredPracticeVocab() {
  if (state.practiceLevel === "All") return state.vocab;
  return state.vocab.filter((v) => v.level === state.practiceLevel);
}

function renderPractice() {
  const emptyEl = $("practice-empty");
  const mainEl = $("practice-main");

  if (!state.vocab.length) {
    emptyEl.classList.remove("hidden");
    mainEl.classList.add("hidden");
    return;
  }

  emptyEl.classList.add("hidden");
  mainEl.classList.remove("hidden");

  const filtered = getFilteredPracticeVocab();
  const select = $("practice-vocab-select");
  if (!filtered.length) {
    select.innerHTML = `<option value="">No words for ${state.practiceLevel}</option>`;
    $("target-vocab-card").innerHTML = `<p class="muted">No vocabulary entries for level ${state.practiceLevel}.</p>`;
    $("btn-generate").disabled = true;
    return;
  }

  $("btn-generate").disabled = false;
  if (!filtered.some((v) => v.id === state.selectedVocabId)) {
    state.selectedVocabId = filtered[0].id;
  }

  select.innerHTML = filtered
    .map((v) => `<option value="${v.id}">${escapeHtml(v.german)} (${v.level})</option>`)
    .join("");
  select.value = String(state.selectedVocabId);

  const selected = filtered.find((v) => v.id === state.selectedVocabId) || filtered[0];
  const grammarHtml = selected.grammar_info
    ? `<div class="meta-line" style="margin-top:6px;">Grammar: ${escapeHtml(selected.grammar_info)}</div>`
    : "";

  $("target-vocab-card").innerHTML = `
    <div>
      <span class="badge">${escapeHtml(selected.level)}</span>
      <span class="list-row-title">${escapeHtml(selected.german)}</span>
      ${ttsButtonsHtml(selected.german)}
    </div>
    <div class="list-row-sub" style="margin-top:6px;">${escapeHtml(selected.english)}</div>
    ${grammarHtml}
  `;

  if (state.activeSentence) {
    $("challenge-section").classList.remove("hidden");
    const s = state.activeSentence;
    const meta = [s.level, s.context_tag, s.structure_tag].filter(Boolean).join(" · ");
    $("prompt-card").innerHTML = `
      <div class="meta-line">${escapeHtml(meta)}</div>
      <p class="prompt-text">${escapeHtml(s.english_prompt)}</p>
    `;
  } else {
    $("challenge-section").classList.add("hidden");
  }

  renderEvaluation();
}

function verdictBadge(verdict) {
  if (verdict === "correct") return `<span class="badge badge-green">Valid Translation</span>`;
  if (verdict === "minor_issues") return `<span class="badge badge-amber">Minor Issues</span>`;
  return `<span class="badge badge-red">Needs Work</span>`;
}

function buildFeedbackHtml(ev, referenceGerman, userTranslation) {
  const gramBadge = ev.grammar_correct
    ? `<span class="badge badge-green">Grammar: Correct</span>`
    : `<span class="badge badge-red">Grammar: Errors found</span>`;
  const semBadge = ev.semantic_accurate
    ? `<span class="badge badge-green">Meaning: Accurate</span>`
    : `<span class="badge badge-amber">Meaning: Check nuance</span>`;

  const alts = [...(ev.alternatives || [])];
  if (referenceGerman && !alts.includes(referenceGerman) && referenceGerman !== ev.corrected_german) {
    alts.push(referenceGerman);
  }

  return `
    ${verdictBadge(ev.verdict)}
    <div class="eval-grid" style="margin-top:10px;">
      <div class="card" style="margin:0;">
        ${gramBadge}
        <p class="small-text" style="margin:8px 0 0;">${escapeHtml(ev.grammar_summary)}</p>
      </div>
      <div class="card" style="margin:0;">
        ${semBadge}
        <p class="small-text" style="margin:8px 0 0;">${escapeHtml(ev.semantic_summary)}</p>
      </div>
    </div>
    <span class="section-label">Your submission</span>
    <p class="small-text muted" style="margin:4px 0 10px;">${escapeHtml(userTranslation)}</p>
    <span class="section-label">Corrected German ${ttsButtonsHtml(ev.corrected_german)}</span>
    <div class="corrected-box">${escapeHtml(ev.corrected_german)}</div>
    <div class="card">
      <p class="small-text" style="margin:0 0 8px;"><strong>Grammar explanations</strong><br/>${escapeHtml(ev.grammar_feedback || "No grammatical mistakes.")}</p>
      <p class="small-text" style="margin:0 0 8px;"><strong>Word order</strong><br/>${escapeHtml(ev.word_order_feedback || "Word order is natural and correct.")}</p>
      ${ev.natural_expressions ? `<p class="small-text" style="margin:0 0 8px;"><strong>Optional stylistic improvements</strong><br/>${escapeHtml(ev.natural_expressions)}</p>` : ""}
      ${alts.length ? `<p class="small-text" style="margin:0;"><strong>Alternative valid translations</strong></p><ul class="small-text" style="margin:4px 0 0;padding-left:18px;">${alts.map((a) => `<li>${escapeHtml(a)} ${ttsButtonsHtml(a)}</li>`).join("")}</ul>` : ""}
    </div>
  `;
}

function renderEvaluation() {
  const el = $("evaluation-section");
  if (!state.lastEvaluation || !state.activeSentence) {
    el.classList.add("hidden");
    el.innerHTML = "";
    return;
  }

  el.classList.remove("hidden");
  const isFav = Boolean(state.activeSentence.is_favorite);
  el.innerHTML = `
    <div class="eval-header">
      <h2 class="sheet-title" style="margin:0;">Evaluation</h2>
      <button id="btn-toggle-fav" class="btn-secondary small ${isFav ? "fav-active" : ""}" type="button">
        ${isFav ? "★ Favorited" : "☆ Save to Favorites"}
      </button>
    </div>
    ${buildFeedbackHtml(state.lastEvaluation, state.lastReferenceGerman, state.lastUserTranslation)}
  `;

  $("btn-toggle-fav").addEventListener("click", async () => {
    try {
      const nextFav = !state.activeSentence.is_favorite;
      await api(`/api/sentences/${state.activeSentence.id}/favorite`, {
        method: "POST",
        body: JSON.stringify({ is_favorite: nextFav }),
      });
      state.activeSentence.is_favorite = nextFav;
      renderEvaluation();
      showToast(nextFav ? "Saved to Favorites" : "Removed from Favorites");
    } catch (err) {
      showToast(err.message);
    }
  });
}

async function handleGenerate() {
  if (!state.selectedVocabId) return;
  const btn = $("btn-generate");
  btn.disabled = true;
  btn.textContent = "Generating...";
  try {
    const data = await api("/api/practice/generate", {
      method: "POST",
      body: JSON.stringify({ vocab_id: state.selectedVocabId }),
    });
    state.activeSentence = data.sentence;
    state.lastEvaluation = null;
    state.lastUserTranslation = "";
    state.lastReferenceGerman = "";
    $("translation-input").value = "";
    renderPractice();
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate English Challenge";
  }
}

async function handleSubmitTranslation(e) {
  e.preventDefault();
  if (!state.activeSentence) return;
  const text = $("translation-input").value.trim();
  if (!text) {
    showToast("Please write a German translation first.");
    return;
  }
  const btn = $("btn-submit-translation");
  btn.disabled = true;
  btn.textContent = "Checking...";
  try {
    const data = await api("/api/practice/submit", {
      method: "POST",
      body: JSON.stringify({
        sentence_id: state.activeSentence.id,
        user_translation: text,
      }),
    });
    state.lastEvaluation = data.evaluation;
    state.lastUserTranslation = text;
    state.lastReferenceGerman = data.reference_german;
    state.activeSentence.is_favorite = data.is_favorite;
    renderEvaluation();
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Check Translation";
  }
}

// ---------------------------------------------------------------------------
// My Sentences View (Personal Sentence Library)
// ---------------------------------------------------------------------------

function formatShortDate(isoStr) {
  if (!isoStr) return "";
  const d = new Date(isoStr.replace(" ", "T"));
  if (Number.isNaN(d.getTime())) return isoStr.slice(0, 10);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function safeExternalUrl(url) {
  const raw = (url || "").trim();
  if (!raw) return "";
  if (/^https?:\/\//i.test(raw)) return raw;
  return "";
}

function buildPersonalSentenceCardHtml(item) {
  const isFav = Boolean(item.is_favorite);
  const url = safeExternalUrl(item.source_url);
  const sourceHtml = url
    ? `<a class="source-link" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.source_type)} ↗</a>`
    : `<span class="badge badge-neutral">${escapeHtml(item.source_type)}</span>`;
  const added = formatShortDate(item.created_at);
  const reviewed = item.last_reviewed_at ? ` · Reviewed ${formatShortDate(item.last_reviewed_at)}` : "";

  return `
    <article class="sentence-card" data-ps-card="${item.id}">
      <div class="card-top-row">
        <div class="card-badges">
          <span class="badge">${escapeHtml(item.level)}</span>
          ${sourceHtml}
          ${added ? `<span class="muted small-text">Added ${escapeHtml(added)}${escapeHtml(reviewed)}</span>` : ""}
        </div>
        <button
          class="icon-btn ${isFav ? "fav-active" : ""}"
          data-ps-fav="${item.id}"
          data-ps-fav-val="${isFav ? "1" : "0"}"
          type="button"
          aria-label="${isFav ? "Remove from favorites" : "Add to favorites"}"
          title="${isFav ? "Remove favorite" : "Mark as favorite"}"
        >${isFav ? "★" : "☆"}</button>
      </div>
      <p class="german-sentence">${escapeHtml(item.german_text)} ${ttsButtonsHtml(item.german_text)}</p>
      ${item.english_translation ? `<div class="english-meaning">${escapeHtml(item.english_translation)}</div>` : ""}
      ${item.notes ? `<div class="muted small-text">Note: ${escapeHtml(item.notes)}</div>` : ""}
      <div class="card-actions">
        <button class="btn-primary small" data-ps-practice="${item.id}" type="button">Practice</button>
        <button class="btn-secondary small" data-ps-edit="${item.id}" type="button">Edit</button>
        <button class="icon-btn danger-hover" data-ps-del="${item.id}" type="button" aria-label="Delete sentence" title="Delete sentence">✕</button>
      </div>
    </article>
  `;
}

function bindPersonalSentenceCardActions(container, items, onReload) {
  container.querySelectorAll("[data-ps-fav]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.psFav);
      const nextFav = btn.dataset.psFavVal !== "1";
      try {
        await api(`/api/personal-sentences/${id}/favorite`, {
          method: "POST",
          body: JSON.stringify({ is_favorite: nextFav }),
        });
        showToast(nextFav ? "Added to Favorites ★" : "Removed from Favorites");
        await onReload();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  container.querySelectorAll("[data-ps-edit]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.psEdit);
      const item = items.find((x) => x.id === id);
      if (item) openPersonalSentenceModal(item);
    });
  });

  container.querySelectorAll("[data-ps-del]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.psDel);
      const item = items.find((x) => x.id === id);
      if (item) openPersonalDeleteModal(item);
    });
  });

  container.querySelectorAll("[data-ps-practice]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.psPractice);
      startPersonalSentencePractice(id, btn);
    });
  });
}

async function loadPersonalSentences() {
  try {
    const params = new URLSearchParams({
      search: state.psSearch,
      level: state.psLevel,
      source: state.psSource,
      favorites_only: state.psFavoritesOnly ? "true" : "false",
      sort: state.psSort,
    });
    const data = await api(`/api/personal-sentences?${params.toString()}`);
    state.personalSentences = data.items || [];
    renderPersonalSentences();
  } catch (err) {
    showToast(err.message);
  }
}

function renderPersonalSentences() {
  const items = state.personalSentences;
  $("ps-count").textContent = `${items.length} sentence${items.length === 1 ? "" : "s"}`;
  const listEl = $("ps-list");

  if (!items.length) {
    listEl.innerHTML = `<div class="card"><p class="muted" style="margin:0;">No saved sentences match your filter. Tap <strong>+ Add Sentence</strong> to save one.</p></div>`;
    return;
  }

  listEl.innerHTML = items.map(buildPersonalSentenceCardHtml).join("");
  bindPersonalSentenceCardActions(listEl, items, loadPersonalSentences);
}

function openPersonalSentenceModal(item = null) {
  $("ps-edit-id").value = item ? String(item.id) : "";
  $("ps-modal-title").textContent = item ? "Edit Sentence" : "Add Sentence";
  $("ps-german").value = item ? item.german_text : "";
  $("ps-english").value = item ? item.english_translation : "";
  $("ps-source").value = item ? item.source_type : "Other";
  $("ps-level").value = item ? item.level : "Unknown";
  $("ps-url").value = item ? item.source_url : "";
  $("ps-notes").value = item ? item.notes : "";
  $("ps-favorite").checked = item ? Boolean(item.is_favorite) : false;
  $("ps-modal").classList.remove("hidden");
}

async function handleSavePersonalSentence(e) {
  e.preventDefault();
  const editId = $("ps-edit-id").value;
  const payload = {
    german_text: $("ps-german").value,
    english_translation: $("ps-english").value,
    source_type: $("ps-source").value,
    level: $("ps-level").value,
    source_url: $("ps-url").value,
    notes: $("ps-notes").value,
    is_favorite: $("ps-favorite").checked,
  };
  try {
    if (editId) {
      await api(`/api/personal-sentences/${editId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Sentence updated");
    } else {
      await api("/api/personal-sentences", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Sentence saved to My Sentences");
    }
    $("ps-modal").classList.add("hidden");
    await loadPersonalSentences();
    if (state.tab === "favorites") await loadFavorites();
  } catch (err) {
    showToast(err.message);
  }
}

function openPersonalDeleteModal(item) {
  state.psDeleteTargetId = item.id;
  $("ps-delete-preview").textContent = `Remove "${item.german_text}" from your library? This cannot be undone.`;
  $("ps-delete-modal").classList.remove("hidden");
}

async function confirmDeletePersonalSentence() {
  const id = state.psDeleteTargetId;
  if (!id) return;
  try {
    await api(`/api/personal-sentences/${id}`, { method: "DELETE" });
    $("ps-delete-modal").classList.add("hidden");
    state.psDeleteTargetId = null;
    showToast("Sentence deleted");
    await loadPersonalSentences();
    if (state.tab === "favorites") await loadFavorites();
  } catch (err) {
    showToast(err.message);
  }
}

async function startPersonalSentencePractice(sentenceId, triggerBtn = null) {
  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = "Preparing...";
  }
  try {
    const data = await api(`/api/personal-sentences/${sentenceId}/practice/prepare`, {
      method: "POST",
    });
    const ex = data.exercise;
    state.psPracticeState = {
      sentence_id: ex.sentence_id,
      english_prompt: ex.english_prompt,
      level: ex.level,
      source_type: ex.source_type,
    };
    const meta = [ex.level, ex.source_type, ex.used_ai_prompt ? "AI prompt" : "Saved translation"]
      .filter(Boolean)
      .join(" · ");
    $("ps-practice-prompt-card").innerHTML = `
      <div class="meta-line">${escapeHtml(meta)}</div>
      <p class="prompt-text" style="font-size:1.12rem;">${escapeHtml(ex.english_prompt)}</p>
    `;
    $("ps-practice-input").value = "";
    $("ps-practice-eval").classList.add("hidden");
    $("ps-practice-eval").innerHTML = "";
    $("ps-practice-modal").classList.remove("hidden");
  } catch (err) {
    showToast(err.message);
  } finally {
    if (triggerBtn) {
      triggerBtn.disabled = false;
      triggerBtn.textContent = "Practice";
    }
  }
}

async function handleSubmitPersonalPractice(e) {
  e.preventDefault();
  if (!state.psPracticeState) return;
  const text = $("ps-practice-input").value.trim();
  if (!text) {
    showToast("Please write a German translation first.");
    return;
  }
  const btn = $("btn-submit-ps-practice");
  btn.disabled = true;
  btn.textContent = "Checking...";
  try {
    const data = await api(`/api/personal-sentences/${state.psPracticeState.sentence_id}/practice/submit`, {
      method: "POST",
      body: JSON.stringify({
        user_translation: text,
        english_prompt: state.psPracticeState.english_prompt,
      }),
    });
    const evalEl = $("ps-practice-eval");
    evalEl.classList.remove("hidden");
    evalEl.innerHTML = buildFeedbackHtml(data.evaluation, data.reference_german, text);
    if (state.tab === "sentences") await loadPersonalSentences();
    if (state.tab === "favorites") await loadFavorites();
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Check Translation";
  }
}

// ---------------------------------------------------------------------------
// Favorites View
// ---------------------------------------------------------------------------

async function loadFavorites() {
  try {
    if (state.favMode === "personal") {
      const params = new URLSearchParams({
        search: state.favSearch,
        level: state.favLevel,
        favorites_only: "true",
        sort: "newest",
      });
      const data = await api(`/api/personal-sentences?${params.toString()}`);
      state.favorites = data.items || [];
      renderFavoritePersonalSentences();
      return;
    }
    const params = new URLSearchParams({
      search: state.favSearch,
      level: state.favLevel,
    });
    const data = await api(`/api/favorites?${params.toString()}`);
    state.favorites = data.items || [];
    renderFavorites();
  } catch (err) {
    showToast(err.message);
  }
}

function renderFavoritePersonalSentences() {
  const count = state.favorites.length;
  $("fav-count").textContent = `${count} favorite personal sentence${count === 1 ? "" : "s"}`;
  const listEl = $("favorites-list");

  if (!count) {
    listEl.innerHTML = `<div class="card"><p class="muted" style="margin:0;">No favorite personal sentences yet. Tap ☆ on any sentence in <strong>My Sentences</strong>.</p></div>`;
    return;
  }

  listEl.innerHTML = state.favorites.map(buildPersonalSentenceCardHtml).join("");
  bindPersonalSentenceCardActions(listEl, state.favorites, loadFavorites);
}

function renderFavorites() {
  const count = state.favorites.length;
  $("fav-count").textContent = `${count} saved sentence${count === 1 ? "" : "s"}`;
  const listEl = $("favorites-list");

  if (!count) {
    listEl.innerHTML = `<div class="card"><p class="muted" style="margin:0;">No favorited sentences yet.</p></div>`;
    return;
  }

  listEl.innerHTML = state.favorites
    .map((item) => {
      const meta = [item.level, item.context_tag, item.structure_tag].filter(Boolean).join(" · ");
      const attemptHtml = item.latest_attempt
        ? buildFeedbackHtml(item.latest_attempt, item.reference_german, item.latest_attempt.user_translation)
        : `<p class="small-text" style="margin:6px 0 0;"><strong>Reference German:</strong> ${escapeHtml(item.reference_german)} ${ttsButtonsHtml(item.reference_german)}</p>`;

      return `
        <div class="card">
          <div class="meta-line">
            <span class="badge">${escapeHtml(item.vocab_german)}</span>
            ${escapeHtml(meta)}
          </div>
          <p class="prompt-text" style="font-size:1.1rem;margin-top:8px;">${escapeHtml(item.english_prompt)}</p>
          <div class="card-actions" style="margin:12px 0 0;">
            <button class="btn-primary small" data-fav-practice="${item.id}" type="button">Practice Again</button>
            <button class="btn-secondary small" data-fav-remove="${item.id}" type="button">Remove Favorite</button>
          </div>
          <details class="drawer">
            <summary>View saved correction &amp; alternatives</summary>
            <div style="margin-top:10px;">${attemptHtml}</div>
          </details>
        </div>
      `;
    })
    .join("");

  listEl.querySelectorAll("[data-fav-practice]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const id = Number(btn.dataset.favPractice);
        const data = await api(`/api/sentences/${id}`);
        state.selectedVocabId = data.sentence.vocab_id;
        state.practiceLevel = "All";
        $("practice-level-filter").value = "All";
        state.activeSentence = data.sentence;
        state.lastEvaluation = null;
        state.lastUserTranslation = "";
        state.lastReferenceGerman = "";
        $("translation-input").value = "";
        switchTab("practice");
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  listEl.querySelectorAll("[data-fav-remove]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const id = Number(btn.dataset.favRemove);
        await api(`/api/sentences/${id}/favorite`, {
          method: "POST",
          body: JSON.stringify({ is_favorite: false }),
        });
        await loadFavorites();
        showToast("Removed from Favorites");
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

// ---------------------------------------------------------------------------
// Vocabulary View
// ---------------------------------------------------------------------------

async function loadVocabulary() {
  try {
    const params = new URLSearchParams({
      search: state.vocabSearch,
      level: state.vocabLevel,
    });
    const data = await api(`/api/vocab?${params.toString()}`);
    const items = data.items || [];
    if (!state.vocabSearch && state.vocabLevel === "All") {
      state.vocab = items;
    }
    renderVocabularyList(items);
    if (state.tab === "practice") renderPractice();
  } catch (err) {
    showToast(err.message);
  }
}

function renderVocabularyList(items) {
  $("vocab-count").textContent = `${items.length} saved word${items.length === 1 ? "" : "s"}`;
  const listEl = $("vocab-list");

  if (!items.length) {
    listEl.innerHTML = `<div class="card empty-state"><p class="muted" style="margin:0;">No vocabulary entries found. Add a German word to begin.</p></div>`;
    return;
  }

  listEl.innerHTML = items
    .map((item) => `
      <article class="vocab-card">
        <div class="card-top-row">
          <div class="card-badges">
            <span class="badge">${escapeHtml(item.level)}</span>
          </div>
          ${ttsButtonsHtml(item.german)}
        </div>
        <div class="german-word">${escapeHtml(item.german)}</div>
        <div class="english-meaning">${escapeHtml(item.english)}</div>
        ${item.grammar_info ? `<div class="grammar-pill">${escapeHtml(item.grammar_info)}</div>` : ""}
        <div class="card-actions">
          <button class="btn-primary small" data-vocab-practice="${item.id}" type="button">Practice</button>
          <button class="btn-secondary small" data-vocab-edit="${item.id}" type="button">Edit</button>
          <button class="icon-btn danger-hover" data-vocab-del="${item.id}" type="button" aria-label="Delete word" title="Delete word">✕</button>
        </div>
      </article>
    `)
    .join("");

  listEl.querySelectorAll("[data-vocab-practice]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedVocabId = Number(btn.dataset.vocabPractice);
      state.practiceLevel = "All";
      $("practice-level-filter").value = "All";
      state.activeSentence = null;
      state.lastEvaluation = null;
      switchTab("practice");
    });
  });

  listEl.querySelectorAll("[data-vocab-edit]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.vocabEdit);
      const item = items.find((x) => x.id === id);
      if (item) openVocabModal(item);
    });
  });

  listEl.querySelectorAll("[data-vocab-del]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.vocabDel);
      try {
        await api(`/api/vocab/${id}`, { method: "DELETE" });
        if (state.selectedVocabId === id) state.selectedVocabId = null;
        if (state.activeSentence && state.activeSentence.vocab_id === id) {
          state.activeSentence = null;
          state.lastEvaluation = null;
        }
        document.addEventListener("click", (e) => {
    const ttsBtn = e.target.closest("[data-tts-text]");
    if (ttsBtn) {
      speakGerman(ttsBtn.dataset.ttsText, ttsBtn.dataset.ttsSlow === "1", ttsBtn);
    }
  });

  await refreshAllVocab();
        showToast("Deleted entry");
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

async function refreshAllVocab() {
  const allData = await api("/api/vocab");
  state.vocab = allData.items || [];
  if (state.tab === "vocabulary") {
    await loadVocabulary();
  } else {
    renderPractice();
  }
}

function openVocabModal(item = null) {
  $("vocab-edit-id").value = item ? String(item.id) : "";
  $("vocab-modal-title").textContent = item ? "Edit Vocabulary" : "Add Vocabulary";
  $("vocab-german").value = item ? item.german : "";
  $("vocab-english").value = item ? item.english : "";
  $("vocab-level").value = item ? item.level : "B1";
  $("vocab-grammar").value = item ? item.grammar_info : "";
  $("vocab-notes").value = item ? item.notes : "";
  $("vocab-modal").classList.remove("hidden");
}

async function handleSaveVocab(e) {
  e.preventDefault();
  const editId = $("vocab-edit-id").value;
  const payload = {
    german: $("vocab-german").value,
    english: $("vocab-english").value,
    level: $("vocab-level").value,
    grammar_info: $("vocab-grammar").value,
    notes: $("vocab-notes").value,
  };
  try {
    if (editId) {
      await api(`/api/vocab/${editId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Updated vocabulary");
    } else {
      const created = await api("/api/vocab", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.selectedVocabId = created.item.id;
      showToast("Added vocabulary");
    }
    $("vocab-modal").classList.add("hidden");
    document.addEventListener("click", (e) => {
    const ttsBtn = e.target.closest("[data-tts-text]");
    if (ttsBtn) {
      speakGerman(ttsBtn.dataset.ttsText, ttsBtn.dataset.ttsSlow === "1", ttsBtn);
    }
  });

  await refreshAllVocab();
  } catch (err) {
    showToast(err.message);
  }
}

// ---------------------------------------------------------------------------
// Settings View
// ---------------------------------------------------------------------------

async function loadSettingsView() {
  $("setting-daily-goal").value = String(state.dailyGoal);
  try {
    const info = await api("/api/settings");
    const active = [info.has_groq ? "Groq" : "", info.has_gemini ? "Gemini" : ""].filter(Boolean).join(" + ") || "None";
    $("settings-summary").textContent = `Configured keys: ${active} · Synced with local deutschflow.db`;
    $("setting-provider").value = info.provider || "groq_first";
    $("setting-groq-model").value = info.groq_model || "openai/gpt-oss-120b";
    $("setting-gemini-model").value = info.gemini_model || "gemini-2.5-flash";
    $("setting-groq-key").value = "";
    $("setting-gemini-key").value = "";
  } catch (err) {
    showToast(err.message);
  }
}

async function handleSaveSettings(e) {
  e.preventDefault();
  try {
    await api("/api/settings", {
      method: "POST",
      body: JSON.stringify({
        provider: $("setting-provider").value,
        groq_api_key: $("setting-groq-key").value,
        groq_model: $("setting-groq-model").value,
        gemini_api_key: $("setting-gemini-key").value,
        gemini_model: $("setting-gemini-model").value,
      }),
    });
    await loadSettingsView();
    showToast("Saved AI settings to .env");
  } catch (err) {
    showToast(err.message);
  }
}

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------

function bindChipGroup(containerId, onChange) {
  const wrap = $(containerId);
  wrap.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      wrap.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      onChange(chip.dataset.level);
    });
  });
}

// ---------------------------------------------------------------------------
// Obsidian-style Knowledge Graph & Tree View
// ---------------------------------------------------------------------------

const RELATION_COLORS = {
  word_family: "#7CC47F",
  shared_root: "#7CC47F",
  synonym: "#E3B341",
  antonym: "#F47067",
  theme: "#6CB6FF",
  collocation: "#D2A8FF",
  grammar: "#FF9E64",
  context: "#8DDB8C",
  related: "#9AA396",
};

const LEVEL_COLORS = {
  A2: "#7CC47F",
  B1: "#E3B341",
  B2: "#6CB6FF",
};

const graphEngine = {
  nodes: [],
  edges: [],
  nodeMap: new Map(),
  camX: 0,
  camY: 0,
  zoom: 1,
  hoveredId: null,
  dragNodeId: null,
  isPanning: false,
  panStartX: 0,
  panStartY: 0,
  pointerDownPos: null,
  rafId: null,
  initialized: false,
};

function ensureGraphCanvasLoop() {
  if (graphEngine.initialized) return;
  const canvas = $("graph-canvas");
  if (!canvas) return;
  graphEngine.initialized = true;

  const resize = () => {
    const stage = $("graph-stage");
    if (!stage) return;
    const dpr = window.devicePixelRatio || 1;
    const rect = stage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
  };
  window.addEventListener("resize", resize);
  resize();

  const screenToWorld = (clientX, clientY) => {
    const rect = canvas.getBoundingClientRect();
    const sx = clientX - rect.left - rect.width / 2;
    const sy = clientY - rect.top - rect.height / 2;
    return {
      x: (sx - graphEngine.camX) / graphEngine.zoom,
      y: (sy - graphEngine.camY) / graphEngine.zoom,
    };
  };

  const findNodeAt = (wx, wy) => {
    for (let i = graphEngine.nodes.length - 1; i >= 0; i--) {
      const n = graphEngine.nodes[i];
      const r = n.radius + 7 / graphEngine.zoom;
      const dx = wx - n.x;
      const dy = wy - n.y;
      if (dx * dx + dy * dy <= r * r) return n;
    }
    return null;
  };

  canvas.addEventListener("pointerdown", (e) => {
    canvas.setPointerCapture(e.pointerId);
    const world = screenToWorld(e.clientX, e.clientY);
    const hit = findNodeAt(world.x, world.y);
    graphEngine.pointerDownPos = { x: e.clientX, y: e.clientY };
    if (hit) {
      graphEngine.dragNodeId = hit.id;
      hit.fx = world.x;
      hit.fy = world.y;
    } else {
      graphEngine.isPanning = true;
      graphEngine.panStartX = e.clientX - graphEngine.camX;
      graphEngine.panStartY = e.clientY - graphEngine.camY;
    }
  });

  canvas.addEventListener("pointermove", (e) => {
    const world = screenToWorld(e.clientX, e.clientY);
    if (graphEngine.dragNodeId !== null) {
      const node = graphEngine.nodeMap.get(graphEngine.dragNodeId);
      if (node) {
        node.x = world.x;
        node.y = world.y;
        node.fx = world.x;
        node.fy = world.y;
      }
      return;
    }
    if (graphEngine.isPanning) {
      graphEngine.camX = e.clientX - graphEngine.panStartX;
      graphEngine.camY = e.clientY - graphEngine.panStartY;
      return;
    }
    const hit = findNodeAt(world.x, world.y);
    graphEngine.hoveredId = hit ? hit.id : null;
    canvas.style.cursor = hit ? "pointer" : "grab";
  });

  const endPointer = (e) => {
    const moved = graphEngine.pointerDownPos
      ? Math.hypot(e.clientX - graphEngine.pointerDownPos.x, e.clientY - graphEngine.pointerDownPos.y)
      : 99;
    if (graphEngine.dragNodeId !== null) {
      const node = graphEngine.nodeMap.get(graphEngine.dragNodeId);
      if (node) {
        node.fx = null;
        node.fy = null;
      }
      if (moved < 6) {
        selectGraphNode(graphEngine.dragNodeId);
      }
    } else if (graphEngine.isPanning && moved < 6) {
      selectGraphNode(null);
    }
    graphEngine.dragNodeId = null;
    graphEngine.isPanning = false;
    graphEngine.pointerDownPos = null;
  };

  canvas.addEventListener("pointerup", endPointer);
  canvas.addEventListener("pointercancel", endPointer);

  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.1 : 0.9;
      graphEngine.zoom = Math.max(0.35, Math.min(2.8, graphEngine.zoom * factor));
    },
    { passive: false }
  );

  const tick = () => {
    if (state.tab === "graph") {
      stepGraphPhysics();
      drawGraphCanvas();
    }
    graphEngine.rafId = requestAnimationFrame(tick);
  };
  graphEngine.rafId = requestAnimationFrame(tick);
}

function buildGraphSimulation() {
  const prevPos = new Map(graphEngine.nodes.map((n) => [n.id, { x: n.x, y: n.y }]));
  const rawNodes = state.graphData.nodes || [];
  const rawEdges = state.graphData.edges || [];

  const nodes = rawNodes.map((n, idx) => {
    const prev = prevPos.get(n.id);
    const angle = (idx / Math.max(1, rawNodes.length)) * Math.PI * 2;
    const rad = 85 + (idx % 3) * 35;
    return {
      ...n,
      x: prev ? prev.x : Math.cos(angle) * rad,
      y: prev ? prev.y : Math.sin(angle) * rad,
      vx: 0,
      vy: 0,
      tx: null,
      ty: null,
      fx: null,
      fy: null,
      radius: 6 + Math.min(9, (n.degree || 0) * 1.8),
    };
  });

  graphEngine.nodes = nodes;
  graphEngine.edges = rawEdges;
  graphEngine.nodeMap = new Map(nodes.map((n) => [n.id, n]));

  if (state.graphMode === "tree") {
    computeTreeTargets();
  }
}

function computeTreeTargets() {
  const nodes = graphEngine.nodes;
  if (!nodes.length) return;

  const adj = new Map(nodes.map((n) => [n.id, []]));
  for (const e of graphEngine.edges) {
    if (adj.has(e.source) && adj.has(e.target)) {
      adj.get(e.source).push(e.target);
      adj.get(e.target).push(e.source);
    }
  }

  let root =
    (state.selectedGraphNodeId && graphEngine.nodeMap.get(state.selectedGraphNodeId)) ||
    [...nodes].sort((a, b) => (b.degree || 0) - (a.degree || 0))[0];

  const depth = new Map();
  const visited = new Set([root.id]);
  const queue = [root.id];
  depth.set(root.id, 0);

  while (queue.length) {
    const cur = queue.shift();
    const d = depth.get(cur);
    for (const nxt of adj.get(cur) || []) {
      if (!visited.has(nxt)) {
        visited.add(nxt);
        depth.set(nxt, d + 1);
        queue.push(nxt);
      }
    }
  }

  let maxDepth = 0;
  for (const d of depth.values()) maxDepth = Math.max(maxDepth, d);
  for (const n of nodes) {
    if (!visited.has(n.id)) {
      depth.set(n.id, maxDepth + 1);
    }
  }

  const levels = new Map();
  for (const n of nodes) {
    const d = depth.get(n.id) || 0;
    if (!levels.has(d)) levels.set(d, []);
    levels.get(d).push(n);
  }

  const tierCount = levels.size;
  const tierSpacing = Math.max(68, Math.min(95, 290 / Math.max(1, tierCount)));
  const startY = -((tierCount - 1) * tierSpacing) / 2;

  for (const [d, group] of levels.entries()) {
    const y = startY + d * tierSpacing;
    const spacing = Math.max(76, Math.min(130, 460 / Math.max(1, group.length)));
    const startX = -((group.length - 1) * spacing) / 2;
    group.forEach((n, idx) => {
      n.tx = startX + idx * spacing;
      n.ty = y;
    });
  }
}

function stepGraphPhysics() {
  const nodes = graphEngine.nodes;
  if (!nodes.length) return;

  if (state.graphMode === "tree") {
    for (const n of nodes) {
      if (n.fx !== null) continue;
      if (n.tx !== null && n.ty !== null) {
        n.x += (n.tx - n.x) * 0.14;
        n.y += (n.ty - n.y) * 0.14;
      }
    }
    return;
  }

  // Obsidian-style force-directed layout
  for (let i = 0; i < nodes.length; i++) {
    const a = nodes[i];
    for (let j = i + 1; j < nodes.length; j++) {
      const b = nodes[j];
      let dx = b.x - a.x;
      let dy = b.y - a.y;
      let distSq = dx * dx + dy * dy;
      if (distSq < 1) {
        dx = 0.5;
        dy = 0.5;
        distSq = 0.5;
      }
      const force = 2100 / distSq;
      const dist = Math.sqrt(distSq);
      const fx = (dx / dist) * force;
      const fy = (dy / dist) * force;
      a.vx -= fx;
      a.vy -= fy;
      b.vx += fx;
      b.vy += fy;
    }
  }

  for (const e of graphEngine.edges) {
    const a = graphEngine.nodeMap.get(e.source);
    const b = graphEngine.nodeMap.get(e.target);
    if (!a || !b) continue;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const dist = Math.max(1, Math.sqrt(dx * dx + dy * dy));
    const targetLen = 115 - (e.strength || 0.7) * 28;
    const spring = (dist - targetLen) * 0.032;
    const fx = (dx / dist) * spring;
    const fy = (dy / dist) * spring;
    a.vx += fx;
    a.vy += fy;
    b.vx -= fx;
    b.vy -= fy;
  }

  for (const n of nodes) {
    if (n.fx !== null) {
      n.x = n.fx;
      n.y = n.fy;
      n.vx = 0;
      n.vy = 0;
      continue;
    }
    n.vx = (n.vx - n.x * 0.008) * 0.82;
    n.vy = (n.vy - n.y * 0.008) * 0.82;
    n.x += Math.max(-8, Math.min(8, n.vx));
    n.y += Math.max(-8, Math.min(8, n.vy));
  }
}

function drawGraphCanvas() {
  const canvas = $("graph-canvas");
  if (!canvas || !canvas.width || !canvas.height) return;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.width / dpr;
  const h = canvas.height / dpr;

  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);

  if (!graphEngine.nodes.length) {
    ctx.fillStyle = "rgba(235, 232, 222, 0.55)";
    ctx.font = "14px -apple-system, BlinkMacSystemFont, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Add at least 2 vocabulary words to build your word graph.", w / 2, h / 2);
    ctx.restore();
    return;
  }

  ctx.translate(w / 2 + graphEngine.camX, h / 2 + graphEngine.camY);
  ctx.scale(graphEngine.zoom, graphEngine.zoom);

  const focusId = graphEngine.hoveredId ?? state.selectedGraphNodeId;
  const connectedIds = new Set();
  if (focusId !== null) {
    connectedIds.add(focusId);
    for (const e of graphEngine.edges) {
      if (e.source === focusId) connectedIds.add(e.target);
      if (e.target === focusId) connectedIds.add(e.source);
    }
  }

  const query = state.graphSearch.trim().toLowerCase();

  // Draw edges
  for (const e of graphEngine.edges) {
    const a = graphEngine.nodeMap.get(e.source);
    const b = graphEngine.nodeMap.get(e.target);
    if (!a || !b) continue;

    const isHighlighted = focusId !== null && (e.source === focusId || e.target === focusId);
    const isDimmed = focusId !== null && !isHighlighted;
    const color = RELATION_COLORS[e.relation_type] || RELATION_COLORS.related;

    ctx.beginPath();
    if (state.graphMode === "tree") {
      const midY = (a.y + b.y) / 2;
      ctx.moveTo(a.x, a.y);
      ctx.bezierCurveTo(a.x, midY, b.x, midY, b.x, b.y);
    } else {
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
    }
    ctx.strokeStyle = color;
    ctx.globalAlpha = isDimmed ? 0.12 : isHighlighted ? 0.95 : 0.48;
    ctx.lineWidth = isHighlighted ? 2.4 : 1.3;
    ctx.stroke();
  }

  // Draw nodes
  ctx.globalAlpha = 1;
  for (const n of graphEngine.nodes) {
    const isSelected = n.id === state.selectedGraphNodeId;
    const isHovered = n.id === graphEngine.hoveredId;
    const matchesSearch =
      query &&
      (n.german.toLowerCase().includes(query) || n.english.toLowerCase().includes(query));
    const isDimmed =
      (focusId !== null && !connectedIds.has(n.id)) || (query && !matchesSearch && !isSelected);

    const nodeColor = LEVEL_COLORS[n.level] || "#9AA396";
    ctx.globalAlpha = isDimmed ? 0.22 : 1;

    if (isSelected || isHovered || matchesSearch) {
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.radius + 5, 0, Math.PI * 2);
      ctx.fillStyle = matchesSearch ? "rgba(227, 179, 65, 0.32)" : "rgba(124, 196, 127, 0.28)";
      ctx.fill();
    }

    ctx.beginPath();
    ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
    ctx.fillStyle = nodeColor;
    ctx.fill();
    ctx.lineWidth = isSelected ? 2.5 : 1.2;
    ctx.strokeStyle = isSelected ? "#FFFFFF" : "#171B16";
    ctx.stroke();

    // Label
    ctx.font = `${isSelected || isHovered ? "600 " : "500 "}11.5px -apple-system, BlinkMacSystemFont, sans-serif`;
    ctx.textAlign = "center";
    ctx.fillStyle = isSelected ? "#FFFFFF" : "rgba(243, 239, 230, 0.92)";
    ctx.fillText(n.german, n.x, n.y + n.radius + 14);
  }

  ctx.restore();
}

function selectGraphNode(nodeId) {
  state.selectedGraphNodeId = nodeId;
  if (state.graphMode === "tree" && nodeId !== null) {
    computeTreeTargets();
  }
  renderGraphDetail();
}

function renderGraphDetail() {
  const panel = $("graph-node-detail");
  if (!panel) return;
  if (state.selectedGraphNodeId === null) {
    panel.classList.add("hidden");
    panel.innerHTML = "";
    return;
  }

  const node = graphEngine.nodeMap.get(state.selectedGraphNodeId);
  if (!node) {
    panel.classList.add("hidden");
    return;
  }

  const neighbors = [];
  for (const e of state.graphData.edges || []) {
    if (e.source === node.id) {
      const other = graphEngine.nodeMap.get(e.target);
      if (other) neighbors.push({ edge: e, node: other });
    } else if (e.target === node.id) {
      const other = graphEngine.nodeMap.get(e.source);
      if (other) neighbors.push({ edge: e, node: other });
    }
  }

  const otherOptions = (state.graphData.nodes || [])
    .filter((n) => n.id !== node.id)
    .map((n) => `<option value="${n.id}">${escapeHtml(n.german)} (${escapeHtml(n.english)})</option>`)
    .join("");

  const neighborHtml = neighbors.length
    ? neighbors
        .map(
          ({ edge, node: other }) => `
        <div class="graph-neighbor-row">
          <button type="button" class="graph-neighbor-btn" data-jump-node="${other.id}">
            <div style="font-weight:600; font-size:0.92rem;">
              ${escapeHtml(other.german)}
              <span class="badge" style="margin-left:4px;">${escapeHtml(edge.relation_type.replace("_", " "))}</span>
            </div>
            <div class="meta-line">${escapeHtml(other.english)}${edge.reason ? " · " + escapeHtml(edge.reason) : ""}</div>
          </button>
          <button type="button" class="circle-btn small" data-unlink-id="${edge.id}" title="Remove link">✕</button>
        </div>
      `
        )
        .join("")
    : `<p class="muted small-text" style="margin:8px 0 0;">No linked words yet. Click "Recognize Words" or link one below.</p>`;

  panel.classList.remove("hidden");
  panel.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
      <div>
        <span class="badge">${escapeHtml(node.level)}</span>
        <span class="list-row-title">${escapeHtml(node.german)}</span>
        <div class="list-row-sub" style="margin-top:4px;">${escapeHtml(node.english)}</div>
        ${node.grammar_info ? `<div class="meta-line" style="margin-top:4px;">Grammar: ${escapeHtml(node.grammar_info)}</div>` : ""}
      </div>
      <button id="btn-practice-from-graph" class="btn-primary-pill small-pill" type="button">Practice</button>
    </div>

    <div class="section-label" style="margin-top:12px;">Connected Words (${neighbors.length})</div>
    <div class="graph-neighbor-list">${neighborHtml}</div>

    ${
      otherOptions
        ? `
      <form id="graph-manual-link-form" class="graph-link-form">
        <select id="graph-link-target" class="pill-select flex-1">${otherOptions}</select>
        <select id="graph-link-type" class="pill-select">
          <option value="word_family">Word family</option>
          <option value="synonym">Synonym</option>
          <option value="theme">Theme</option>
          <option value="collocation">Collocation</option>
          <option value="grammar">Grammar</option>
          <option value="related">Related</option>
        </select>
        <button class="btn-soft-pill small-pill" type="submit">+ Link</button>
      </form>
    `
        : ""
    }
  `;

  $("btn-practice-from-graph").addEventListener("click", () => {
    state.selectedVocabId = node.id;
    state.practiceLevel = "All";
    $("practice-level-filter").value = "All";
    switchTab("practice");
  });

  panel.querySelectorAll("[data-jump-node]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = Number(btn.dataset.jumpNode);
      selectGraphNode(targetId);
    });
  });

  panel.querySelectorAll("[data-unlink-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const linkId = Number(btn.dataset.unlinkId);
      try {
        await api(`/api/graph/links/${linkId}`, { method: "DELETE" });
        showToast("Link removed.");
        await loadGraph();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  const linkForm = $("graph-manual-link-form");
  if (linkForm) {
    linkForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/api/graph/links", {
          method: "POST",
          body: JSON.stringify({
            source_id: node.id,
            target_id: Number($("graph-link-target").value),
            relation_type: $("graph-link-type").value,
            reason: "Linked manually",
          }),
        });
        showToast("Words linked!");
        await loadGraph();
      } catch (err) {
        showToast(err.message);
      }
    });
  }
}

async function loadGraph() {
  ensureGraphCanvasLoop();
  const params = new URLSearchParams({ level: state.graphLevel });
  try {
    const data = await api(`/api/graph?${params.toString()}`);
    state.graphData = data;
    const nodeCount = (data.nodes || []).length;
    const edgeCount = (data.edges || []).length;
    $("graph-stats").textContent = `${nodeCount} word${nodeCount === 1 ? "" : "s"} · ${edgeCount} connection${edgeCount === 1 ? "" : "s"}`;
    buildGraphSimulation();
    renderGraphDetail();
  } catch (err) {
    showToast(err.message);
  }
}

async function handleRecognizeGraph() {
  const btn = $("btn-recognize-graph");
  btn.disabled = true;
  btn.textContent = "Recognizing...";
  try {
    const data = await api("/api/graph/recognize", {
      method: "POST",
      body: JSON.stringify({ mode: "auto" }),
    });
    state.graphData = data.graph || { nodes: [], edges: [] };
    buildGraphSimulation();
    renderGraphDetail();
    const edgeCount = (state.graphData.edges || []).length;
    const nodeCount = (state.graphData.nodes || []).length;
    $("graph-stats").textContent = `${nodeCount} word${nodeCount === 1 ? "" : "s"} · ${edgeCount} connection${edgeCount === 1 ? "" : "s"}`;
    const aiMsg = data.ai_links ? ` (${data.ai_links} AI + ${data.local_links} local)` : ` (${data.local_links} local)`;
    showToast(`Recognized ${edgeCount} links${aiMsg}`);
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Recognize Words";
  }
}

async function init() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  applyTheme(state.theme);
  document.querySelectorAll(".theme-toggle-btn").forEach((btn) => {
    btn.addEventListener("click", toggleTheme);
  });

  document.querySelectorAll(".nav-item, .mobile-nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll("[data-tab-jump]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tabJump));
  });

  $("btn-dash-practice").addEventListener("click", () => switchTab("practice"));

  $("btn-vocab-view-list").addEventListener("click", () => {
    state.vocabSubView = "list";
    $("btn-vocab-view-list").classList.add("active");
    $("btn-vocab-view-graph").classList.remove("active");
    $("vocab-list-panel").classList.remove("hidden");
    $("vocab-graph-panel").classList.add("hidden");
    loadVocabulary();
  });
  $("btn-vocab-view-graph").addEventListener("click", () => {
    state.vocabSubView = "graph";
    $("btn-vocab-view-graph").classList.add("active");
    $("btn-vocab-view-list").classList.remove("active");
    $("vocab-graph-panel").classList.remove("hidden");
    $("vocab-list-panel").classList.add("hidden");
    loadGraph();
  });

  $("btn-save-study-prefs").addEventListener("click", () => {
    const val = Math.max(1, Math.min(100, Number($("setting-daily-goal").value || "10")));
    state.dailyGoal = val;
    localStorage.setItem("df_daily_goal", String(val));
    showToast(`Daily goal set to ${val} reviews`);
  });

  $("btn-go-vocab").addEventListener("click", () => {
    switchTab("vocabulary");
    openVocabModal();
  });

  $("practice-level-filter").addEventListener("change", (e) => {
    state.practiceLevel = e.target.value;
    renderPractice();
  });

  $("practice-vocab-select").addEventListener("change", (e) => {
    state.selectedVocabId = Number(e.target.value);
    renderPractice();
  });

  $("btn-random-vocab").addEventListener("click", () => {
    const filtered = getFilteredPracticeVocab();
    if (!filtered.length) return;
    const pick = filtered[Math.floor(Math.random() * filtered.length)];
    state.selectedVocabId = pick.id;
    renderPractice();
  });

  $("btn-generate").addEventListener("click", handleGenerate);
  $("translation-form").addEventListener("submit", handleSubmitTranslation);

  $("vocab-search").addEventListener("input", (e) => {
    state.vocabSearch = e.target.value;
    loadVocabulary();
  });
  bindChipGroup("vocab-level-chips", (lvl) => {
    state.vocabLevel = lvl;
    loadVocabulary();
  });

  $("fav-search").addEventListener("input", (e) => {
    state.favSearch = e.target.value;
    loadFavorites();
  });
  bindChipGroup("fav-level-chips", (lvl) => {
    state.favLevel = lvl;
    loadFavorites();
  });
  document.querySelectorAll("#fav-view-mode-chips .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#fav-view-mode-chips .seg-btn").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      state.favMode = btn.dataset.favMode;
      loadFavorites();
    });
  });

  $("ps-search").addEventListener("input", (e) => {
    state.psSearch = e.target.value;
    loadPersonalSentences();
  });
  $("ps-source-filter").addEventListener("change", (e) => {
    state.psSource = e.target.value;
    loadPersonalSentences();
  });
  $("ps-sort-order").addEventListener("change", (e) => {
    state.psSort = e.target.value;
    loadPersonalSentences();
  });
  document.querySelectorAll("#ps-fav-chips .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#ps-fav-chips .seg-btn").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      state.psFavoritesOnly = btn.dataset.fav === "only";
      loadPersonalSentences();
    });
  });
  bindChipGroup("ps-level-chips", (lvl) => {
    state.psLevel = lvl;
    loadPersonalSentences();
  });

  $("btn-fab-add-sentence").addEventListener("click", () => openPersonalSentenceModal());
  $("btn-close-ps-modal").addEventListener("click", () => $("ps-modal").classList.add("hidden"));
  $("ps-form").addEventListener("submit", handleSavePersonalSentence);

  $("btn-close-ps-delete").addEventListener("click", () => $("ps-delete-modal").classList.add("hidden"));
  $("btn-cancel-ps-delete").addEventListener("click", () => $("ps-delete-modal").classList.add("hidden"));
  $("btn-confirm-ps-delete").addEventListener("click", confirmDeletePersonalSentence);

  $("btn-close-ps-practice").addEventListener("click", () => $("ps-practice-modal").classList.add("hidden"));
  $("ps-practice-form").addEventListener("submit", handleSubmitPersonalPractice);

  $("btn-fab-add").addEventListener("click", () => openVocabModal());
  $("btn-close-vocab-modal").addEventListener("click", () => $("vocab-modal").classList.add("hidden"));
  $("vocab-form").addEventListener("submit", handleSaveVocab);

  $("settings-form").addEventListener("submit", handleSaveSettings);

  $("graph-search").addEventListener("input", (e) => {
    state.graphSearch = e.target.value;
  });
  bindChipGroup("graph-level-chips", (lvl) => {
    state.graphLevel = lvl;
    loadGraph();
  });
  $("btn-mode-graph").addEventListener("click", () => {
    state.graphMode = "graph";
    $("btn-mode-graph").classList.add("active");
    $("btn-mode-tree").classList.remove("active");
  });
  $("btn-mode-tree").addEventListener("click", () => {
    state.graphMode = "tree";
    $("btn-mode-tree").classList.add("active");
    $("btn-mode-graph").classList.remove("active");
    computeTreeTargets();
  });
  $("btn-recognize-graph").addEventListener("click", handleRecognizeGraph);
  $("btn-reset-graph").addEventListener("click", () => {
    graphEngine.camX = 0;
    graphEngine.camY = 0;
    graphEngine.zoom = 1;
    selectGraphNode(null);
    buildGraphSimulation();
  });

  document.addEventListener("click", (e) => {
    const ttsBtn = e.target.closest("[data-tts-text]");
    if (ttsBtn) {
      speakGerman(ttsBtn.dataset.ttsText, ttsBtn.dataset.ttsSlow === "1", ttsBtn);
    }
  });

  await refreshAllVocab();
  await loadDashboard();
}

init();
