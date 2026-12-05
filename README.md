# PocketBase webapp + FastAPI AI service

## Introduction

This folder is a **self-contained** teaching demo of an AI chat assistant with
**RAG** (knowledge-base retrieval). It uses two local processes:

1. **PocketBase** — static HTML/CSS/JS UI (`pb_public/`), authentication, and
   collections (`users`, `chathistory`, `documents`, `embeddings`)
2. **FastAPI** (`FastAPI_services/`) — all LLM / RAG work: chat, retrieve, and
   knowledge-base build, using the Python classes under `FastAPI_services/src/`

```text
Browser ──► PocketBase :8090   (login, sessions, history, KB browse via JS SDK)
Browser ──► FastAPI    :8001   (chat / retrieve / build + PocketBase JWT)
FastAPI ──► PocketBase         (as the logged-in user)
FastAPI ──► OpenRouter         (optional Online Models chat / embeddings)
FastAPI ──► llama-server       (optional local GGUF chat via Local_llm/)
FastAPI ──► Sentence Transformers (local knowledge-base embeddings)
```

If you only have this folder, that is enough: download PocketBase, create the
collections and API rules below, install the Python deps, configure any
required OpenRouter API key, and run `./start_pocketbase_app.sh`.

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [How to use PocketBase](https://pocketbase.io/docs/how-to-use/) — tutorial-style intro
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds

## What’s in this folder

| Path | Role |
|------|------|
| `pb_public/` | Static web UI (login, chat, knowledge, settings) |
| `pb_hooks/` | Kept for `--hooksDir` (chat hook removed; AI goes through FastAPI) |
| `FastAPI_services/` | FastAPI app + teaching copy of Python AI/RAG classes |
| `PocketBase/` | PocketBase executable and its local database (`pb_data/`) |
| `Local_llm/` | GGUF files, `models.json`, local embeddings, and llama.cpp build |
| `start_pocketbase_app.sh` | Starts PocketBase **and** uvicorn together |
| `.env.example` | Committed non-secret defaults (hosts, models, llama-server path) |
| `.env` | Gitignored secrets — `OPENROUTER_API_KEY` only (plus optional overrides) |

## Prerequisites

1. **PocketBase 0.39.x** executable. Download it from
   [pocketbase.io](https://pocketbase.io/) or
   [GitHub Releases](https://github.com/pocketbase/pocketbase/releases), then
   place the executable at `PocketBase/pocketbase` inside this project.
2. **Python 3.12+** and a venv (recommended).
3. An **OpenRouter API key** ([openrouter.ai](https://openrouter.ai/)) if you
   use **Online Models** chat or choose online knowledge-base embeddings.
   Local embeddings use Sentence Transformers; the selected model downloads
   on first use if it is not already under `Local_llm/`.
4. (Optional) **llama.cpp** built with `llama-server` under
   `Local_llm/llama.cpp/` if you want local GGUF chat from Settings → Language
   models. The source/build is ignored by Git; install it locally as below.
5. Bash (Linux/macOS; on Windows use WSL or Git Bash).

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

### 3. Install Python deps

```bash
cd FastAPI_services
python3 -m venv .venv          # or use an existing venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Environment

Non-secret defaults live in **`.env.example`** (committed). The start script
and FastAPI load that file first, then gitignored **`.env`** for the API key
and any local overrides.

Create `.env` next to `start_pocketbase_app.sh` with **only** the secret:

```bash
OPENROUTER_API_KEY='sk-or-...'
```

Optional overrides (ports, model ids, llama-server path) can stay in `.env`
if you need to differ from `.env.example`. The same names already have
code defaults if both files omit them.

PocketBase does **not** read these files itself; the start script sources
them for both processes. Never put the API key in `pb_public/` or
`.env.example`.

### Language and embedding models

- **Online Models** — single chat entry using `OPENROUTER_MODEL`. Toggle visibility
  in **Settings → Language models**.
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

```bash
cd "/path/to/AI Agent pocketbase_app"
export PYTHON_BIN="/path/to/venv/bin/python"   # optional if python3 is enough
./start_pocketbase_app.sh
```

The script:

1. Loads `.env.example` then `.env`
2. Starts PocketBase with this folder’s `pb_public` / `pb_hooks`
3. Waits until `/api/health` is OK
4. Starts uvicorn for `FastAPI_services/main:app` on port `8001`
5. On Ctrl+C, stops both

PocketBase uses its default database directory at `PocketBase/pb_data/`.
Set `POCKETBASE_DIR` in `.env` only if you want to use another install folder.
If you already have data in another PocketBase `pb_data/`, stop PocketBase
before copying that directory into `PocketBase/pb_data/`; otherwise this setup
will start with a new database.

### URLs (do not mix logins)

| URL | What it is | Credentials |
|-----|------------|-------------|
| **http://127.0.0.1:8090/** | **Chat web app** | `users` collection (sign up in the UI or Admin) |
| http://127.0.0.1:8090/_/ | PocketBase **Admin** | Superuser — **not** your chat user |
| http://127.0.0.1:8001/health | FastAPI liveness | none |

If you see “Invalid login credentials” at `/_/#/login`, you are on the admin
page. Use **http://127.0.0.1:8090/** for the chat UI.

### After changing FastAPI Python code

Restart `./start_pocketbase_app.sh`. Uvicorn is started **without** `--reload`,
so a long-lived process keeps old code in memory.

## Pages

- `index.html` — login / create account
- `chat.html` — sessions + chat; optional RAG (company/topic) via FastAPI
- `knowledge.html` — build / browse / delete company knowledge bases
- `settings.html` — profile (including `company`) and session clear/delete

## FastAPI routes

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health` | no | Liveness |
| POST | `/chat` | Bearer PB JWT | Plain or RAG-grounded chat |
| POST | `/retrieve` | Bearer PB JWT | Cosine search over `embeddings` |
| POST | `/build` | Bearer PB JWT | Ingest a file into `documents` + `embeddings` |

Python for the AI sidecar lives only under `FastAPI_services/` (including
`FastAPI_services/src/`).

### How knowledge-base RAG works

1. On the Knowledge page, upload a supported file and choose the embedding
   provider/model. Supported formats are PDF, DOCX, TXT, JSON, XLSX, and XLS.
2. The service extracts text, splits it into overlapping chunks (default:
   1,000 tokens with 200-token overlap), and embeds the chunks in batches.
3. Only after chunk embedding succeeds does the service create the document
   record. It stores the vectors and chunk text in the PocketBase
   `embeddings` collection, tagged by company, topic, user, source metadata,
   and embedding provider/model. After saving chunks, it sets the document's
   `processed` flag.
4. With **Ground with knowledge base (RAG)** enabled, each chat turn embeds the
   current question with the model used by that knowledge base, searches the
   selected company/topic chunks using cosine similarity, and places the
   highest-ranked five chunks into that turn's system prompt.
5. The selected chat language model receives that prompt along with the chat
   history and produces the answer. The Chat page's **Sources** panel displays
   retrieved chunk text and similarity scores for inspection.

FastAPI's
`ChatSession` handles retrieval and prompt construction, then calls the
selected chat model. The Sources panel is populated by a separate `/retrieve`
request made by the browser; the `/chat` request performs retrieval again for
its own prompt.

Retrieval provides evidence to the language model; it does not guarantee that
the model will interpret every detail correctly. Small local chat models can
misread times, dates, or tables even when the Sources panel shows the relevant
text. Check the retrieved chunks, ask a more precise question, or select a
stronger chat model when exact details matter. If RAG retrieval fails or
returns no usable context, chat now reports an error instead of silently
continuing without grounding.

#### Build and permission troubleshooting

- The **Also upload the file** checkbox only stores the original source file
  in the `documents.file` field; it is not required for extraction, chunking,
  or embedding.
- The `documents` collection's company-scoped **Update** rule is required to
  mark a successfully embedded document as processed. If PocketBase denies
  that final update, chunks may already have been saved while the document
  remains unprocessed. Fix the rule, then mark the existing document processed
  in Admin; do not rebuild unless you first remove its existing chunks.
- For both `documents` and `embeddings`, use company-scoped **List / View**,
  **Create**, and **Update / Delete** rules as shown above. Delete rules must
  not reference `@request.body.*` because delete requests have no body.
- If a document is visible but deletion returns “The requested resource wasn't
  found,” verify the `documents` **Delete** rule. Deleting processed documents
  also requires permission to list and delete their embedding chunks unless
  the `document` relation is configured to cascade deletes.

## Known limitations

- No streaming replies

- PocketBase has no native vector index; similarity is computed in Python over
  company/topic-filtered candidates
- Retrieved context helps ground an answer but does not guarantee that the
  selected chat model will interpret every detail correctly; see
  [How knowledge-base RAG works](#how-knowledge-base-rag-works).
