"""Supabase PostgREST persistence layer for DeutschFlow."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from supabase_client import (
    get_supabase_session,
    rest_delete,
    rest_insert,
    rest_select,
    rest_update,
)

VALID_LEVELS = ("A2", "B1", "B2")
VALID_VERDICTS = ("correct", "minor_issues", "needs_work")
PERSONAL_SENTENCE_LEVELS = ("A2", "B1", "B2", "C1", "Unknown")
PERSONAL_SENTENCE_SOURCES = ("DW", "YouTube", "Book", "Website", "Podcast", "Other")
VALID_RELATION_TYPES = (
    "word_family",
    "shared_root",
    "synonym",
    "antonym",
    "collocation",
    "theme",
    "grammar",
    "context",
    "related",
)


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _parse_local_date(ts: str | None) -> date | None:
    if not ts:
        return None
    raw = str(ts).strip()
    if not raw:
        return None
    try:
        normalized = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        return dt.date()
    except ValueError:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None


def _validate_level(level: str) -> str:
    upper = level.strip().upper()
    if upper not in VALID_LEVELS:
        raise ValueError(f"Level must be one of {VALID_LEVELS}, got {level!r}")
    return upper


def _validate_personal_level(level: str) -> str:
    raw = (level or "Unknown").strip()
    if not raw or raw.lower() == "unknown":
        return "Unknown"
    upper = raw.upper()
    if upper not in ("A2", "B1", "B2", "C1"):
        raise ValueError(f"Level must be one of {PERSONAL_SENTENCE_LEVELS}, got {level!r}")
    return upper


def _validate_personal_source(source_type: str) -> str:
    raw = (source_type or "Other").strip()
    if not raw:
        return "Other"
    mapping = {s.lower(): s for s in PERSONAL_SENTENCE_SOURCES}
    if raw.lower() not in mapping:
        raise ValueError(f"Source must be one of {PERSONAL_SENTENCE_SOURCES}, got {source_type!r}")
    return mapping[raw.lower()]


def _decode_attempt(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["grammar_correct"] = bool(item.get("grammar_correct"))
    item["semantic_accurate"] = bool(item.get("semantic_accurate"))
    try:
        alternatives = json.loads(item.get("alternatives_json") or "[]")
        item["alternatives"] = alternatives if isinstance(alternatives, list) else []
    except (json.JSONDecodeError, TypeError):
        item["alternatives"] = []
    return item


def _decode_personal_sentence(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["is_favorite"] = bool(item.get("is_favorite"))
    return item


def _current_user_id() -> str:
    session = get_supabase_session()
    if not session or not session.user_id:
        raise RuntimeError("Not signed in to Supabase.")
    return session.user_id


# ---------------------------------------------------------------------------
# Vocabulary CRUD
# ---------------------------------------------------------------------------

def add_vocabulary(
    german: str,
    english: str,
    grammar_info: str = "",
    level: str = "B1",
    notes: str = "",
) -> int:
    german_clean = german.strip()
    english_clean = english.strip()
    if not german_clean or not english_clean:
        raise ValueError("Both German expression and English meaning are required.")

    valid_level = _validate_level(level)
    rows = rest_insert(
        "vocabulary",
        {
            "user_id": _current_user_id(),
            "german": german_clean,
            "english": english_clean,
            "grammar_info": grammar_info.strip(),
            "level": valid_level,
            "notes": notes.strip(),
        },
    )
    return int(rows[0]["id"])


def list_vocabulary(search: str = "", level: str = "All") -> list[dict]:
    params: list[tuple[str, str]] = [
        ("select", "id,german,english,grammar_info,level,notes,created_at,updated_at"),
        ("order", "updated_at.desc,id.desc"),
    ]
    if level and level != "All":
        params.append(("level", f"eq.{_validate_level(level)}"))
    query = search.strip()
    if query:
        like = f"*{query}*"
        params.append(
            ("or", f"(german.ilike.{like},english.ilike.{like},grammar_info.ilike.{like},notes.ilike.{like})")
        )
    return rest_select("vocabulary", params)


def get_vocabulary(vocab_id: int) -> dict | None:
    rows = rest_select(
        "vocabulary",
        {
            "select": "id,german,english,grammar_info,level,notes,created_at,updated_at",
            "id": f"eq.{int(vocab_id)}",
            "limit": "1",
        },
    )
    return rows[0] if rows else None


def update_vocabulary(
    vocab_id: int,
    german: str,
    english: str,
    grammar_info: str,
    level: str,
    notes: str = "",
) -> bool:
    german_clean = german.strip()
    english_clean = english.strip()
    if not german_clean or not english_clean:
        raise ValueError("Both German expression and English meaning are required.")

    valid_level = _validate_level(level)
    rows = rest_update(
        "vocabulary",
        {"id": f"eq.{int(vocab_id)}"},
        {
            "german": german_clean,
            "english": english_clean,
            "grammar_info": grammar_info.strip(),
            "level": valid_level,
            "notes": notes.strip(),
            "updated_at": _now_iso(),
        },
    )
    return len(rows) > 0


def delete_vocabulary(vocab_id: int) -> bool:
    rows = rest_delete("vocabulary", {"id": f"eq.{int(vocab_id)}"})
    return len(rows) > 0


# ---------------------------------------------------------------------------
# Sentences & Favorites
# ---------------------------------------------------------------------------

def create_sentence(
    vocab_id: int,
    english_prompt: str,
    reference_german: str,
    level: str,
    context_tag: str = "",
    structure_tag: str = "",
) -> int:
    valid_level = _validate_level(level)
    rows = rest_insert(
        "sentences",
        {
            "user_id": _current_user_id(),
            "vocab_id": int(vocab_id),
            "english_prompt": english_prompt.strip(),
            "reference_german": reference_german.strip(),
            "context_tag": context_tag.strip(),
            "structure_tag": structure_tag.strip(),
            "level": valid_level,
        },
    )
    return int(rows[0]["id"])


def get_sentence(sentence_id: int) -> dict | None:
    rows = rest_select(
        "sentences",
        {
            "select": "id,vocab_id,english_prompt,reference_german,context_tag,structure_tag,level,is_favorite,created_at,vocabulary(german,english,grammar_info,level)",
            "id": f"eq.{int(sentence_id)}",
            "limit": "1",
        },
    )
    if not rows:
        return None
    row = dict(rows[0])
    vocab = row.pop("vocabulary", None) or {}
    row["is_favorite"] = bool(row.get("is_favorite"))
    row["vocab_german"] = vocab.get("german", "")
    row["vocab_english"] = vocab.get("english", "")
    row["vocab_grammar_info"] = vocab.get("grammar_info", "")
    row["vocab_level"] = vocab.get("level", row.get("level", ""))
    return row


def get_recent_sentences_for_vocab(vocab_id: int, limit: int = 8) -> list[dict]:
    return rest_select(
        "sentences",
        {
            "select": "id,english_prompt,context_tag,structure_tag,level,created_at",
            "vocab_id": f"eq.{int(vocab_id)}",
            "order": "id.desc",
            "limit": str(int(limit)),
        },
    )


def set_sentence_favorite(sentence_id: int, is_favorite: bool) -> bool:
    rows = rest_update(
        "sentences",
        {"id": f"eq.{int(sentence_id)}"},
        {"is_favorite": 1 if is_favorite else 0},
    )
    return len(rows) > 0


def list_favorite_sentences(search: str = "", level: str = "All") -> list[dict]:
    params: list[tuple[str, str]] = [
        ("select", "id,vocab_id,english_prompt,reference_german,context_tag,structure_tag,level,is_favorite,created_at,vocabulary(german,english,grammar_info)"),
        ("is_favorite", "eq.1"),
        ("order", "id.desc"),
    ]
    if level and level != "All":
        params.append(("level", f"eq.{_validate_level(level)}"))

    rows = rest_select("sentences", params)
    query = search.strip().lower()

    results: list[dict] = []
    for raw in rows:
        item = dict(raw)
        vocab = item.pop("vocabulary", None) or {}
        item["vocab_german"] = vocab.get("german", "")
        item["vocab_english"] = vocab.get("english", "")
        item["vocab_grammar_info"] = vocab.get("grammar_info", "")
        item["is_favorite"] = bool(item.get("is_favorite"))

        if query:
            haystack = " ".join(
                [
                    str(item.get("english_prompt", "")),
                    str(item.get("reference_german", "")),
                    str(item.get("context_tag", "")),
                    str(item["vocab_german"]),
                    str(item["vocab_english"]),
                ]
            ).lower()
            if query not in haystack:
                continue

        item["latest_attempt"] = get_latest_attempt_for_sentence(int(item["id"]))
        results.append(item)
    return results


# ---------------------------------------------------------------------------
# Attempts
# ---------------------------------------------------------------------------

def save_attempt(
    sentence_id: int,
    user_translation: str,
    verdict: str,
    grammar_correct: bool,
    semantic_accurate: bool,
    grammar_summary: str,
    semantic_summary: str,
    score: int,
    corrected_german: str,
    grammar_feedback: str = "",
    word_order_feedback: str = "",
    natural_expressions: str = "",
    alternatives: list[str] | None = None,
) -> int:
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Verdict must be one of {VALID_VERDICTS}, got {verdict!r}")
    bounded_score = max(0, min(100, int(score)))
    alts_json = json.dumps(alternatives or [], ensure_ascii=False)

    rows = rest_insert(
        "attempts",
        {
            "user_id": _current_user_id(),
            "sentence_id": int(sentence_id),
            "user_translation": user_translation.strip(),
            "verdict": verdict,
            "grammar_correct": 1 if grammar_correct else 0,
            "semantic_accurate": 1 if semantic_accurate else 0,
            "grammar_summary": grammar_summary.strip(),
            "semantic_summary": semantic_summary.strip(),
            "score": bounded_score,
            "corrected_german": corrected_german.strip(),
            "grammar_feedback": grammar_feedback.strip(),
            "word_order_feedback": word_order_feedback.strip(),
            "natural_expressions": natural_expressions.strip(),
            "alternatives_json": alts_json,
        },
    )
    return int(rows[0]["id"])


def list_attempts_for_sentence(sentence_id: int) -> list[dict]:
    rows = rest_select(
        "attempts",
        {
            "select": "id,sentence_id,user_translation,verdict,grammar_correct,semantic_accurate,grammar_summary,semantic_summary,score,corrected_german,grammar_feedback,word_order_feedback,natural_expressions,alternatives_json,created_at",
            "sentence_id": f"eq.{int(sentence_id)}",
            "order": "id.desc",
        },
    )
    return [_decode_attempt(row) for row in rows]


def get_latest_attempt_for_sentence(sentence_id: int) -> dict | None:
    rows = rest_select(
        "attempts",
        {
            "select": "id,sentence_id,user_translation,verdict,grammar_correct,semantic_accurate,grammar_summary,semantic_summary,score,corrected_german,grammar_feedback,word_order_feedback,natural_expressions,alternatives_json,created_at",
            "sentence_id": f"eq.{int(sentence_id)}",
            "order": "id.desc",
            "limit": "1",
        },
    )
    return _decode_attempt(rows[0]) if rows else None


# ---------------------------------------------------------------------------
# Vocabulary Knowledge Graph
# ---------------------------------------------------------------------------

def upsert_vocab_link(
    source_vocab_id: int,
    target_vocab_id: int,
    relation_type: str = "related",
    reason: str = "",
    strength: float = 0.7,
    is_auto: bool = True,
) -> int:
    if source_vocab_id == target_vocab_id:
        raise ValueError("Cannot link a vocabulary word to itself.")
    a, b = (min(source_vocab_id, target_vocab_id), max(source_vocab_id, target_vocab_id))
    rel = relation_type.strip().lower().replace(" ", "_")
    if rel not in VALID_RELATION_TYPES:
        rel = "related"
    bounded_strength = max(0.1, min(1.0, float(strength)))
    cleaned_reason = reason.strip()

    existing = rest_select(
        "vocab_links",
        {
            "select": "id,is_auto",
            "source_vocab_id": f"eq.{a}",
            "target_vocab_id": f"eq.{b}",
            "limit": "1",
        },
    )
    if existing:
        if not existing[0].get("is_auto") and is_auto:
            return int(existing[0]["id"])
        rest_update(
            "vocab_links",
            {"id": f"eq.{int(existing[0]['id'])}"},
            {
                "relation_type": rel,
                "reason": cleaned_reason,
                "strength": bounded_strength,
                "is_auto": 1 if is_auto else 0,
            },
        )
        return int(existing[0]["id"])

    rows = rest_insert(
        "vocab_links",
        {
            "user_id": _current_user_id(),
            "source_vocab_id": a,
            "target_vocab_id": b,
            "relation_type": rel,
            "reason": cleaned_reason,
            "strength": bounded_strength,
            "is_auto": 1 if is_auto else 0,
        },
    )
    return int(rows[0]["id"])


def delete_vocab_link(link_id: int) -> bool:
    rows = rest_delete("vocab_links", {"id": f"eq.{int(link_id)}"})
    return len(rows) > 0


def get_vocab_graph(level: str = "All") -> dict:
    nodes = list_vocabulary(level=level)
    node_ids = {int(n["id"]) for n in nodes}
    rows = rest_select(
        "vocab_links",
        {
            "select": "id,source_vocab_id,target_vocab_id,relation_type,reason,strength,is_auto,created_at",
            "order": "strength.desc,id.asc",
        },
    )

    edges: list[dict] = []
    degree_map: dict[int, int] = {nid: 0 for nid in node_ids}
    for row in rows:
        src = int(row["source_vocab_id"])
        tgt = int(row["target_vocab_id"])
        if src in node_ids and tgt in node_ids:
            degree_map[src] = degree_map.get(src, 0) + 1
            degree_map[tgt] = degree_map.get(tgt, 0) + 1
            edges.append(
                {
                    "id": int(row["id"]),
                    "source": src,
                    "target": tgt,
                    "relation_type": row["relation_type"],
                    "reason": row["reason"],
                    "strength": float(row["strength"]),
                    "is_auto": bool(row["is_auto"]),
                    "created_at": row["created_at"],
                }
            )

    for node in nodes:
        node["degree"] = degree_map.get(int(node["id"]), 0)

    return {"nodes": nodes, "edges": edges}


def get_sentence_contexts_by_vocab() -> dict[int, list[str]]:
    rows = rest_select("sentences", {"select": "vocab_id,reference_german,context_tag"})
    by_vocab: dict[int, list[str]] = {}
    for row in rows:
        by_vocab.setdefault(int(row["vocab_id"]), []).append(
            f"{row.get('reference_german', '')} {row.get('context_tag', '')}".lower()
        )
    return by_vocab


# ---------------------------------------------------------------------------
# Personal Sentence Library (My Sentences)
# ---------------------------------------------------------------------------

def add_personal_sentence(
    german_text: str,
    english_translation: str = "",
    source_type: str = "Other",
    source_url: str = "",
    level: str = "Unknown",
    notes: str = "",
    is_favorite: bool = False,
) -> int:
    german_clean = " ".join(german_text.strip().split())
    if not german_clean:
        raise ValueError("German sentence is required.")

    valid_level = _validate_personal_level(level)
    valid_source = _validate_personal_source(source_type)

    existing = rest_select(
        "personal_sentences",
        {"select": "id,german_text"},
    )
    lower_clean = german_clean.lower()
    for row in existing:
        if str(row.get("german_text") or "").strip().lower() == lower_clean:
            raise ValueError("This German sentence is already saved in your library.")

    rows = rest_insert(
        "personal_sentences",
        {
            "user_id": _current_user_id(),
            "german_text": german_clean,
            "english_translation": english_translation.strip(),
            "source_type": valid_source,
            "source_url": source_url.strip(),
            "level": valid_level,
            "notes": notes.strip(),
            "is_favorite": 1 if is_favorite else 0,
        },
    )
    return int(rows[0]["id"])


def get_personal_sentence(sentence_id: int) -> dict | None:
    rows = rest_select(
        "personal_sentences",
        {
            "select": "id,german_text,english_translation,source_type,source_url,level,notes,is_favorite,created_at,updated_at,last_reviewed_at",
            "id": f"eq.{int(sentence_id)}",
            "limit": "1",
        },
    )
    return _decode_personal_sentence(rows[0]) if rows else None


def list_personal_sentences(
    search: str = "",
    level: str = "All",
    source_type: str = "All",
    favorites_only: bool = False,
    sort_order: str = "newest",
) -> list[dict]:
    order = "created_at.asc,id.asc" if sort_order == "oldest" else "created_at.desc,id.desc"
    params: list[tuple[str, str]] = [
        ("select", "id,german_text,english_translation,source_type,source_url,level,notes,is_favorite,created_at,updated_at,last_reviewed_at"),
        ("order", order),
    ]
    if favorites_only:
        params.append(("is_favorite", "eq.1"))
    if level and level != "All":
        params.append(("level", f"eq.{_validate_personal_level(level)}"))
    if source_type and source_type != "All":
        params.append(("source_type", f"eq.{_validate_personal_source(source_type)}"))

    query = search.strip()
    if query:
        like = f"*{query}*"
        params.append(
            ("or", f"(german_text.ilike.{like},english_translation.ilike.{like},notes.ilike.{like})")
        )

    rows = rest_select("personal_sentences", params)
    return [_decode_personal_sentence(row) for row in rows]


def update_personal_sentence(
    sentence_id: int,
    german_text: str,
    english_translation: str = "",
    source_type: str = "Other",
    source_url: str = "",
    level: str = "Unknown",
    notes: str = "",
    is_favorite: bool | None = None,
) -> bool:
    german_clean = " ".join(german_text.strip().split())
    if not german_clean:
        raise ValueError("German sentence is required.")

    valid_level = _validate_personal_level(level)
    valid_source = _validate_personal_source(source_type)

    existing = rest_select("personal_sentences", {"select": "id,german_text"})
    lower_clean = german_clean.lower()
    for row in existing:
        if int(row["id"]) != int(sentence_id) and str(row.get("german_text") or "").strip().lower() == lower_clean:
            raise ValueError("Another saved sentence already has this exact German text.")

    payload: dict[str, Any] = {
        "german_text": german_clean,
        "english_translation": english_translation.strip(),
        "source_type": valid_source,
        "source_url": source_url.strip(),
        "level": valid_level,
        "notes": notes.strip(),
        "updated_at": _now_iso(),
    }
    if is_favorite is not None:
        payload["is_favorite"] = 1 if is_favorite else 0

    rows = rest_update("personal_sentences", {"id": f"eq.{int(sentence_id)}"}, payload)
    return len(rows) > 0


def set_personal_sentence_favorite(sentence_id: int, is_favorite: bool) -> bool:
    rows = rest_update(
        "personal_sentences",
        {"id": f"eq.{int(sentence_id)}"},
        {"is_favorite": 1 if is_favorite else 0, "updated_at": _now_iso()},
    )
    return len(rows) > 0


def mark_personal_sentence_reviewed(sentence_id: int) -> bool:
    now = _now_iso()
    rows = rest_update(
        "personal_sentences",
        {"id": f"eq.{int(sentence_id)}"},
        {"last_reviewed_at": now, "updated_at": now},
    )
    return len(rows) > 0


def delete_personal_sentence(sentence_id: int) -> bool:
    rows = rest_delete("personal_sentences", {"id": f"eq.{int(sentence_id)}"})
    return len(rows) > 0


# ---------------------------------------------------------------------------
# Learning Progress & Dashboard Statistics
# ---------------------------------------------------------------------------

def get_learning_stats(daily_goal: int = 10) -> dict:
    goal = max(1, int(daily_goal))
    today = date.today()

    vocab_rows = rest_select(
        "vocabulary",
        {"select": "id,german,english,grammar_info,level,created_at,updated_at", "order": "updated_at.desc,id.desc"},
    )
    vocab_by_level: dict[str, int] = {}
    for row in vocab_rows:
        lvl = row["level"]
        vocab_by_level[lvl] = vocab_by_level.get(lvl, 0) + 1

    ps_rows = rest_select(
        "personal_sentences",
        {
            "select": "id,german_text,english_translation,source_type,source_url,level,notes,is_favorite,created_at,updated_at,last_reviewed_at",
            "order": "created_at.desc,id.desc",
        },
    )
    personal_by_level: dict[str, int] = {}
    ps_favorites = 0
    ps_reviewed_today = 0
    active_days: set[date] = set()

    for row in ps_rows:
        lvl = row["level"]
        personal_by_level[lvl] = personal_by_level.get(lvl, 0) + 1
        if row.get("is_favorite"):
            ps_favorites += 1
        rev_day = _parse_local_date(row.get("last_reviewed_at"))
        if rev_day:
            active_days.add(rev_day)
            if rev_day == today:
                ps_reviewed_today += 1

    fav_sentences = rest_select(
        "sentences",
        {"select": "id", "is_favorite": "eq.1"},
    )

    attempt_rows = rest_select(
        "attempts",
        {"select": "score,verdict,created_at"},
    )
    attempts_total = len(attempt_rows)
    attempts_today = 0
    today_scores: list[int] = []
    all_scores: list[int] = []
    correct_cnt = 0

    for row in attempt_rows:
        score_val = int(row.get("score") or 0)
        all_scores.append(score_val)
        if row.get("verdict") == "correct":
            correct_cnt += 1
        att_day = _parse_local_date(row.get("created_at"))
        if att_day:
            active_days.add(att_day)
            if att_day == today:
                attempts_today += 1
                today_scores.append(score_val)

    avg_score_all = round(sum(all_scores) / attempts_total) if attempts_total else 0
    avg_score_today = round(sum(today_scores) / attempts_today) if attempts_today else 0
    correct_rate = round((correct_cnt / attempts_total) * 100) if attempts_total else 0

    streak_days = 0
    if active_days:
        cursor_day = today if today in active_days else today - timedelta(days=1)
        while cursor_day in active_days:
            streak_days += 1
            cursor_day -= timedelta(days=1)

    recent_vocab = vocab_rows[:4]
    recent_personal = [_decode_personal_sentence(r) for r in ps_rows[:4]]
    fav_ps_sorted = sorted(
        (r for r in ps_rows if r.get("is_favorite")),
        key=lambda r: (str(r.get("updated_at") or ""), int(r["id"])),
        reverse=True,
    )
    recent_favorites = [_decode_personal_sentence(r) for r in fav_ps_sorted[:4]]

    return {
        "daily_goal": goal,
        "today_activity": attempts_today + ps_reviewed_today,
        "attempts_today": attempts_today,
        "personal_reviewed_today": ps_reviewed_today,
        "attempts_total": attempts_total,
        "avg_score_today": avg_score_today,
        "avg_score_all": avg_score_all,
        "correct_rate": correct_rate,
        "streak_days": streak_days,
        "vocab_total": len(vocab_rows),
        "vocab_by_level": vocab_by_level,
        "personal_total": len(ps_rows),
        "personal_favorites": ps_favorites,
        "personal_by_level": personal_by_level,
        "favorite_challenges": len(fav_sentences),
        "recent_vocab": recent_vocab,
        "recent_personal": recent_personal,
        "recent_favorites": recent_favorites,
    }
