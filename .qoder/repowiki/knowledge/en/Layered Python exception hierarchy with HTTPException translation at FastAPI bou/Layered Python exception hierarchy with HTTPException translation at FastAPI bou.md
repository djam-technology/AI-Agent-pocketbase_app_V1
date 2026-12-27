---
kind: error_handling
name: Layered Python exception hierarchy with HTTPException translation at FastAPI boundaries
category: error_handling
scope:
    - '**'
source_files:
    - FastAPI_services/src/exceptions.py
    - FastAPI_services/src/llama/exceptions.py
    - FastAPI_services/main.py
    - FastAPI_services/deps.py
    - FastAPI_services/src/chat_session.py
    - FastAPI_services/src/llama/llama_client.py
    - FastAPI_services/src/llama/llama_server_manager.py
    - FastAPI_services/src/local_models_catalog.py
---

## What system is used

The repository's error handling lives entirely in the `FastAPI_services/` sidecar (Python). It uses a two-layer approach:

1. **Domain exceptions** — small custom classes defined in dedicated modules, raised by library/orchestration code.
2. **HTTP translation** — FastAPI route handlers catch those domain exceptions and re-raise them as `fastapi.HTTPException` with an appropriate status code and user-facing `detail` string.

There is no global `@app.exception_handler(...)` or custom middleware that maps exceptions to responses; translation happens inline in each route handler. The only registered middleware is `CORSMiddleware` (`main.py`).

## Key files and packages

- `FastAPI_services/src/exceptions.py` — central domain exception module: `PocketBaseClientError`, `AuthenticationError(PocketBaseClientError)`, `OpenRouterClientError`, `ChatSessionError`, `PocketBaseServerError`, `VectorStoreError`, `RAGError`. The module docstring states the rationale: "Keeping dedicated exception types lets callers ... catch specific failure modes instead of relying on whatever raw exception a third-party SDK or HTTP library happens to raise."
- `FastAPI_services/src/llama/exceptions.py` — local-inference sub-package exceptions: `LlamaServerError` (process start/stop/health failures) and `LlamaClientError` (HTTP API call/response-shape failures).
- `FastAPI_services/main.py` — all route handlers; imports the domain exceptions and converts them to `HTTPException`.
- `FastAPI_services/deps.py` — auth dependency `get_auth_context`; catches `AuthenticationError` from `PocketBaseClient.authenticate_with_token` and raises `HTTPException(401)`.
- `FastAPI_services/src/chat_session.py` — orchestrator raising `ChatSessionError` for misuse (e.g. calling `chat()` before `start_new_session()`/`continue_session()`).
- `FastAPI_services/src/llama/llama_client.py`, `llama_server_manager.py` — wrap `requests.RequestException`, `ValueError`, `OSError`, `subprocess.TimeoutExpired` into `LlamaClientError` / `LlamaServerError` using `raise ... from exc`.

## Architecture and conventions

### Domain exception design

- All custom exceptions derive directly from `Exception` (no shared base class across modules), except `AuthenticationError` which subclasses `PocketBaseClientError` so callers can catch either the specific or the family type.
- Each exception has a one-line docstring describing when it is raised; the file-level docstrings explain the design intent.
- Exceptions are organized by subsystem: top-level `src/exceptions.py` for cross-cutting concerns (PocketBase, OpenRouter, chat session, vector store, RAG); `src/llama/exceptions.py` for the local llama.cpp integration.

### Wrapping third-party errors

Library code consistently translates low-level errors into domain exceptions with exception chaining (`raise X(...) from exc`):

- `requests.RequestException` → `LlamaClientError` / `LlamaServerError`
- `ValueError` (bad JSON) → `LlamaClientError`
- `(KeyError, IndexError, TypeError)` (unexpected response shape) → `LlamaClientError`
- `OSError` (subprocess launch) → `LlamaServerError`
- `FileNotFoundError` (missing GGUF) propagates up to `_make_chat_llm` in `main.py`, which converts it to `HTTPException(500)`.

### HTTP boundary translation

Route handlers follow a uniform pattern: `try: <domain call> except <DomainError> as exc: raise HTTPException(status_code=..., detail=str(exc)) from exc`. Observed mappings include:

- `AuthenticationError` → `401 Unauthorized` (in `deps.get_auth_context`)
- `ValueError` from catalog/key validation → `400 Bad Request`
- `KeyError` (model not found) → `404 Not Found`
- `LlamaServerError` → `502 Bad Gateway` ("Failed to start local model")
- `FileNotFoundError` from runtime → `500 Internal Server Error`
- `VectorStoreError` from image OCR → `400 Bad Request`
- Upstream HTTP failures (OpenRouter, Hugging Face) → `502 Bad Gateway`

Status codes are chosen semantically: client input problems use 4xx, upstream/provider failures use 502, internal misconfiguration uses 500.

### Streaming endpoint behavior

`/v1/chat/completions` returns a `StreamingResponse` whose inner `event_stream()` coroutine wraps the LLM/RAG work in its own `try/except`, persisting partial state and emitting SSE error events rather than letting an unhandled exception escape mid-stream.

### Logging

A single root logger is configured in `main.py` via `logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")`. Modules obtain loggers with `logger = logging.getLogger(__name__)`. Errors that are recoverable (e.g. missing mmproj, `.env` sync failure during lifespan startup) are logged at `warning` level and execution continues; fatal conditions raise.

## Conventions and constraints

- **Descriptive convention:** Domain exceptions are raised by non-FastAPI layers (`src/*`) and translated to `HTTPException` only inside route handlers in `main.py` and `deps.py`. This keeps the orchestration layer framework-agnostic — consistent with the `ChatLLM` Protocol design described in `chat_session.py`.
- **Descriptive convention:** Exception chaining is used throughout (`raise ... from exc`) so original tracebacks are preserved.
- **Descriptive convention:** No global exception-handling middleware is installed; every route explicitly handles its expected exceptions. Uncaught exceptions fall through to FastAPI's default 500 handler.
- **No documented enforcement rule** was found (no lint config, test suite, or author guideline mandating a specific exception style); the patterns above are observed conventions rather than enforced rules.