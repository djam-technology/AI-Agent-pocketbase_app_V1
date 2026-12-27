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

- `main.py` — HTTP routes, including `/health`, `/v1/models`, `/models`, `/chat`, `/retrieve`, `/build`, `/v1/chat/completions`, and `/settings/...`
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
- `src/llama_runtime.py` — starts or reuses the local `llama-server` for the selected GGUF
- `src/exceptions.py` — service errors and HTTP error mapping
- `src/env_load.py` — loads gitignored `../.env` only
- `prompts.json` — `chat_system_prompt` and `image_ocr_prompt`

## Install

From this folder, once per machine:

```bash
python3 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

`.venv` is gitignored. `pytesseract` is only the wrapper. Install the OCR program for scanned PDFs, knowledge-base images, and images attached in chat. Chat and the knowledge base share `ocr_image_bytes` in `src/vector_store.py` (`eng+fra`).

Linux:

```bash
sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra
```

Windows: install Tesseract from the [UB Mannheim builds](https://github.com/UB-Mannheim/tesseract/wiki), include English and French, and add `C:\Program Files\Tesseract-OCR` to `PATH`.

## Environment file

This service reads `../.env` only. It does not read `../.env.example`.
`CHAT_SYSTEM_PROMPT` is not an environment variable.

Host and port settings also come from `../.env`:

| Key | Default | Used for |
|-----|---------|----------|
| `POCKETBASE_HOST` / `POCKETBASE_PORT` | `127.0.0.1` / `8090` | PocketBase address used by `start_pocketbase_app.sh` |
| `POCKETBASE_URL` | `http://127.0.0.1:8090` | PocketBase calls and the CORS allow-list (that origin, loopback aliases on the same port, plus any `CORS_ORIGINS` entries) |
| `AI_SERVICE_HOST` / `AI_SERVICE_PORT` | `127.0.0.1` / `8001` | FastAPI listen address; the start script also publishes `AI_SERVICE_PORT` to the browser via generated `../pb_public/app-config.js` |
| `LLAMA_SERVER_HOST` / `LLAMA_SERVER_PORT` | `127.0.0.1` / `8080` | local `llama-server` address |

On a new PC, create the file from the template, then put the API key in the copy:

```bash
cp ../.env.example ../.env
```

## Prompts

`prompts.json` in this folder holds the wording:

| Key | When it is used |
|-----|-----------------|
| `chat_system_prompt` | Every chat turn |
| `image_ocr_prompt` | Appended to the user message only after `ocr_image_bytes` reads an attached image |

The image prompt stays general. The user's question chooses the format. Image turns use temperature 0, `max_tokens` 2048, `repeat_penalty` 1.12 on local models, and `frequency_penalty` 0.3 on OpenRouter. Ordinary chat is unchanged. Restart after editing this file.

## Run

From the project folder, start PocketBase and this service together:

```bash
./start_pocketbase_app.sh
```

The script uses `FastAPI_services/.venv/bin/python` and passes `AI_SERVICE_HOST`
and `AI_SERVICE_PORT` from `../.env` (defaults `127.0.0.1` / `8001`). To run only
this service after that environment exists:

```bash
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

Chat and embedding calls read `../.env` for keys, model ids, and paths.
`OPENROUTER_REFERER` and `OPENROUTER_TITLE` are sent with every OpenRouter
request so usage can be identified. Prompt text is read from `prompts.json`.

The chat page uses streaming `POST /v1/chat/completions`. An attached PNG, JPG,
JPEG, or WEBP is read with Tesseract before the selected model answers. The
image is not stored in PocketBase. The extracted text is saved with the user
message. If OCR finds no text, the request returns an error and the model is
not called. `POST /chat` stays the non-streaming route and does not add this
image step. **Excel / CSV** and **Word** on a reply are downloads in the
browser, not a FastAPI route. Restart the process after Python or
`prompts.json` changes. Uvicorn is not started with auto-reload.
