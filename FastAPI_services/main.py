"""FastAPI AI sidecar for the PocketBase webapp.

Owns all LLM / RAG work (chat, retrieve, knowledge-base build) using the
teaching copy of the Python classes in ``./src``. PocketBase itself still
handles login, session CRUD from the browser, and static UI.

Run (from this directory, after installing requirements.txt)::

    uvicorn main:app --host 127.0.0.1 --port 8001

Or use ``../start_pocketbase_app.sh``, which starts PocketBase and this
service together.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal, Optional
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import requests
from pydantic import BaseModel, Field

from deps import AuthContext, get_auth_context
from src.chat_session import ChatLLM, ChatSession
from src.env_load import load_app_env
from src.exceptions import (
    ChatSessionError,
    OpenRouterClientError,
    PocketBaseClientError,
    RAGError,
    VectorStoreError,
)
from src.llama import LlamaClientError, LlamaServerError
from src import local_models_catalog as models_catalog
from src import llama_runtime
from src.local_embedding_client import (
    DEFAULT_LOCAL_EMBEDDING_MODEL,
    EmbeddingClient,
    LocalEmbeddingClient,
    add_embedding_model,
    delete_embedding_model,
    embedding_model_info,
    public_embedding_models,
    set_embedding_enabled,
)
from src.openrouter_client import OpenRouterClient, openrouter_headers
from src import openrouter_keys
from src.rag import RAG
from src.vector_store import VectorStore, ocr_image_bytes

load_app_env(models_catalog.app_root())

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        openrouter_keys.sync_active_key_to_env()
    except OSError as exc:
        logger.warning("Could not sync the active OpenRouter key into .env: %s", exc)
    yield
    llama_runtime.stop_runtime()


app = FastAPI(
    title="PocketBase AI service",
    description="Chat, RAG retrieve, and knowledge-base build for the webapp.",
    version="1.0.0",
    lifespan=lifespan,
)

# PocketBase serves the UI; derive allowed origins from POCKETBASE_URL so the
# host/port only needs to be set once (in .env).
_pb_origin = os.getenv("POCKETBASE_URL", "http://127.0.0.1:8090").rstrip("/")
_cors_origins = [_pb_origin]
for _loopback in ("127.0.0.1", "localhost"):
    _alt = (
        _pb_origin.replace("127.0.0.1", _loopback)
        if "127.0.0.1" in _pb_origin
        else _pb_origin.replace("localhost", _loopback)
    )
    if _alt not in _cors_origins:
        _cors_origins.append(_alt)
for _origin in os.getenv("CORS_ORIGINS", "").split(","):
    _origin = _origin.strip()
    if _origin and _origin not in _cors_origins:
        _cors_origins.append(_origin)

_pb_port = urlparse(_pb_origin).port or 8090

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    # This is not a wildcard: other ports and other sites are rejected.
    # For a reverse proxy on another port, set CORS_ORIGINS to that exact origin.
    allow_origin_regex=rf"^https?://[^/]+:{_pb_port}$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _env_file() -> Path:
    return models_catalog.app_root() / ".env"


def _read_env_lines() -> list[str]:
    path = _env_file()
    if not path.is_file():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def _write_env_key(name: str, value: str) -> None:
    """Set one variable in the gitignored .env without returning the value.

    A missing line is inserted before the chat system prompt so that block
    stays at the end of the file.
    """
    if "\n" in value or "\r" in value:
        raise ValueError("The value must be a single line.")
    quoted = "'" + value.replace("'", "'\"'\"'") + "'"
    lines = _read_env_lines()
    prefix = name + "="
    assignment = f"{name}={quoted}"
    updated: list[str] = []
    replaced = False
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith(prefix) or stripped.startswith("export " + prefix):
            updated.append(assignment)
            replaced = True
        else:
            updated.append(line)
    if not replaced:
        insert_at = len(updated)
        for index, line in enumerate(updated):
            if "CHAT_SYSTEM_PROMPT" in line or line.strip().startswith("# Chat system prompt"):
                insert_at = index
                break
        updated.insert(insert_at, assignment)
    _env_file().write_text("\n".join(updated).rstrip() + "\n", encoding="utf-8")
    os.environ[name] = value


def _clear_env_key(name: str) -> None:
    lines = [
        line
        for line in _read_env_lines()
        if not line.lstrip().startswith(name + "=")
        and not line.lstrip().startswith("export " + name + "=")
    ]
    _env_file().write_text(("\n".join(lines) + "\n") if lines else "", encoding="utf-8")
    os.environ.pop(name, None)


def _require_api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OPENROUTER_API_KEY is not set. Add it under Settings → Online models.",
        )
    return key


def _online_embedding_model() -> str:
    return os.getenv("OPENROUTER_EMBEDDING_MODEL", "openai/text-embedding-3-small").strip()


def _make_llm(*, embedding_model: Optional[str] = None) -> OpenRouterClient:
    """Create the OpenRouter client for online chat and/or embeddings."""
    return OpenRouterClient(
        api_key=_require_api_key(),
        model=os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash"),
        temperature=0.2,
        max_tokens=4096,
        embedding_model=embedding_model or _online_embedding_model(),
    )


def _make_embedding_client(
    provider: str, model: Optional[str] = None
) -> EmbeddingClient:
    if provider == "local":
        model_id = model or os.getenv("LOCAL_EMBEDDING_MODEL", DEFAULT_LOCAL_EMBEDDING_MODEL).strip() or DEFAULT_LOCAL_EMBEDDING_MODEL
        if embedding_model_info(model_id) is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported local embedding model: {model_id}",
            )
        return LocalEmbeddingClient(model_id)
    if provider == "online":
        configured_model = _online_embedding_model()
        if model and model != configured_model:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The requested online embedding model does not match "
                "OPENROUTER_EMBEDDING_MODEL.",
            )
        return _make_llm(embedding_model=configured_model)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="embedding_provider must be 'local' or 'online'.",
    )


def _make_chat_llm(provider: str, local_model_id: Optional[str]) -> ChatLLM:
    """Return the chat generation backend for the requested provider."""
    if provider == "online":
        catalog = models_catalog.load_catalog()
        if not catalog.get("online_enabled", True):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Online Models is disabled in Settings.",
            )
        return _make_llm()

    if provider == "local":
        if not local_model_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="local_model_id is required when provider is 'local'.",
            )
        entry = models_catalog.find_local_model(local_model_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Local model '{local_model_id}' not found.",
            )
        if not entry.get("enabled", True):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Local model '{entry['display_name']}' is disabled in Settings.",
            )
        try:
            path = models_catalog.resolve_model_file(entry["filename"])
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        if not path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"GGUF file missing for '{entry['display_name']}' ({entry['filename']}).",
            )
        mmproj_name = str(entry.get("mmproj_filename") or "").strip()
        mmproj_path = None
        if mmproj_name:
            try:
                candidate = models_catalog.resolve_mmproj_file(mmproj_name)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc
            if candidate.is_file():
                mmproj_path = candidate
            else:
                logger.warning(
                    "mmproj missing for %s (%s); starting without vision",
                    entry["display_name"],
                    mmproj_name,
                )
        try:
            return llama_runtime.ensure_model(path, mmproj_path)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        except LlamaServerError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to start local model: {exc}",
            ) from exc

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="provider must be 'online' or 'local'.",
    )


def _prompts() -> dict[str, str]:
    """Chat and image instructions live in prompts.json, not in .env."""
    path = Path(__file__).resolve().parent / "prompts.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not read prompts.json: {exc}",
        ) from exc
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="prompts.json must be an object.",
        )
    return {str(key): str(value) for key, value in data.items()}


def _system_prompt() -> str:
    return _prompts().get("chat_system_prompt", "").strip() or (
        "You are a helpful AI assistant."
    )


def _image_ocr_prompt() -> str:
    return _prompts().get("image_ocr_prompt", "").strip()


def _user_company(auth: AuthContext) -> str:
    return str(auth.user.get("company") or "").strip()


def _require_company_access(auth: AuthContext, company: str) -> str:
    """Ensure the requested company matches the authenticated user's company."""
    requested = (company or "").strip()
    user_company = _user_company(auth)
    if not user_company:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your user profile has no company set. Update it in Settings first.",
        )
    if not requested:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company is required.",
        )
    if requested != user_company:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access knowledge bases for your own company.",
        )
    return requested


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: str
    message: str
    session_name: Optional[str] = None
    rag: bool = False
    company: Optional[str] = None
    topic: Optional[str] = None
    rag_top_k: int = Field(default=5, ge=1, le=20)
    provider: Literal["online", "local"] = "online"
    local_model_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str


class RetrieveRequest(BaseModel):
    query: str
    company: Optional[str] = None
    topic: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)


class RetrieveHit(BaseModel):
    score: float
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrieveResponse(BaseModel):
    context: str
    hits: list[RetrieveHit]


class ChatModelItem(BaseModel):
    id: str
    provider: Literal["online", "local"]
    label: str
    vision: bool = False


class ChatModelsResponse(BaseModel):
    models: list[ChatModelItem]


class OnlineSettings(BaseModel):
    id: str
    label: str
    enabled: bool


class LocalModelSettings(BaseModel):
    id: str
    display_name: str
    filename: str
    enabled: bool
    mmproj_filename: str = ""


class SettingsModelsResponse(BaseModel):
    online: OnlineSettings
    local_models: list[LocalModelSettings]


class OnlineEnabledRequest(BaseModel):
    enabled: bool


class OpenRouterKeyRequest(BaseModel):
    name: str = "OpenRouter"
    api_key: str = ""


class OpenRouterActiveRequest(BaseModel):
    active: bool


class OpenRouterModelRequest(BaseModel):
    model: Optional[str] = None
    embedding_model: Optional[str] = None


class LocalEmbeddingRequest(BaseModel):
    model: str


class LocalModelPatchRequest(BaseModel):
    display_name: Optional[str] = None
    enabled: Optional[bool] = None


class ContentPart(BaseModel):
    type: str
    text: Optional[str] = None
    image_url: Optional[dict[str, Any]] = None


class CompletionMessage(BaseModel):
    role: str
    content: str | list[ContentPart]


class CompletionRequest(BaseModel):
    messages: list[CompletionMessage]
    stream: bool = True
    session_id: str
    session_name: Optional[str] = None
    rag: bool = False
    company: Optional[str] = None
    topic: Optional[str] = None
    rag_top_k: int = Field(default=5, ge=1, le=20)
    provider: Literal["online", "local"] = "online"
    local_model_id: Optional[str] = None


def _ocr_chat_image(data_url: str) -> str:
    """Decode a chat image and read it with the RAG Tesseract function."""
    _header, separator, encoded = data_url.partition(",")
    if not separator:
        raise VectorStoreError("The attached image is not a valid data URL.")
    try:
        raw = base64.b64decode(encoded, validate=False)
    except Exception as exc:
        raise VectorStoreError("The attached image could not be decoded.") from exc
    return ocr_image_bytes(raw)


def _message_text_and_images(message: CompletionMessage) -> tuple[str, list[dict[str, Any]]]:
    """Split a chat message into plain text and image_url parts."""
    if isinstance(message.content, str):
        return message.content, []
    texts: list[str] = []
    images: list[dict[str, Any]] = []
    for part in message.content:
        if part.type == "text" and part.text:
            texts.append(part.text)
        elif part.type == "image_url" and part.image_url:
            url = str(part.image_url.get("url") or "")
            if not url.startswith("data:image/"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Images must be data:image/...;base64 URLs.",
                )
            images.append({"type": "image_url", "image_url": {"url": url}})
    return "\n".join(texts).strip(), images


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload)}\n\n"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/v1/models")
def list_v1_models(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    """OpenAI-shaped catalog for the chat UI. Vision is true only with an mmproj."""
    _ = auth
    items = [ChatModelItem(**m) for m in models_catalog.list_chat_models()]
    return {
        "object": "list",
        "data": [
            {
                "id": item.id,
                "object": "model",
                "owned_by": item.provider,
                "name": item.label,
                "vision": item.vision,
            }
            for item in items
        ],
    }


@app.get("/models", response_model=ChatModelsResponse)
def list_chat_models(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> ChatModelsResponse:
    _ = auth
    items = [ChatModelItem(**m) for m in models_catalog.list_chat_models()]
    return ChatModelsResponse(models=items)


@app.get("/settings/openrouter")
def list_openrouter_keys(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    """Names and active flags only. The key value is never returned."""
    _ = auth
    keys = openrouter_keys.public_keys()
    return {"keys": keys}


@app.post("/settings/openrouter")
def add_openrouter_key(
    body: OpenRouterKeyRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    """Save a named key, make it the active one, and write it to .env."""
    _ = auth
    try:
        keys = openrouter_keys.add_key(body.name, body.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save the OpenRouter key: {exc}",
        ) from exc
    return {"keys": keys}


def _current_openrouter_model() -> str:
    return os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash").strip() or "google/gemini-2.5-flash"


def _valid_openrouter_id(model_id: str, label: str) -> str:
    cleaned = model_id.strip()
    if not cleaned or "/" not in cleaned or any(ch in cleaned for ch in "\n\r "):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Enter an OpenRouter {label} such as google/gemini-2.5-flash.",
        )
    return cleaned


def _openrouter_model_is_listed(model_id: str, *, embeddings: bool = False) -> None:
    """Raise if the active key cannot see this model on OpenRouter."""
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Activate an OpenRouter key before saving a model name.",
        )
    params = {"output_modalities": "embeddings"} if embeddings else None
    kind = "embedding model" if embeddings else "model"
    try:
        response = requests.get(
            "https://openrouter.ai/api/v1/models",
            headers=openrouter_headers(key),
            params=params,
            timeout=30,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not reach OpenRouter to check the {kind}: {exc}",
        ) from exc
    if not response.ok:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenRouter {kind} check failed ({response.status_code}).",
        )
    payload = response.json()
    models = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(models, list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter did not return a model list.",
        )
    for item in models:
        if isinstance(item, dict) and item.get("id") == model_id:
            return
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"OpenRouter has no active {kind} named '{model_id}'.",
    )


@app.get("/settings/openrouter/model")
def get_openrouter_model(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, str]:
    _ = auth
    return {
        "model": _current_openrouter_model(),
        "embedding_model": _online_embedding_model(),
    }


@app.put("/settings/openrouter/model")
def save_openrouter_model(
    body: OpenRouterModelRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, str]:
    """Check the ids that were sent, then store only those in .env."""
    _ = auth
    if body.model is None and body.embedding_model is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a chat model id or an embedding model id.",
        )
    saved: dict[str, str] = {}
    try:
        if body.model is not None:
            model_id = _valid_openrouter_id(body.model, "model id")
            _openrouter_model_is_listed(model_id)
            _write_env_key("OPENROUTER_MODEL", model_id)
            saved["model"] = model_id
        if body.embedding_model is not None:
            embedding_id = _valid_openrouter_id(body.embedding_model, "embedding model id")
            _openrouter_model_is_listed(embedding_id, embeddings=True)
            _write_env_key("OPENROUTER_EMBEDDING_MODEL", embedding_id)
            saved["embedding_model"] = embedding_id
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not update .env: {exc}",
        ) from exc
    return saved


def _current_local_embedding_model() -> str:
    model_id = os.getenv("LOCAL_EMBEDDING_MODEL", DEFAULT_LOCAL_EMBEDDING_MODEL).strip()
    info = embedding_model_info(model_id)
    if info is not None and info.get("enabled"):
        return model_id
    for item in public_embedding_models():
        if item.get("enabled"):
            return str(item["id"])
    return DEFAULT_LOCAL_EMBEDDING_MODEL


@app.get("/settings/local-embedding")
def get_local_embedding_model(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    _ = auth
    return {"model": _current_local_embedding_model(), "models": public_embedding_models()}


@app.get("/settings/local-embedding/search")
def search_local_embedding_models(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    q: str = "",
) -> dict[str, Any]:
    """Search Hugging Face sentence-transformer models."""
    _ = auth
    query = q.strip()
    if len(query) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Type at least 2 characters to search.",
        )
    try:
        response = requests.get(
            "https://huggingface.co/api/models",
            params={
                "library": "sentence-transformers",
                "search": query,
                "limit": 8,
                "sort": "downloads",
            },
            timeout=30,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not reach Hugging Face: {exc}",
        ) from exc
    if not response.ok:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Hugging Face search failed ({response.status_code}).",
        )
    payload = response.json()
    results = []
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict) and item.get("id"):
                results.append({"id": item["id"], "label": item["id"]})
    return {"results": results}


@app.post("/settings/local-embedding")
def add_local_embedding_model(
    body: LocalEmbeddingRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    _ = auth
    try:
        models = add_embedding_model(body.model, body.model)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"model": _current_local_embedding_model(), "models": models}


class LocalEmbeddingEnabledRequest(BaseModel):
    model: str
    enabled: bool


@app.patch("/settings/local-embedding")
def patch_local_embedding_model(
    body: LocalEmbeddingEnabledRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    _ = auth
    try:
        models = set_embedding_enabled(body.model.strip(), body.enabled)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.") from exc
    return {"model": _current_local_embedding_model(), "models": models}


@app.delete("/settings/local-embedding")
def remove_local_embedding_model(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    model: str = "",
) -> dict[str, Any]:
    _ = auth
    try:
        models = delete_embedding_model(model.strip())
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.") from exc
    return {"model": _current_local_embedding_model(), "models": models}


@app.post("/settings/openrouter/{key_id}/active")
def set_openrouter_key_active(
    key_id: str,
    body: OpenRouterActiveRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    _ = auth
    try:
        keys = openrouter_keys.set_active(key_id, body.active)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"keys": keys}


@app.delete("/settings/openrouter/{key_id}")
def delete_openrouter_key(
    key_id: str,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, Any]:
    _ = auth
    try:
        keys = openrouter_keys.delete_key(key_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"keys": keys}


@app.get("/settings/models", response_model=SettingsModelsResponse)
def get_settings_models(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> SettingsModelsResponse:
    _ = auth
    data = models_catalog.get_settings_catalog()
    return SettingsModelsResponse(
        online=OnlineSettings(**data["online"]),
        local_models=[LocalModelSettings(**m) for m in data["local_models"]],
    )


@app.patch("/settings/models/online", response_model=SettingsModelsResponse)
def patch_online_models(
    body: OnlineEnabledRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> SettingsModelsResponse:
    _ = auth
    data = models_catalog.set_online_enabled(body.enabled)
    return SettingsModelsResponse(
        online=OnlineSettings(**data["online"]),
        local_models=[LocalModelSettings(**m) for m in data["local_models"]],
    )


@app.post("/settings/models/local", response_model=LocalModelSettings)
async def add_local_model(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    display_name: str = Form(...),
    file: UploadFile = File(...),
) -> LocalModelSettings:
    _ = auth
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A .gguf file upload is required.",
        )
    content = await file.read()
    try:
        entry = models_catalog.add_local_model(
            display_name=display_name,
            filename=file.filename,
            file_bytes=content,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    finally:
        await file.close()
    return LocalModelSettings(**entry)


@app.patch("/settings/models/local/{model_id}", response_model=LocalModelSettings)
def patch_local_model(
    model_id: str,
    body: LocalModelPatchRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> LocalModelSettings:
    _ = auth
    if body.display_name is None and body.enabled is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide display_name and/or enabled.",
        )
    try:
        entry = models_catalog.update_local_model(
            model_id,
            display_name=body.display_name,
            enabled=body.enabled,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return LocalModelSettings(**entry)


@app.delete("/settings/models/local/{model_id}")
def delete_local_model(
    model_id: str,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> dict[str, bool]:
    _ = auth
    try:
        models_catalog.delete_local_model(model_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {"ok": True}


@app.post("/settings/models/local/{model_id}/mmproj", response_model=LocalModelSettings)
async def upload_local_mmproj(
    model_id: str,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    file: UploadFile = File(...),
) -> LocalModelSettings:
    """Attach a SmolVLM mmproj GGUF to an existing local model."""
    _ = auth
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An mmproj .gguf upload is required.",
        )
    content = await file.read()
    try:
        entry = models_catalog.set_local_mmproj(model_id, file.filename, content)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        await file.close()
    return LocalModelSettings(**entry)


@app.delete("/settings/models/local/{model_id}/mmproj", response_model=LocalModelSettings)
def remove_local_mmproj(
    model_id: str,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> LocalModelSettings:
    """Drop a model's vision projector. Shared files in subfolders are kept."""
    _ = auth
    try:
        entry = models_catalog.clear_local_mmproj(model_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return LocalModelSettings(**entry)


@app.post("/v1/chat/completions")
def stream_chat_completions(
    body: CompletionRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> StreamingResponse:
    """Stream a reply as OpenAI SSE and store the turn in chathistory."""
    if not body.session_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="session_id is required.",
        )
    user_messages = [m for m in body.messages if m.role == "user"]
    if not user_messages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user message is required.",
        )
    user_text, images = _message_text_and_images(user_messages[-1])
    if not user_text and not images:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user message is empty.",
        )
    ocr_text = ""
    if images:
        try:
            ocr_text = _ocr_chat_image(images[0]["image_url"]["url"])
        except VectorStoreError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if not ocr_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tesseract found no readable text in this image. Try a sharper image.",
            )

    async def event_stream():
        session: ChatSession | None = None
        started = False
        persisted = False
        parts: list[str] = []
        try:
            chat_llm = _make_chat_llm(body.provider, body.local_model_id)
            rag: RAG | None = None
            if body.rag:
                if not body.company or not body.topic:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="RAG grounding requires both company and topic.",
                    )
                company = _require_company_access(auth, body.company)
                rag = RAG(
                    auth.pb,
                    embedding_client_factory=_make_embedding_client,
                    company=company,
                    topic=body.topic.strip(),
                    user_id=None,
                    auto_load=True,
                )
            session = ChatSession(
                auth.pb,
                chat_llm,
                _system_prompt(),
                rag=rag,
                rag_top_k=body.rag_top_k,
            )
            session.continue_session(auth.user_id, body.session_id.strip())
            if body.session_name:
                session.session_name = body.session_name
            # begin_turn stores the user row once and, when rag is set, puts
            # retrieved chunks into this turn's system message for the model.
            stored_text = user_text
            if ocr_text:
                question = user_text or "Read the attached image."
                stored_text = question + "\n\n[Text read from the attached image]\n" + ocr_text
            payload = session.begin_turn(stored_text)
            started = True
            sampling: dict[str, Any] = {}
            if ocr_text:
                image_prompt = _image_ocr_prompt()
                payload[-1]["content"] = (
                    stored_text + ("\n\n" + image_prompt if image_prompt else "")
                )
                sampling = {
                    "temperature": 0.0,
                    "max_tokens": 2048,
                    "repeat_penalty": 1.12,
                    "frequency_penalty": 0.3,
                }
            stream = getattr(chat_llm, "stream_deltas", None)
            if stream is None:
                reply = chat_llm.generate(payload, **sampling)
                parts.append(reply)
                yield _sse({"choices": [{"delta": {"content": reply}}]})
            else:
                iterator = iter(stream(payload, **sampling))

                def _next_delta() -> str | None:
                    try:
                        return next(iterator)
                    except StopIteration:
                        return None

                while True:
                    delta = await asyncio.to_thread(_next_delta)
                    if delta is None:
                        break
                    parts.append(delta)
                    yield _sse({"choices": [{"delta": {"content": delta}}]})
            session.finish_turn("".join(parts))
            persisted = True
            yield "data: [DONE]\n\n"
        except HTTPException as exc:
            yield _sse({"error": {"message": str(exc.detail)}})
        except Exception as exc:  # noqa: BLE001 — surface as an SSE error event
            logger.exception("Streaming chat failed")
            yield _sse({"error": {"message": f"{type(exc).__name__}: {exc}"}})
        finally:
            # Client abort raises GeneratorExit. Save one partial assistant row.
            if started and not persisted and session is not None:
                try:
                    partial = "".join(parts).strip()
                    session.finish_turn(partial if partial else "[stopped]")
                except Exception:
                    logger.exception("Could not store the partial assistant reply")

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> ChatResponse:
    if not body.session_id.strip() or not body.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both session_id and message are required.",
        )

    try:
        chat_llm = _make_chat_llm(body.provider, body.local_model_id)

        rag: RAG | None = None
        if body.rag:
            if not body.company or not body.topic:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="RAG grounding requires both company and topic.",
                )
            company = _require_company_access(auth, body.company)
            rag = RAG(
                auth.pb,
                embedding_client_factory=_make_embedding_client,
                company=company,
                topic=body.topic.strip(),
                user_id=None,
                auto_load=True,
            )

        session = ChatSession(
            auth.pb,
            chat_llm,
            _system_prompt(),
            rag=rag,
            rag_top_k=body.rag_top_k,
        )
        session.continue_session(auth.user_id, body.session_id.strip())
        if body.session_name:
            session.session_name = body.session_name
        reply = session.chat(body.message.strip())
    except HTTPException:
        raise
    except (
        ChatSessionError,
        OpenRouterClientError,
        LlamaClientError,
        LlamaServerError,
        PocketBaseClientError,
        RAGError,
        FileNotFoundError,
        OSError,
        ValueError,
    ) as exc:
        logger.exception("Chat failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected chat failure")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unexpected chat error: {type(exc).__name__}: {exc}",
        ) from exc

    return ChatResponse(reply=reply)


@app.post("/retrieve", response_model=RetrieveResponse)
def retrieve(
    body: RetrieveRequest,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> RetrieveResponse:
    if not body.query.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="query is required.",
        )
    if not body.company or not body.topic:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="company and topic are required for retrieve.",
        )

    company = _require_company_access(auth, body.company)
    rag = RAG(
        auth.pb,
        embedding_client_factory=_make_embedding_client,
        company=company,
        topic=body.topic.strip(),
        user_id=None,
        auto_load=True,
    )
    try:
        hits_raw = rag.search(body.query.strip(), top_k=body.top_k)
        context = "\n\n".join(text for _, text, _ in hits_raw)
    except RAGError as exc:
        logger.error("Retrieve failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    hits = [
        RetrieveHit(score=score, text=text, metadata=meta or {})
        for score, text, meta in hits_raw
    ]
    return RetrieveResponse(context=context, hits=hits)


@app.post("/build")
async def build(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    file: UploadFile = File(...),
    company: str = Form(...),
    topic: str = Form(...),
    description: Optional[str] = Form(None),
    upload_file: str = Form("false"),
    embedding_provider: Literal["local", "online"] = Form("local"),
    embedding_model: Optional[str] = Form(None),
) -> dict[str, Any]:
    company = _require_company_access(auth, company)
    topic = topic.strip()
    if not topic:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="topic is required.",
        )
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A file upload is required.",
        )

    upload_files = str(upload_file).strip().lower() in {"1", "true", "yes", "on"}

    model_id = embedding_model or (
        DEFAULT_LOCAL_EMBEDDING_MODEL
        if embedding_provider == "local"
        else _online_embedding_model()
    )
    embedding_client = _make_embedding_client(embedding_provider, model_id)
    try:
        existing_metadata = auth.pb.list_embedding_metadata(company, topic)
    except PocketBaseClientError as exc:
        logger.error("Could not verify existing knowledge-base embedding model: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    for metadata in existing_metadata:
        existing_provider = str(metadata.get("embedding_provider") or "online")
        existing_model = metadata.get("embedding_model")
        if not existing_model and existing_provider == "online":
            existing_model = _online_embedding_model()
        if (existing_provider, existing_model) != (embedding_provider, model_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "This knowledge base already contains chunks created with a "
                    f"different embedding model ({existing_provider}: {existing_model}). "
                    "Use that same model or build a new company/topic knowledge base."
                ),
            )

    store = VectorStore(
        auth.pb,
        embedding_client,
        embedding_provider=embedding_provider,
        embedding_model=model_id,
    )

    try:
        with tempfile.TemporaryDirectory(prefix="kb_upload_") as tmpdir:
            dest = Path(tmpdir) / Path(file.filename).name
            content = await file.read()
            dest.write_bytes(content)
            summary = store.build_and_store(
                str(dest),
                user_id=auth.user_id,
                company=company,
                topic=topic,
                description=(description.strip() if description else None),
                upload_files=upload_files,
            )
    except (VectorStoreError, OpenRouterClientError, PocketBaseClientError) as exc:
        logger.error("Build failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    finally:
        await file.close()

    return summary
