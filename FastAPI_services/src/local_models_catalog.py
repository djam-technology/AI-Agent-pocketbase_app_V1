"""Catalog of local GGUF models + Online Models visibility.

Persists to ``Local_llm/models.json`` under the pocketbase_app root.
GGUF binaries live alongside that file in ``Local_llm/``.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

ONLINE_MODEL_ID = "online"
ONLINE_MODEL_LABEL = "Online Models"
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.gguf$", re.IGNORECASE)


def app_root() -> Path:
    """Return the pocketbase_app directory (parent of FastAPI_services)."""
    # .../AI Agent pocketbase_app/FastAPI_services/src/local_models_catalog.py
    return Path(__file__).resolve().parents[2]


def local_llm_dir(root: Optional[Path] = None) -> Path:
    return (root or app_root()) / "Local_llm"


def catalog_path(root: Optional[Path] = None) -> Path:
    return local_llm_dir(root) / "models.json"


def _default_catalog() -> dict[str, Any]:
    return {"online_enabled": True, "local_models": []}


def _ensure_dirs(root: Optional[Path] = None) -> Path:
    directory = local_llm_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def load_catalog(root: Optional[Path] = None) -> dict[str, Any]:
    """Load ``models.json``, creating a default file if missing."""
    _ensure_dirs(root)
    path = catalog_path(root)
    if not path.is_file():
        data = _default_catalog()
        save_catalog(data, root=root)
        return data

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Corrupt models.json (%s); resetting to defaults.", exc)
        data = _default_catalog()
        save_catalog(data, root=root)
        return data

    if not isinstance(raw, dict):
        data = _default_catalog()
        save_catalog(data, root=root)
        return data

    online_enabled = bool(raw.get("online_enabled", True))
    local_models = raw.get("local_models") or []
    if not isinstance(local_models, list):
        local_models = []

    cleaned: list[dict[str, Any]] = []
    for item in local_models:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("id") or "").strip()
        name = str(item.get("display_name") or "").strip()
        filename = str(item.get("filename") or "").strip()
        if not mid or not name or not filename:
            continue
        mmproj = str(item.get("mmproj_filename") or "").strip()
        cleaned.append(
            {
                "id": mid,
                "display_name": name,
                "filename": filename,
                "enabled": bool(item.get("enabled", True)),
                "mmproj_filename": mmproj,
            }
        )

    return {"online_enabled": online_enabled, "local_models": cleaned}


def save_catalog(data: dict[str, Any], root: Optional[Path] = None) -> None:
    """Atomically write the catalog JSON."""
    _ensure_dirs(root)
    path = catalog_path(root)
    payload = {
        "online_enabled": bool(data.get("online_enabled", True)),
        "local_models": list(data.get("local_models") or []),
    }
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def sanitize_gguf_filename(name: str) -> str:
    """Return a safe ``*.gguf`` basename or raise ``ValueError``."""
    base = Path(name or "").name.strip()
    if not base or not _SAFE_FILENAME_RE.match(base):
        raise ValueError(
            "Invalid GGUF filename. Use only letters, numbers, dots, dashes, "
            "underscores, and a .gguf extension."
        )
    return base


def resolve_model_file(filename: str, root: Optional[Path] = None) -> Path:
    """Resolve ``filename`` under Local_llm/ with path-traversal protection."""
    safe = sanitize_gguf_filename(filename)
    directory = _ensure_dirs(root).resolve()
    path = (directory / safe).resolve()
    if path.parent != directory:
        raise ValueError("Model path escapes Local_llm/.")
    return path


def resolve_mmproj_file(filename: str, root: Optional[Path] = None) -> Path:
    """Resolve an mmproj path that may live in a subfolder of Local_llm/."""
    raw = (filename or "").strip().replace("\\", "/")
    if not raw or raw.startswith("/") or any(part == ".." for part in Path(raw).parts):
        raise ValueError("Invalid mmproj path.")
    if not raw.lower().endswith(".gguf"):
        raise ValueError("mmproj file must use a .gguf extension.")
    directory = _ensure_dirs(root).resolve()
    path = (directory / raw).resolve()
    if directory != path and directory not in path.parents:
        raise ValueError("mmproj path escapes Local_llm/.")
    if path.is_file():
        return path
    matches = [item for item in directory.rglob(Path(raw).name) if item.is_file()]
    if len(matches) == 1:
        return matches[0].resolve()
    return path


def find_local_model(model_id: str, root: Optional[Path] = None) -> Optional[dict[str, Any]]:
    catalog = load_catalog(root)
    for item in catalog["local_models"]:
        if item["id"] == model_id:
            return item
    return None


def list_chat_models(root: Optional[Path] = None) -> list[dict[str, Any]]:
    """Models visible in the chat picker (enabled only)."""
    catalog = load_catalog(root)
    models: list[dict[str, Any]] = []
    if catalog.get("online_enabled", True):
        models.append(
            {
                "id": ONLINE_MODEL_ID,
                "provider": "online",
                "label": ONLINE_MODEL_LABEL,
                "vision": False,
            }
        )
    for item in catalog["local_models"]:
        if not item.get("enabled", True):
            continue
        mmproj_name = str(item.get("mmproj_filename") or "").strip()
        vision = False
        if mmproj_name:
            try:
                vision = resolve_mmproj_file(mmproj_name, root).is_file()
            except ValueError:
                vision = False
        models.append(
            {
                "id": item["id"],
                "provider": "local",
                "label": item["display_name"],
                "vision": vision,
            }
        )
    return models


def get_settings_catalog(root: Optional[Path] = None) -> dict[str, Any]:
    """Full catalog for the Settings page (includes disabled entries + filenames)."""
    catalog = load_catalog(root)
    return {
        "online": {
            "id": ONLINE_MODEL_ID,
            "label": ONLINE_MODEL_LABEL,
            "enabled": bool(catalog.get("online_enabled", True)),
        },
        "local_models": list(catalog.get("local_models") or []),
    }


def set_online_enabled(enabled: bool, root: Optional[Path] = None) -> dict[str, Any]:
    catalog = load_catalog(root)
    catalog["online_enabled"] = bool(enabled)
    save_catalog(catalog, root=root)
    return get_settings_catalog(root)


def add_local_model(
    display_name: str,
    filename: str,
    file_bytes: bytes,
    root: Optional[Path] = None,
) -> dict[str, Any]:
    """Save a GGUF under Local_llm/ and append a catalog entry."""
    name = (display_name or "").strip()
    if not name:
        raise ValueError("display_name is required.")
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    safe_name = sanitize_gguf_filename(filename)
    dest = resolve_model_file(safe_name, root)
    catalog = load_catalog(root)

    for item in catalog["local_models"]:
        if item["filename"].lower() == safe_name.lower():
            raise ValueError(f"A local model file named '{safe_name}' already exists.")
        if item["display_name"].lower() == name.lower():
            raise ValueError(f"A local model named '{name}' already exists.")

    dest.write_bytes(file_bytes)
    entry = {
        "id": str(uuid.uuid4()),
        "display_name": name,
        "filename": safe_name,
        "enabled": True,
        "mmproj_filename": "",
    }
    catalog["local_models"].append(entry)
    save_catalog(catalog, root=root)
    logger.info("Added local model %s (%s)", entry["display_name"], entry["filename"])
    return entry


def update_local_model(
    model_id: str,
    *,
    display_name: Optional[str] = None,
    enabled: Optional[bool] = None,
    root: Optional[Path] = None,
) -> dict[str, Any]:
    catalog = load_catalog(root)
    target: Optional[dict[str, Any]] = None
    for item in catalog["local_models"]:
        if item["id"] == model_id:
            target = item
            break
    if target is None:
        raise KeyError(f"Local model '{model_id}' not found.")

    if display_name is not None:
        name = display_name.strip()
        if not name:
            raise ValueError("display_name cannot be empty.")
        for item in catalog["local_models"]:
            if item["id"] != model_id and item["display_name"].lower() == name.lower():
                raise ValueError(f"A local model named '{name}' already exists.")
        target["display_name"] = name

    if enabled is not None:
        target["enabled"] = bool(enabled)

    save_catalog(catalog, root=root)
    return target


def set_local_mmproj(
    model_id: str,
    filename: str,
    file_bytes: bytes,
    root: Optional[Path] = None,
) -> dict[str, Any]:
    """Store a SmolVLM (or other) mmproj GGUF next to a local model."""
    if not file_bytes:
        raise ValueError("Uploaded mmproj file is empty.")
    safe_name = sanitize_gguf_filename(filename)
    catalog = load_catalog(root)
    target: Optional[dict[str, Any]] = None
    for item in catalog["local_models"]:
        if item["id"] == model_id:
            target = item
            break
    if target is None:
        raise KeyError(f"Local model '{model_id}' not found.")
    for item in catalog["local_models"]:
        if item["id"] != model_id and item["filename"].lower() == safe_name.lower():
            raise ValueError(f"'{safe_name}' is already used as a model file.")
        other = str(item.get("mmproj_filename") or "")
        if item["id"] != model_id and other.lower() == safe_name.lower():
            raise ValueError(f"'{safe_name}' is already used as another mmproj.")
    if target["filename"].lower() == safe_name.lower():
        raise ValueError("The mmproj filename must differ from the language-model GGUF.")
    dest = resolve_model_file(safe_name, root)
    previous = str(target.get("mmproj_filename") or "")
    dest.write_bytes(file_bytes)
    target["mmproj_filename"] = safe_name
    save_catalog(catalog, root=root)
    if previous and previous.lower() != safe_name.lower():
        try:
            old = resolve_mmproj_file(previous, root)
            if old.is_file() and old.parent == _ensure_dirs(root).resolve():
                old.unlink()
        except ValueError:
            logger.warning("Skipped deleting previous mmproj for %s", model_id)
    return target


def clear_local_mmproj(model_id: str, root: Optional[Path] = None) -> dict[str, Any]:
    """Unlink a model's mmproj. Delete the file only when no other model uses it.

    A projector that lives in a subfolder of ``Local_llm/`` is left on disk,
    because that copy is shared (for example SmolVLM's own mmproj).
    """
    catalog = load_catalog(root)
    target: Optional[dict[str, Any]] = None
    for item in catalog["local_models"]:
        if item["id"] == model_id:
            target = item
            break
    if target is None:
        raise KeyError(f"Local model '{model_id}' not found.")
    previous = str(target.get("mmproj_filename") or "")
    target["mmproj_filename"] = ""
    save_catalog(catalog, root=root)
    if not previous:
        return target
    still_used = any(
        str(item.get("mmproj_filename") or "") == previous
        for item in catalog["local_models"]
    )
    if still_used:
        return target
    try:
        path = resolve_mmproj_file(previous, root)
    except ValueError:
        return target
    root_dir = _ensure_dirs(root).resolve()
    if path.is_file() and path.parent == root_dir:
        path.unlink()
        logger.info("Deleted unused mmproj %s", path.name)
    return target


def delete_local_model(model_id: str, root: Optional[Path] = None) -> None:
    catalog = load_catalog(root)
    remaining: list[dict[str, Any]] = []
    removed: Optional[dict[str, Any]] = None
    for item in catalog["local_models"]:
        if item["id"] == model_id:
            removed = item
        else:
            remaining.append(item)

    if removed is None:
        raise KeyError(f"Local model '{model_id}' not found.")

    catalog["local_models"] = remaining
    save_catalog(catalog, root=root)

    try:
        path = resolve_model_file(removed["filename"], root)
        if path.is_file():
            path.unlink()
            logger.info("Deleted GGUF file %s", path)
    except ValueError:
        logger.warning("Skipped deleting unsafe filename for model %s", model_id)
    previous = str(removed.get("mmproj_filename") or "")
    if previous:
        try:
            projector = resolve_mmproj_file(previous, root)
            if projector.is_file() and projector.parent == _ensure_dirs(root).resolve():
                projector.unlink()
        except ValueError:
            logger.warning("Skipped deleting mmproj for model %s", model_id)
