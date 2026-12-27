# FastAPI AI service Python package (`src/`)

Importable package used by `../main.py`. It holds the chat, RAG, model, and
PocketBase logic; the HTTP routes and startup live in `../main.py`.

## Modules

- `chat_session.py` — one chat turn, including RAG context and saved history
- `rag.py` — retrieval over stored embeddings
- `vector_store.py` — document loading, chunking, OCR, embedding, and storage
- `pocketbase_client.py` — PocketBase reads and writes
- `openrouter_client.py` — online chat and embeddings via OpenRouter
- `openrouter_keys.py` — named OpenRouter keys and the active key in `../.env`
- `local_embedding_client.py` — local Sentence Transformers embeddings
- `local_models_catalog.py` — `../../Local_llm/models.json` and GGUF files
- `llama_runtime.py` — starts or reuses `llama-server` for the selected GGUF
- `llama/` — llama-server process manager, config, client, and errors
- `env_load.py` — loads gitignored `../../.env` only
- `exceptions.py` — service error types mapped to HTTP errors in `main.py`

## Rules

- Keep paths relative to the project folder (resolved from `../main.py`), not
  machine-specific absolute paths.
- Hosts, ports, API keys, and model ids come from `../../.env`; prompt wording
  lives in `../prompts.json`.
- `pytesseract` is only the Python wrapper; Tesseract itself is installed on the
  system (see `../README_fastapi.md`).
