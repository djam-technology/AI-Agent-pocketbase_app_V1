---
kind: logging_system
name: Python stdlib `logging` with per-module loggers and a single root configuration in FastAPI sidecar
category: logging_system
scope:
    - '**'
source_files:
    - FastAPI_services/main.py
    - FastAPI_services/src/chat_session.py
    - FastAPI_services/src/llama/llama_client.py
    - FastAPI_services/src/llama/llama_server_manager.py
    - FastAPI_services/src/llama_runtime.py
    - FastAPI_services/src/local_embedding_client.py
    - FastAPI_services/src/local_models_catalog.py
    - FastAPI_services/src/openrouter_client.py
    - FastAPI_services/src/pocketbase_client.py
    - FastAPI_services/src/rag.py
    - FastAPI_services/src/vector_store.py
---

## What system is used

The repository uses Python's standard-library `logging` module — no third-party framework (no `loguru`, `structlog`, or custom logger package). The FastAPI sidecar (`FastAPI_services/`) is the only place that configures logging; PocketBase hooks (`pb_hooks/no-cache.pb.js`) and the static frontend (`pb_public/js/*.js`) contain no logging calls at all.

## Key files

- `FastAPI_services/main.py` — the single entry point that calls `logging.basicConfig(...)` once at import time and defines the process-wide format and level.
- Every other Python module under `FastAPI_services/src/` follows the same pattern: `import logging` + `logger = logging.getLogger(__name__)` at module top, then `logger.info/warning/error/exception(...)` throughout.

Modules that define their own module-level logger (verified by grep):
`main.py`, `src/chat_session.py`, `src/llama/llama_client.py`, `src/llama/llama_server_manager.py`, `src/llama_runtime.py`, `src/local_embedding_client.py`, `src/local_models_catalog.py`, `src/openrouter_client.py`, `src/pocketbase_client.py`, `src/rag.py`, `src/vector_store.py`.

## Architecture and conventions

**Root configuration.** A single call in `main.py` sets up the root logger:

```python
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
```

This means every module logger inherits `INFO` severity and the timestamped `[LEVEL] name: message` format from the root handler. There is no file sink, no JSON formatter, no structured-field convention — output goes to stderr via the default `StreamHandler`.

**Per-module loggers.** Each module obtains its logger via `logging.getLogger(__name__)`, so the `%(name)s` field in the format string resolves to the dotted module path (e.g. `src.chat_session`, `src.llama.llama_client`). This is the mechanism by which log lines are attributed to their source module.

**Level usage observed across the codebase:**
- `logger.info(...)` for lifecycle events — session start/clear, model load, server startup/shutdown, catalog mutations (e.g. `"Started new session %s for user %s"`, `"LlamaClient initialized (base_url=%s)"`, `"Added local model %s (%s)"`).
- `logger.warning(...)` for recoverable anomalies — missing mmproj projector, corrupt `models.json`, failed `.env` sync, llama-server shutdown errors.
- `logger.error(...)` for request-scoped failures surfaced to callers — retrieve/build failures, embedding-model verification failures.
- `logger.exception(...)` inside `except` blocks for unexpected/unhandled paths — streaming chat failure, partial-reply persistence failure, RAG retrieval failure (which then refuses ungrounded chat).

**Message style.** Log messages use `%`-style lazy formatting (`logger.info("...%s", value)`) rather than f-strings, consistent with stdlib best practice. No structured key-value pairs, no correlation IDs, no request-ID propagation — logs are plain human-readable text.

**No log-level override.** There is no environment variable (e.g. `LOG_LEVEL`) read to adjust verbosity; the level is hard-coded to `INFO` in `basicConfig`. Operators change verbosity by editing `main.py` or by attaching their own handlers before importing the app.

## Conventions and constraints

- **Observed convention:** every Python module that emits log output declares `logger = logging.getLogger(__name__)` at module scope and never instantiates ad-hoc loggers. This pattern holds uniformly across all 11 modules that log.
- **Observed convention:** `logger.exception(...)` is used inside `except` blocks where the traceback matters (streaming chat, RAG retrieval, partial persistence); `logger.error(...)` is used where the exception object alone suffices as context.
- **Scope limit:** this convention applies only to the FastAPI sidecar. The PocketBase JS hook and browser-side JavaScript do not participate in this logging system — they contain zero `console.log/debug/error/warn` calls in `pb_hooks/` and `pb_public/js/`.
- **Not enforced:** there is no lint rule, test, or CI check that verifies logger naming or level choice; the conventions above are descriptive of what the code does, not prescriptive rules stated anywhere in the repo.