---
kind: build_system
name: Build & Artifact Management — Shell Launcher, CMake for llama.cpp, pip/uv for FastAPI
category: build_system
scope:
    - '**'
source_files:
    - start_pocketbase_app.sh
    - FastAPI_services/requirements.txt
    - Local_llm/llama.cpp/CMakeLists.txt
    - Local_llm/llama.cpp/CMakePresets.json
    - Local_llm/llama.cpp/Makefile
    - Local_llm/llama.cpp/docs/build.md
    - .env.example
    - README.md
---

## What system/approach is used

The repository has no single top-level build orchestrator. Instead it combines three independent artifact pipelines:

1. **Shell launcher** (`start_pocketbase_app.sh`) — the only entry point that starts the application. It launches PocketBase and the FastAPI uvicorn worker as child processes, health-checks PocketBase via `/api/health`, writes a generated `pb_public/app-config.js` with the AI service port, and traps `EXIT/INT/TERM` to kill both children.
2. **CMake + Ninja** for the vendored `Local_llm/llama.cpp` binary (the local GGUF inference server). The legacy `Makefile` explicitly fails with an error directing users to `docs/build.md` and the CMake presets in `CMakePresets.json`.
3. **pip / uv** for the FastAPI sidecar, declared in `FastAPI_services/requirements.txt`. A `.venv` is created per machine and is gitignored.

There is **no Dockerfile, docker-compose, CI pipeline, or release script at the repository root**. PocketBase itself is a prebuilt binary downloaded from GitHub Releases; the repo ships a copy under `PocketBase/pocketbase_0.39.8_linux_amd64/` plus its migrations and `pb_data/`.

## Key files and packages

- `start_pocketbase_app.sh` — process supervisor, env loader, health probe, child cleanup.
- `FastAPI_services/requirements.txt` — Python dependency manifest (`fastapi`, `uvicorn[standard]`, `pocketbase`, `requests`, `python-dotenv`, `tiktoken`, `numpy`, `pypdf`, `pymupdf`, `pytesseract`, `python-docx`, `openpyxl`, `xlrd`, `sentence-transformers`).
- `Local_llm/llama.cpp/CMakeLists.txt` — project root CMake; enables `LLAMA_BUILD_TOOLS`, `LLAMA_BUILD_TESTS`, `LLAMA_BUILD_SERVER`, `LLAMA_BUILD_APP`, `LLAMA_BUILD_UI`; defaults `CMAKE_BUILD_TYPE=Release` on non-Make/Xcode/MSVC generators.
- `Local_llm/llama.cpp/CMakePresets.json` — named presets for `debug`/`release`/`reldbg`, `static`, `sycl_f16`, `vulkan`, and toolchains for `x64-windows-llvm`, `arm64-windows-llvm`, `arm64-apple-clang`, `x64-linux-gcc` (+ debug/release/reldbg/static variants), MSVC, SYCL, Vulkan.
- `Local_llm/llama.cpp/docs/build.md` — canonical build instructions (CPU, BLAS/OpenBLAS/BLIS/oneMKL, Metal, CUDA, SYCL, HIP, Vulkan, CANN, ZenDNN, OpenVINO).
- `Local_llm/models.json`, `Local_llm/embedding_models.json` — manifests of shipped GGUF/Sentence-Transformers weights consumed by the runtime.
- `pb_hooks/no-cache.pb.js` — PocketBase JS hook that injects `Cache-Control: no-store` for static pages.
- `.env.example` — template of every supported environment variable.

## Architecture and conventions

### Process model
`start_pocketbase_app.sh` is the single coordinator. It sources `.env` (if present), strips carriage returns and surrounding quotes from values, then:

- Resolves `POCKETBASE_DIR` (relative to the script directory if not absolute) and asserts `$POCKETBASE_DIR/pocketbase` exists and is executable.
- Resolves `PYTHON_BIN`: prefers `FastAPI_services/.venv/bin/python`, falls back to `<repo>/.venv/bin/python`, otherwise prints installation instructions and exits 1.
- Verifies `uvicorn` is importable in that interpreter; if not, prints `uv pip install -r requirements.txt` and exits 1.
- Writes `pb_public/app-config.js` containing `window.AI_SERVICE_URL = window.location.protocol + "//" + window.location.hostname + ":<port>"` so the frontend never hardcodes the AI port.
- Exports `POCKETBASE_URL`, `POCKETBASE_HOST`, `POCKETBASE_PORT`, `AI_SERVICE_HOST`, `AI_SERVICE_PORT`, and conditionally `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL`.
- Starts PocketBase with `serve --http=<host>:<port> --publicDir=... --hooksDir=... --hooksWatch=true` in a subshell, then polls `curl -sf ${POCKETBASE_URL}/api/health` up to 60 × 0.5 s before starting FastAPI.
- Starts FastAPI with `exec "$PYTHON_BIN" -m uvicorn main:app --host $AI_SERVICE_HOST --port $AI_SERVICE_PORT` in a subshell.
- Uses `trap cleanup EXIT INT TERM` and `wait -n PB_PID AI_PID` so whichever child dies first tears down the other and propagates its exit code.

Optional llama-server settings (`LLAMA_SERVER_BIN`, `LLAMA_SERVER_HOST`, `LLAMA_SERVER_PORT`, `LLAMA_START_TIMEOUT_SEC`, `LLAMA_REQUEST_TIMEOUT_SEC`, `LLAMA_TEMPERATURE`, `LLAMA_MAX_TOKENS`) are exported only when non-empty, so Python defaults still apply.

### Environment convention
All runtime configuration flows through `.env` (gitignored); `.env.example` documents keys. The README documents the full table: `POCKETBASE_HOST`/`POCKETBASE_PORT`, `POCKETBASE_URL`, `AI_SERVICE_HOST`/`AI_SERVICE_PORT`, `LLAMA_SERVER_HOST`/`LLAMA_SERVER_PORT`, plus `CORS_ORIGINS`. Multiple local projects can coexist by assigning different loopback IPs and ports.

### Frontend config generation
`pb_public/app-config.js` is regenerated on every start from `AI_SERVICE_PORT`; it is listed in `.gitignore`. The browser uses `window.location.origin` for PocketBase and `window.AI_SERVICE_URL` for FastAPI.

### Dependency isolation
Python dependencies live in `FastAPI_services/.venv/` (gitignored) and are installed with `uv pip install -r requirements.txt` (or `python -m venv .venv && source .venv/bin/activate && uv pip install -r requirements.txt`). The launcher auto-detects which `.venv` to use.

### llama.cpp build
The vendored `llama.cpp` is built with CMake/Ninja. `CMakeLists.txt` sets `CMAKE_RUNTIME_OUTPUT_DIRECTORY` and `CMAKE_LIBRARY_OUTPUT_DIRECTORY` to `${CMAKE_BINARY_DIR}/bin`, enables `CMAKE_EXPORT_COMPILE_COMMANDS`, and includes `cmake/common.cmake`, `cmake/git-vars.cmake`, `cmake/build-info.cmake`, and `cmake/license.cmake`. Presets in `CMakePresets.json` compose `base` + `debug|release|reldbg` + `static` + backend flags (`GGML_CUDA`, `GGML_METAL`, `GGML_SYCL`, `GGML_VULKAN`, `GGML_OPENSSL`) across Windows LLVM, Apple clang, Linux GCC, and MSVC toolchains. The old `Makefile` deliberately errors out to force migration to CMake.

### Versioning strategy
- PocketBase version is pinned by the directory name `PocketBase/pocketbase_0.39.8_linux_amd64/` and referenced in `.env` via `POCKETBASE_DIR`; the README points users to `https://github.com/pocketbase/pocketbase/releases` for updates.
- `llama.cpp` derives `LLAMA_BUILD_NUMBER`/`LLAMA_BUILD_COMMIT` from git metadata via `cmake/git-vars.cmake` and sets `LLAMA_INSTALL_VERSION=0.0.${LLAMA_BUILD_NUMBER}`.
- No semantic-release, tag-based, or CI-driven publish step exists in this repo.

## Conventions and constraints

- **Single launcher**: all development runs go through `./start_pocketbase_app.sh`; there is no Makefile, package.json, or pyproject.toml at the repo root.
- **Env-first configuration**: `POCKETBASE_*`, `AI_SERVICE_*`, `LLAMA_SERVER_*`, `OPENROUTER_*`, `CORS_ORIGINS`, `PYTHON_BIN` are the only knobs; they are sourced from `.env` and stripped of CR/quotes before export.
- **Health-gated startup**: the launcher refuses to start FastAPI until `curl -sf ${POCKETBASE_URL}/api/health` succeeds within 30 seconds.
- **Child-process coupling**: `trap cleanup EXIT INT TERM` kills both children; `wait -n` propagates the first child's exit status.
- **No hardcoded frontend ports**: `pb_public/app-config.js` is written at runtime from `AI_SERVICE_PORT`; `pb_public/js/api.js` reads it.
- **CORS follows `.env`**: FastAPI allows only origins derived from `POCKETBASE_URL` plus loopback aliases and any `CORS_ORIGINS` entries.
- **Python env per machine**: `.venv/` is gitignored; the launcher requires `uvicorn` to be importable and prints explicit `uv pip install -r requirements.txt` guidance otherwise.
- **llama.cpp must be built with CMake**: `Local_llm/llama.cpp/Makefile` raises `$(error Build system changed: ...)` instructing users to follow `docs/build.md` and `CMakePresets.json`.
- **Prebuilt PocketBase binary**: the repo ships a specific `0.39.8` Linux amd64 binary; updating means replacing the folder and adjusting `POCKETBASE_DIR`.
- **No containerization or CI**: no `Dockerfile`, `docker-compose.yml`, or `.github/workflows/` exist at the repository root; builds are manual/local-only.