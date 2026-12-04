"""Tests for the Personal Sentence Library (My Sentences) feature."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from starlette.requests import Request

import ai_service
import db
import pwa_server


class _FakePersonalModels:
    def generate_content(self, *, model: str, contents: str, config: object):
        schema = getattr(config, "response_schema", None)
        if schema is ai_service._PersonalExercisePromptSchema:
            return SimpleNamespace(
                parsed=ai_service._PersonalExercisePromptSchema(
                    english_prompt="The federal government has announced new measures."
                ),
                text="",
            )
        if schema is ai_service._EvaluationSchema:
            return SimpleNamespace(
                parsed=ai_service._EvaluationSchema(
                    verdict="correct",
                    grammar_correct=True,
                    semantic_accurate=True,
                    grammar_summary="No grammatical errors.",
                    semantic_summary="Accurately matches the sentence.",
                    score=98,
                    corrected_german="Die Bundesregierung hat neue Maßnahmen angekündigt.",
                    grammar_feedback="No grammatical mistakes.",
                    word_order_feedback="Word order is natural and correct.",
                    natural_expressions="",
                    alternatives=["Neue Maßnahmen wurden von der Bundesregierung angekündigt."],
                ),
                text="",
            )
        raise AssertionError(f"Unexpected schema: {schema}")


class _FakePersonalClient:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.models = _FakePersonalModels()


class PersonalSentencesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_personal.db"
        db.init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_crud_favorites_filters_and_persistence(self) -> None:
        # Existing vocabulary stays untouched
        vocab_id = db.add_vocabulary("allerdings", "however", "adverb", "B1", db_path=self.db_path)

        # Add sentences
        s1 = db.add_personal_sentence(
            german_text="Die Bundesregierung hat neue Maßnahmen angekündigt.",
            english_translation="The federal government has announced new measures.",
            source_type="DW",
            source_url="https://www.dw.com/de",
            level="B2",
            notes="Heard on DW Nachrichten",
            is_favorite=False,
            db_path=self.db_path,
        )
        s2 = db.add_personal_sentence(
            german_text="Das ist mir völlig egal.",
            english_translation="I don't care at all.",
            source_type="YouTube",
            level="A2",
            is_favorite=True,
            db_path=self.db_path,
        )
        s3 = db.add_personal_sentence(
            german_text="In Anbetracht der aktuellen Lage müssen wir handeln.",
            source_type="Book",
            level="C1",
            db_path=self.db_path,
        )

        # Duplicate prevention (case-insensitive & whitespace-normalized)
        with self.assertRaises(ValueError):
            db.add_personal_sentence(
                german_text="  das ist mir völlig egal. ",
                db_path=self.db_path,
            )

        # Re-init DB must preserve all data
        db.init_db(self.db_path)
        self.assertEqual(len(db.list_vocabulary(db_path=self.db_path)), 1)
        self.assertIsNotNone(db.get_vocabulary(vocab_id, db_path=self.db_path))

        all_items = db.list_personal_sentences(db_path=self.db_path)
        self.assertEqual(len(all_items), 3)

        # Search by German or English
        self.assertEqual(len(db.list_personal_sentences(search="Bundesregierung", db_path=self.db_path)), 1)
        self.assertEqual(len(db.list_personal_sentences(search="don't care", db_path=self.db_path)), 1)

        # Filter by level and source
        self.assertEqual(len(db.list_personal_sentences(level="C1", db_path=self.db_path)), 1)
        self.assertEqual(len(db.list_personal_sentences(source_type="DW", db_path=self.db_path)), 1)

        # Favorites toggle & persistence
        self.assertTrue(db.set_personal_sentence_favorite(s1, True, db_path=self.db_path))
        favs = db.list_personal_sentences(favorites_only=True, db_path=self.db_path)
        self.assertEqual({item["id"] for item in favs}, {s1, s2})

        # Unfavorite without deleting
        self.assertTrue(db.set_personal_sentence_favorite(s2, False, db_path=self.db_path))
        self.assertIsNotNone(db.get_personal_sentence(s2, db_path=self.db_path))
        self.assertEqual(len(db.list_personal_sentences(favorites_only=True, db_path=self.db_path)), 1)

        # Sort newest vs oldest
        newest = db.list_personal_sentences(sort_order="newest", db_path=self.db_path)
        oldest = db.list_personal_sentences(sort_order="oldest", db_path=self.db_path)
        self.assertEqual([x["id"] for x in newest], [s3, s2, s1])
        self.assertEqual([x["id"] for x in oldest], [s1, s2, s3])

        # Edit
        self.assertTrue(
            db.update_personal_sentence(
                s3,
                german_text="Angesichts der aktuellen Lage müssen wir handeln.",
                english_translation="In view of the current situation, we must act.",
                source_type="Website",
                level="C1",
                notes="Edited note",
                db_path=self.db_path,
            )
        )
        updated_s3 = db.get_personal_sentence(s3, db_path=self.db_path)
        self.assertEqual(updated_s3["source_type"], "Website")
        self.assertEqual(updated_s3["notes"], "Edited note")

        # Delete
        self.assertTrue(db.delete_personal_sentence(s2, db_path=self.db_path))
        self.assertIsNone(db.get_personal_sentence(s2, db_path=self.db_path))
        self.assertEqual(len(db.list_personal_sentences(db_path=self.db_path)), 2)

    def test_migration_preserves_existing_db_data(self) -> None:
        legacy_db = Path(self.tmp_dir.name) / "legacy.db"
        conn = sqlite3.connect(legacy_db)
        conn.execute(
            """
            CREATE TABLE vocabulary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                german TEXT NOT NULL,
                english TEXT NOT NULL,
                grammar_info TEXT NOT NULL DEFAULT '',
                level TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            "INSERT INTO vocabulary (german, english, level) VALUES ('das Haus', 'the house', 'A2')"
        )
        conn.commit()
        conn.close()

        db.init_db(legacy_db)
        vocab = db.list_vocabulary(db_path=legacy_db)
        self.assertEqual(len(vocab), 1)
        self.assertEqual(vocab[0]["german"], "das Haus")
        # New table exists
        self.assertEqual(db.list_personal_sentences(db_path=legacy_db), [])

    def test_pwa_personal_sentences_api_and_practice(self) -> None:
        pwa_app = pwa_server.create_app(db_path=self.db_path)

        def _make_req(
            method: str,
            path: str,
            *,
            body: dict | None = None,
            query: str = "",
            path_params: dict | None = None,
        ) -> Request:
            raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
            sent = False

            async def _receive():
                nonlocal sent
                if sent:
                    return {"type": "http.disconnect"}
                sent = True
                return {"type": "http.request", "body": raw_body, "more_body": False}

            scope = {
                "type": "http",
                "method": method,
                "path": path,
                "query_string": query.encode("utf-8"),
                "headers": [(b"content-type", b"application/json")],
                "app": pwa_app,
                "path_params": path_params or {},
            }
            return Request(scope, _receive)

        async def _run():
            # 1. Create sentence without English translation
            r_create = await pwa_server.api_create_personal_sentence(
                _make_req(
                    "POST",
                    "/api/personal-sentences",
                    body={
                        "german_text": "Die Bundesregierung hat neue Maßnahmen angekündigt.",
                        "source_type": "DW",
                        "level": "B2",
                        "is_favorite": False,
                    },
                )
            )
            self.assertEqual(r_create.status_code, 201)
            sid = json.loads(r_create.body)["item"]["id"]

            # 2. Favorite it
            r_fav = await pwa_server.api_toggle_personal_sentence_favorite(
                _make_req(
                    "POST",
                    f"/api/personal-sentences/{sid}/favorite",
                    body={"is_favorite": True},
                    path_params={"sentence_id": sid},
                )
            )
            self.assertEqual(r_fav.status_code, 200)
            self.assertTrue(json.loads(r_fav.body)["is_favorite"])

            # 3. Filter favorites
            r_list = await pwa_server.api_list_personal_sentences(
                _make_req(
                    "GET",
                    "/api/personal-sentences",
                    query="favorites_only=true&source=DW",
                )
            )
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual(len(json.loads(r_list.body)["items"]), 1)

            # 4. Prepare & submit translation exercise (mocked AI)
            r_prep = await pwa_server.api_prepare_personal_practice(
                _make_req(
                    "POST",
                    f"/api/personal-sentences/{sid}/practice/prepare",
                    path_params={"sentence_id": sid},
                )
            )
            self.assertEqual(r_prep.status_code, 200)
            ex = json.loads(r_prep.body)["exercise"]
            self.assertIn("federal government", ex["english_prompt"])

            r_sub = await pwa_server.api_submit_personal_practice(
                _make_req(
                    "POST",
                    f"/api/personal-sentences/{sid}/practice/submit",
                    body={
                        "user_translation": "Die Bundesregierung hat neue Maßnahmen angekündigt.",
                        "english_prompt": ex["english_prompt"],
                    },
                    path_params={"sentence_id": sid},
                )
            )
            self.assertEqual(r_sub.status_code, 200)
            sub_data = json.loads(r_sub.body)
            self.assertEqual(sub_data["evaluation"]["verdict"], "correct")
            self.assertEqual(
                sub_data["reference_german"],
                "Die Bundesregierung hat neue Maßnahmen angekündigt.",
            )
            self.assertIsNotNone(sub_data["last_reviewed_at"])

            # Original sentence is preserved
            saved = db.get_personal_sentence(sid, db_path=self.db_path)
            self.assertEqual(
                saved["german_text"],
                "Die Bundesregierung hat neue Maßnahmen angekündigt.",
            )

            # 5. Update & delete
            r_upd = await pwa_server.api_update_personal_sentence(
                _make_req(
                    "PUT",
                    f"/api/personal-sentences/{sid}",
                    body={
                        "german_text": "Die Bundesregierung hat neue Maßnahmen angekündigt.",
                        "english_translation": "The federal government announced new measures.",
                        "source_type": "DW",
                        "level": "B2",
                    },
                    path_params={"sentence_id": sid},
                )
            )
            self.assertEqual(r_upd.status_code, 200)

            r_del = await pwa_server.api_delete_personal_sentence(
                _make_req(
                    "DELETE",
                    f"/api/personal-sentences/{sid}",
                    path_params={"sentence_id": sid},
                )
            )
            self.assertEqual(r_del.status_code, 200)
            self.assertIsNone(db.get_personal_sentence(sid, db_path=self.db_path))

            # 6. Dashboard stats endpoint
            r_dash = await pwa_server.api_dashboard(
                _make_req("GET", "/api/dashboard", query="daily_goal=15")
            )
            self.assertEqual(r_dash.status_code, 200)
            dash = json.loads(r_dash.body)
            self.assertEqual(dash["daily_goal"], 15)
            self.assertIn("vocab_total", dash)
            self.assertIn("personal_total", dash)
            self.assertIn("streak_days", dash)

        async def _sync_threadpool(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        with (
            patch.object(pwa_server, "run_in_threadpool", _sync_threadpool),
            patch.object(ai_service.genai, "Client", _FakePersonalClient),
            patch.dict(
                os.environ,
                {"GEMINI_API_KEY": "test-key", "GROQ_API_KEY": "", "AI_PROVIDER": "gemini"},
            ),
        ):
            coro = _run()
            try:
                coro.send(None)
            except StopIteration:
                pass


if __name__ == "__main__":
    unittest.main()
