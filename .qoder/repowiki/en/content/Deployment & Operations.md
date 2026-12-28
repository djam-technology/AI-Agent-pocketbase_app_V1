# Deployment & Operations

<cite>
**Referenced Files in This Document**
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [README.md](file://README.md)
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/requirements.txt](file://FastAPI_services/requirements.txt)
- [pb_hooks/no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
- [pb_public/js/api.js](file://pb_public/js/api.js)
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
This document provides production deployment and operations guidance for the DjamAI PocketBase App V1. It explains how to install dependencies, orchestrate services with `start_pocketbase_app.sh`, configure security, monitor and log behavior, optimize performance, plan capacity, back up data, and troubleshoot common issues. The application consists of:
- A PocketBase web app that serves static UI, authentication, and collections.
- A FastAPI AI sidecar that handles chat, retrieval, knowledge-base ingestion, and model management.
- Optional local or online language models and embedding providers.

The launcher script starts both processes together, validates health, writes runtime configuration into the static folder, and ensures coordinated shutdown.

## Project Structure
The repository is organized around two runtime services plus shared assets:
- `pb_public/` contains the static web pages and client-side JavaScript used by the browser.
- `pb_hooks/` contains a PocketBase hook that disables caching for the web app.
- `FastAPI_services/` contains the FastAPI application, Python dependencies, prompts, and source modules.
- `Local_llm/` holds GGUF files, embedding model metadata, and optional llama.cpp build artifacts.
- `PocketBase/` holds the PocketBase executable and its local database directory.
- `start_pocketbase_app.sh` orchestrates startup, environment loading, health checks, and cleanup.

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase :8090<br/>Static UI + Auth + Collections"]
Browser --> FAI["FastAPI :8001<br/>Chat / Retrieve / Build / Settings"]
PB --> PBD["PocketBase Data<br/>pb_data/"]
FAI --> PB
FAI --> OR["OpenRouter API<br/>(optional)"]
FAI --> LLM["llama-server<br/>(optional local GGUF)"]
FAI --> ST["Sentence Transformers<br/>(local embeddings)"]
FAI --> TESS["Tesseract OCR<br/>(images and scanned PDFs)"]
```

**Diagram sources**
- [start_pocketbase_app.sh:138-189](file://start_pocketbase_app.sh#L138-L189)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [FastAPI_services/main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [FastAPI_services/main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)

**Section sources**
- [README.md:68-122](file://README.md#L68-L122)
- [README.md:156-170](file://README.md#L156-L170)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

## Core Components
- PocketBase service: Serves the web app from `pb_public/`, manages users, chat history, documents, and embeddings. Its executable path and data directory are controlled by `POCKETBASE_DIR`.
- FastAPI service: Implements `/health`, `/chat`, `/v1/chat/completions`, `/retrieve`, `/build`, and settings endpoints. It derives CORS origins from `POCKETBASE_URL`, reads `.env`, and coordinates with OpenRouter, local GGUF models via `llama-server`, and local Sentence Transformers embeddings.
- Launcher script: Loads `.env`, validates required binaries and Python packages, starts PocketBase, waits for health, generates `app-config.js`, starts FastAPI, and traps signals for clean shutdown.

Key operational responsibilities:
- Environment isolation through `.env` and generated `pb_public/app-config.js`.
- Health-based readiness before starting the AI service.
- Coordinated process lifecycle and error reporting.

**Section sources**
- [start_pocketbase_app.sh:17-59](file://start_pocketbase_app.sh#L17-L59)
- [start_pocketbase_app.sh:86-118](file://start_pocketbase_app.sh#L86-L118)
- [start_pocketbase_app.sh:120-196](file://start_pocketbase_app.sh#L120-L196)
- [FastAPI_services/main.py:64-86](file://FastAPI_services/main.py#L64-L86)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Architecture Overview
The runtime architecture separates concerns between authentication and persistence (PocketBase) and AI workloads (FastAPI). The browser talks to PocketBase for login and stored data, and to FastAPI for chat, retrieval, and knowledge-base builds. FastAPI then calls OpenRouter, a local GGUF model, local embeddings, or Tesseract depending on configuration.

```mermaid
sequenceDiagram
participant User as "Browser"
participant PB as "PocketBase : 8090"
participant FA as "FastAPI : 8001"
participant OR as "OpenRouter"
participant LS as "llama-server"
participant DB as "PocketBase Collections"
User->>PB : GET / (static UI)
User->>PB : POST /auth/* (login)
User->>FA : POST /v1/chat/completions (Bearer PB JWT)
FA->>DB : Load session and user context
alt RAG enabled
FA->>DB : Search embeddings by company/topic
DB-->>FA : Top-k chunks
end
alt Online model
FA->>OR : Chat request
OR-->>FA : Tokens
else Local model
FA->>LS : Chat request
LS-->>FA : Tokens
end
FA-->>User : SSE token stream
FA->>DB : Persist assistant reply
```

**Diagram sources**
- [FastAPI_services/main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [FastAPI_services/main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [FastAPI_services/main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [pb_public/js/api.js:259-361](file://pb_public/js/api.js#L259-L361)

## Detailed Component Analysis

### Service Orchestration with start_pocketbase_app.sh
The launcher script performs these steps:
- Resolves project paths and loads `.env`.
- Strips carriage returns and quotes from environment values.
- Exports host/port variables and optional Llama settings only when set.
- Generates `pb_public/app-config.js` so the frontend knows the AI service port without hardcoding it.
- Validates the PocketBase binary and FastAPI entry point.
- Locates a working Python interpreter and verifies `uvicorn` is installed.
- Starts PocketBase with `--http`, `--publicDir`, `--hooksDir`, and hooks watching.
- Polls `${POCKETBASE_URL}/api/health` until healthy or timeout.
- Starts FastAPI using `uvicorn main:app` with configured host and port.
- Traps `EXIT`, `INT`, and `TERM` to stop both child processes cleanly.
- Waits for either child to exit and propagates the exit code.

Operational notes:
- Use separate loopback IPs and ports per project to avoid origin collisions.
- Ensure `.env` exists and contains required keys such as `OPENROUTER_API_KEY` if online features are needed.
- Restart the script after editing `prompts.json`; uvicorn does not auto-reload.

```mermaid
flowchart TD
Start(["Start Script"]) --> LoadEnv["Load .env and strip CR/quotes"]
LoadEnv --> GenConfig["Generate pb_public/app-config.js"]
GenConfig --> ValidateBinaries["Validate PocketBase binary and FastAPI main.py"]
ValidateBinaries --> FindPython["Find Python and verify uvicorn"]
FindPython --> StartPB["Start PocketBase serve"]
StartPB --> HealthCheck{"Health OK?"}
HealthCheck --> |No| FailPB["Exit with error"]
HealthCheck --> |Yes| StartFA["Start FastAPI uvicorn"]
StartFA --> WaitChildren["Wait for either child to exit"]
WaitChildren --> Cleanup["Stop remaining child process"]
Cleanup --> End(["Exit with status"])
```

**Diagram sources**
- [start_pocketbase_app.sh:17-59](file://start_pocketbase_app.sh#L17-L59)
- [start_pocketbase_app.sh:61-77](file://start_pocketbase_app.sh#L61-L77)
- [start_pocketbase_app.sh:86-118](file://start_pocketbase_app.sh#L86-L118)
- [start_pocketbase_app.sh:120-196](file://start_pocketbase_app.sh#L120-L196)

**Section sources**
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)
- [README.md:88-103](file://README.md#L88-L103)
- [README.md:285-307](file://README.md#L285-L307)

### FastAPI Security, CORS, and Authentication
FastAPI enforces:
- CORS derived from `POCKETBASE_URL`, including loopback aliases and any explicit `CORS_ORIGINS`.
- Bearer PocketBase JWT for protected routes.
- Company scoping for knowledge-base operations.
- Validation of OpenRouter model IDs against the active key.
- Error mapping for upstream failures to HTTP 502 where appropriate.

Security considerations:
- Do not expose FastAPI directly to untrusted networks; route through a reverse proxy with TLS termination.
- Keep `POCKETBASE_URL` accurate so CORS matches the public origin.
- Restrict access to admin endpoints and secrets at the network layer.

**Section sources**
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [FastAPI_services/main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [FastAPI_services/main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [FastAPI_services/main.py:329-352](file://FastAPI_services/main.py#L329-L352)

### Knowledge Base Build Flow
The build endpoint:
- Requires company and topic.
- Checks existing embedding provider/model metadata for the company/topic pair.
- Creates a vector store and ingests the uploaded file into `documents` and `embeddings`.
- Returns a summary once chunk embedding succeeds and the document is marked processed.

```mermaid
flowchart TD
Entry(["POST /build"]) --> Validate["Validate company, topic, file"]
Validate --> CheckMeta["Check existing embedding metadata"]
CheckMeta --> Conflict{"Model mismatch?"}
Conflict --> |Yes| ReturnConflict["Return 409 conflict"]
Conflict --> |No| StoreInit["Initialize VectorStore"]
StoreInit --> TempFile["Write upload to temp dir"]
TempFile --> Embed["Embed chunks and store in PocketBase"]
Embed --> MarkProcessed["Set documents.processed = true"]
MarkProcessed --> Summary["Return build summary"]
```

**Diagram sources**
- [FastAPI_services/main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)

**Section sources**
- [FastAPI_services/main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [README.md:137-147](file://README.md#L137-L147)

### Streaming Chat Flow
Streaming chat:
- Accepts messages, optional images, and RAG options.
- Performs OCR on attached images when present.
- Builds a chat session, optionally retrieves context, and streams tokens back as Server-Sent Events.
- Persists assistant replies even if the client aborts mid-stream.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant FA as "FastAPI /v1/chat/completions"
participant CS as "ChatSession"
participant RAG as "RAG"
participant PB as "PocketBase"
participant LLM as "Online or Local Model"
Client->>FA : POST messages + session_id + rag flags
FA->>FA : Validate inputs and OCR image
FA->>CS : begin_turn(user text)
opt RAG enabled
FA->>RAG : search(company, topic, query)
RAG->>PB : Query embeddings
PB-->>RAG : Top-k chunks
RAG-->>FA : Context
end
FA->>LLM : Generate/stream deltas
LLM-->>FA : Token deltas
FA-->>Client : SSE events
FA->>CS : finish_turn(reply)
CS->>PB : Persist assistant row
```

**Diagram sources**
- [FastAPI_services/main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [pb_public/js/api.js:259-361](file://pb_public/js/api.js#L259-L361)

**Section sources**
- [FastAPI_services/main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [README.md:114-121](file://README.md#L114-L121)

### Static Caching Hook
A PocketBase JS hook sets `Cache-Control: no-store` for all static responses except `/api/` and `/_/`. This prevents stale frontend execution when another project later uses the same address.

**Section sources**
- [pb_hooks/no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)
- [README.md:99-103](file://README.md#L99-L103)

## Dependency Analysis
Runtime dependencies include:
- Python packages defined in `requirements.txt`.
- External tools: PocketBase executable, Tesseract OCR, optional llama.cpp `llama-server`.
- Optional third-party APIs: OpenRouter.

```mermaid
graph LR
Req["requirements.txt"] --> FastAPI["FastAPI app"]
FastAPI --> PocketBaseSDK["pocketbase SDK"]
FastAPI --> Requests["requests"]
FastAPI --> Uvicorn["uvicorn"]
FastAPI --> Embedding["sentence-transformers"]
FastAPI --> OCR["pytesseract"]
FastAPI --> Docs["pypdf / pymupdf / python-docx / openpyxl / xlrd"]
FastAPI --> Tokens["tiktoken / numpy"]
FastAPI --> Env["python-dotenv"]
```

**Diagram sources**
- [FastAPI_services/requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)
- [FastAPI_services/main.py:1-61](file://FastAPI_services/main.py#L1-L61)

**Section sources**
- [FastAPI_services/requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)
- [FastAPI_services/main.py:1-61](file://FastAPI_services/main.py#L1-L61)

## Performance Considerations
- Prefer small single-file instruct GGUF models for CPU-only local chat. Models around 0.4–1.1 GB load faster and respond more quickly than larger models.
- Tune sampling parameters for image OCR turns to reduce hallucination and repetition.
- Use RAG top_k judiciously; higher values increase retrieval cost and prompt size.
- Avoid rebuilding knowledge bases unnecessarily; ensure the correct embedding provider/model is selected to prevent conflicts.
- Keep Tesseract language packs minimal for the languages you need.
- Monitor memory usage when loading large GGUF files or embedding models.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- PocketBase health check fails:
  - Verify `POCKETBASE_HOST`, `POCKETBASE_PORT`, and `POCKETBASE_URL`.
  - Confirm the executable exists at `POCKETBASE_DIR/pocketbase`.
  - Check logs printed by the script during polling.
- No Python environment found:
  - Create a virtual environment under `FastAPI_services/.venv` and install requirements.
  - Ensure `uvicorn` is importable by the selected Python interpreter.
- CORS errors from the browser:
  - Ensure `POCKETBASE_URL` matches the origin served by your reverse proxy.
  - Add explicit `CORS_ORIGINS` entries if serving from a different hostname or port.
- OpenRouter model validation fails:
  - Confirm the active key has access to the requested model or embedding model.
  - Re-check the model ID format and availability.
- Knowledge base delete returns “not found”:
  - Verify the `documents` Delete rule is company-scoped.
  - For processed documents, ensure permission to list and delete embedding chunks or configure cascade deletes.
- Stale frontend behavior:
  - The hook already sets `Cache-Control: no-store` for static assets. Clear browser cache if necessary.

**Section sources**
- [start_pocketbase_app.sh:86-118](file://start_pocketbase_app.sh#L86-L118)
- [start_pocketbase_app.sh:150-174](file://start_pocketbase_app.sh#L150-L174)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [FastAPI_services/main.py:591-631](file://FastAPI_services/main.py#L591-L631)
- [README.md:362-410](file://README.md#L362-L410)
- [pb_hooks/no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Conclusion
Deploying DjamAI PocketBase App V1 requires careful setup of PocketBase, FastAPI, Python dependencies, and optional external tools. Use `start_pocketbase_app.sh` for consistent orchestration, validate environment configuration, and secure the stack behind a reverse proxy with TLS. Monitor health endpoints, tune model choices, and follow backup procedures for the PocketBase database and local model files. Apply the troubleshooting guidance above to resolve common deployment issues efficiently.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Production Deployment Procedures
- Install prerequisites:
  - Python 3.12+ and `uv`.
  - Bash shell.
  - PocketBase 0.39.x executable placed under `PocketBase/`.
  - Tesseract OCR installed and discoverable by `pytesseract`.
- Prepare the Python environment:
  - Create a virtual environment under `FastAPI_services/.venv`.
  - Install dependencies from `requirements.txt`.
- Configure `.env`:
  - Set `POCKETBASE_HOST`, `POCKETBASE_PORT`, `POCKETBASE_URL`.
  - Set `AI_SERVICE_HOST`, `AI_SERVICE_PORT`.
  - Set `OPENROUTER_API_KEY` if using online models.
  - Optionally set `LLAMA_SERVER_*` variables.
- Start the application:
  - Run `./start_pocketbase_app.sh` from the project root.
  - Open the chat URL printed by the script.
- One-time PocketBase setup:
  - Create a superuser in Admin.
  - Create collections and API rules as documented.

**Section sources**
- [README.md:172-215](file://README.md#L172-L215)
- [README.md:241-267](file://README.md#L241-L267)
- [README.md:268-410](file://README.md#L268-L410)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

### Monitoring and Logging Strategies
- Health endpoints:
  - FastAPI liveness: `GET /health`.
  - PocketBase health: `${POCKETBASE_URL}/api/health`.
- Application logging:
  - FastAPI configures basic logging with timestamps and levels.
  - Errors from streaming chat and build operations are logged with exception details.
- Operational monitoring:
  - Use a process supervisor to restart failed services.
  - Collect stdout/stderr from both PocketBase and FastAPI.
  - Track response times and error rates for `/v1/chat/completions`, `/chat`, `/retrieve`, and `/build`.

**Section sources**
- [FastAPI_services/main.py:64-68](file://FastAPI_services/main.py#L64-L68)
- [FastAPI_services/main.py:1061-1074](file://FastAPI_services/main.py#L1061-L1074)
- [FastAPI_services/main.py:1140-1151](file://FastAPI_services/main.py#L1140-L1151)
- [FastAPI_services/main.py:1274-1279](file://FastAPI_services/main.py#L1274-L1279)

### Backup and Recovery Procedures
- PocketBase database:
  - Stop PocketBase before copying `pb_data/` to avoid corruption.
  - Back up the entire `pb_data/` directory associated with `POCKETBASE_DIR`.
  - Restore by placing the backed-up `pb_data/` next to the executable and restarting.
- Local model files:
  - Back up `Local_llm/` contents, including GGUF files and `models.json`.
  - Back up embedding model caches under `Local_llm/` if used.
- Configuration:
  - Back up `.env` securely; it may contain API keys.
  - Back up `prompts.json` if customized.

**Section sources**
- [README.md:483-487](file://README.md#L483-L487)
- [start_pocketbase_app.sh:138-147](file://start_pocketbase_app.sh#L138-L147)

### Security Hardening, SSL/TLS, and Firewall Requirements
- Reverse proxy:
  - Terminate TLS at a reverse proxy and forward to localhost ports.
  - Ensure `POCKETBASE_URL` reflects the public HTTPS origin.
  - Add explicit `CORS_ORIGINS` if the proxy changes the origin.
- Network exposure:
  - Bind PocketBase and FastAPI to loopback unless explicitly proxied.
  - Restrict firewall rules to allow only the proxy and internal clients.
- Secrets:
  - Keep `.env` out of version control.
  - Rotate OpenRouter keys regularly.
- Frontend caching:
  - The hook disables caching for static assets; confirm it remains active.

**Section sources**
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [pb_hooks/no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)
- [README.md:88-103](file://README.md#L88-L103)

### Capacity Planning Guidelines
- CPU-only local chat:
  - Choose models around 0.4–1.1 GB for reasonable latency.
  - Expect slower responses for larger models; avoid multi-shard checkpoints.
- Memory:
  - Allocate sufficient RAM for the selected GGUF and embedding model.
  - Monitor peak memory during knowledge-base builds.
- Concurrency:
  - Scale FastAPI workers horizontally behind a reverse proxy.
  - Limit concurrent streaming sessions based on available CPU and memory.
- Storage:
  - Plan disk space for `pb_data/`, model weights, and temporary uploads.
  - Implement retention policies for chat history and embeddings.

**Section sources**
- [README.md:441-459](file://README.md#L441-L459)
- [FastAPI_services/main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)