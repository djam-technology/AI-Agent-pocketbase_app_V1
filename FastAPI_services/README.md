# FastAPI AI sidecar (teaching copy)

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [How to use PocketBase](https://pocketbase.io/docs/how-to-use/) — tutorial-style intro
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds

This folder is the Python half of the PocketBase webapp build. It owns
chat, RAG retrieval, and knowledge-base ingestion. The browser still talks
to PocketBase for login and chat-history CRUD.

Knowledge-base ingestion supports local Sentence Transformers embeddings
(default, with multilingual E5 Small) or the configured OpenRouter embedding
model. Local models are loaded from `../Local_llm/` and downloaded on first
use if they are not present. RAG records the selected model with each chunk
and uses the same model for query embeddings.

## Layout

- `src/` — teaching copy of the notebook AI classes (not imported from
  `jupyterNB_pocketbase/`; the two trees may diverge).
- `main.py` — FastAPI routes: `/health`, `/chat`, `/retrieve`, `/build`.
- `deps.py` — validates the browser's PocketBase JWT on each request.
- `src/env_load.py` — loads committed ``../.env.example`` then gitignored ``../.env``.

## Install

```bash
cd FastAPI_services
uv pip install -r requirements.txt
```

## Run alone

```bash
# Hosts / model ids come from ../.env.example; put the key in ../.env
export OPENROUTER_API_KEY=...   # or rely on ../.env
uvicorn main:app --host 127.0.0.1 --port 8001
```

Prefer `../start_pocketbase_app.sh`, which starts PocketBase and this
service together.
