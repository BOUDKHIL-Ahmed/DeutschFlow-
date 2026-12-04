"""Lightweight mobile PWA server for DeutschFlow.

Reuses db.py and ai_service.py directly so the Streamlit web app and the
mobile PWA stay synchronized against the exact same local SQLite database.
"""

from __future__ import annotations

import os
import socket
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import ai_service
import db
import tts_service

PWA_DIR = Path(__file__).resolve().parent / "pwa"


def _get_db_path(request: Request):
    return getattr(request.app.state, "db_path", None)


def _public_sentence(sentence: dict) -> dict:
    """Return sentence fields safe to display BEFORE submission (hides reference_german)."""
    return {
        "id": sentence["id"],
        "vocab_id": sentence["vocab_id"],
        "english_prompt": sentence["english_prompt"],
        "context_tag": sentence["context_tag"],
        "structure_tag": sentence["structure_tag"],
        "level": sentence["level"],
        "is_favorite": bool(sentence["is_favorite"]),
        "created_at": sentence["created_at"],
        "vocab_german": sentence["vocab_german"],
        "vocab_english": sentence["vocab_english"],
        "vocab_grammar_info": sentence["vocab_grammar_info"],
    }


async def _parse_json(request: Request) -> dict:
    try:
        body = await request.json()
        return body if isinstance(body, dict) else {}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

async def api_health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "app": "DeutschFlow PWA"})


async def api_dashboard(request: Request) -> JSONResponse:
    db_path = _get_db_path(request)
    try:
        daily_goal = int(request.query_params.get("daily_goal", "10"))
    except ValueError:
        daily_goal = 10
    stats = await run_in_threadpool(db.get_learning_stats, daily_goal, db_path)
    return JSONResponse(stats)


async def api_list_vocab(request: Request) -> JSONResponse:
    search = request.query_params.get("search", "")
    level = request.query_params.get("level", "All")
    db_path = _get_db_path(request)
    try:
        items = await run_in_threadpool(db.list_vocabulary, search, level, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"items": items})


async def api_create_vocab(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        vocab_id = await run_in_threadpool(
            db.add_vocabulary,
            str(data.get("german", "")),
            str(data.get("english", "")),
            str(data.get("grammar_info", "")),
            str(data.get("level", "B1")),
            str(data.get("notes", "")),
            db_path,
        )
        await run_in_threadpool(db.recognize_local_vocab_links, db_path)
        item = await run_in_threadpool(db.get_vocabulary, vocab_id, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"item": item}, status_code=201)


async def api_update_vocab(request: Request) -> JSONResponse:
    vocab_id = int(request.path_params["vocab_id"])
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        updated = await run_in_threadpool(
            db.update_vocabulary,
            vocab_id,
            str(data.get("german", "")),
            str(data.get("english", "")),
            str(data.get("grammar_info", "")),
            str(data.get("level", "B1")),
            str(data.get("notes", "")),
            db_path,
        )
        if not updated:
            return JSONResponse({"error": "Vocabulary item not found."}, status_code=404)
        item = await run_in_threadpool(db.get_vocabulary, vocab_id, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"item": item})


async def api_delete_vocab(request: Request) -> JSONResponse:
    vocab_id = int(request.path_params["vocab_id"])
    db_path = _get_db_path(request)
    deleted = await run_in_threadpool(db.delete_vocabulary, vocab_id, db_path)
    if not deleted:
        return JSONResponse({"error": "Vocabulary item not found."}, status_code=404)
    return JSONResponse({"deleted": True})


async def api_generate_challenge(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        vocab_id = int(data["vocab_id"])
    except (KeyError, TypeError, ValueError):
        return JSONResponse({"error": "Valid vocab_id is required."}, status_code=400)

    vocab = await run_in_threadpool(db.get_vocabulary, vocab_id, db_path)
    if not vocab:
        return JSONResponse({"error": "Vocabulary item not found."}, status_code=404)

    recent = await run_in_threadpool(db.get_recent_sentences_for_vocab, vocab_id, 8, db_path)

    def _generate():
        service = ai_service.get_ai_service()
        return service.generate_challenge(
            german_expression=vocab["german"],
            english_meaning=vocab["english"],
            grammar_info=vocab["grammar_info"],
            level=vocab["level"],
            recent_sentences=recent,
        )

    try:
        challenge = await run_in_threadpool(_generate)
    except ai_service.AIServiceError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)

    sentence_id = await run_in_threadpool(
        db.create_sentence,
        vocab["id"],
        challenge.english_prompt,
        challenge.reference_german,
        vocab["level"],
        challenge.context_tag,
        challenge.structure_tag,
        db_path,
    )
    sentence = await run_in_threadpool(db.get_sentence, sentence_id, db_path)
    return JSONResponse({"sentence": _public_sentence(sentence)}, status_code=201)


async def api_get_sentence(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    db_path = _get_db_path(request)
    sentence = await run_in_threadpool(db.get_sentence, sentence_id, db_path)
    if not sentence:
        return JSONResponse({"error": "Sentence not found."}, status_code=404)
    return JSONResponse({"sentence": _public_sentence(sentence)})


async def api_submit_translation(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        sentence_id = int(data["sentence_id"])
    except (KeyError, TypeError, ValueError):
        return JSONResponse({"error": "Valid sentence_id is required."}, status_code=400)

    user_translation = str(data.get("user_translation", "")).strip()
    if not user_translation:
        return JSONResponse({"error": "Please enter a German translation."}, status_code=400)

    sentence = await run_in_threadpool(db.get_sentence, sentence_id, db_path)
    if not sentence:
        return JSONResponse({"error": "Sentence not found."}, status_code=404)

    def _evaluate():
        service = ai_service.get_ai_service()
        result = service.evaluate_translation(
            english_prompt=sentence["english_prompt"],
            user_translation=user_translation,
            target_german=sentence["vocab_german"],
            target_english=sentence["vocab_english"],
            target_grammar_info=sentence["vocab_grammar_info"],
            reference_german=sentence["reference_german"],
            level=sentence["level"],
        )
        return result, service.last_provider_used

    try:
        result, provider_used = await run_in_threadpool(_evaluate)
    except ai_service.AIServiceError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)

    attempt_id = await run_in_threadpool(
        db.save_attempt,
        sentence_id,
        user_translation,
        result.verdict,
        result.grammar_correct,
        result.semantic_accurate,
        result.grammar_summary,
        result.semantic_summary,
        result.score,
        result.corrected_german,
        result.grammar_feedback,
        result.word_order_feedback,
        result.natural_expressions,
        result.alternatives,
        db_path,
    )

    return JSONResponse(
        {
            "attempt_id": attempt_id,
            "is_favorite": bool(sentence["is_favorite"]),
            "reference_german": sentence["reference_german"],
            "provider_used": provider_used,
            "evaluation": {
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
            },
        }
    )


async def api_toggle_favorite(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    is_favorite = bool(data.get("is_favorite", True))
    updated = await run_in_threadpool(db.set_sentence_favorite, sentence_id, is_favorite, db_path)
    if not updated:
        return JSONResponse({"error": "Sentence not found."}, status_code=404)
    return JSONResponse({"sentence_id": sentence_id, "is_favorite": is_favorite})


async def api_list_favorites(request: Request) -> JSONResponse:
    search = request.query_params.get("search", "")
    level = request.query_params.get("level", "All")
    db_path = _get_db_path(request)
    try:
        items = await run_in_threadpool(db.list_favorite_sentences, search, level, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"items": items})


async def api_list_personal_sentences(request: Request) -> JSONResponse:
    search = request.query_params.get("search", "")
    level = request.query_params.get("level", "All")
    source_type = request.query_params.get("source", "All")
    favorites_only = request.query_params.get("favorites_only", "").lower() in ("1", "true", "yes")
    sort_order = request.query_params.get("sort", "newest").lower()
    db_path = _get_db_path(request)
    try:
        items = await run_in_threadpool(
            db.list_personal_sentences,
            search,
            level,
            source_type,
            favorites_only,
            sort_order,
            db_path,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"items": items})


async def api_create_personal_sentence(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        sentence_id = await run_in_threadpool(
            db.add_personal_sentence,
            str(data.get("german_text", "")),
            str(data.get("english_translation", "")),
            str(data.get("source_type", "Other")),
            str(data.get("source_url", "")),
            str(data.get("level", "Unknown")),
            str(data.get("notes", "")),
            bool(data.get("is_favorite", False)),
            db_path,
        )
        item = await run_in_threadpool(db.get_personal_sentence, sentence_id, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"item": item}, status_code=201)


async def api_update_personal_sentence(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    is_fav_val = data["is_favorite"] if "is_favorite" in data else None
    try:
        updated = await run_in_threadpool(
            db.update_personal_sentence,
            sentence_id,
            str(data.get("german_text", "")),
            str(data.get("english_translation", "")),
            str(data.get("source_type", "Other")),
            str(data.get("source_url", "")),
            str(data.get("level", "Unknown")),
            str(data.get("notes", "")),
            bool(is_fav_val) if is_fav_val is not None else None,
            db_path,
        )
        if not updated:
            return JSONResponse({"error": "Saved sentence not found."}, status_code=404)
        item = await run_in_threadpool(db.get_personal_sentence, sentence_id, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse({"item": item})


async def api_delete_personal_sentence(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    db_path = _get_db_path(request)
    deleted = await run_in_threadpool(db.delete_personal_sentence, sentence_id, db_path)
    if not deleted:
        return JSONResponse({"error": "Saved sentence not found."}, status_code=404)
    return JSONResponse({"deleted": True})


async def api_toggle_personal_sentence_favorite(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    is_favorite = bool(data.get("is_favorite", True))
    updated = await run_in_threadpool(db.set_personal_sentence_favorite, sentence_id, is_favorite, db_path)
    if not updated:
        return JSONResponse({"error": "Saved sentence not found."}, status_code=404)
    return JSONResponse({"id": sentence_id, "is_favorite": is_favorite})


async def api_prepare_personal_practice(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    db_path = _get_db_path(request)
    item = await run_in_threadpool(db.get_personal_sentence, sentence_id, db_path)
    if not item:
        return JSONResponse({"error": "Saved sentence not found."}, status_code=404)

    english_prompt = (item.get("english_translation") or "").strip()
    used_ai = False
    if not english_prompt:
        def _generate_prompt():
            service = ai_service.get_ai_service()
            return service.generate_english_prompt_from_german(
                german_sentence=item["german_text"],
                level=item["level"],
            )

        try:
            english_prompt = await run_in_threadpool(_generate_prompt)
            used_ai = True
        except ai_service.AIServiceError as exc:
            return JSONResponse({"error": str(exc)}, status_code=502)

    return JSONResponse(
        {
            "exercise": {
                "sentence_id": item["id"],
                "english_prompt": english_prompt,
                "level": item["level"],
                "source_type": item["source_type"],
                "is_favorite": item["is_favorite"],
                "used_ai_prompt": used_ai,
            }
        }
    )


async def api_submit_personal_practice(request: Request) -> JSONResponse:
    sentence_id = int(request.path_params["sentence_id"])
    data = await _parse_json(request)
    db_path = _get_db_path(request)

    user_translation = str(data.get("user_translation", "")).strip()
    if not user_translation:
        return JSONResponse({"error": "Please enter a German translation."}, status_code=400)

    item = await run_in_threadpool(db.get_personal_sentence, sentence_id, db_path)
    if not item:
        return JSONResponse({"error": "Saved sentence not found."}, status_code=404)

    english_prompt = str(data.get("english_prompt") or item.get("english_translation") or "").strip()
    if not english_prompt:
        english_prompt = f"Translate this sentence naturally into German (matching: {item['german_text']})"

    eval_level = item["level"] if item["level"] in ("A2", "B1", "B2") else "B1"

    def _evaluate():
        service = ai_service.get_ai_service()
        result = service.evaluate_translation(
            english_prompt=english_prompt,
            user_translation=user_translation,
            target_german=item["german_text"],
            target_english=english_prompt,
            target_grammar_info=item["notes"] or "Personal saved sentence",
            reference_german=item["german_text"],
            level=eval_level,
        )
        return result, service.last_provider_used

    try:
        result, provider_used = await run_in_threadpool(_evaluate)
    except ai_service.AIServiceError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)

    await run_in_threadpool(db.mark_personal_sentence_reviewed, sentence_id, db_path)
    updated_item = await run_in_threadpool(db.get_personal_sentence, sentence_id, db_path)

    return JSONResponse(
        {
            "sentence_id": sentence_id,
            "reference_german": item["german_text"],
            "is_favorite": bool(updated_item["is_favorite"]) if updated_item else item["is_favorite"],
            "last_reviewed_at": updated_item["last_reviewed_at"] if updated_item else None,
            "provider_used": provider_used,
            "evaluation": {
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
            },
        }
    )


async def api_get_graph(request: Request) -> JSONResponse:
    level = request.query_params.get("level", "All")
    db_path = _get_db_path(request)
    try:
        graph = await run_in_threadpool(db.get_vocab_graph, level, db_path)
        if not graph["edges"] and len(graph["nodes"]) >= 2:
            await run_in_threadpool(db.recognize_local_vocab_links, db_path)
            graph = await run_in_threadpool(db.get_vocab_graph, level, db_path)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return JSONResponse(graph)


async def api_recognize_graph(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    mode = str(data.get("mode", "auto")).lower()
    db_path = _get_db_path(request)

    local_count = await run_in_threadpool(db.recognize_local_vocab_links, db_path)
    ai_count = 0
    provider_used = ""
    ai_warning = ""

    if mode in ("auto", "ai"):
        vocab_items = await run_in_threadpool(db.list_vocabulary, "", "All", db_path)
        if len(vocab_items) >= 2:
            try:
                service = ai_service.get_ai_service()
                ai_links = await run_in_threadpool(service.recognize_word_relationships, vocab_items)
                for rel in ai_links:
                    await run_in_threadpool(
                        db.upsert_vocab_link,
                        rel.source_id,
                        rel.target_id,
                        rel.relation_type,
                        rel.reason,
                        rel.strength,
                        True,
                        db_path,
                    )
                    ai_count += 1
                provider_used = service.last_provider_used
            except ai_service.AIServiceError as exc:
                if mode == "ai":
                    return JSONResponse({"error": str(exc)}, status_code=503)
                ai_warning = str(exc)

    graph = await run_in_threadpool(db.get_vocab_graph, "All", db_path)
    return JSONResponse(
        {
            "graph": graph,
            "local_links": local_count,
            "ai_links": ai_count,
            "provider": provider_used,
            "warning": ai_warning,
        }
    )


async def api_create_graph_link(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    db_path = _get_db_path(request)
    try:
        source_id = int(data.get("source_id", 0))
        target_id = int(data.get("target_id", 0))
        link_id = await run_in_threadpool(
            db.upsert_vocab_link,
            source_id,
            target_id,
            str(data.get("relation_type", "related")),
            str(data.get("reason", "Manual link")),
            float(data.get("strength", 0.85)),
            False,
            db_path,
        )
    except (TypeError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    graph = await run_in_threadpool(db.get_vocab_graph, "All", db_path)
    return JSONResponse({"link_id": link_id, "graph": graph}, status_code=201)


async def api_delete_graph_link(request: Request) -> JSONResponse:
    link_id = int(request.path_params["link_id"])
    db_path = _get_db_path(request)
    deleted = await run_in_threadpool(db.delete_vocab_link, link_id, db_path)
    if not deleted:
        return JSONResponse({"error": "Link not found."}, status_code=404)
    return JSONResponse({"deleted": True, "link_id": link_id})


async def api_tts(request: Request) -> Response:
    data = await _parse_json(request)
    text = str(data.get("text", "")).strip()
    if not text:
        return JSONResponse({"error": "Text is required for German speech."}, status_code=400)

    gender = str(data.get("voice", tts_service.DEFAULT_VOICE_GENDER)).lower()
    voice_name = tts_service.VOICES.get(gender, tts_service.VOICES["female"])
    slow = bool(data.get("slow", False))

    try:
        audio_bytes = await (
            tts_service.synthesize_slow(text, voice=voice_name)
            if slow
            else tts_service.synthesize(text, voice=voice_name)
        )
    except tts_service.TTSServiceError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    except Exception as exc:
        return JSONResponse({"error": f"TTS synthesis failed: {exc}"}, status_code=503)

    if not audio_bytes:
        return JSONResponse({"error": "No audio generated."}, status_code=500)

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


async def api_get_settings(request: Request) -> JSONResponse:
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    return JSONResponse(
        {
            "has_groq": bool(groq_key and groq_key != "your_groq_api_key_here"),
            "has_gemini": bool(gemini_key and gemini_key != "your_gemini_api_key_here"),
            "provider": os.getenv("AI_PROVIDER", ai_service.DEFAULT_AI_PROVIDER),
            "groq_model": os.getenv("GROQ_MODEL", ai_service.DEFAULT_GROQ_MODEL),
            "gemini_model": os.getenv("GEMINI_MODEL", ai_service.DEFAULT_GEMINI_MODEL),
        }
    )


async def api_update_settings(request: Request) -> JSONResponse:
    data = await _parse_json(request)
    env_path = getattr(request.app.state, "env_path", None)
    await run_in_threadpool(
        ai_service.save_api_settings,
        str(data.get("gemini_api_key", "")),
        str(data.get("gemini_model", "")) or None,
        groq_api_key=str(data.get("groq_api_key", "")),
        groq_model=str(data.get("groq_model", "")) or None,
        provider=str(data.get("provider", "")) or None,
        env_path=env_path,
    )
    return await api_get_settings(request)


# ---------------------------------------------------------------------------
# PWA static endpoints
# ---------------------------------------------------------------------------

async def serve_index(_request: Request) -> Response:
    return FileResponse(PWA_DIR / "index.html", headers={"Cache-Control": "no-cache"})


async def serve_manifest(_request: Request) -> Response:
    return FileResponse(
        PWA_DIR / "manifest.json",
        media_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


async def serve_sw(_request: Request) -> Response:
    return FileResponse(
        PWA_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


def create_app(db_path: Path | str | None = None, env_path: Path | None = None) -> Starlette:
    """Create the Starlette PWA application sharing the local SQLite database."""
    db.init_db(db_path)

    routes = [
        Route("/", serve_index),
        Route("/manifest.json", serve_manifest),
        Route("/sw.js", serve_sw),
        Route("/api/health", api_health, methods=["GET"]),
        Route("/api/dashboard", api_dashboard, methods=["GET"]),
        Route("/api/vocab", api_list_vocab, methods=["GET"]),
        Route("/api/vocab", api_create_vocab, methods=["POST"]),
        Route("/api/vocab/{vocab_id:int}", api_update_vocab, methods=["PUT"]),
        Route("/api/vocab/{vocab_id:int}", api_delete_vocab, methods=["DELETE"]),
        Route("/api/practice/generate", api_generate_challenge, methods=["POST"]),
        Route("/api/practice/submit", api_submit_translation, methods=["POST"]),
        Route("/api/sentences/{sentence_id:int}", api_get_sentence, methods=["GET"]),
        Route("/api/sentences/{sentence_id:int}/favorite", api_toggle_favorite, methods=["POST"]),
        Route("/api/favorites", api_list_favorites, methods=["GET"]),
        Route("/api/personal-sentences", api_list_personal_sentences, methods=["GET"]),
        Route("/api/personal-sentences", api_create_personal_sentence, methods=["POST"]),
        Route("/api/personal-sentences/{sentence_id:int}", api_update_personal_sentence, methods=["PUT"]),
        Route("/api/personal-sentences/{sentence_id:int}", api_delete_personal_sentence, methods=["DELETE"]),
        Route("/api/personal-sentences/{sentence_id:int}/favorite", api_toggle_personal_sentence_favorite, methods=["POST"]),
        Route("/api/personal-sentences/{sentence_id:int}/practice/prepare", api_prepare_personal_practice, methods=["POST"]),
        Route("/api/personal-sentences/{sentence_id:int}/practice/submit", api_submit_personal_practice, methods=["POST"]),
        Route("/api/graph", api_get_graph, methods=["GET"]),
        Route("/api/graph/recognize", api_recognize_graph, methods=["POST"]),
        Route("/api/graph/links", api_create_graph_link, methods=["POST"]),
        Route("/api/graph/links/{link_id:int}", api_delete_graph_link, methods=["DELETE"]),
        Route("/api/tts", api_tts, methods=["POST"]),
        Route("/api/settings", api_get_settings, methods=["GET"]),
        Route("/api/settings", api_update_settings, methods=["POST"]),
        Mount("/static", app=StaticFiles(directory=str(PWA_DIR)), name="static"),
    ]
    app = Starlette(routes=routes)
    app.state.db_path = db_path
    app.state.env_path = env_path
    return app


def _get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT") or os.getenv("PWA_PORT") or "8000")
    lan_ip = _get_lan_ip()
    print(f"\nDeutschFlow PWA running:")
    print(f"  Laptop: http://localhost:{port}")
    print(f"  Phone (same Wi-Fi): http://{lan_ip}:{port}\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
