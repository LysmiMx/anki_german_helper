"""
Self-test suite for the Bridge.

Each test returns a TestResult dict:
  {
    "name": str,        # human-readable test name
    "ok": bool,         # True = pass
    "message": str,     # user-facing detail
  }

All tests are synchronous wrappers around async helpers so they can be called
from the tkinter GUI thread via run_all_tests().
"""
from __future__ import annotations

import asyncio
from typing import Any

import httpx


# ---------------------------------------------------------------------------
# Individual tests
# ---------------------------------------------------------------------------

def test_anki_connect(anki_connect_url: str) -> dict[str, Any]:
    """Check AnkiConnect is reachable at localhost:8765 (or configured URL)."""
    async def _check():
        payload = {"action": "version", "version": 6}
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(anki_connect_url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if data.get("error"):
                raise ValueError(data["error"])
            return data["result"]

    try:
        version = asyncio.run(_check())
        return {
            "name": "AnkiConnect",
            "ok": True,
            "message": f"Reachable — AnkiConnect version {version}",
        }
    except (httpx.ConnectError, ConnectionRefusedError):
        return {
            "name": "AnkiConnect",
            "ok": False,
            "message": (
                "Cannot reach AnkiConnect at " + anki_connect_url + ".\n"
                "Make sure Anki Desktop is running and the AnkiConnect add-on is installed."
            ),
        }
    except Exception as exc:
        return {"name": "AnkiConnect", "ok": False, "message": f"Unexpected error: {exc}"}


def test_deck_exists(anki_connect_url: str, target_deck: str) -> dict[str, Any]:
    """Check whether the target deck exists in Anki."""
    async def _check():
        payload = {"action": "deckNames", "version": 6, "params": {}}
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(anki_connect_url, json=payload)
            resp.raise_for_status()
            return resp.json().get("result", [])

    try:
        decks = asyncio.run(_check())
        if target_deck in decks:
            return {"name": "Target deck", "ok": True, "message": f'Deck "{target_deck}" exists.'}
        else:
            return {
                "name": "Target deck",
                "ok": False,
                "message": (
                    f'Deck "{target_deck}" not found in Anki.\n'
                    "The Bridge will create it automatically on first sync, "
                    "but you can also create it manually in Anki now."
                ),
            }
    except Exception as exc:
        return {"name": "Target deck", "ok": False, "message": f"Could not check decks: {exc}"}


def test_note_type_exists(anki_connect_url: str) -> dict[str, Any]:
    """Check whether the GermanAnkiHelperBasic note type exists."""
    NOTE_TYPE = "GermanAnkiHelperBasic"

    async def _check():
        payload = {"action": "modelNames", "version": 6, "params": {}}
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(anki_connect_url, json=payload)
            resp.raise_for_status()
            return resp.json().get("result", [])

    try:
        models = asyncio.run(_check())
        if NOTE_TYPE in models:
            return {
                "name": "Note type",
                "ok": True,
                "message": f'Note type "{NOTE_TYPE}" exists.',
            }
        else:
            return {
                "name": "Note type",
                "ok": False,
                "message": (
                    f'Note type "{NOTE_TYPE}" not found.\n'
                    "The Bridge will create it automatically on first sync."
                ),
            }
    except Exception as exc:
        return {"name": "Note type", "ok": False, "message": f"Could not check note types: {exc}"}


def test_backend_connection(backend_url: str) -> dict[str, Any]:
    """Check the backend is reachable (unauthenticated health check)."""
    async def _check():
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{backend_url}/health")
            resp.raise_for_status()
            return resp.json()

    try:
        data = asyncio.run(_check())
        return {
            "name": "Backend connection",
            "ok": True,
            "message": f"Backend reachable. Status: {data.get('status', 'ok')}",
        }
    except httpx.HTTPStatusError as exc:
        return {
            "name": "Backend connection",
            "ok": False,
            "message": f"Backend returned HTTP {exc.response.status_code}.",
        }
    except (httpx.ConnectError, httpx.ConnectTimeout):
        return {
            "name": "Backend connection",
            "ok": False,
            "message": (
                f"Cannot reach backend at {backend_url}.\n"
                "Check the URL in settings and your internet connection."
            ),
        }
    except Exception as exc:
        return {"name": "Backend connection", "ok": False, "message": f"Unexpected error: {exc}"}


def test_bridge_token(backend_url: str, bridge_token: str) -> dict[str, Any]:
    """Validate the Bridge token against the backend."""
    async def _check():
        headers = {"Authorization": f"Bearer {bridge_token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{backend_url}/api/v1/bridge/me", headers=headers)
            return resp.status_code, resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}

    if not bridge_token:
        return {"name": "Bridge token", "ok": False, "message": "No token configured."}

    try:
        status, data = asyncio.run(_check())
        if status == 200:
            user_label = data.get("user_name") or data.get("display_name") or data.get("bridge_id") or "unknown"
            return {
                "name": "Bridge token",
                "ok": True,
                "message": f"Token valid. User: {user_label}",
            }
        elif status == 401:
            return {
                "name": "Bridge token",
                "ok": False,
                "message": "Token rejected (401 Unauthorized). Check your token in settings.",
            }
        elif status == 403:
            return {
                "name": "Bridge token",
                "ok": False,
                "message": "Token forbidden (403). This token may be revoked or inactive.",
            }
        else:
            return {
                "name": "Bridge token",
                "ok": False,
                "message": f"Unexpected HTTP {status} from backend.",
            }
    except Exception as exc:
        return {"name": "Bridge token", "ok": False, "message": f"Could not validate token: {exc}"}


# ---------------------------------------------------------------------------
# Run all tests
# ---------------------------------------------------------------------------

def run_all_tests(cfg: dict) -> list[dict[str, Any]]:
    """Run all tests in sequence. Returns list of TestResult dicts."""
    backend_url = cfg.get("backend_url", "").rstrip("/")
    bridge_token = cfg.get("bridge_token", "")
    anki_connect_url = cfg.get("anki_connect_url", "http://localhost:8765")
    target_deck = cfg.get("target_deck", "")

    results = []
    results.append(test_backend_connection(backend_url))
    results.append(test_bridge_token(backend_url, bridge_token))
    results.append(test_anki_connect(anki_connect_url))
    # Deck/note type tests only make sense if AnkiConnect is up
    if results[-1]["ok"]:
        results.append(test_deck_exists(anki_connect_url, target_deck))
        results.append(test_note_type_exists(anki_connect_url))
    else:
        results.append({
            "name": "Target deck",
            "ok": False,
            "message": "Skipped — AnkiConnect unavailable.",
        })
        results.append({
            "name": "Note type",
            "ok": False,
            "message": "Skipped — AnkiConnect unavailable.",
        })
    return results
