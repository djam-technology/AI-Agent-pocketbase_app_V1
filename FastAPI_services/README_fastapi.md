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

`.venv` is gitignored.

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

Restart the process after Python
code changes. Uvicorn is not started with auto-reload.
