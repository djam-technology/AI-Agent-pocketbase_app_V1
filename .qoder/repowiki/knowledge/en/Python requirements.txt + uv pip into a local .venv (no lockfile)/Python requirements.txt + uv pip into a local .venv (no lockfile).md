---
kind: dependency_management
name: Python requirements.txt + uv pip into a local .venv (no lockfile)
category: dependency_management
scope:
    - '**'
source_files:
    - FastAPI_services/requirements.txt
    - start_pocketbase_app.sh
    - FastAPI_services/.venv/
    - PocketBase/pocketbase_0.39.8_linux_amd64/pocketbase
    - Local_llm/llama.cpp/pyproject.toml
    - Local_llm/llama.cpp/requirements.txt
    - Local_llm/models.json
    - Local_llm/embedding_models.json
---

## What system/approach is used

The repository has no Go module (`go.mod`/`go.sum`), no `package.json`, and no vendored Python packages checked in. Dependency management is limited to a single flat **`FastAPI_services/requirements.txt`** consumed by **`uv pip install -r requirements.txt`** inside a developer-created virtualenv.

- The launcher script `start_pocketbase_app.sh` resolves the interpreter in this order: `$PYTHON_BIN` env var → `FastAPI_services/.venv/bin/python` → repo-root `.venv/bin/python`. If none exists it prints the exact bootstrap recipe:
  ```
  python3 -m venv .venv
  source .venv/bin/activate
  uv pip install -r requirements.txt
  ```
- It then hard-checks that the chosen interpreter can `import uvicorn`; otherwise it aborts with the same `uv pip install -r requirements.txt` hint. This is the only enforced gate on dependencies — there is no CI workflow or pre-commit hook that installs them.
- `FastAPI_services/.venv/` exists but is empty in the tree, consistent with a gitignored, locally-provisioned environment rather than a committed one.

## Key files

- `FastAPI_services/requirements.txt` — the sole manifest; 15 unpinned entries (see below).
- `start_pocketbase_app.sh` — the only place that invokes `pip`/`uv` and validates the environment before launching PocketBase + FastAPI.
- `FastAPI_services/.venv/` — per-developer virtualenv location referenced by the launcher.

## Architecture and conventions

- **Single flat manifest, no version pins.** Every line of `requirements.txt` is a bare package name with no `==`/`>=` constraint and no extras beyond `uvicorn[standard]`: `fastapi`, `uvicorn[standard]`, `python-multipart`, `pocketbase`, `requests`, `python-dotenv`, `tiktoken`, `numpy`, `pypdf`, `pymupdf`, `pytesseract`, `python-docx`, `openpyxl`, `xlrd`, `sentence-transformers`. There is no `pyproject.toml`, `Pipfile`, `poetry.lock`, `uv.lock`, or `setup.py` under `FastAPI_services/`.
- **No lockfile / reproducibility layer.** Because nothing pins versions and no lock artifact is committed, two developers installing today will resolve different transitive trees. The launcher's only safety net is the runtime `import uvicorn` probe.
- **Tool choice is `uv`, not plain `pip`.** Both error messages in `start_pocketbase_app.sh` instruct `uv pip install -r requirements.txt`; plain `pip` is never mentioned. `uv` is assumed to be on PATH but is not itself declared as a project dependency anywhere.
- **Native binaries are shipped, not installed.** Two heavyweight third-party runtimes bypass the Python dependency manager entirely:
  - PocketBase is a prebuilt binary committed under `PocketBase/pocketbase_0.39.8_linux_amd64/pocketbase` (version encoded in the directory name); the launcher just `exec`s it with `--publicDir`/`--hooksDir` flags.
  - llama.cpp is vendored as a full source checkout under `Local_llm/llama.cpp/` (with its own `CMakeLists.txt`, `pyproject.toml`, `requirements.txt`, and `vendor/` dir) plus prebuilt GGUF weights. The FastAPI side discovers it via the optional `LLAMA_SERVER_BIN` env var exported by the launcher — it does not build or install it.
- **Frontend JS has no package manager.** `pb_public/vendor/` is an empty directory and the HTML pages load scripts directly from `pb_public/js/*.js`; there is no `package.json` or bundler config at the repo root.
- **Model assets are data, not dependencies.** `Local_llm/models.json`, `embedding_models.json`, and the `.gguf`/`safetensors` files sit alongside the code and are selected at runtime by `local_models_catalog.py` / `local_embedding_client.py`; they are not fetched by any installer.

## Conventions and constraints

- **Observed convention:** new Python dependencies go into `FastAPI_services/requirements.txt` as unpinned names; the launcher is the documented entry point for installation (`uv pip install -r requirements.txt`).
- **Enforced rule (by the launcher):** the process refuses to start unless the resolved interpreter can import `uvicorn` — so `uvicorn` must be present in whichever `.venv` the launcher picks. Source: `start_pocketbase_app.sh` lines 114–118.
- **Enforced rule (by the launcher):** `POCKETBASE_DIR` must contain an executable `pocketbase` binary, else the script exits with an error pointing at the `POCKETBASE_DIR=... ./start_pocketbase_app.sh` override. Source: `start_pocketbase_app.sh` lines 86–92.
- **Not enforced:** no pinning policy, no lockfile regeneration step, no automated update/audit tooling, and no CI job that runs `uv pip install` — all of these are absent from the repository.