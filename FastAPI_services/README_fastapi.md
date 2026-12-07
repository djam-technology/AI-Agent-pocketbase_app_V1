# FastAPI AI service

This folder is the Python service for the PocketBase chat app. It handles
chat, streaming, RAG retrieval, knowledge-base ingestion, local GGUF models,
and OpenRouter settings. The browser still uses PocketBase for login and for
reading and writing chat history.

Full setup for a new PC is in the project `README.md`. PocketBase itself, its
database, and the model weights are not part of this folder.

## What it calls

- PocketBase, as the logged-in user, for documents and embeddings
- OpenRouter, for online chat and online embeddings
- `llama-server`, for local GGUF chat
- Sentence Transformers, for local knowledge-base embeddings under `../Local_llm/`

## Layout

- `main.py` — HTTP routes, including `/health`, `/chat`, `/retrieve`, `/build`, `/v1/chat/completions`, and `/settings/...`
- `deps.py` — checks the PocketBase JWT sent by the browser
- `src/chat_session.py` — one chat turn, including RAG context and saved history
- `src/rag.py` — retrieval
- `src/vector_store.py` — document loading, chunking, embedding, and storage
- `src/pocketbase_client.py` — PocketBase reads and writes
- `src/openrouter_client.py` — online chat and embeddings
- `src/openrouter_keys.py` — named OpenRouter keys and the active key in `../.env`
- `src/local_embedding_client.py` — local embedding models
- `src/local_models_catalog.py` — `../Local_llm/models.json` and GGUF files
- `src/llama/` — llama-server process, config, and client
- `src/env_load.py` — loads gitignored `../.env` only

## Install

From this folder, once per machine:

```bash
python3 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

`.venv` is gitignored. `pytesseract` is only the wrapper. Install the OCR program too if you need scanned PDFs or images.

Linux:

```bash
sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra
```

Windows: install Tesseract from the [UB Mannheim builds](https://github.com/UB-Mannheim/tesseract/wiki), include English and French, and add `C:\Program Files\Tesseract-OCR` to `PATH`.

## Environment file

This service reads `../.env` only. It does not read `../.env.example`.

On a new PC, create the file from the template, then put the API key in the copy:

```bash
cp ../.env.example ../.env
```

## Run

From the project folder, start PocketBase and this service together:

```bash
./start_pocketbase_app.sh
```

The script uses `FastAPI_services/.venv/bin/python`. To run only this service
after that environment exists:

```bash
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

Chat and embedding calls read `../.env`. `OPENROUTER_REFERER` and
`OPENROUTER_TITLE` are sent with every OpenRouter request so usage can be
identified. The chat page uses streaming `POST /v1/chat/completions`. Restart
the process after Python code changes. Uvicorn is not started with auto-reload.
