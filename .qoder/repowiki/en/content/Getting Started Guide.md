# Getting Started Guide

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [.env.example](file://.env.example)
- [FastAPI_services/requirements.txt](file://FastAPI_services/requirements.txt)
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/src/vector_store.py](file://FastAPI_services/src/vector_store.py)
- [FastAPI_services/src/pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [pb_public/knowledge.html](file://pb_public/knowledge.html)
- [pb_public/js/knowledge.js](file://pb_public/js/knowledge.js)
- [pb_public/js/api.js](file://pb_public/js/api.js)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [System Requirements](#system-requirements)
3. [Installation Steps](#installation-steps)
4. [Environment Configuration](#environment-configuration)
5. [Initial Setup and First Run](#initial-setup-and-first-run)
6. [Startup Process](#startup-process)
7. [First-Run Tutorial](#first-run-tutorial)
8. [Verification Steps](#verification-steps)
9. [Troubleshooting Guide](#troubleshooting-guide)
10. [Conclusion](#conclusion)

## Introduction
DjamAI PocketBase App V1 is a self-contained AI chat application. You sign in, choose a language model, and talk to it. Replies can use a company knowledge base, and attached images are read as text before the model answers. The app consists of:
- A static web UI served by PocketBase.
- A FastAPI AI service that handles chat, retrieval, and knowledge-base builds.
- Optional local or online language models and embedding providers.

This guide walks you through installation, configuration, startup, first run, and troubleshooting.

## System Requirements
Install these tools before running the app:
- Python 3.12+
- Node.js (for general development; the runtime uses Python and Bash)
- Tesseract OCR for image text extraction
- PocketBase 0.39.x executable
- Bash (Linux/macOS; Windows users should use WSL or Git Bash)
- `uv` for installing Python dependencies

The project’s Python dependencies include FastAPI, Uvicorn, PocketBase SDK, PDF and Office document libraries, Tesseract wrapper, and Sentence Transformers.

**Section sources**
- [README.md:178-215](file://README.md#L178-L215)
- [FastAPI_services/requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)

## Installation Steps
Follow these steps on a new machine:
1. Install Python 3.12+, `uv`, Bash, and Tesseract OCR.
2. Download PocketBase 0.39.x and place it under `PocketBase/`.
3. Create a Python virtual environment inside `FastAPI_services/` and install requirements with `uv pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and fill in secrets and paths.
5. Start the app once to create collections and API rules.

```mermaid
flowchart TD
A["Install Python 3.12+, uv, Bash"] --> B["Install Tesseract OCR"]
B --> C["Place PocketBase 0.39.x under PocketBase/"]
C --> D["Create .venv and install requirements"]
D --> E["Copy .env.example to .env and configure"]
E --> F["Start app once to set up collections"]
```

[No sources needed since this diagram shows conceptual workflow, not actual code structure]

**Section sources**
- [README.md:178-215](file://README.md#L178-L215)
- [README.md:217-240](file://README.md#L217-L240)
- [README.md:241-266](file://README.md#L241-L266)
- [README.md:268-272](file://README.md#L268-L272)

## Environment Configuration
Use `.env.example` as a template. The app reads only `.env`; `.env.example` is not used at runtime.

Key settings:
- `POCKETBASE_DIR`: Path to the PocketBase folder containing the executable.
- `POCKETBASE_HOST`, `POCKETBASE_PORT`: Host and port where PocketBase serves the web app and API (`--http`). Defaults are `127.0.0.1` and `8090`.
- `POCKETBASE_URL`: Full URL the launcher health-checks and the origin FastAPI derives its CORS policy from. If unset, it is computed as `http://${POCKETBASE_HOST}:${POCKETBASE_PORT}`.
- `AI_SERVICE_HOST`, `AI_SERVICE_PORT`: Where FastAPI listens. Defaults are `127.0.0.1` and `8001`.
- `LLAMA_SERVER_BIN`, `LLAMA_SERVER_HOST`, `LLAMA_SERVER_PORT`: Local llama-server settings.
- `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL`: Online model settings.
- `LOCAL_EMBEDDING_MODEL`: Default local embedding model.

On each start, the launcher writes `pb_public/app-config.js` so the frontend knows which port the AI service uses. The generated file sets `window.AI_SERVICE_URL` using the page's own hostname plus `AI_SERVICE_PORT`, so no address is hardcoded in the frontend JavaScript. CORS is derived from `POCKETBASE_URL`, plus loopback aliases (`127.0.0.1`/`localhost`) and any `CORS_ORIGINS` entries.

### Multi-Instance Deployment Support
To run multiple instances side-by-side on the same machine, give each instance its own loopback IP and/or ports in its `.env`. Different IPs are separate browser origins, so logins and caches never mix. For example:

| Setting | Instance A (default) | Instance B (example) |
|---------|----------------------|----------------------|
| `POCKETBASE_HOST` | `127.0.0.1` | `127.0.0.2` |
| `POCKETBASE_PORT` | `8090` | `8095` |
| `POCKETBASE_URL` | `http://127.0.0.1:8090` | `http://127.0.0.2:8095` |
| `AI_SERVICE_HOST` | `127.0.0.1` | `127.0.0.2` |
| `AI_SERVICE_PORT` | `8001` | `8005` |
| `LLAMA_SERVER_HOST` | `127.0.0.1` | `127.0.0.2` |
| `LLAMA_SERVER_PORT` | `8080` | `8085` |

Paths in `.env` are relative to the project folder, so each copy can live in its own directory. `.venv/`, `pb_data/`, and model weights are machine-specific and not in Git; recreate `.venv` on a new PC.

```mermaid
graph TB
Env[".env<br/>POCKETBASE_HOST/PORT<br/>AI_SERVICE_HOST/PORT"] --> Launcher["start_pocketbase_app.sh"]
Launcher --> GenCfg["Generate pb_public/app-config.js<br/>with window.AI_SERVICE_URL"]
Launcher --> PB["PocketBase --http=HOST:PORT"]
Launcher --> FAI["FastAPI --host --port"]
GenCfg --> Browser["Browser loads app-config.js"]
PB --> UI["Static UI pb_public/"]
FAI --> PB
FAI --> OR["OpenRouter (optional)"]
FAI --> LLM["llama-server (optional)"]
FAI --> ST["Sentence Transformers (local embeddings)"]
```

**Diagram sources**
- [start_pocketbase_app.sh:10-15](file://start_pocketbase_app.sh#L10-L15)
- [start_pocketbase_app.sh:39-53](file://start_pocketbase_app.sh#L39-L53)
- [start_pocketbase_app.sh:61-64](file://start_pocketbase_app.sh#L61-L64)
- [start_pocketbase_app.sh:138-147](file://start_pocketbase_app.sh#L138-L147)
- [start_pocketbase_app.sh:176-184](file://start_pocketbase_app.sh#L176-L184)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [pb_public/js/api.js:11-24](file://pb_public/js/api.js#L11-L24)

**Section sources**
- [README.md:88-103](file://README.md#L88-L103)
- [README.md:241-266](file://README.md#L241-L266)
- [.env.example:1-30](file://.env.example#L1-L30)
- [start_pocketbase_app.sh:17-59](file://start_pocketbase_app.sh#L17-L59)
- [start_pocketbase_app.sh:61-85](file://start_pocketbase_app.sh#L61-L85)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Initial Setup and First Run
After installing tools and configuring `.env`:
1. Start the app once to initialize the database and create collections.
2. Open the PocketBase Admin UI at `http://127.0.0.1:8090/_/` and create a superuser if prompted.
3. Create the required collections and API rules:
   - `users` (Auth collection) with custom fields: `fullname`, `company`, `role`, `phone`.
   - `chathistory` (Base collection) with `user`, `session_id`, `session_name`, `role`, `message`.
   - `documents` (Base collection) with `user`, `file`, `processed`, `company`, `topic`, `title`, `description`.
   - `embeddings` (Base collection) with `document`, `user`, `company`, `topic`, `chunk_index`, `chunk_text`, `embedding`, `metadata`.
4. Set API rules:
   - `chathistory`: per-user access using `@request.auth.id`.
   - `documents` and `embeddings`: company-scoped List/View/Create/Update/Delete rules. Ensure both collections share the same company-scoped rules.
5. Add models only if needed:
   - Local chat: build `llama-server` and add a `.gguf` file in Settings.
   - Local embeddings: first build downloads the selected Sentence Transformers model into `Local_llm/`.
   - Online chat/embeddings: set model IDs in Settings and provide an OpenRouter key.

**Section sources**
- [README.md:268-272](file://README.md#L268-L272)
- [README.md:309-403](file://README.md#L309-L403)
- [README.md:411-445](file://README.md#L411-L445)

## Startup Process
The script orchestrates two services:
- PocketBase serves the static UI, authentication, and collections.
- FastAPI handles chat, retrieval, and knowledge-base builds.

Startup flow:
1. Load `.env` and compute defaults for `POCKETBASE_HOST`, `POCKETBASE_PORT`, `AI_SERVICE_HOST`, `AI_SERVICE_PORT`, and `POCKETBASE_URL`.
2. Write `pb_public/app-config.js` with `window.AI_SERVICE_URL` built from the page's hostname and `AI_SERVICE_PORT`.
3. Validate PocketBase executable and FastAPI entry point.
4. Start PocketBase with `--http=${POCKETBASE_HOST}:${POCKETBASE_PORT}`, public and hooks directories.
5. Wait until `${POCKETBASE_URL}/api/health` succeeds.
6. Start FastAPI via Uvicorn on `AI_SERVICE_HOST:AI_SERVICE_PORT`.
7. Print URLs and stop both processes on Ctrl+C.

```mermaid
sequenceDiagram
participant User as "User"
participant Script as "start_pocketbase_app.sh"
participant PB as "PocketBase"
participant FAI as "FastAPI (Uvicorn)"
participant Browser as "Browser"
User->>Script : "./start_pocketbase_app.sh"
Script->>Script : "Load .env, resolve HOST/PORT defaults"
Script->>Script : "Write pb_public/app-config.js"
Script->>PB : "serve --http=HOST : PORT --publicDir --hooksDir"
Script->>Script : "Wait for ${POCKETBASE_URL}/api/health"
Script->>FAI : "uvicorn main : app --host --port"
Script-->>User : "Print URLs"
Browser->>PB : "GET http : //HOST : PORT/"
Browser->>FAI : "POST /chat, /retrieve, /build"
```

**Diagram sources**
- [start_pocketbase_app.sh:10-15](file://start_pocketbase_app.sh#L10-L15)
- [start_pocketbase_app.sh:39-53](file://start_pocketbase_app.sh#L39-L53)
- [start_pocketbase_app.sh:61-64](file://start_pocketbase_app.sh#L61-L64)
- [start_pocketbase_app.sh:138-147](file://start_pocketbase_app.sh#L138-L147)
- [start_pocketbase_app.sh:150-174](file://start_pocketbase_app.sh#L150-L174)
- [start_pocketbase_app.sh:176-189](file://start_pocketbase_app.sh#L176-L189)

**Section sources**
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)
- [README.md:469-486](file://README.md#L469-L486)

## First-Run Tutorial
Complete these steps after setup:
1. Sign in at `http://127.0.0.1:8090/`. Create a user account if needed. This is not the Admin login.
2. Set your profile company name in Settings. Knowledge bases are scoped by exact company string.
3. Choose a chat model:
   - Online: set an OpenRouter key and model ID in Settings.
   - Local: upload a single-file GGUF and enable it in Settings.
4. Try basic chat:
   - Send a message. If RAG is enabled, the system embeds the question and retrieves relevant chunks.
   - Attach an image (PNG/JPG/WEBP). The image is read with Tesseract and appended as text.
5. Build a knowledge base:
   - Go to Knowledge → Build.
   - Upload a supported file (PDF, DOCX, TXT, JSON, XLSX, XLS, common images).
   - Choose embedding provider and model. For local, the first build downloads the model into `Local_llm/`.
   - After processing, the document is marked processed and chunks are stored.
6. Use RAG in chat:
   - Enable Ground with knowledge base.
   - Select the company/topic.
   - Chat turns embed the question and retrieve top-k chunks. Sources panel shows retrieved chunks and scores.

```mermaid
flowchart TD
Start(["First Run"]) --> Login["Sign in at http://127.0.0.1:8090/"]
Login --> Profile["Set company in Settings"]
Profile --> Model["Choose Online or Local chat model"]
Model --> Chat["Send a message"]
Chat --> Image{"Attach image?"}
Image --> |Yes| OCR["Tesseract reads image text"]
Image --> |No| Continue["Continue without OCR"]
OCR --> KB["Build knowledge base"]
Continue --> KB
KB --> RAG["Enable RAG and select company/topic"]
RAG --> Verify["Check Sources panel and reply quality"]
```

[No sources needed since this diagram shows conceptual workflow, not actual code structure]

**Section sources**
- [README.md:24-67](file://README.md#L24-L67)
- [README.md:137-147](file://README.md#L137-L147)
- [README.md:411-445](file://README.md#L411-L445)
- [pb_public/knowledge.html:1-30](file://pb_public/knowledge.html#L1-L30)
- [pb_public/js/knowledge.js:35-49](file://pb_public/js/knowledge.js#L35-L49)
- [pb_public/js/knowledge.js:77-122](file://pb_public/js/knowledge.js#L77-L122)
- [pb_public/js/api.js:501-524](file://pb_public/js/api.js#L501-L524)

## Verification Steps
Confirm everything works:
- Open the chat UI at `http://127.0.0.1:8090/` (or the URL printed by the startup script).
- Check FastAPI liveness at `http://127.0.0.1:8001/health` (or the configured `AI_SERVICE_HOST:AI_SERVICE_PORT`).
- Confirm CORS allows the origin derived from `POCKETBASE_URL`.
- Test chat with a simple message.
- Attach an image and confirm OCR text appears in the prompt context.
- Build a small knowledge base and verify the document becomes processed.
- Enable RAG and check the Sources panel for retrieved chunks.

If you changed hosts or ports, use the URLs printed by `./start_pocketbase_app.sh`. The script prints the exact URLs it is using at startup, including the configured PocketBase URL and FastAPI health endpoint.

**Section sources**
- [README.md:488-501](file://README.md#L488-L501)
- [start_pocketbase_app.sh:186-189](file://start_pocketbase_app.sh#L186-L189)
- [FastAPI_services/main.py:512-514](file://FastAPI_services/main.py#L512-L514)

## Troubleshooting Guide
Common issues and fixes:
- No Python environment found:
  - Ensure `.venv` exists under `FastAPI_services/` and `uvicorn` is installed.
  - The script prints commands to recreate the environment.
- PocketBase executable missing:
  - Set `POCKETBASE_DIR` to the folder containing the executable.
- PocketBase did not become healthy:
  - Verify `POCKETBASE_URL` and port. Check logs and curl `/api/health`.
- Tesseract OCR errors:
  - Install `tesseract-ocr`, `tesseract-ocr-eng`, and `tesseract-ocr-fra`.
  - On Windows, add the install folder to `PATH`.
- Knowledge base permissions:
  - Ensure both `documents` and `embeddings` have company-scoped API rules.
  - If a document remains unprocessed, fix the Update rule and mark it processed in Admin.
- “No embeddings available”:
  - Check that the `embeddings` List rule matches the user’s company.
- CORS failures:
  - Confirm `POCKETBASE_URL` and `CORS_ORIGINS` match the browser origin.
- Frontend cannot reach FastAPI:
  - Verify `pb_public/app-config.js` was regenerated by the latest startup.
  - Confirm `AI_SERVICE_PORT` in `.env` matches the port FastAPI actually listens on.
- Port already in use:
  - Change `POCKETBASE_HOST`/`POCKETBASE_PORT` or `AI_SERVICE_HOST`/`AI_SERVICE_PORT` in `.env` to free values, then restart.
- Local model startup failures:
  - Ensure `llama-server` binary and model file exist. Rebuild if incomplete.

```mermaid
flowchart TD
A["App fails to start"] --> B{"PocketBase healthy?"}
B --> |No| C["Check POCKETBASE_URL and port"]
B --> |Yes| D{"FastAPI healthy?"}
D --> |No| E["Check .venv and uvicorn"]
D --> |Yes| F{"OCR works?"}
F --> |No| G["Install Tesseract and languages"]
F --> |Yes| H{"Knowledge base accessible?"}
H --> |No| I["Fix documents and embeddings API rules"]
H --> |Yes| J["Verify CORS and origins"]
```

**Diagram sources**
- [start_pocketbase_app.sh:150-174](file://start_pocketbase_app.sh#L150-L174)
- [FastAPI_services/src/vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76)
- [FastAPI_services/src/pocketbase_client.py:863-886](file://FastAPI_services/src/pocketbase_client.py#L863-L886)

**Section sources**
- [start_pocketbase_app.sh:86-118](file://start_pocketbase_app.sh#L86-L118)
- [start_pocketbase_app.sh:150-174](file://start_pocketbase_app.sh#L150-L174)
- [FastAPI_services/src/vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76)
- [FastAPI_services/src/pocketbase_client.py:863-886](file://FastAPI_services/src/pocketbase_client.py#L863-L886)
- [README.md:404-410](file://README.md#L404-L410)

## Conclusion
You now have the prerequisites, installation steps, environment configuration, startup process, first-run tutorial, verification steps, and troubleshooting guidance for DjamAI PocketBase App V1. Start with the default settings, verify health endpoints, then add models and knowledge bases as needed. Keep `.env` private, ensure API rules are company-scoped, and restart the app after changing prompts or Python code. When running multiple instances on one machine, assign each instance its own loopback IP and ports in `.env` so logins and caches stay isolated.