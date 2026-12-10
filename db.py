"""SQLite persistence layer for DeutschFlow."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import supabase_db
from supabase_client import is_supabase_configured

DEFAULT_DB_PATH = Path(
    os.getenv("DEUTSCHFLOW_DB_PATH") or (Path(__file__).resolve().parent / "deutschflow.db")
)
VALID_LEVELS = ("A2", "B1", "B2")
VALID_VERDICTS = ("correct", "minor_issues", "needs_work")
PERSONAL_SENTENCE_LEVELS = ("A2", "B1", "B2", "C1", "Unknown")
PERSONAL_SENTENCE_SOURCES = ("DW", "YouTube", "Book", "Website", "Podcast", "Other")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS vocabulary (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    german       TEXT NOT NULL,
    english      TEXT NOT NULL,
    grammar_info TEXT NOT NULL DEFAULT '',
    level        TEXT NOT NULL CHECK (level IN ('A2', 'B1', 'B2')),
    notes        TEXT NOT NULL DEFAULT '',
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sentences (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    vocab_id          INTEGER NOT NULL REFERENCES vocabulary(id) ON DELETE CASCADE,
    english_prompt    TEXT NOT NULL,
    reference_german  TEXT NOT NULL,
    context_tag       TEXT NOT NULL DEFAULT '',
    structure_tag     TEXT NOT NULL DEFAULT '',
    level             TEXT NOT NULL CHECK (level IN ('A2', 'B1', 'B2')),
    is_favorite       INTEGER NOT NULL DEFAULT 0,
    created_at        DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attempts (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    sentence_id         INTEGER NOT NULL REFERENCES sentences(id) ON DELETE CASCADE,
    user_translation    TEXT NOT NULL,
    verdict             TEXT NOT NULL CHECK (verdict IN ('correct', 'minor_issues', 'needs_work')),
    grammar_correct     INTEGER NOT NULL DEFAULT 0,
    semantic_accurate   INTEGER NOT NULL DEFAULT 0,
    grammar_summary     TEXT NOT NULL DEFAULT '',
    semantic_summary    TEXT NOT NULL DEFAULT '',
    score               INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    corrected_german    TEXT NOT NULL,
    grammar_feedback    TEXT NOT NULL DEFAULT '',
    word_order_feedback TEXT NOT NULL DEFAULT '',
    natural_expressions TEXT NOT NULL DEFAULT '',
    alternatives_json   TEXT NOT NULL DEFAULT '[]',
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sentences_vocab_id ON sentences(vocab_id);
CREATE INDEX IF NOT EXISTS idx_sentences_favorite ON sentences(is_favorite);
CREATE INDEX IF NOT EXISTS idx_attempts_sentence_id ON attempts(sentence_id);

CREATE TABLE IF NOT EXISTS vocab_links (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_vocab_id INTEGER NOT NULL REFERENCES vocabulary(id) ON DELETE CASCADE,
    target_vocab_id INTEGER NOT NULL REFERENCES vocabulary(id) ON DELETE CASCADE,
    relation_type   TEXT NOT NULL DEFAULT 'related',
    reason          TEXT NOT NULL DEFAULT '',
    strength        REAL NOT NULL DEFAULT 0.7,
    is_auto         INTEGER NOT NULL DEFAULT 1,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    CHECK (source_vocab_id < target_vocab_id),
    UNIQUE (source_vocab_id, target_vocab_id)
);

CREATE INDEX IF NOT EXISTS idx_vocab_links_source ON vocab_links(source_vocab_id);
CREATE INDEX IF NOT EXISTS idx_vocab_links_target ON vocab_links(target_vocab_id);

CREATE TABLE IF NOT EXISTS personal_sentences (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    german_text         TEXT NOT NULL,
    english_translation TEXT NOT NULL DEFAULT '',
    source_type         TEXT NOT NULL DEFAULT 'Other',
    source_url          TEXT NOT NULL DEFAULT '',
    level               TEXT NOT NULL DEFAULT 'Unknown' CHECK (level IN ('A2', 'B1', 'B2', 'C1', 'Unknown')),
    notes               TEXT NOT NULL DEFAULT '',
    is_favorite         INTEGER NOT NULL DEFAULT 0,
    created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_reviewed_at    DATETIME
);

CREATE INDEX IF NOT EXISTS idx_personal_sentences_favorite ON personal_sentences(is_favorite);
CREATE INDEX IF NOT EXISTS idx_personal_sentences_level ON personal_sentences(level);
CREATE INDEX IF NOT EXISTS idx_personal_sentences_source ON personal_sentences(source_type);
"""


def _resolve_db_path(db_path: Path | str | None) -> str:
    return str(db_path) if db_path is not None else str(DEFAULT_DB_PATH)


@contextmanager
def get_connection(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with foreign keys enabled and dict-like rows."""
    resolved = _resolve_db_path(db_path)
    if resolved != ":memory:":
        Path(resolved).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _use_supabase(db_path: Path | str | None) -> bool:
    return db_path is None and is_supabase_configured()


def init_db(db_path: Path | str | None = None) -> None:
    """Create tables and indexes if they do not exist, and run safe migrations."""
    if _use_supabase(db_path):
        return
    with get_connection(db_path) as conn:
        if str(db_path or DEFAULT_DB_PATH) != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(SCHEMA_SQL)
        _migrate_personal_sentences(conn)


def _migrate_personal_sentences(conn: sqlite3.Connection) -> None:
    """Safely ensure all expected columns exist on personal_sentences without altering existing data."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(personal_sentences)").fetchall()}
    expected = {
        "english_translation": "TEXT NOT NULL DEFAULT ''",
        "source_type": "TEXT NOT NULL DEFAULT 'Other'",
        "source_url": "TEXT NOT NULL DEFAULT ''",
        "level": "TEXT NOT NULL DEFAULT 'Unknown'",
        "notes": "TEXT NOT NULL DEFAULT ''",
        "is_favorite": "INTEGER NOT NULL DEFAULT 0",
        "created_at": "DATETIME DEFAULT CURRENT_TIMESTAMP",
        "updated_at": "DATETIME DEFAULT CURRENT_TIMESTAMP",
        "last_reviewed_at": "DATETIME",
    }
    for col_name, col_def in expected.items():
        if col_name not in cols:
            conn.execute(f"ALTER TABLE personal_sentences ADD COLUMN {col_name} {col_def};")


def _validate_level(level: str) -> str:
    normalized = level.strip().upper()
    if normalized not in VALID_LEVELS:
        raise ValueError(f"Level must be one of {VALID_LEVELS}, got {level!r}")
    return normalized


def _decode_attempt(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["grammar_correct"] = bool(item["grammar_correct"])
    item["semantic_accurate"] = bool(item["semantic_accurate"])
    try:
        alternatives = json.loads(item.get("alternatives_json") or "[]")
        item["alternatives"] = alternatives if isinstance(alternatives, list) else []
    except json.JSONDecodeError:
        item["alternatives"] = []
    return item


# ---------------------------------------------------------------------------
# Vocabulary CRUD
# ---------------------------------------------------------------------------

def add_vocabulary(
    german: str,
    english: str,
    grammar_info: str = "",
    level: str = "B1",
    notes: str = "",
    db_path: Path | str | None = None,
) -> int:
    """Insert a vocabulary entry and return its new ID."""
    if _use_supabase(db_path):
        return supabase_db.add_vocabulary(german, english, grammar_info, level, notes)
    german_clean = german.strip()
    english_clean = english.strip()
    if not german_clean or not english_clean:
        raise ValueError("Both German expression and English meaning are required.")

    valid_level = _validate_level(level)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO vocabulary (german, english, grammar_info, level, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (german_clean, english_clean, grammar_info.strip(), valid_level, notes.strip()),
        )
        return int(cursor.lastrowid)


def list_vocabulary(
    search: str = "",
    level: str = "All",
    db_path: Path | str | None = None,
) -> list[dict]:
    """Return vocabulary entries filtered by search text and CEFR level."""
    if _use_supabase(db_path):
        return supabase_db.list_vocabulary(search=search, level=level)
    clauses: list[str] = []
    params: list[str] = []

    if level and level != "All":
        clauses.append("level = ?")
        params.append(_validate_level(level))

    query = search.strip()
    if query:
        like = f"%{query}%"
        clauses.append("(german LIKE ? OR english LIKE ? OR grammar_info LIKE ? OR notes LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT id, german, english, grammar_info, level, notes, created_at, updated_at
            FROM vocabulary
            {where_sql}
            ORDER BY updated_at DESC, id DESC
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]


def get_vocabulary(vocab_id: int, db_path: Path | str | None = None) -> dict | None:
    """Fetch a single vocabulary entry by ID."""
    if _use_supabase(db_path):
        return supabase_db.get_vocabulary(vocab_id)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, german, english, grammar_info, level, notes, created_at, updated_at
            FROM vocabulary
            WHERE id = ?
            """,
            (vocab_id,),
        ).fetchone()
        return dict(row) if row else None


def update_vocabulary(
    vocab_id: int,
    german: str,
    english: str,
    grammar_info: str,
    level: str,
    notes: str = "",
    db_path: Path | str | None = None,
) -> bool:
    """Update an existing vocabulary entry. Returns True if a row was updated."""
    if _use_supabase(db_path):
        return supabase_db.update_vocabulary(vocab_id, german, english, grammar_info, level, notes)
    german_clean = german.strip()
    english_clean = english.strip()
    if not german_clean or not english_clean:
        raise ValueError("Both German expression and English meaning are required.")

    valid_level = _validate_level(level)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE vocabulary
            SET german = ?,
                english = ?,
                grammar_info = ?,
                level = ?,
                notes = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (german_clean, english_clean, grammar_info.strip(), valid_level, notes.strip(), vocab_id),
        )
        return cursor.rowcount > 0


def delete_vocabulary(vocab_id: int, db_path: Path | str | None = None) -> bool:
    """Delete a vocabulary entry and its cascaded sentences/attempts."""
    if _use_supabase(db_path):
        return supabase_db.delete_vocabulary(vocab_id)
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM vocabulary WHERE id = ?", (vocab_id,))
        return cursor.rowcount > 0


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
    db_path: Path | str | None = None,
) -> int:
    """Store a generated English challenge sentence linked to a vocabulary item."""
    if _use_supabase(db_path):
        return supabase_db.create_sentence(
            vocab_id, english_prompt, reference_german, level, context_tag, structure_tag
        )
    valid_level = _validate_level(level)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO sentences (
                vocab_id, english_prompt, reference_german, context_tag, structure_tag, level
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                vocab_id,
                english_prompt.strip(),
                reference_german.strip(),
                context_tag.strip(),
                structure_tag.strip(),
                valid_level,
            ),
        )
        return int(cursor.lastrowid)


def get_sentence(sentence_id: int, db_path: Path | str | None = None) -> dict | None:
    """Fetch a sentence joined with its target vocabulary metadata."""
    if _use_supabase(db_path):
        return supabase_db.get_sentence(sentence_id)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                s.id,
                s.vocab_id,
                s.english_prompt,
                s.reference_german,
                s.context_tag,
                s.structure_tag,
                s.level,
                s.is_favorite,
                s.created_at,
                v.german AS vocab_german,
                v.english AS vocab_english,
                v.grammar_info AS vocab_grammar_info,
                v.level AS vocab_level
            FROM sentences s
            JOIN vocabulary v ON v.id = s.vocab_id
            WHERE s.id = ?
            """,
            (sentence_id,),
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["is_favorite"] = bool(item["is_favorite"])
        return item


def get_recent_sentences_for_vocab(
    vocab_id: int,
    limit: int = 8,
    db_path: Path | str | None = None,
) -> list[dict]:
    """Return recent prompts/tags for a vocabulary item to avoid repetition."""
    if _use_supabase(db_path):
        return supabase_db.get_recent_sentences_for_vocab(vocab_id, limit=limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, english_prompt, context_tag, structure_tag, level, created_at
            FROM sentences
            WHERE vocab_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (vocab_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def set_sentence_favorite(
    sentence_id: int,
    is_favorite: bool,
    db_path: Path | str | None = None,
) -> bool:
    """Mark or unmark a sentence as a favorite."""
    if _use_supabase(db_path):
        return supabase_db.set_sentence_favorite(sentence_id, is_favorite)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE sentences SET is_favorite = ? WHERE id = ?",
            (1 if is_favorite else 0, sentence_id),
        )
        return cursor.rowcount > 0


def list_favorite_sentences(
    search: str = "",
    level: str = "All",
    db_path: Path | str | None = None,
) -> list[dict]:
    """List favorited sentences with vocabulary info and latest attempt details."""
    if _use_supabase(db_path):
        return supabase_db.list_favorite_sentences(search=search, level=level)
    clauses = ["s.is_favorite = 1"]
    params: list[str] = []

    if level and level != "All":
        clauses.append("s.level = ?")
        params.append(_validate_level(level))

    query = search.strip()
    if query:
        like = f"%{query}%"
        clauses.append(
            "(s.english_prompt LIKE ? OR s.reference_german LIKE ? OR s.context_tag LIKE ? "
            "OR v.german LIKE ? OR v.english LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}"
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT
                s.id,
                s.vocab_id,
                s.english_prompt,
                s.reference_german,
                s.context_tag,
                s.structure_tag,
                s.level,
                s.is_favorite,
                s.created_at,
                v.german AS vocab_german,
                v.english AS vocab_english,
                v.grammar_info AS vocab_grammar_info
            FROM sentences s
            JOIN vocabulary v ON v.id = s.vocab_id
            {where_sql}
            ORDER BY s.id DESC
            """,
            params,
        ).fetchall()

        results: list[dict] = []
        for row in rows:
            item = dict(row)
            item["is_favorite"] = bool(item["is_favorite"])
            attempt_row = conn.execute(
                """
                SELECT
                    id, sentence_id, user_translation, verdict,
                    grammar_correct, semantic_accurate, grammar_summary, semantic_summary,
                    score, corrected_german, grammar_feedback, word_order_feedback,
                    natural_expressions, alternatives_json, created_at
                FROM attempts
                WHERE sentence_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (item["id"],),
            ).fetchone()
            item["latest_attempt"] = _decode_attempt(attempt_row) if attempt_row else None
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
    db_path: Path | str | None = None,
) -> int:
    """Persist a user translation attempt and structured AI evaluation."""
    if _use_supabase(db_path):
        return supabase_db.save_attempt(
            sentence_id,
            user_translation,
            verdict,
            grammar_correct,
            semantic_accurate,
            grammar_summary,
            semantic_summary,
            score,
            corrected_german,
            grammar_feedback,
            word_order_feedback,
            natural_expressions,
            alternatives,
        )
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Verdict must be one of {VALID_VERDICTS}, got {verdict!r}")
    bounded_score = max(0, min(100, int(score)))
    alts_json = json.dumps(alternatives or [], ensure_ascii=False)

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO attempts (
                sentence_id, user_translation, verdict,
                grammar_correct, semantic_accurate, grammar_summary, semantic_summary,
                score, corrected_german, grammar_feedback, word_order_feedback,
                natural_expressions, alternatives_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sentence_id,
                user_translation.strip(),
                verdict,
                1 if grammar_correct else 0,
                1 if semantic_accurate else 0,
                grammar_summary.strip(),
                semantic_summary.strip(),
                bounded_score,
                corrected_german.strip(),
                grammar_feedback.strip(),
                word_order_feedback.strip(),
                natural_expressions.strip(),
                alts_json,
            ),
        )
        return int(cursor.lastrowid)


def list_attempts_for_sentence(
    sentence_id: int,
    db_path: Path | str | None = None,
) -> list[dict]:
    """Return all recorded attempts for a sentence, newest first."""
    if _use_supabase(db_path):
        return supabase_db.list_attempts_for_sentence(sentence_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                id, sentence_id, user_translation, verdict,
                grammar_correct, semantic_accurate, grammar_summary, semantic_summary,
                score, corrected_german, grammar_feedback, word_order_feedback,
                natural_expressions, alternatives_json, created_at
            FROM attempts
            WHERE sentence_id = ?
            ORDER BY id DESC
            """,
            (sentence_id,),
        ).fetchall()
        return [_decode_attempt(row) for row in rows]


def get_latest_attempt_for_sentence(
    sentence_id: int,
    db_path: Path | str | None = None,
) -> dict | None:
    """Return the most recent attempt for a sentence, if any."""
    if _use_supabase(db_path):
        return supabase_db.get_latest_attempt_for_sentence(sentence_id)
    attempts = list_attempts_for_sentence(sentence_id, db_path=db_path)
    return attempts[0] if attempts else None


# ---------------------------------------------------------------------------
# Vocabulary Knowledge Graph & Local Word Recognizer
# ---------------------------------------------------------------------------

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

_GERMAN_ARTICLES = {"der", "die", "das", "ein", "eine", "einen", "einem", "einer", "sich", "jdn", "etw"}
_GERMAN_PREFIXES = (
    "gegen", "unter", "durch", "über", "ueber", "nach", "vor", "aus", "auf",
    "bei", "ein", "mit", "ent", "ver", "zer", "emp", "ab", "an", "be", "er",
    "ge", "um", "un", "zu",
)
_GERMAN_SUFFIXES = (
    "schaft", "keiten", "heiten", "ungen", "lich", "isch", "keit", "heit",
    "ung", "bar", "los", "sam", "ern", "eln", "ten", "ig", "en", "er", "es",
    "te", "st", "e", "n", "s",
)
_ENGLISH_STOPWORDS = {
    "that", "with", "from", "this", "have", "been", "were", "will", "would",
    "could", "should", "about", "into", "over", "after", "before", "someone",
    "something", "make", "take", "give", "very", "more", "most", "some", "such",
    "than", "then", "them", "they", "what", "when", "where", "which", "while",
    "your", "their", "there", "also", "only", "just",
}
_GRAMMAR_MARKERS = (
    "reflexive", "separable", "inseparable", "akkusativ", "akk", "dativ", "dat",
    "genitiv", "gen", "konjunktiv", "modal", "passive", "passiv", "partizip",
    "preposition", "präposition", "adjective", "adjektiv", "noun", "nomen", "verb",
)


def _normalize_german(text: str) -> str:
    return (
        text.lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def _extract_german_stems(text: str) -> set[str]:
    """Extract normalized German stems/roots from a word or expression."""
    tokens = re.findall(r"[a-zA-ZäöüÄÖÜß]{3,}", text.lower())
    stems: set[str] = set()
    for tok in tokens:
        if tok in _GERMAN_ARTICLES:
            continue
        forms = {tok, _normalize_german(tok)}
        for form in list(forms):
            stems.add(form)
            stripped = form
            for pref in _GERMAN_PREFIXES:
                if stripped.startswith(pref) and len(stripped) - len(pref) >= 4:
                    forms.add(stripped[len(pref):])
            for candidate in list(forms):
                for suff in _GERMAN_SUFFIXES:
                    if candidate.endswith(suff) and len(candidate) - len(suff) >= 4:
                        stems.add(candidate[: -len(suff)])
                if len(candidate) >= 4:
                    stems.add(candidate)
    return {s for s in stems if len(s) >= 4}


def _extract_english_keywords(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z]{4,}", text.lower())
    return {t for t in tokens if t not in _ENGLISH_STOPWORDS}


def _extract_grammar_tags(text: str) -> set[str]:
    lowered = text.lower()
    tags: set[str] = set()
    for marker in _GRAMMAR_MARKERS:
        if re.search(rf"\b{re.escape(marker)}\b", lowered):
            if marker == "akk":
                tags.add("akkusativ")
            elif marker == "dat":
                tags.add("dativ")
            elif marker == "gen":
                tags.add("genitiv")
            else:
                tags.add(marker)
    return tags


def upsert_vocab_link(
    source_vocab_id: int,
    target_vocab_id: int,
    relation_type: str = "related",
    reason: str = "",
    strength: float = 0.7,
    is_auto: bool = True,
    db_path: Path | str | None = None,
) -> int:
    """Create or update an undirected link between two vocabulary items."""
    if _use_supabase(db_path):
        return supabase_db.upsert_vocab_link(
            source_vocab_id, target_vocab_id, relation_type, reason, strength, is_auto
        )
    if source_vocab_id == target_vocab_id:
        raise ValueError("Cannot link a vocabulary word to itself.")
    a, b = (min(source_vocab_id, target_vocab_id), max(source_vocab_id, target_vocab_id))
    rel = relation_type.strip().lower().replace(" ", "_")
    if rel not in VALID_RELATION_TYPES:
        rel = "related"
    bounded_strength = max(0.1, min(1.0, float(strength)))
    cleaned_reason = reason.strip()

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id, is_auto FROM vocab_links WHERE source_vocab_id = ? AND target_vocab_id = ?",
            (a, b),
        ).fetchone()
        if existing:
            if not existing["is_auto"] and is_auto:
                return int(existing["id"])
            conn.execute(
                """
                UPDATE vocab_links
                SET relation_type = ?, reason = ?, strength = ?, is_auto = ?
                WHERE id = ?
                """,
                (rel, cleaned_reason, bounded_strength, 1 if is_auto else 0, existing["id"]),
            )
            return int(existing["id"])

        cursor = conn.execute(
            """
            INSERT INTO vocab_links (
                source_vocab_id, target_vocab_id, relation_type, reason, strength, is_auto
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (a, b, rel, cleaned_reason, bounded_strength, 1 if is_auto else 0),
        )
        return int(cursor.lastrowid)


def delete_vocab_link(link_id: int, db_path: Path | str | None = None) -> bool:
    """Delete a vocabulary link by id."""
    if _use_supabase(db_path):
        return supabase_db.delete_vocab_link(link_id)
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM vocab_links WHERE id = ?", (link_id,))
        return cursor.rowcount > 0


def get_vocab_graph(level: str = "All", db_path: Path | str | None = None) -> dict:
    """Return nodes and edges for the Obsidian-style vocabulary knowledge graph."""
    if _use_supabase(db_path):
        return supabase_db.get_vocab_graph(level=level)
    nodes = list_vocabulary(level=level, db_path=db_path)
    node_ids = {n["id"] for n in nodes}

    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, source_vocab_id, target_vocab_id, relation_type, reason, strength, is_auto, created_at
            FROM vocab_links
            ORDER BY strength DESC, id ASC
            """
        ).fetchall()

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
        node["degree"] = degree_map.get(node["id"], 0)

    return {"nodes": nodes, "edges": edges}


def recognize_local_vocab_links(db_path: Path | str | None = None) -> int:
    """Deterministically recognize related vocabulary words by roots, compounds, meanings, grammar, and sentences.

    Returns the number of links created or updated.
    """
    vocab_items = list_vocabulary(db_path=db_path)
    if len(vocab_items) < 2:
        return 0

    if _use_supabase(db_path):
        sentences_by_vocab = supabase_db.get_sentence_contexts_by_vocab()
    else:
        with get_connection(db_path) as conn:
            sentence_rows = conn.execute(
                "SELECT vocab_id, reference_german, context_tag FROM sentences"
            ).fetchall()

        sentences_by_vocab: dict[int, list[str]] = {}
        for row in sentence_rows:
            sentences_by_vocab.setdefault(int(row["vocab_id"]), []).append(
                f"{row['reference_german']} {row['context_tag']}".lower()
            )

    features: dict[int, dict] = {}
    for item in vocab_items:
        vid = int(item["id"])
        stems = _extract_german_stems(item["german"])
        eng_kw = _extract_english_keywords(item["english"])
        gram_tags = _extract_grammar_tags(item["grammar_info"])
        note_text = f"{item['notes']} {item['grammar_info']} {' '.join(sentences_by_vocab.get(vid, []))}".lower()
        features[vid] = {
            "item": item,
            "stems": stems,
            "english": eng_kw,
            "grammar": gram_tags,
            "context_blob": note_text,
            "core_tokens": {
                t for t in re.findall(r"[a-zA-ZäöüÄÖÜß]{4,}", item["german"].lower())
                if t not in _GERMAN_ARTICLES
            },
        }

    linked_count = 0
    ids = [int(v["id"]) for v in vocab_items]
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a_id, b_id = ids[i], ids[j]
            fa, fb = features[a_id], features[b_id]

            shared_stems = fa["stems"] & fb["stems"]
            compound_match = any(
                (len(ta) >= 4 and len(tb) >= 4 and (ta in tb or tb in ta))
                for ta in fa["core_tokens"]
                for tb in fb["core_tokens"]
            )
            shared_eng = fa["english"] & fb["english"]
            shared_gram = fa["grammar"] & fb["grammar"]
            context_cross = any(t in fb["context_blob"] for t in fa["core_tokens"]) or any(
                t in fa["context_blob"] for t in fb["core_tokens"]
            )

            rel_type = None
            reason = ""
            strength = 0.6

            if shared_stems or compound_match:
                rel_type = "word_family"
                sample = sorted(shared_stems)[:3]
                reason = (
                    f"Shared German root: {', '.join(sample)}"
                    if sample
                    else "Related German compound / stem"
                )
                strength = 0.92
            elif shared_eng:
                rel_type = "synonym"
                reason = f"Shared meaning: {', '.join(sorted(shared_eng)[:3])}"
                strength = 0.8
            elif context_cross:
                rel_type = "context"
                reason = "Co-occurs in notes or practice sentences"
                strength = 0.72
            elif shared_gram:
                rel_type = "grammar"
                reason = f"Shared grammar: {', '.join(sorted(shared_gram)[:3])}"
                strength = 0.58

            if rel_type:
                upsert_vocab_link(
                    a_id,
                    b_id,
                    relation_type=rel_type,
                    reason=reason,
                    strength=strength,
                    is_auto=True,
                    db_path=db_path,
                )
                linked_count += 1

    return linked_count


# ---------------------------------------------------------------------------
# Personal Sentence Library (My Sentences)
# ---------------------------------------------------------------------------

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


def _decode_personal_sentence(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["is_favorite"] = bool(item["is_favorite"])
    return item


def add_personal_sentence(
    german_text: str,
    english_translation: str = "",
    source_type: str = "Other",
    source_url: str = "",
    level: str = "Unknown",
    notes: str = "",
    is_favorite: bool = False,
    db_path: Path | str | None = None,
) -> int:
    """Insert a personal German sentence, preventing duplicate entries."""
    if _use_supabase(db_path):
        return supabase_db.add_personal_sentence(
            german_text, english_translation, source_type, source_url, level, notes, is_favorite
        )
    german_clean = " ".join(german_text.strip().split())
    if not german_clean:
        raise ValueError("German sentence is required.")

    valid_level = _validate_personal_level(level)
    valid_source = _validate_personal_source(source_type)

    with get_connection(db_path) as conn:
        dup = conn.execute(
            "SELECT id FROM personal_sentences WHERE LOWER(TRIM(german_text)) = LOWER(?) LIMIT 1",
            (german_clean,),
        ).fetchone()
        if dup:
            raise ValueError("This German sentence is already saved in your library.")

        cursor = conn.execute(
            """
            INSERT INTO personal_sentences (
                german_text, english_translation, source_type, source_url, level, notes, is_favorite
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                german_clean,
                english_translation.strip(),
                valid_source,
                source_url.strip(),
                valid_level,
                notes.strip(),
                1 if is_favorite else 0,
            ),
        )
        return int(cursor.lastrowid)


def get_personal_sentence(
    sentence_id: int,
    db_path: Path | str | None = None,
) -> dict | None:
    """Fetch a single personal sentence by ID."""
    if _use_supabase(db_path):
        return supabase_db.get_personal_sentence(sentence_id)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, german_text, english_translation, source_type, source_url,
                   level, notes, is_favorite, created_at, updated_at, last_reviewed_at
            FROM personal_sentences
            WHERE id = ?
            """,
            (sentence_id,),
        ).fetchone()
        return _decode_personal_sentence(row) if row else None


def list_personal_sentences(
    search: str = "",
    level: str = "All",
    source_type: str = "All",
    favorites_only: bool = False,
    sort_order: str = "newest",
    db_path: Path | str | None = None,
) -> list[dict]:
    """List personal sentences filtered by search, level, source, favorite status, and sort order."""
    if _use_supabase(db_path):
        return supabase_db.list_personal_sentences(
            search=search,
            level=level,
            source_type=source_type,
            favorites_only=favorites_only,
            sort_order=sort_order,
        )
    clauses: list[str] = []
    params: list[str] = []

    if favorites_only:
        clauses.append("is_favorite = 1")

    if level and level != "All":
        clauses.append("level = ?")
        params.append(_validate_personal_level(level))

    if source_type and source_type != "All":
        clauses.append("source_type = ?")
        params.append(_validate_personal_source(source_type))

    query = search.strip()
    if query:
        like = f"%{query}%"
        clauses.append("(german_text LIKE ? OR english_translation LIKE ? OR notes LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = "ORDER BY created_at ASC, id ASC" if sort_order == "oldest" else "ORDER BY created_at DESC, id DESC"

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT id, german_text, english_translation, source_type, source_url,
                   level, notes, is_favorite, created_at, updated_at, last_reviewed_at
            FROM personal_sentences
            {where_sql}
            {order_sql}
            """,
            params,
        ).fetchall()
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
    db_path: Path | str | None = None,
) -> bool:
    """Update an existing personal sentence. Returns True if a row was updated."""
    if _use_supabase(db_path):
        return supabase_db.update_personal_sentence(
            sentence_id,
            german_text,
            english_translation,
            source_type,
            source_url,
            level,
            notes,
            is_favorite,
        )
    german_clean = " ".join(german_text.strip().split())
    if not german_clean:
        raise ValueError("German sentence is required.")

    valid_level = _validate_personal_level(level)
    valid_source = _validate_personal_source(source_type)

    with get_connection(db_path) as conn:
        dup = conn.execute(
            "SELECT id FROM personal_sentences WHERE LOWER(TRIM(german_text)) = LOWER(?) AND id != ? LIMIT 1",
            (german_clean, sentence_id),
        ).fetchone()
        if dup:
            raise ValueError("Another saved sentence already has this exact German text.")

        if is_favorite is None:
            cursor = conn.execute(
                """
                UPDATE personal_sentences
                SET german_text = ?,
                    english_translation = ?,
                    source_type = ?,
                    source_url = ?,
                    level = ?,
                    notes = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    german_clean,
                    english_translation.strip(),
                    valid_source,
                    source_url.strip(),
                    valid_level,
                    notes.strip(),
                    sentence_id,
                ),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE personal_sentences
                SET german_text = ?,
                    english_translation = ?,
                    source_type = ?,
                    source_url = ?,
                    level = ?,
                    notes = ?,
                    is_favorite = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    german_clean,
                    english_translation.strip(),
                    valid_source,
                    source_url.strip(),
                    valid_level,
                    notes.strip(),
                    1 if is_favorite else 0,
                    sentence_id,
                ),
            )
        return cursor.rowcount > 0


def set_personal_sentence_favorite(
    sentence_id: int,
    is_favorite: bool,
    db_path: Path | str | None = None,
) -> bool:
    """Mark or unmark a personal sentence as a favorite."""
    if _use_supabase(db_path):
        return supabase_db.set_personal_sentence_favorite(sentence_id, is_favorite)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE personal_sentences
            SET is_favorite = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (1 if is_favorite else 0, sentence_id),
        )
        return cursor.rowcount > 0


def mark_personal_sentence_reviewed(
    sentence_id: int,
    db_path: Path | str | None = None,
) -> bool:
    """Update last_reviewed_at timestamp when a user practices a personal sentence."""
    if _use_supabase(db_path):
        return supabase_db.mark_personal_sentence_reviewed(sentence_id)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE personal_sentences
            SET last_reviewed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (sentence_id,),
        )
        return cursor.rowcount > 0


def delete_personal_sentence(
    sentence_id: int,
    db_path: Path | str | None = None,
) -> bool:
    """Delete a personal sentence by ID."""
    if _use_supabase(db_path):
        return supabase_db.delete_personal_sentence(sentence_id)
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM personal_sentences WHERE id = ?", (sentence_id,))
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Learning Progress & Dashboard Statistics
# ---------------------------------------------------------------------------

def get_learning_stats(
    daily_goal: int = 10,
    db_path: Path | str | None = None,
) -> dict:
    """Compute real educational statistics for the Dashboard and Progress views."""
    if _use_supabase(db_path):
        return supabase_db.get_learning_stats(daily_goal=daily_goal)
    goal = max(1, int(daily_goal))
    with get_connection(db_path) as conn:
        vocab_total = int(conn.execute("SELECT COUNT(*) FROM vocabulary").fetchone()[0])
        vocab_levels_rows = conn.execute(
            "SELECT level, COUNT(*) AS cnt FROM vocabulary GROUP BY level"
        ).fetchall()
        vocab_by_level = {row["level"]: int(row["cnt"]) for row in vocab_levels_rows}

        ps_total = int(conn.execute("SELECT COUNT(*) FROM personal_sentences").fetchone()[0])
        ps_favorites = int(
            conn.execute("SELECT COUNT(*) FROM personal_sentences WHERE is_favorite = 1").fetchone()[0]
        )
        ps_levels_rows = conn.execute(
            "SELECT level, COUNT(*) AS cnt FROM personal_sentences GROUP BY level"
        ).fetchall()
        personal_by_level = {row["level"]: int(row["cnt"]) for row in ps_levels_rows}

        fav_challenges = int(
            conn.execute("SELECT COUNT(*) FROM sentences WHERE is_favorite = 1").fetchone()[0]
        )

        attempts_total = int(conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0])
        attempts_today = int(
            conn.execute(
                "SELECT COUNT(*) FROM attempts WHERE date(created_at, 'localtime') = date('now', 'localtime')"
            ).fetchone()[0]
        )
        ps_reviewed_today = int(
            conn.execute(
                "SELECT COUNT(*) FROM personal_sentences WHERE last_reviewed_at IS NOT NULL "
                "AND date(last_reviewed_at, 'localtime') = date('now', 'localtime')"
            ).fetchone()[0]
        )

        avg_row = conn.execute(
            "SELECT AVG(score) AS avg_score, "
            "SUM(CASE WHEN verdict = 'correct' THEN 1 ELSE 0 END) AS correct_cnt "
            "FROM attempts"
        ).fetchone()
        avg_score_all = round(float(avg_row["avg_score"] or 0.0)) if attempts_total else 0
        correct_rate = (
            round((int(avg_row["correct_cnt"] or 0) / attempts_total) * 100)
            if attempts_total
            else 0
        )

        avg_today_row = conn.execute(
            "SELECT AVG(score) AS avg_score FROM attempts "
            "WHERE date(created_at, 'localtime') = date('now', 'localtime')"
        ).fetchone()
        avg_score_today = (
            round(float(avg_today_row["avg_score"] or 0.0)) if attempts_today else 0
        )

        # Active study days for streak calculation
        day_rows = conn.execute(
            """
            SELECT DISTINCT d FROM (
                SELECT date(created_at, 'localtime') AS d FROM attempts
                UNION
                SELECT date(last_reviewed_at, 'localtime') AS d FROM personal_sentences
                WHERE last_reviewed_at IS NOT NULL
            )
            WHERE d IS NOT NULL
            ORDER BY d DESC
            """
        ).fetchall()
        active_days = [row["d"] for row in day_rows]

        recent_vocab = [
            dict(r)
            for r in conn.execute(
                "SELECT id, german, english, grammar_info, level, created_at "
                "FROM vocabulary ORDER BY updated_at DESC, id DESC LIMIT 4"
            ).fetchall()
        ]
        recent_personal = [
            _decode_personal_sentence(r)
            for r in conn.execute(
                "SELECT id, german_text, english_translation, source_type, source_url, "
                "level, notes, is_favorite, created_at, updated_at, last_reviewed_at "
                "FROM personal_sentences ORDER BY created_at DESC, id DESC LIMIT 4"
            ).fetchall()
        ]
        recent_favorites = [
            _decode_personal_sentence(r)
            for r in conn.execute(
                "SELECT id, german_text, english_translation, source_type, source_url, "
                "level, notes, is_favorite, created_at, updated_at, last_reviewed_at "
                "FROM personal_sentences WHERE is_favorite = 1 "
                "ORDER BY updated_at DESC, id DESC LIMIT 4"
            ).fetchall()
        ]

    # Compute consecutive streak ending today or yesterday
    from datetime import date, timedelta

    streak_days = 0
    if active_days:
        day_set = set(active_days)
        cursor_day = date.today()
        if cursor_day.isoformat() not in day_set:
            cursor_day = cursor_day - timedelta(days=1)
        while cursor_day.isoformat() in day_set:
            streak_days += 1
            cursor_day = cursor_day - timedelta(days=1)

    today_activity = attempts_today + ps_reviewed_today
    return {
        "daily_goal": goal,
        "today_activity": today_activity,
        "attempts_today": attempts_today,
        "personal_reviewed_today": ps_reviewed_today,
        "attempts_total": attempts_total,
        "avg_score_today": avg_score_today,
        "avg_score_all": avg_score_all,
        "correct_rate": correct_rate,
        "streak_days": streak_days,
        "vocab_total": vocab_total,
        "vocab_by_level": vocab_by_level,
        "personal_total": ps_total,
        "personal_favorites": ps_favorites,
        "personal_by_level": personal_by_level,
        "favorite_challenges": fav_challenges,
        "recent_vocab": recent_vocab,
        "recent_personal": recent_personal,
        "recent_favorites": recent_favorites,
    }

