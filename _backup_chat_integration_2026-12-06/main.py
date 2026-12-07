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

import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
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
    LOCAL_EMBEDDING_MODELS,
    LocalEmbeddingClient,
)
from src.openrouter_client import OpenRouterClient
from src.rag import RAG
from src.vector_store import VectorStore

load_app_env(models_catalog.app_root())

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    llama_runtime.stop_runtime()


app = FastAPI(
    title="PocketBase AI service",
    description="Chat, RAG retrieve, and knowledge-base build for the webapp.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8090",
        "http://localhost:8090",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OPENROUTER_API_KEY is not set in the environment.",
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
        model_id = model or DEFAULT_LOCAL_EMBEDDING_MODEL
        if model_id not in LOCAL_EMBEDDING_MODELS:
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
                mmproj_path = models_catalog.resolve_model_file(mmproj_name)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc
            if not mmproj_path.is_file():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"mmproj file missing for '{entry['display_name']}' ({mmproj_name}).",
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


def _system_prompt() -> str:
    return os.getenv(
        "CHAT_SYSTEM_PROMPT",
        "You are a helpful AI assistant.\n"
        "Answer clearly and professionally, using the provided knowledge base when available.",
    )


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
    if images and body.provider != "local":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image understanding requires a local vision model (SmolVLM with mmproj).",
        )
    if images and body.provider == "local":
        entry = models_catalog.find_local_model(body.local_model_id or "")
        if entry is None or not str(entry.get("mmproj_filename") or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This local model has no mmproj file, so it cannot read images.",
            )

    def event_stream():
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
            payload = session.begin_turn(user_text)
            if images:
                payload[-1]["content"] = [{"type": "text", "text": user_text or "Describe this image."}] + images
            parts: list[str] = []
            stream = getattr(chat_llm, "stream_deltas", None)
            if stream is None:
                reply = chat_llm.generate(payload)
                parts.append(reply)
                yield _sse({"choices": [{"delta": {"content": reply}}]})
            else:
                for delta in stream(payload):
                    parts.append(delta)
                    yield _sse({"choices": [{"delta": {"content": delta}}]})
            session.finish_turn("".join(parts))
            yield "data: [DONE]\n\n"
        except HTTPException as exc:
            yield _sse({"error": {"message": str(exc.detail)}})
        except Exception as exc:  # noqa: BLE001 — surface as an SSE error event
            logger.exception("Streaming chat failed")
            yield _sse({"error": {"message": f"{type(exc).__name__}: {exc}"}})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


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
