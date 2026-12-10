"""Migrate local deutschflow.db SQLite data into a Supabase user account."""

from __future__ import annotations

import argparse
import getpass
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

from supabase_client import rest_insert, set_supabase_session, sign_in


def migrate(db_path: Path, email: str, password: str) -> None:
    if not db_path.exists():
        raise FileNotFoundError(f"Local database not found: {db_path}")

    session = sign_in(email, password)
    set_supabase_session(session)
    uid = session.user_id

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        # 1. Vocabulary
        vocab_map: dict[int, int] = {}
        vocab_rows = conn.execute("SELECT * FROM vocabulary ORDER BY id ASC").fetchall()
        for row in vocab_rows:
            inserted = rest_insert(
                "vocabulary",
                {
                    "user_id": uid,
                    "german": row["german"],
                    "english": row["english"],
                    "grammar_info": row["grammar_info"],
                    "level": row["level"],
                    "notes": row["notes"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                },
            )
            vocab_map[int(row["id"])] = int(inserted[0]["id"])
        print(f"Migrated vocabulary: {len(vocab_map)}")

        # 2. Sentences
        sentence_map: dict[int, int] = {}
        sentence_rows = conn.execute("SELECT * FROM sentences ORDER BY id ASC").fetchall()
        for row in sentence_rows:
            new_vocab_id = vocab_map.get(int(row["vocab_id"]))
            if not new_vocab_id:
                continue
            inserted = rest_insert(
                "sentences",
                {
                    "user_id": uid,
                    "vocab_id": new_vocab_id,
                    "english_prompt": row["english_prompt"],
                    "reference_german": row["reference_german"],
                    "context_tag": row["context_tag"],
                    "structure_tag": row["structure_tag"],
                    "level": row["level"],
                    "is_favorite": int(row["is_favorite"]),
                    "created_at": row["created_at"],
                },
            )
            sentence_map[int(row["id"])] = int(inserted[0]["id"])
        print(f"Migrated sentences: {len(sentence_map)}")

        # 3. Attempts
        attempt_count = 0
        attempt_rows = conn.execute("SELECT * FROM attempts ORDER BY id ASC").fetchall()
        for row in attempt_rows:
            new_sentence_id = sentence_map.get(int(row["sentence_id"]))
            if not new_sentence_id:
                continue
            rest_insert(
                "attempts",
                {
                    "user_id": uid,
                    "sentence_id": new_sentence_id,
                    "user_translation": row["user_translation"],
                    "verdict": row["verdict"],
                    "grammar_correct": int(row["grammar_correct"]),
                    "semantic_accurate": int(row["semantic_accurate"]),
                    "grammar_summary": row["grammar_summary"],
                    "semantic_summary": row["semantic_summary"],
                    "score": int(row["score"]),
                    "corrected_german": row["corrected_german"],
                    "grammar_feedback": row["grammar_feedback"],
                    "word_order_feedback": row["word_order_feedback"],
                    "natural_expressions": row["natural_expressions"],
                    "alternatives_json": row["alternatives_json"],
                    "created_at": row["created_at"],
                },
            )
            attempt_count += 1
        print(f"Migrated attempts: {attempt_count}")

        # 4. Vocab links
        link_count = 0
        link_rows = conn.execute("SELECT * FROM vocab_links ORDER BY id ASC").fetchall()
        for row in link_rows:
            src = vocab_map.get(int(row["source_vocab_id"]))
            tgt = vocab_map.get(int(row["target_vocab_id"]))
            if not src or not tgt or src == tgt:
                continue
            a, b = min(src, tgt), max(src, tgt)
            rest_insert(
                "vocab_links",
                {
                    "user_id": uid,
                    "source_vocab_id": a,
                    "target_vocab_id": b,
                    "relation_type": row["relation_type"],
                    "reason": row["reason"],
                    "strength": float(row["strength"]),
                    "is_auto": int(row["is_auto"]),
                    "created_at": row["created_at"],
                },
                upsert=True,
                on_conflict="user_id,source_vocab_id,target_vocab_id",
            )
            link_count += 1
        print(f"Migrated vocab_links: {link_count}")

        # 5. Personal sentences
        ps_count = 0
        ps_rows = conn.execute("SELECT * FROM personal_sentences ORDER BY id ASC").fetchall()
        for row in ps_rows:
            rest_insert(
                "personal_sentences",
                {
                    "user_id": uid,
                    "german_text": row["german_text"],
                    "english_translation": row["english_translation"],
                    "source_type": row["source_type"],
                    "source_url": row["source_url"],
                    "level": row["level"],
                    "notes": row["notes"],
                    "is_favorite": int(row["is_favorite"]),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "last_reviewed_at": row["last_reviewed_at"],
                },
            )
            ps_count += 1
        print(f"Migrated personal_sentences: {ps_count}")
        print("Migration complete!")
    finally:
        conn.close()


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Migrate local deutschflow.db to Supabase.")
    parser.add_argument("--db", default="deutschflow.db", help="Path to local SQLite DB")
    parser.add_argument("--email", default="", help="Supabase account email")
    parser.add_argument("--password", default="", help="Supabase account password")
    args = parser.parse_args()

    if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_ANON_KEY"):
        raise SystemExit("Set SUPABASE_URL and SUPABASE_ANON_KEY in .env or environment first.")

    email = args.email.strip() or input("Supabase email: ").strip()
    password = args.password or getpass.getpass("Supabase password: ")
    migrate(Path(args.db), email, password)


if __name__ == "__main__":
    main()
