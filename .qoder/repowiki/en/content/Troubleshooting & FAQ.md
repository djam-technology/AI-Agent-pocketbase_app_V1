# Troubleshooting & FAQ

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [main.py](file://FastAPI_services/main.py)
- [requirements.txt](file://FastAPI_services/requirements.txt)
- [deps.py](file://FastAPI_services/deps.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [models.json](file://Local_llm/models.json)
- [api.js](file://pb_public/js/api.js)
- [chat.js](file://pb_public/js/chat.js)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)
10. [Appendices](#appendices)

## Introduction
This document provides practical troubleshooting and frequently asked questions for the DjamAI PocketBase App V1. It focuses on installation, configuration, model loading, API connectivity, debugging FastAPI services, PocketBase database issues, local LLM runtime problems, performance tuning, known limitations, diagnostic techniques, and escalation paths. The goal is to help you resolve common failures quickly while understanding how the system works.

## Project Structure
The application consists of:
- A static web UI served by PocketBase under `pb_public/`.
- A FastAPI AI sidecar under `FastAPI_services/` that handles chat, retrieval, knowledge-base ingestion, and model management.
- Local models and embeddings under `Local_llm/`.
- A launcher script that starts both processes together.

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase :8090<br/>Static UI + Auth + Collections"]
Browser --> FAI["FastAPI :8001<br/>Chat / Retrieve / Build / Settings"]
FAI --> PB
FAI --> OR["OpenRouter (optional)"]
FAI --> LLAMA["llama-server (optional)<br/>Local GGUF"]
FAI --> ST["Sentence Transformers<br/>Local Embeddings"]
```

**Diagram sources**
- [start_pocketbase_app.sh:138-183](file://start_pocketbase_app.sh#L138-L183)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

**Section sources**
- [README.md:68-126](file://README.md#L68-L126)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

## Core Components
- FastAPI entrypoint and routes: `/health`, `/v1/chat/completions`, `/chat`, `/retrieve`, `/build`, and settings endpoints.
- Authentication dependency that validates the PocketBase JWT from the browser.
- PocketBase client wrapper for users, chathistory, documents, and embeddings.
- Chat session orchestration with optional RAG grounding.
- Retrieval over cosine similarity using stored vectors.
- Knowledge-base ingestion pipeline with OCR, chunking, embedding, and persistence.
- Local model catalog and llama-server lifecycle manager.

Key responsibilities:
- FastAPI routes validate inputs, enforce company scoping, and call business logic.
- `ChatSession` persists messages and composes prompts, optionally injecting retrieved context.
- `RAG` loads chunks, embeds queries, ranks hits, and returns context or hits.
- `VectorStore` extracts text, chunks it, embeds batches, and stores results.
- `llama_runtime` ensures a single managed `llama-server` process per model.

**Section sources**
- [main.py:512-800](file://FastAPI_services/main.py#L512-L800)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

## Architecture Overview
The browser authenticates against PocketBase and forwards its JWT to FastAPI. FastAPI uses the token to act as the logged-in user when reading/writing data. Chat replies can be grounded with retrieved knowledge-base chunks. Online models use OpenRouter; local models run through a managed `llama-server`.

```mermaid
sequenceDiagram
participant U as "User"
participant B as "Browser"
participant PB as "PocketBase"
participant FA as "FastAPI"
participant OR as "OpenRouter"
participant LM as "llama-server"
U->>B : Open chat page
B->>PB : Login (users collection)
PB-->>B : JWT + user record
B->>FA : POST /v1/chat/completions (Bearer PB JWT)
FA->>FA : Validate token via deps.get_auth_context()
alt provider = online
FA->>OR : Stream chat completions
OR-->>FA : Tokens
FA-->>B : SSE deltas
else provider = local
FA->>LM : Ensure model loaded
LM-->>FA : Client ready
FA->>LM : Generate reply
LM-->>FA : Reply
FA-->>B : SSE deltas
end
FA->>PB : Save user/assistant messages
```

**Diagram sources**
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [main.py:512-800](file://FastAPI_services/main.py#L512-L800)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

## Detailed Component Analysis

### FastAPI Service and Routes
Common failure points:
- Missing or invalid Authorization header.
- CORS mismatch between browser origin and `POCKETBASE_URL`.
- Invalid or missing `.env` keys such as `OPENROUTER_API_KEY`.
- Prompt file errors in `prompts.json`.

Diagnostics:
- Check `/health` for liveness.
- Inspect FastAPI logs for HTTP exceptions and request details.
- Verify CORS origins derived from `POCKETBASE_URL` and any `CORS_ORIGINS` entries.

```mermaid
flowchart TD
Start(["Request received"]) --> Auth["Extract Bearer token<br/>Validate with PocketBase"]
Auth --> |Valid| Route{"Route"}
Auth --> |Invalid| Err401["Return 401 Unauthorized"]
Route --> |Chat| ChatProc["Build prompt<br/>Call LLM backend"]
Route --> |Retrieve| RetProc["Load embeddings<br/>Embed query<br/>Rank hits"]
Route --> |Build| BuildProc["Extract text<br/>Chunk<br/>Embed<br/>Persist"]
ChatProc --> Persist["Save history"]
RetProc --> ReturnHits["Return context + hits"]
BuildProc --> MarkDone["Mark document processed"]
Persist --> End(["Response"])
ReturnHits --> End
MarkDone --> End
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [main.py:512-800](file://FastAPI_services/main.py#L512-L800)

**Section sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [main.py:512-800](file://FastAPI_services/main.py#L512-L800)

### Authentication Dependency
Symptoms:
- “Missing Authorization header” or “Authorization header must be: Bearer <pocketbase_token>.”
- 401 responses even after logging in.

Checks:
- Confirm the browser sends `Authorization: Bearer <token>`.
- Ensure `POCKETBASE_URL` matches the running PocketBase instance.
- Verify the token is not expired; re-login if needed.

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)

### PocketBase Client
Typical issues:
- Authentication refresh fails due to network or invalid token.
- Collection rules block reads/writes (company scoping).
- Missing or incorrect field names (for example, `chunk_text`).

Remedies:
- Re-authenticate and retry.
- Review PocketBase API rules for `chathistory`, `documents`, and `embeddings`.
- Ensure `chunk_text` exists in the `embeddings` collection.

**Section sources**
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)

### Chat Session Orchestration
Failure modes:
- No active session error when calling chat methods without starting/resuming a session.
- RAG retrieval failures cause ungrounded chat to be rejected intentionally.

Resolution:
- Always start or continue a session before sending messages.
- If RAG is enabled, ensure company/topic are set and retrievable.

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

### Retrieval (RAG)
Common causes of “No embeddings available”:
- `embeddings` List rule hides rows for other users in the same company.
- Mixed embedding providers/models within one company/topic.
- Query embedding client not configured for the stored metadata.

Fixes:
- Set `embeddings` List/View to `@request.auth.id != "" && company = @request.auth.company`.
- Use a single embedding provider/model per company/topic; rebuild if changed.
- Ensure an embedding client factory or OpenRouter client matches the stored metadata.

```mermaid
flowchart TD
QStart(["Search(query)"]) --> Load{"Chunks loaded?"}
Load --> |No| LoadEmb["Load embeddings by scope"]
LoadEmb --> Empty{"Any chunks?"}
Empty --> |No| ErrNo["Raise RAGError: no visible embeddings"]
Empty --> |Yes| Meta["Read provider/model from metadata"]
Meta --> One{"Single config?"}
One --> |No| ErrMix["Raise RAGError: mixed embedding models"]
One --> |Yes| EmbedQ["Embed query"]
EmbedQ --> Rank["Cosine similarity ranking"]
Rank --> TopK["Return top_k hits"]
```

**Diagram sources**
- [rag.py:139-230](file://FastAPI_services/src/rag.py#L139-L230)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

### Knowledge Base Ingestion
Issues:
- Tesseract not installed or OCR finds no readable text.
- Unsupported file formats or unreadable PDFs.
- Embedding batch failures or missing embedding client.
- Documents remain unprocessed because the `documents` Update rule denies the final update.

Actions:
- Install Tesseract and language packs (`eng+fra`).
- Prefer files with a text layer; scanned images may fail OCR.
- Ensure the correct embedding provider/model is selected.
- Fix PocketBase API rules so `documents.processed` can be updated.

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:176-552](file://FastAPI_services/src/vector_store.py#L176-L552)
- [README.md:362-410](file://README.md#L362-L410)

### Local Models and llama-server Runtime
Symptoms:
- “Failed to start local model” or 502 Bad Gateway.
- Model file missing or disabled in Settings.
- mmproj missing for vision-capable models.

Diagnosis:
- Verify the GGUF file exists under `Local_llm/`.
- Confirm the model is enabled in `Local_llm/models.json`.
- Check that `LLAMA_SERVER_HOST`/`LLAMA_SERVER_PORT` are reachable.
- Restart the app to reload the runtime.

```mermaid
classDiagram
class LlamaRuntime {
+ensure_model(model_path, mmproj_path) LlamaClient
+stop_runtime() void
}
class LlamaServerManager {
+start(replace_existing) void
+stop(also_by_port) string
+is_reachable() bool
+config LlamaConfig
}
class LlamaClient {
+from_config(config) LlamaClient
}
LlamaRuntime --> LlamaServerManager : "manages lifecycle"
LlamaRuntime --> LlamaClient : "returns client"
```

**Diagram sources**
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)

**Section sources**
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)
- [local_models_catalog.py:158-209](file://FastAPI_services/src/local_models_catalog.py#L158-L209)
- [local_models_catalog.py:212-389](file://FastAPI_services/src/local_models_catalog.py#L212-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

### Frontend JavaScript Integration
Common issues:
- AI service URL mismatch or CORS rejection.
- Streaming not available in some browsers.
- Image attachment validation failures.

Checks:
- Confirm `window.AI_SERVICE_URL` is generated correctly by the launcher.
- Verify CORS allows the page origin and loopback aliases.
- Ensure images are PNG/JPG/WEBP and under 8 MB.

**Section sources**
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [chat.js:364-440](file://pb_public/js/chat.js#L364-L440)

## Dependency Analysis
FastAPI depends on:
- `deps.get_auth_context` for authentication.
- `PocketBaseClient` for persistence.
- `ChatSession` for conversation orchestration.
- `RAG` for retrieval.
- `VectorStore` for ingestion.
- `llama_runtime` for local model lifecycle.
- `local_models_catalog` for GGUF management.

```mermaid
graph LR
Main["main.py"] --> Deps["deps.py"]
Main --> PBC["pocketbase_client.py"]
Main --> CS["chat_session.py"]
Main --> RAG["rag.py"]
Main --> VS["vector_store.py"]
Main --> LR["llama_runtime.py"]
Main --> LMC["local_models_catalog.py"]
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)

**Section sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)

## Performance Considerations
- Slow responses:
  - Reduce `rag_top_k` and `top_k` to limit vector comparisons.
  - Use smaller local GGUF models (around 0.4–1.1 GB) for CPU inference.
  - Avoid large image attachments; keep under 8 MB.
- Memory usage:
  - Limit concurrent streaming requests; each local model runs in a single managed server process.
  - Keep chunk sizes reasonable; default 1,000 tokens with 200-token overlap balances quality and memory.
- Concurrent requests:
  - Online models stream tokens; avoid overwhelming OpenRouter by limiting parallel calls.
  - Local models restart only when the model path or mmproj changes; switching models triggers a controlled restart.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide

### Installation Problems
- PocketBase executable not found:
  - Ensure `POCKETBASE_DIR` points to the folder containing the `pocketbase` binary.
  - The launcher checks for the executable and prints instructions if missing.
- Python environment missing:
  - Create and activate the virtual environment under `FastAPI_services/.venv`.
  - Install dependencies from `requirements.txt`.
- Tesseract not installed:
  - Install `tesseract-ocr` plus English and French language packs.
  - On Windows, add the install folder to `PATH`.

**Section sources**
- [start_pocketbase_app.sh:86-118](file://start_pocketbase_app.sh#L86-L118)
- [README.md:217-240](file://README.md#L217-L240)
- [requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)

### Configuration Errors
- Missing `OPENROUTER_API_KEY`:
  - Add the key in Settings → Online models or in `.env`.
  - Without it, online chat and embeddings are unavailable.
- CORS mismatch:
  - FastAPI derives allowed origins from `POCKETBASE_URL`; ensure the browser origin matches.
  - Use `CORS_ORIGINS` for reverse proxy setups.
- Prompt file errors:
  - `prompts.json` must be valid JSON; restart the app after editing.

**Section sources**
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [README.md:124-136](file://README.md#L124-L136)

### Model Loading Failures
- Local model not found or disabled:
  - Confirm the GGUF file exists under `Local_llm/`.
  - Enable the model in Settings; check `Local_llm/models.json`.
- mmproj missing for vision:
  - Upload the projector file; the UI marks vision capability when present.
- llama-server startup failure:
  - Check `LLAMA_SERVER_HOST`/`LLAMA_SERVER_PORT` reachability.
  - Restart the app to reset the managed runtime.

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)
- [local_models_catalog.py:158-209](file://FastAPI_services/src/local_models_catalog.py#L158-L209)

### API Connection Issues
- 401 Unauthorized:
  - Ensure the browser sends `Authorization: Bearer <token>`.
  - Re-login if the token expired.
- 502 Bad Gateway:
  - OpenRouter unreachable or model list check failed.
  - Local model failed to start; verify GGUF and runtime.
- CORS blocked:
  - Align `POCKETBASE_URL` with the page origin; adjust `CORS_ORIGINS` if behind a proxy.

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

### PocketBase Database Problems
- “No embeddings available” for another user in the same company:
  - Set `embeddings` List/View to `@request.auth.id != "" && company = @request.auth.company`.
- Document visible but deletion reports “not found”:
  - Verify the `documents` Delete rule is company-scoped.
- Unprocessed documents:
  - Ensure the `documents` Update rule allows setting `processed=true`.

**Section sources**
- [README.md:362-410](file://README.md#L362-L410)
- [rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)

### Local LLM Runtime Issues
- Model switch causes restart:
  - The runtime stops the previous server and starts a new one when the model or mmproj changes.
- Vision not detected:
  - The UI shows vision only when the mmproj file resolves and exists.

**Section sources**
- [llama_runtime.py:37-107](file://FastAPI_services/src/llama_runtime.py#L37-L107)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

### Diagnostic Tools and Log Analysis
- Health check:
  - Call `http://<AI_SERVICE_HOST>:<AI_SERVICE_PORT>/health`.
- Logs:
  - FastAPI logs include timestamps, levels, module names, and messages.
  - Look for authentication errors, HTTP exceptions, and RAG/vector store errors.
- Frontend diagnostics:
  - Check browser console for CORS and fetch errors.
  - Confirm `window.AI_SERVICE_URL` is set by the launcher.

**Section sources**
- [main.py:64-68](file://FastAPI_services/main.py#L64-L68)
- [main.py:512-515](file://FastAPI_services/main.py#L512-L515)
- [api.js:10-24](file://pb_public/js/api.js#L10-L24)

### Frequently Asked Questions
- What happens if RAG retrieval fails?
  - Chat refuses to answer without grounding and raises an error instead of continuing blindly.
- Can I mix embedding providers in one knowledge base?
  - No. Each company/topic must use a single embedding provider/model; rebuild if changing.
- Why does my image attachment fail?
  - Only PNG/JPG/WEBP under 8 MB are accepted; Tesseract must find readable text.
- How do I share knowledge bases across users?
  - Set the exact same `users.company` string for all users and ensure API rules allow company-scoped access.

**Section sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176)
- [chat.js:364-440](file://pb_public/js/chat.js#L364-L440)
- [README.md:394-402](file://README.md#L394-L402)

### Known Limitations and Workarounds
- No native vector index in PocketBase; similarity is computed in Python.
- Retrieved context helps but does not guarantee perfect interpretation by small local models.
- Chat images are read as text; blurry images or handwriting may fail.
- `prompts.json` requires a restart to take effect.

Workarounds:
- Use stronger chat models for exact details.
- Provide clearer images and ensure a text layer in PDFs.
- Restart the app after editing prompts.

**Section sources**
- [README.md:503-512](file://README.md#L503-L512)

### Escalation Procedures
- If authentication or CORS issues persist:
  - Verify `POCKETBASE_URL`, `CORS_ORIGINS`, and browser-origin alignment.
- If OpenRouter integration fails:
  - Confirm the API key is active and the model id is listed by OpenRouter.
- If local models fail repeatedly:
  - Validate GGUF filenames, enablement in `models.json`, and `LLAMA_SERVER_*` settings.
- For complex database rule issues:
  - Review `chathistory`, `documents`, and `embeddings` API rules in PocketBase Admin.

[No sources needed since this section summarizes operational steps]

## Conclusion
Most failures stem from configuration mismatches, missing dependencies, or restrictive API rules. Use the health endpoint, logs, and the checks above to isolate issues quickly. For RAG, ensure consistent embedding providers and correct company scoping. For local models, confirm GGUF presence and runtime reachability. When in doubt, restart the app and revalidate the environment.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Quick Checklist
- Start services with `./start_pocketbase_app.sh`.
- Confirm `/health` returns `ok`.
- Verify `OPENROUTER_API_KEY` if using online models.
- Ensure Tesseract is installed for OCR.
- Check `Local_llm/models.json` for enabled local models.
- Validate PocketBase API rules for company-scoped access.

**Section sources**
- [start_pocketbase_app.sh:138-183](file://start_pocketbase_app.sh#L138-L183)
- [main.py:512-515](file://FastAPI_services/main.py#L512-L515)
- [README.md:217-240](file://README.md#L217-L240)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)
- [README.md:362-410](file://README.md#L362-L410)