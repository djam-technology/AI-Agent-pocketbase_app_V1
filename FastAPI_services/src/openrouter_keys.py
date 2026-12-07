"""Named OpenRouter keys. The secret stays in this file and in .env.

The API only returns id, name, and whether the key is active.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any, Optional


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def _store_path() -> Path:
    return _root() / "openrouter_keys.json"


def _env_path() -> Path:
    return _root() / ".env"


def _is_api_key_line(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith("OPENROUTER_API_KEY=") or stripped.startswith("export OPENROUTER_API_KEY=")


def _put_env_api_key(quoted: str) -> None:
    """Set OPENROUTER_API_KEY in place. Never append it after CHAT_SYSTEM_PROMPT."""
    path = _env_path()
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    assignment = f"OPENROUTER_API_KEY={quoted}"
    updated = [assignment if _is_api_key_line(line) else line for line in lines]
    if not any(_is_api_key_line(line) for line in lines):
        insert_at = len(updated)
        for index, line in enumerate(updated):
            if "CHAT_SYSTEM_PROMPT" in line or line.strip().startswith("# Chat system prompt"):
                insert_at = index
                break
        updated.insert(insert_at, assignment)
    path.write_text("\n".join(updated).rstrip() + "\n", encoding="utf-8")


def _write_env_key(value: str) -> None:
    if "\n" in value or "\r" in value:
        raise ValueError("The API key must be a single line.")
    quoted = "'" + value.replace("'", "'\"'\"'") + "'"
    _put_env_api_key(quoted)
    os.environ["OPENROUTER_API_KEY"] = value


def _clear_env_key() -> None:
    """Leave OPENROUTER_API_KEY='' in .env instead of deleting the line."""
    _put_env_api_key("''")
    os.environ["OPENROUTER_API_KEY"] = ""


def _load() -> list[dict[str, Any]]:
    path = _store_path()
    items: list[dict[str, Any]] = []
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = []
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                key = str(item.get("api_key") or "")
                name = str(item.get("name") or "").strip()
                item_id = str(item.get("id") or "").strip()
                if not key or not item_id:
                    continue
                items.append(
                    {
                        "id": item_id,
                        "name": name or "OpenRouter",
                        "api_key": key,
                        "active": bool(item.get("active")),
                    }
                )
    existing = os.getenv("OPENROUTER_API_KEY", "").strip().strip("'\"")
    if existing and not any(item["api_key"] == existing for item in items):
        for item in items:
            item["active"] = False
        items.insert(
            0,
            {
                "id": str(uuid.uuid4()),
                "name": "OpenRouter",
                "api_key": existing,
                "active": True,
            },
        )
        _store_path().write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
    return items


def _apply_env(items: list[dict[str, Any]]) -> None:
    """Copy the active key into .env, or leave the line empty when none is active."""
    active = next((item for item in items if item.get("active") and item.get("api_key")), None)
    if active:
        _write_env_key(str(active["api_key"]))
    else:
        _clear_env_key()


def _save(items: list[dict[str, Any]]) -> None:
    _store_path().write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
    _apply_env(items)


def sync_active_key_to_env() -> None:
    """Rewrite OPENROUTER_API_KEY from the active saved key. Does not clear a key by listing."""
    _apply_env(_load())


def public_keys() -> list[dict[str, Any]]:
    return [
        {"id": item["id"], "name": item["name"], "active": bool(item.get("active"))}
        for item in _load()
    ]


def _default_name(items: list[dict[str, Any]], requested: str) -> str:
    name = requested.strip() or "OpenRouter"
    taken = {item["name"].lower() for item in items}
    if name.lower() not in taken:
        return name
    number = 2
    while f"{name} {number}".lower() in taken:
        number += 1
    return f"{name} {number}"


def add_key(name: str, api_key: str) -> list[dict[str, Any]]:
    key = api_key.strip()
    if not key:
        raise ValueError("An API key is required.")
    if "\n" in key or "\r" in key:
        raise ValueError("The API key must be a single line.")
    items = _load()
    for item in items:
        item["active"] = False
    items.append(
        {
            "id": str(uuid.uuid4()),
            "name": _default_name(items, name),
            "api_key": key,
            "active": True,
        }
    )
    _save(items)
    return public_keys()


def set_active(key_id: str, active: bool) -> list[dict[str, Any]]:
    items = _load()
    found: Optional[dict[str, Any]] = None
    for item in items:
        if item["id"] == key_id:
            found = item
        item["active"] = False
    if found is None:
        raise KeyError("OpenRouter key not found.")
    found["active"] = bool(active)
    _save(items)
    return public_keys()


def delete_key(key_id: str) -> list[dict[str, Any]]:
    items = _load()
    remaining = [item for item in items if item["id"] != key_id]
    if len(remaining) == len(items):
        raise KeyError("OpenRouter key not found.")
    _save(remaining)
    return public_keys()
