# PocketBase webapp + FastAPI AI service

<p align="center">
  <img src="demo_images/DjamAi%20Logo_V2.png" alt="DjamAI logo" width="300">
</p>

DjamAI is developed by [Djam Technologies](https://github.com/djam-technology) ([LinkedIn](https://www.linkedin.com/company/djam-technologies/)).

Author: [Youssoufa M.](https://github.com/usufcom) ([LinkedIn](https://www.linkedin.com/in/usufcom/)).

## Introduction

This folder is a self-contained AI chat app. You sign in, choose a language model, and talk to it. A reply can use a company knowledge base, and an attached image is read as text before the model answers.

<p align="center">
  <img src="demo_images/pocketbase_AI_Chat_App_Architecture.jpeg" alt="Architecture of the system" width="500">
</p>

## Jump to a specific section:
1. [The interface](#the-interface)  
2. [How it works](#how-it-works) 
3. [Setup on a new PC](#setup-on-a-new-pc)

## The interface

Open **http://127.0.0.1:8090/** after installing and running (see how to set it up [here](#setup-on-a-new-pc)). That is the default address; the start script prints the exact URL from your `.env`. The PocketBase Admin screen at `http://127.0.0.1:8090/_/` is a different login.

### Sign in

![Sign-in page](demo_images/login_page.png)

*Sign in with a PocketBase user, or create an account. This is not the Admin login.*

### Chat

![Chat page with a conversation and export buttons](demo_images/chat_interface1.png)

*The chat page. The sidebar holds saved chats, the language model, and the optional knowledge base. Each assistant reply has Copy, Excel / CSV, and Word.*

![Chat list with rename, share, and delete](demo_images/chat_list_and_history.png)

*Each saved chat can be renamed, shared, or deleted.*

![Language model menu in the chat sidebar](demo_images/LLM_selection.png)

*The language-model menu lists Online Models and each local model marked Show in chat.*

Attach or paste a PNG, JPG, JPEG, or WEBP (up to 8 MB). The image is not stored. If the picture has no readable text, the request stops with an error.

### Knowledge

![Knowledge page for browsing and building a knowledge base](demo_images/knowledge_base_managment_page.png)

*Knowledge is split into Browse and Build. Build takes a document plus an embedding provider and model.*

### Settings

![Online model settings: OpenRouter key, chat model, and embedding model](demo_images/online_llm_mangement.png)

*Online models. Add an OpenRouter key, then save the chat model and the embedding model separately.*

![Local GGUF models and local embedding models](demo_images/local_llm_management.png)

*Local models. Show or delete a GGUF file, add another one, and manage the local embedding models used by the knowledge base.*

The Settings page also holds the user profile, including the company name, and the controls to clear or delete chat sessions.

## How it works

Two local processes serve the screens above:

1. **PocketBase** — the pages in `pb_public/`, authentication, and the collections `users`, `chathistory`, `documents`, and `embeddings`.
2. **FastAPI** (`FastAPI_services/`) — chat, retrieval, and knowledge-base builds, using the Python classes under `FastAPI_services/src/`.

```text
Browser ──► PocketBase :8090   (login, sessions, history, KB browse via JS SDK)
Browser ──► FastAPI    :8001   (chat / retrieve / build + PocketBase JWT)
FastAPI ──► PocketBase         (as the logged-in user)
FastAPI ──► OpenRouter         (optional Online Models chat / embeddings)
FastAPI ──► llama-server       (optional local GGUF chat via Local_llm/)
FastAPI ──► Sentence Transformers (local knowledge-base embeddings)
```

![Architecture of the PocketBase chat app and the FastAPI AI service](demo_images/pocketbase_AI_Chat_App_Architecture.jpeg)

*The browser talks to PocketBase for login and stored data, and to FastAPI for chat, retrieval, and knowledge-base builds. FastAPI then calls OpenRouter, a local GGUF model, local embeddings, or Tesseract.*

### Configuration and isolation

Everything is relative to the project folder and controlled from `.env` (see [`.env.example`](.env.example) for every key):

| Setting | Default | What it controls |
|---------|---------|------------------|
| `POCKETBASE_HOST` / `POCKETBASE_PORT` | `127.0.0.1` / `8090` | Where PocketBase serves the web app and API (`--http`) |
| `POCKETBASE_URL` | `http://127.0.0.1:8090` | URL the launcher health-checks, and the origin FastAPI derives its CORS policy from |
| `AI_SERVICE_HOST` / `AI_SERVICE_PORT` | `127.0.0.1` / `8001` | Where FastAPI listens |
| `LLAMA_SERVER_HOST` / `LLAMA_SERVER_PORT` | `127.0.0.1` / `8080` | Where local `llama-server` is started and contacted |

- **No hardcoded addresses in the frontend.** On each start, `start_pocketbase_app.sh` writes `pb_public/app-config.js` (gitignored) with `window.AI_SERVICE_URL` built from the page's own hostname and `AI_SERVICE_PORT`. `pb_public/js/api.js` uses the page origin for PocketBase and that config for FastAPI.
- **CORS follows `.env`.** FastAPI allows only the origins derived from `POCKETBASE_URL` (that origin plus loopback aliases `127.0.0.1`/`localhost` on the same port, and any `CORS_ORIGINS` entries).
- **No stale browser cache.** `pb_hooks/no-cache.pb.js` adds `Cache-Control: no-store` to the static web app (everything except `/api/` and `/_/`), so an old frontend cannot stay cached if another app later uses the same address.
- **Running alongside other local projects.** Give each project its own loopback IP and/or ports in its `.env`, for example `POCKETBASE_HOST='127.0.0.2'`, `POCKETBASE_URL='http://127.0.0.2:8095'`, `AI_SERVICE_HOST='127.0.0.2'`, `AI_SERVICE_PORT='8005'`, `LLAMA_SERVER_HOST='127.0.0.2'`, `LLAMA_SERVER_PORT='8085'`. Different IPs are separate browser origins, so logins and caches never mix.
- **Portable copy.** Paths in `.env` are relative to the project folder. `.venv/`, `pb_data/`, and model weights are machine-specific and not in Git; recreate `.venv` on a new PC (see [Setup on a new PC](#setup-on-a-new-pc)).

### Pages and routes

| Page | File | What it does |
|------|------|----------------|
| Sign in | `index.html` | Log in or create a PocketBase user |
| Chat | `chat.html` | Sessions, streaming replies, optional RAG, image OCR, and browser downloads |
| Knowledge | `knowledge.html` | Browse, build, and delete company knowledge bases |
| Settings | `settings.html` | Profile, OpenRouter keys, and local or online models |

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health` | no | Liveness |
| POST | `/chat` | Bearer PB JWT | Non-streaming chat |
| POST | `/v1/chat/completions` | Bearer PB JWT | Streaming chat used by the chat page. An attached image is read with Tesseract first; the model receives the question plus that text. |
| POST | `/retrieve` | Bearer PB JWT | Cosine search over `embeddings` |
| POST | `/build` | Bearer PB JWT | Ingest a file into `documents` + `embeddings` |

Python for the AI service lives only under `FastAPI_services/` (including `FastAPI_services/src/`).

### Prompts

Chat wording is in `FastAPI_services/prompts.json`, not in `.env`.

| Key | When it is used |
|-----|-----------------|
| `chat_system_prompt` | Every chat turn, including ordinary text chat and RAG |
| `image_ocr_prompt` | Only after Tesseract has read an attached image. It is appended to that turn's user message |

The image prompt is general. It tells the model to follow the user's question, answer once, keep values as written, and not invent missing text. It does not force an invoice, table, JSON, or CSV layout. Image turns also use a colder sampling setting (temperature 0, a 2048-token cap, and a repeat penalty). Other chat turns keep their normal sampling.

Restart `./start_pocketbase_app.sh` after editing `prompts.json`. The file is read when a request starts, but uvicorn is not started with auto-reload.

### How knowledge-base RAG works

1. On the Knowledge page, upload a supported file and choose the embedding provider and model. Supported formats are PDF, DOCX, TXT, JSON, XLSX, XLS, and common images. A scanned PDF or image is read with Tesseract when the file has no text layer.
2. The service extracts text, splits it into overlapping chunks (default: 1,000 tokens with 200-token overlap), and embeds the chunks in batches.
3. Only after chunk embedding succeeds does the service create the document record. It stores the vectors and chunk text in the PocketBase `embeddings` collection, tagged by company, topic, user, source metadata, and embedding provider/model. After saving chunks, it sets the document's `processed` flag.
4. With **Ground with knowledge base (RAG)** enabled, each chat turn embeds the current question with the model used by that knowledge base, searches the selected company/topic chunks using cosine similarity, and places the highest-ranked five chunks into that turn's system prompt.
5. The selected chat language model receives that prompt along with the chat history and produces the answer. The Chat page's **Sources** panel displays retrieved chunk text and similarity scores for inspection.

`ChatSession` handles retrieval and prompt construction, then calls the selected chat model. The Sources panel is populated by a separate `/retrieve` request made by the browser; the chat request performs retrieval again for its own prompt.

Retrieval provides evidence to the language model. It does not guarantee that the model will interpret every detail correctly. Small local chat models can misread times, dates, or tables even when the Sources panel shows the relevant text. Check the retrieved chunks, ask a more precise question, or select a stronger chat model when exact details matter. If RAG retrieval fails or returns no usable context, chat reports an error instead of continuing without grounding.

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [How to use PocketBase](https://pocketbase.io/docs/how-to-use/) — tutorial-style intro
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds

## What’s in this folder

| Path | Role |
|------|------|
| `pb_public/` | Static web UI (login, chat, knowledge, settings) |
| `pb_hooks/` | PocketBase JS hooks: `no-cache.pb.js` disables browser caching for the web app |
| `FastAPI_services/` | FastAPI app: chat, RAG, local models, and OpenRouter |
| `PocketBase/` | PocketBase executable and its local database (`pb_data/`) |
| `Local_llm/` | GGUF files, `models.json`, local embeddings, and llama.cpp build |
| `start_pocketbase_app.sh` | Starts PocketBase **and** uvicorn together |
| `.env.example` | Template for `.env`. The app does not read this file |
| `.env` | Gitignored local settings and the OpenRouter key |
| `pb_public/app-config.js` | Generated at each start from `AI_SERVICE_PORT` (gitignored) |
| `FastAPI_services/prompts.json` | Chat system prompt and the image OCR prompt |
| `demo_images/` | Logo, architecture diagram, and screenshots used in this README |

## Setup on a new PC

Git does not contain the Python libraries, the PocketBase program, the database,
or the model weights. Install those on each machine. After the one-time steps
below, every later start is just `./start_pocketbase_app.sh`.

### 1. Install the tools

- **Python 3.12+**
- **uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/)) — used to install the Python libraries
- **Bash** (Linux or macOS; on Windows use WSL or Git Bash)
- **PocketBase 0.39.x** from [pocketbase.io](https://pocketbase.io/) or
  [GitHub Releases](https://github.com/pocketbase/pocketbase/releases)

### 2. Put PocketBase in the project

Unpack the download into `PocketBase/`, for example:

```text
PocketBase/pocketbase_0.39.8_linux_amd64/pocketbase
```

Point `POCKETBASE_DIR` in `.env` at that folder (the template already uses
`PocketBase/pocketbase_0.39.8_linux_amd64`). The database is created next to the
executable in `pb_data/` inside that folder the first time the app starts. That
folder is not in Git.

### 3. Install the Python libraries

From the project folder:

```bash
cd FastAPI_services
python3 -m venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

This creates `FastAPI_services/.venv`. Git ignores it, so the installed
libraries are not pushed. On Windows the activate command is
`.venv\Scripts\activate`.

`requirements.txt` includes `pytesseract`, the Python wrapper. The OCR program
itself is installed separately below.

### 4. Install Tesseract OCR

Used for scanned PDFs and images in the knowledge base, and for images attached
in chat. A PDF that already has a text layer does not use it. The program is
about 12 MB with English and French. Chat reads PNG, JPG, JPEG, and WEBP with
the same Tesseract install (`eng+fra`). The selected text model then answers
from that text. The image itself is not stored in PocketBase. If Tesseract
finds no readable text, the request stops with an error.

**Linux (Debian, Ubuntu):**

```bash
sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra
```

**Windows:**

1. Download the installer from the [UB Mannheim Tesseract builds](https://github.com/UB-Mannheim/tesseract/wiki).
2. Run it and select the English and French language data.
3. Add the install folder to `PATH`. The usual folder is `C:\Program Files\Tesseract-OCR`.
4. Open a new terminal and check with `tesseract --version`.

On macOS: `brew install tesseract tesseract-lang`.

### 5. Create `.env` from `.env.example`

The app and `./start_pocketbase_app.sh` read only `.env`. They do not read
`.env.example`. That example file is a template with the same settings and an
empty API key.

From the project folder:

```bash
cp .env.example .env
```

Then open `.env` and set `OPENROUTER_API_KEY`. Chat wording is separate: edit
`FastAPI_services/prompts.json` (`chat_system_prompt` and `image_ocr_prompt`).
See [Prompts](#prompts). You can also add the key later
in **Settings → OpenRouter keys**; that writes it into `.env`. Online chat and
online embeddings need an active key. Local chat and local embeddings do not.

The template also lists the host and port settings (`POCKETBASE_HOST`,
`POCKETBASE_PORT`, `POCKETBASE_URL`, `AI_SERVICE_HOST`, `AI_SERVICE_PORT`, and the
`LLAMA_SERVER_*` keys). Defaults are `127.0.0.1` with ports `8090`, `8001`, and
`8080`. If another local app already uses them, pick a free loopback IP/ports —
see [Configuration and isolation](#configuration-and-isolation).

`.env` is gitignored. Do not commit it. Edit `.env` on each PC when a path or
model id should differ from the template.

### 6. Create the PocketBase collections

Start the app once (step 8), open the admin UI at `http://127.0.0.1:8090/_/`,
create a superuser, then create the collections and API rules in the next
section.

### 7. Add models only if you need them

These files are not in Git. Download them on the machine that will run them.

- **Local chat:** build `llama-server` (commands below) and add a `.gguf` file
  in **Settings → Installed local models**.
- **Local knowledge-base embeddings:** the first build downloads the selected
  Sentence Transformers model into `Local_llm/` if it is not already there.
- **Online chat and online embeddings:** set the model ids in Settings. No
  local weight file is required.

### 8. Start the app

From the project folder:

```bash
./start_pocketbase_app.sh
```

The script looks for Python in this order:

1. `PYTHON_BIN`, if you set it in `.env`
2. `FastAPI_services/.venv/bin/python`
3. `.venv/bin/python` in the project folder

If that environment is missing, the script stops and prints the commands from
step 3. It does not install the libraries for you, and it does not use the
system Python.

Then open **http://127.0.0.1:8090/** for the chat app. The admin UI at
`http://127.0.0.1:8090/_/` uses a different login.

Restart `./start_pocketbase_app.sh` after you change FastAPI Python code.
Uvicorn is started without auto-reload.

## One-time PocketBase setup

Start PocketBase once, open Admin at `http://127.0.0.1:8090/_/`, create a
superuser if prompted, then create the collections below.

### 1. Collections

#### `users` (Auth collection)

Add custom fields:

| Field | Type | Notes |
|-------|------|--------|
| `fullname` | Text | Signup / display name |
| `company` | Text | Tenant for shared knowledge bases (exact string match) |
| `role` | Text | Optional |
| `phone` | Text | Optional |

#### `chathistory` (Base collection)

| Field | Type | Notes |
|-------|------|--------|
| `user` | Relation → `users` | Required |
| `session_id` | Text | Groups messages into a chat |
| `session_name` | Text | Optional display name |
| `role` | Text | `user` or `assistant` |
| `message` | Text (or Editor) | Message body |

#### `documents` (Base collection)

| Field | Type | Notes |
|-------|------|--------|
| `user` | Relation → `users` | Owner who uploaded |
| `file` | File | Optional uploaded source file |
| `processed` | Bool | Set true after embeddings are stored |
| `company` | Text | Tenant tag |
| `topic` | Text | KB sub-grouping (e.g. `HR`, `Company presentation`) |
| `title` | Text | Optional |
| `description` | Text | Optional |

#### `embeddings` (Base collection)

| Field | Type | Notes |
|-------|------|--------|
| `document` | Relation → `documents` | Prefer **Cascade delete** ON |
| `user` | Relation → `users` | Uploader |
| `company` | Text | Denormalized for filtering |
| `topic` | Text | Denormalized for filtering |
| `chunk_index` | Number | Order within the document |
| `chunk_text` | Text | Chunk content (**name must be `chunk_text`**) |
| `embedding` | JSON | Vector (array of floats) |
| `metadata` | JSON | e.g. `source`, `page`, `type` |

### 2. API rules

#### `chathistory` (per-user)

- **List / View / Delete:** `user = @request.auth.id`
- **Create:** `@request.auth.id != "" && @request.body.user = @request.auth.id`

#### `documents` and `embeddings` (company-shared)

Set **the same** rules on **both** collections:

- **List / View:** `@request.auth.id != "" && company = @request.auth.company`
- **Create:** `@request.auth.id != "" && @request.body.user = @request.auth.id && @request.body.company = @request.auth.company`
- **Update / Delete:** `@request.auth.id != "" && company = @request.auth.company`

The `documents` **Update** rule is required: after all chunk vectors have been
stored, the API sets `documents.processed` to `true`. If this rule is missing,
the chunks may already exist while the document remains unprocessed. Set the
company-scoped Update rule above, then mark the existing document as processed
in the Admin UI. Do not rebuild it unless you first remove its existing chunks,
or duplicate vectors may be stored.

Do **not** use `@request.body.*` on Delete (delete requests have no body).
PocketBase 0.23+ uses `@request.body.*` for create/update fields (not `@request.data.*`).

**Critical for a second user in the same company:** update **both**
`documents` and `embeddings`. If only `documents` is company-scoped, user 2
can browse the KB but RAG retrieve fails with “No embeddings available”
(List rules hide rows as an empty list, not a 403). On Knowledge → Browse as
user 2: documents &gt; 0 but **0 embedding chunk(s)** means the `embeddings`
List rule is still wrong.

Every user who should share a KB must have the **exact same** `users.company`
string as on the documents (e.g. `Djam Technologies`).

PocketBase returns `404` when a Delete API rule denies access. If a document
is visible but deletion reports “The requested resource wasn't found,” verify
that the `documents` collection's Delete rule is the company-scoped rule above.
Unprocessed documents are deleted without querying the `embeddings` collection;
processed documents also require permission to list and delete their chunks,
unless the document relation is configured to cascade deletes.

#### Build and permission troubleshooting

- The **Also upload the file** checkbox only stores the original source file in the `documents.file` field. It is not required for extraction, chunking, or embedding.
- The `documents` **Update** rule is required to mark a successfully embedded document as processed. If PocketBase denies that final update, chunks may already have been saved while the document remains unprocessed. Fix the rule, then mark the existing document processed in Admin. Do not rebuild unless you first remove its existing chunks.
- Delete rules must not reference `@request.body.*` because delete requests have no body.
- If a document is visible but deletion returns “The requested resource wasn't found,” verify the `documents` **Delete** rule. Deleting a processed document also requires permission to list and delete its embedding chunks unless the `document` relation cascades deletes.

### Language and embedding models

The Settings screens are in [The interface](#the-interface).

- **Online Models** — one chat entry using `OPENROUTER_MODEL`. The reply streams
  into the chat as OpenRouter sends tokens. Toggle visibility in
  **Settings → Models**. OpenRouter usage is labeled with `OPENROUTER_REFERER`
  and `OPENROUTER_TITLE` from `.env`.
- **Local models** — upload `.gguf` files in Settings; files land in `Local_llm/`
  and the catalog is `Local_llm/models.json`. Chat starts/switches `llama-server`
  on demand when you select a local model.
- **Knowledge-base embeddings** — choose the provider on the Knowledge page.
  **Local** is the default and does not use the OpenRouter API. It uses
  `intfloat/multilingual-e5-small` by default, with
  `TaylorAI/bge-micro-v2` available as an English-only alternative. The model
  is cached under `Local_llm/`; if it is not already there, its first use
  downloads it.
- **Online embeddings** — choose **Online (OpenRouter)** on the Knowledge page.
  The model is set by `OPENROUTER_EMBEDDING_MODEL` and defaults to
  `openai/text-embedding-3-small`; a valid OpenRouter API key is required.
- Chat model and embedding provider are independent: local chat can use online
  embeddings, and online chat can use local embeddings.

Each company/topic knowledge base must use a single embedding provider/model.
The app stores the provider and model in each embedding chunk's `metadata`,
uses that same model for query embeddings, and rejects adding chunks from a
different model to the same company/topic pair. To change embedding models,
create a new topic, or delete the existing knowledge base and its chunks before
rebuilding it.

Local chat is served by **llama-server on CPU** unless you rebuild llama.cpp
with GPU support. Use a **single-file instruct GGUF** (Q4_K_M unless noted).
Stay around **0.4–1.1 GB**: smaller loads faster; 7B+ GGUFs are slow or
impractical on CPU. Upload one file at a time in **Settings → Language models**
(do not clone a whole Hugging Face repo).

#### Best model matches for this app (CPU)

| Model | Size | CPU notes | Download (one file) |
|-------|------|-----------|---------------------|
| **Qwen2.5 1.5B Instruct Q4_K_M** | ~1.1 GB | Default in this demo; best quality that still runs reasonably on CPU | [qwen2.5-1.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) ([repo](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)) |
| **Llama 3.2 1B Instruct Q4_K_M** | 808 MB | Strongest quality under 1 GB; good second local model | [Llama-3.2-1B-Instruct-Q4_K_M.gguf](https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf) ([repo](https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF)) |
| **TinyLlama 1.1B Chat Q4_K_M** | 669 MB | Very compatible with older llama.cpp; fast, weaker answers | [tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf](https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf) ([repo](https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF)) |
| **Qwen2.5 0.5B Instruct Q4_K_M** | 491 MB | Same family as the 1.5B default; fastest Qwen option | [qwen2.5-0.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf) ([repo](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/main)) |
| **SmolLM2 360M Instruct Q8_0** | 386 MB | Smallest official GGUF in this list; snappy on CPU, limited capability | [smollm2-360m-instruct-q8_0.gguf](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/resolve/main/smollm2-360m-instruct-q8_0.gguf) ([repo](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF)) |

Skip multi-shard files (`00002-of-00006.gguf`), safetensors / ModelOpt
checkpoints, and 100 GB+ “local” models. Those will not load through this
app’s `llama-server -m <one file>` path.

Build `llama-server` inside this project folder:

```bash
git clone https://github.com/ggml-org/llama.cpp.git Local_llm/llama.cpp
cmake -S Local_llm/llama.cpp -B Local_llm/llama.cpp/build -DCMAKE_BUILD_TYPE=Release
cmake --build Local_llm/llama.cpp/build --target llama-server -j "$(nproc)"
```

## How to run

After the setup above:

```bash
./start_pocketbase_app.sh
```

The script loads `.env` only, starts PocketBase on
`POCKETBASE_HOST:POCKETBASE_PORT`, waits until `${POCKETBASE_URL}/api/health`
succeeds, writes `pb_public/app-config.js` from `AI_SERVICE_PORT`, and starts
FastAPI on `AI_SERVICE_HOST:AI_SERVICE_PORT` (default `127.0.0.1:8001`). Ctrl+C
stops both. The script prints the exact URLs it is using at startup.

PocketBase stores data in `pb_data/` inside `POCKETBASE_DIR` (by default
`PocketBase/pocketbase_0.39.8_linux_amd64/pb_data/`). Set `POCKETBASE_DIR` in
`.env` only when the executable lives in another folder. Stop PocketBase before
you copy an existing `pb_data/` directory into place.

### URLs (do not mix logins)

The table shows the `.env` defaults. If you changed the host or ports, use the
URLs printed by `./start_pocketbase_app.sh`.

| URL | What it is | Credentials |
|-----|------------|-------------|
| **http://127.0.0.1:8090/** | **Chat web app** | `users` collection (sign up in the UI or Admin) |
| http://127.0.0.1:8090/_/ | PocketBase **Admin** | Superuser — **not** your chat user |
| http://127.0.0.1:8001/health | FastAPI liveness | none |

If you see “Invalid login credentials” at `/_/#/login`, you are on the admin
page. Use **http://127.0.0.1:8090/** (or your configured address) for the chat
UI. The screens are in [The interface](#the-interface).

## Known limitations

- PocketBase has no native vector index; similarity is computed in Python over
  company/topic-filtered candidates
- Retrieved context helps ground an answer but does not guarantee that the
  selected chat model will interpret every detail correctly; see
  [How knowledge-base RAG works](#how-knowledge-base-rag-works).
- Chat images are read as text with Tesseract (`eng+fra`). A blurry image, handwriting, or a photo with no printed text can fail or come back incomplete. The model is not shown the image.
- `prompts.json` is read by the FastAPI process. Restart `./start_pocketbase_app.sh` after changing it.

## License

This project is open source under the MIT License.

Copyright (c) 2026 [Djam Technologies](https://github.com/djam-technology). 
Contact: [Youssoufa M.](https://github.com/usufcom).

Permission is granted to use, copy, modify, merge, publish, distribute, sublicense, and sell copies of this application, provided the copyright notice and this permission notice are included in all copies or substantial portions of the software.

The software is provided "as is", without warranty of any kind. PocketBase, llama.cpp, Tesseract, the Python libraries, and any downloaded model weights keep their own licenses. Those weights are not part of this license.
