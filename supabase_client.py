"""Lightweight Supabase Auth + PostgREST client using requests."""

from __future__ import annotations

import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

import requests


@dataclass(frozen=True)
class SupabaseSession:
    access_token: str
    user_id: str
    email: str = ""
    refresh_token: str = ""


class SupabaseError(RuntimeError):
    """Raised when a Supabase Auth or REST request fails."""

    def __init__(self, message: str, status_code: int = 0) -> None:
        super().__init__(message)
        self.status_code = status_code


_ACTIVE_SESSION: ContextVar[SupabaseSession | None] = ContextVar(
    "deutschflow_supabase_session", default=None
)


def _read_secret(name: str) -> str:
    env_val = (os.getenv(name) or "").strip()
    if env_val:
        return env_val
    try:
        import streamlit as st

        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""


def get_supabase_config() -> tuple[str, str]:
    url = _read_secret("SUPABASE_URL").rstrip("/")
    anon_key = _read_secret("SUPABASE_ANON_KEY")
    return url, anon_key


def is_supabase_configured() -> bool:
    url, anon_key = get_supabase_config()
    return bool(url and anon_key)


def set_supabase_session(session: SupabaseSession | None) -> None:
    _ACTIVE_SESSION.set(session)


def get_supabase_session() -> SupabaseSession | None:
    return _ACTIVE_SESSION.get()


def _extract_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            return str(
                data.get("error_description")
                or data.get("msg")
                or data.get("message")
                or data.get("error")
                or resp.text
            )
    except Exception:
        pass
    return resp.text or f"HTTP {resp.status_code}"


def _auth_headers(anon_key: str, access_token: str = "") -> dict[str, str]:
    headers = {
        "apikey": anon_key,
        "Content-Type": "application/json",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    return headers


def sign_in(email: str, password: str) -> SupabaseSession:
    url, anon_key = get_supabase_config()
    if not url or not anon_key:
        raise SupabaseError("Supabase is not configured.")
    resp = requests.post(
        f"{url}/auth/v1/token",
        params={"grant_type": "password"},
        headers=_auth_headers(anon_key),
        json={"email": email.strip(), "password": password},
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    user = data.get("user") or {}
    access_token = data.get("access_token") or ""
    user_id = user.get("id") or ""
    if not access_token or not user_id:
        raise SupabaseError("Invalid login response from Supabase.")
    return SupabaseSession(
        access_token=access_token,
        user_id=user_id,
        email=str(user.get("email") or email.strip()),
        refresh_token=str(data.get("refresh_token") or ""),
    )


def sign_up(email: str, password: str) -> tuple[SupabaseSession | None, str]:
    """Create a Supabase account. Returns (session_or_none, info_message)."""
    url, anon_key = get_supabase_config()
    if not url or not anon_key:
        raise SupabaseError("Supabase is not configured.")
    resp = requests.post(
        f"{url}/auth/v1/signup",
        headers=_auth_headers(anon_key),
        json={"email": email.strip(), "password": password},
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    access_token = data.get("access_token") or ""
    user = data.get("user") or data
    user_id = str(user.get("id") or "")
    if access_token and user_id:
        return (
            SupabaseSession(
                access_token=access_token,
                user_id=user_id,
                email=str(user.get("email") or email.strip()),
                refresh_token=str(data.get("refresh_token") or ""),
            ),
            "Account created and signed in.",
        )
    return (
        None,
        "Account created! Please check your email to confirm your address, then sign in.",
    )


def refresh_session(refresh_token: str) -> SupabaseSession:
    url, anon_key = get_supabase_config()
    if not url or not anon_key:
        raise SupabaseError("Supabase is not configured.")
    resp = requests.post(
        f"{url}/auth/v1/token",
        params={"grant_type": "refresh_token"},
        headers=_auth_headers(anon_key),
        json={"refresh_token": refresh_token},
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    user = data.get("user") or {}
    return SupabaseSession(
        access_token=str(data.get("access_token") or ""),
        user_id=str(user.get("id") or ""),
        email=str(user.get("email") or ""),
        refresh_token=str(data.get("refresh_token") or refresh_token),
    )


def sign_out(access_token: str) -> None:
    url, anon_key = get_supabase_config()
    if not url or not anon_key or not access_token:
        return
    try:
        requests.post(
            f"{url}/auth/v1/logout",
            headers=_auth_headers(anon_key, access_token),
            timeout=10,
        )
    except Exception:
        pass


def _rest_headers(prefer: str = "") -> tuple[str, dict[str, str]]:
    url, anon_key = get_supabase_config()
    session = get_supabase_session()
    if not url or not anon_key:
        raise SupabaseError("Supabase is not configured.")
    if not session or not session.access_token:
        raise SupabaseError("Please sign in to access your data.", 401)
    headers = {
        "apikey": anon_key,
        "Authorization": f"Bearer {session.access_token}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    return url, headers


def rest_select(table: str, params: dict[str, str] | list[tuple[str, str]] | None = None) -> list[dict[str, Any]]:
    url, headers = _rest_headers()
    resp = requests.get(f"{url}/rest/v1/{table}", headers=headers, params=params, timeout=15)
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    return data if isinstance(data, list) else []


def rest_insert(
    table: str,
    payload: dict[str, Any] | list[dict[str, Any]],
    *,
    upsert: bool = False,
    on_conflict: str | None = None,
) -> list[dict[str, Any]]:
    prefer = "return=representation"
    if upsert:
        prefer = f"resolution=merge-duplicates,{prefer}"
    url, headers = _rest_headers(prefer=prefer)
    params = {"on_conflict": on_conflict} if on_conflict else None
    resp = requests.post(
        f"{url}/rest/v1/{table}",
        headers=headers,
        params=params,
        json=payload,
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    return data if isinstance(data, list) else [data]


def rest_update(
    table: str,
    params: dict[str, str] | list[tuple[str, str]],
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    url, headers = _rest_headers(prefer="return=representation")
    resp = requests.patch(
        f"{url}/rest/v1/{table}",
        headers=headers,
        params=params,
        json=payload,
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    return data if isinstance(data, list) else []


def rest_delete(
    table: str,
    params: dict[str, str] | list[tuple[str, str]],
) -> list[dict[str, Any]]:
    url, headers = _rest_headers(prefer="return=representation")
    resp = requests.delete(
        f"{url}/rest/v1/{table}",
        headers=headers,
        params=params,
        timeout=15,
    )
    if not resp.ok:
        raise SupabaseError(_extract_error(resp), resp.status_code)
    data = resp.json()
    return data if isinstance(data, list) else []
