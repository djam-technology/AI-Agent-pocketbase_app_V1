# Backend API Reference

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [README.md](file://README.md)
- [README_fastapi.md](file://FastAPI_services/README_fastapi.md)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)

## Introduction
This document is the backend API reference for the DjamAI PocketBase App V1 FastAPI sidecar. It covers all REST endpoints exposed by the AI service, including health checks, OpenAI-compatible streaming chat, non-streaming chat, knowledge-base retrieval, knowledge-base construction, model catalog listing, and settings management. Authentication uses a PocketBase JWT passed as a Bearer token. The service integrates with PocketBase for user data and history, OpenRouter for online models and embeddings, local GGUF models via llama-server, and local Sentence Transformers for knowledge-base embeddings.

## Project Structure
The FastAPI application lives under `FastAPI_services`. The HTTP routes are defined in `main.py`, while business logic is split into reusable modules:
- Chat orchestration and memory: `src/chat_session.py`
- Retrieval over stored embeddings: `src/rag.py`
- Knowledge-base ingestion and OCR: `src/vector_store.py`
- PocketBase persistence layer: `src/pocketbase_client.py`
- Online LLM/embeddings client: `src/openrouter_client.py`
- Local embedding client: `src/local_embedding_client.py`
- Auth dependency helper: `deps.py`

```mermaid
graph TB
Browser["Browser UI"] --> PB["PocketBase :8090"]
Browser --> FAI["FastAPI :8001"]
FAI --> PB
FAI --> OR["OpenRouter API"]
FAI --> LLAMA["llama-server (local GGUF)"]
FAI --> ST["Sentence Transformers (Local_llm)"]
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [README.md:68-86](file://README.md#L68-L86)

**Section sources**
- [main.py:1-116](file://FastAPI_services/main.py#L1-L116)
- [README.md:68-86](file://README.md#L68-L86)
- [README_fastapi.md:1-35](file://FastAPI_services/README_fastapi.md#L1-L35)

## Core Components
- Health check endpoint for liveness.
- OpenAI-compatible streaming chat endpoint returning Server-Sent Events.
- Non-streaming chat endpoint returning a single reply.
- Knowledge-base retrieval endpoint returning ranked context hits.
- Knowledge-base build endpoint that ingests documents, chunks them, embeds them, and stores vectors in PocketBase.
- Model catalog endpoints for both OpenAI-style and internal model listings.
- Settings endpoints for managing OpenRouter keys, active key, chat and embedding models, and local embedding models.

Authentication is enforced through a shared dependency that validates the PocketBase JWT and returns an authenticated context used by every protected route.

**Section sources**
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [main.py:950-1153](file://FastAPI_services/main.py#L950-L1153)
- [main.py:1156-1284](file://FastAPI_services/main.py#L1156-L1284)
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)

## Architecture Overview
The FastAPI service acts as an AI sidecar behind the PocketBase web app. The browser authenticates against PocketBase and forwards the resulting JWT to FastAPI. FastAPI then calls:
- PocketBase for session history, documents, and embeddings
- OpenRouter for online chat and embeddings
- llama-server for local GGUF chat
- Sentence Transformers for local embeddings

```mermaid
sequenceDiagram
participant Client as "Client"
participant FastAPI as "FastAPI /v1/chat/completions"
participant Session as "ChatSession"
participant RAG as "RAG"
participant Embed as "Embedding Client"
participant PB as "PocketBase"
participant LLM as "LLM Provider"
Client->>FastAPI : POST /v1/chat/completions<br/>messages, rag, company, topic
FastAPI->>FastAPI : Validate JWT and request fields
alt RAG enabled
FastAPI->>PB : Load embeddings metadata
FastAPI->>RAG : search(query, top_k)
RAG->>Embed : embed(query)
Embed-->>RAG : vector
RAG->>PB : load_embeddings(company, topic)
PB-->>RAG : chunks
RAG-->>FastAPI : ranked hits
end
FastAPI->>Session : begin_turn(user_input)
Session->>PB : save_message(user)
FastAPI->>LLM : generate or stream_deltas
LLM-->>FastAPI : delta or full reply
FastAPI-->>Client : SSE deltas
FastAPI->>Session : finish_turn(reply)
Session->>PB : save_message(assistant)
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

## Detailed Component Analysis

### Authentication
All protected endpoints require a PocketBase JWT in the `Authorization` header using the `Bearer` scheme. The dependency extracts the token, verifies it with PocketBase, and returns an authenticated context containing the PocketBase client, user id, and user record.

- Header: `Authorization: Bearer <pocketbase_token>`
- Missing or invalid token returns `401 Unauthorized`
- Invalid format returns `401 Unauthorized`

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)

### Health Check
- Method: `GET`
- Path: `/health`
- Authentication: Not required
- Response: JSON object with `ok: true`

Use this endpoint for service liveness probes.

**Section sources**
- [main.py:512-514](file://FastAPI_services/main.py#L512-L514)

### OpenAI-Compatible Streaming Chat
- Method: `POST`
- Path: `/v1/chat/completions`
- Authentication: Required (PocketBase JWT)
- Content-Type: `application/json`
- Request body schema:
  - `messages`: array of message objects with `role` and `content`. Last user message may include text parts and image_url parts.
  - `stream`: boolean, default `true`
  - `session_id`: string, required
  - `session_name`: optional string
  - `rag`: boolean, default `false`
  - `company`: optional string; required when `rag` is `true`
  - `topic`: optional string; required when `rag` is `true`
  - `rag_top_k`: integer, default `5`, range `1..20`
  - `provider`: `"online"` or `"local"`, default `"online"`
  - `local_model_id`: optional string when provider is `"local"`
- Response: Server-Sent Events with `data:` lines carrying `{choices:[{delta:{content:...}}]}` and ending with `[DONE]`
- Image handling: If the last user message contains an `image_url` part, Tesseract OCR is run before calling the model. If no readable text is found, the request fails with a `400` error.
- Validation rules:
  - `session_id` must be non-empty
  - At least one user message is required
  - User message content must not be empty after extracting text and images
  - When `rag` is `true`, both `company` and `topic` are required
  - Company access is validated against the authenticated user’s profile
- Error handling:
  - Validation errors return `400 Bad Request`
  - RAG failures return `502 Bad Gateway`
  - Provider configuration errors return `400 Bad Request` or `404 Not Found`
  - Unexpected errors surface as SSE error events

```mermaid
flowchart TD
Start(["Request received"]) --> Validate["Validate session_id, messages, rag flags"]
Validate --> Valid{"Valid?"}
Valid --> |No| Err400["Return 400 with detail"]
Valid --> |Yes| Images{"Has image_url?"}
Images --> |Yes| OCR["Run Tesseract OCR"]
OCR --> OCRok{"Readable text?"}
OCRok --> |No| Err400
OCRok --> |Yes| BuildPayload["Build system + history payload"]
Images --> |No| BuildPayload
BuildPayload --> RAG{"RAG enabled?"}
RAG --> |Yes| Search["Search embeddings(company, topic)"]
Search --> SearchOk{"Hits found?"}
SearchOk --> |No| Err502["Return 502 RAG error"]
SearchOk --> |Yes| CallLLM["Call LLM generate or stream_deltas"]
RAG --> |No| CallLLM
CallLLM --> Stream["Stream deltas as SSE"]
Stream --> Finish["Persist assistant reply"]
Finish --> Done["Send [DONE]"]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-215](file://FastAPI_services/src/chat_session.py#L177-L215)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

**Section sources**
- [main.py:455-471](file://FastAPI_services/main.py#L455-L471)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

### Non-Streaming Chat
- Method: `POST`
- Path: `/chat`
- Authentication: Required (PocketBase JWT)
- Content-Type: `application/json`
- Request body schema:
  - `session_id`: string, required
  - `message`: string, required
  - `session_name`: optional string
  - `rag`: boolean, default `false`
  - `company`: optional string; required when `rag` is `true`
  - `topic`: optional string; required when `rag` is `true`
  - `rag_top_k`: integer, default `5`, range `1..20`
  - `provider`: `"online"` or `"local"`, default `"online"`
  - `local_model_id`: optional string when provider is `"local"`
- Response: JSON object with `reply` string
- Validation rules:
  - Both `session_id` and `message` are required
  - When `rag` is `true`, both `company` and `topic` are required
  - Company access is validated against the authenticated user’s profile
- Error handling:
  - Validation errors return `400 Bad Request`
  - Provider configuration errors return `400 Bad Request` or `404 Not Found`
  - LLM, RAG, and storage errors return `502 Bad Gateway`

**Section sources**
- [main.py:358-372](file://FastAPI_services/main.py#L358-L372)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

### Knowledge Base Retrieval
- Method: `POST`
- Path: `/retrieve`
- Authentication: Required (PocketBase JWT)
- Content-Type: `application/json`
- Request body schema:
  - `query`: string, required
  - `company`: string, required
  - `topic`: string, required
  - `top_k`: integer, default `5`, range `1..20`
- Response: JSON object with:
  - `context`: concatenated chunk texts
  - `hits`: array of `{score, text, metadata}`
- Validation rules:
  - `query`, `company`, and `topic` are required
  - Company access is validated against the authenticated user’s profile
- Error handling:
  - Validation errors return `400 Bad Request`
  - RAG errors return `502 Bad Gateway`

**Section sources**
- [main.py:374-389](file://FastAPI_services/main.py#L374-L389)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)

### Knowledge Base Construction
- Method: `POST`
- Path: `/build`
- Authentication: Required (PocketBase JWT)
- Content-Type: `multipart/form-data`
- Form fields:
  - `file`: file upload, required
  - `company`: string, required
  - `topic`: string, required
  - `description`: optional string
  - `upload_file`: string flag (`"true"`, `"1"`, `"yes"`, `"on"`), default `"false"`
  - `embedding_provider`: `"local"` or `"online"`, default `"local"`
  - `embedding_model`: optional string; defaults based on provider
- Behavior:
  - Validates company access
  - Checks existing embedding metadata for the company/topic pair and rejects mixing providers/models
  - Loads supported files, extracts text, chunks by tokens, embeds in batches, and persists rows in PocketBase
  - Marks the document processed after successful embedding
- Supported formats: PDF, DOCX, TXT, JSON, XLSX, XLS, PNG, JPG, JPEG, WEBP, TIFF
- Error handling:
  - Missing file or topic returns `400 Bad Request`
  - Mixing embedding providers/models returns `409 Conflict`
  - Ingestion errors return `502 Bad Gateway`

**Section sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:125-172](file://FastAPI_services/src/vector_store.py#L125-L172)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Models Catalog
Two endpoints list available chat models:

- OpenAI-shaped catalog:
  - Method: `GET`
  - Path: `/v1/models`
  - Authentication: Required (PocketBase JWT)
  - Response: `{object:"list", data:[{id, object:"model", owned_by, name, vision}]}`

- Internal catalog:
  - Method: `GET`
  - Path: `/models`
  - Authentication: Required (PocketBase JWT)
  - Response: `{models:[{id, provider, label, vision}]}`

Both endpoints derive their data from the local models catalog and online model availability.

**Section sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)

### Settings Management
Settings endpoints manage OpenRouter keys, active key, chat and embedding models, and local embedding models. All require authentication.

- List OpenRouter keys:
  - Method: `GET`
  - Path: `/settings/openrouter`
  - Response: `{keys:[{name, active,...}]}`

- Add OpenRouter key:
  - Method: `POST`
  - Path: `/settings/openrouter`
  - Body: `{name, api_key}`
  - Response: `{keys:[...]}`

- Set active key:
  - Method: `POST`
  - Path: `/settings/openrouter/{key_id}/active`
  - Body: `{active: bool}`
  - Response: `{keys:[...]}`

- Delete key:
  - Method: `DELETE`
  - Path: `/settings/openrouter/{key_id}`
  - Response: `{keys:[...]}`

- Get current models:
  - Method: `GET`
  - Path: `/settings/openrouter/model`
  - Response: `{model, embedding_model}`

- Save models:
  - Method: `PUT`
  - Path: `/settings/openrouter/model`
  - Body: `{model?, embedding_model?}`
  - Response: `{model?, embedding_model?}`

- Local embedding models:
  - GET `/settings/local-embedding` → `{model, models:[{id,label,enabled}]}`
  - GET `/settings/local-embedding/search?q=` → Hugging Face search results
  - POST `/settings/local-embedding` → add model
  - PATCH `/settings/local-embedding` → enable/disable model
  - DELETE `/settings/local-embedding?model=` → remove model

- Local language models:
  - GET `/settings/models` → `{online:{id,label,enabled}, local_models:[...], ...}`
  - PATCH `/settings/models/online` → toggle online availability
  - POST `/settings/models/local` → upload `.gguf`
  - PATCH `/settings/models/local/{model_id}` → update display name or enabled flag
  - DELETE `/settings/models/local/{model_id}` → delete model
  - POST `/settings/models/local/{model_id}/mmproj` → attach mmproj
  - DELETE `/settings/models/local/{model_id}/mmproj` → detach mmproj

Validation and error behavior:
- Model ids must contain a slash and no whitespace/newlines
- Saving models validates presence on OpenRouter
- Missing or invalid parameters return `400 Bad Request`
- Unknown keys or models return `404 Not Found`
- External API failures return `502 Bad Gateway`

**Section sources**
- [main.py:548-575](file://FastAPI_services/main.py#L548-L575)
- [main.py:634-675](file://FastAPI_services/main.py#L634-L675)
- [main.py:688-780](file://FastAPI_services/main.py#L688-L780)
- [main.py:783-807](file://FastAPI_services/main.py#L783-L807)
- [main.py:810-947](file://FastAPI_services/main.py#L810-L947)

### WebSocket and Socket APIs
There are no WebSocket or Socket.IO endpoints in this backend. Real-time interaction is implemented using Server-Sent Events on `/v1/chat/completions`.

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)

## Dependency Analysis
The FastAPI service depends on several components:
- PocketBase for authentication refresh, chat history, documents, and embeddings
- OpenRouter for online chat and embeddings
- llama-server for local GGUF chat
- Sentence Transformers for local embeddings
- Tesseract OCR for scanned documents and attached images

```mermaid
classDiagram
class FastAPI {
+"/health"
+"/v1/chat/completions"
+"/chat"
+"/retrieve"
+"/build"
+"/v1/models"
+"/models"
+"/settings/*"
}
class ChatSession {
+begin_turn()
+finish_turn()
+chat()
}
class RAG {
+search()
+retrieve_context()
}
class VectorStore {
+build_and_store()
+chunk_text()
+embed_chunks()
}
class PocketBaseClient {
+authenticate_with_token()
+save_message()
+load_chat_history()
+create_document()
+save_embeddings()
+load_embeddings()
}
class OpenRouterClient {
+generate()
+stream_deltas()
+embed()
}
class LocalEmbeddingClient {
+embed()
}
FastAPI --> ChatSession : "uses"
FastAPI --> RAG : "uses"
FastAPI --> VectorStore : "uses"
FastAPI --> PocketBaseClient : "authenticates and persists"
ChatSession --> PocketBaseClient : "persists history"
RAG --> PocketBaseClient : "loads embeddings"
RAG --> OpenRouterClient : "optional online embedder"
RAG --> LocalEmbeddingClient : "local embedder"
VectorStore --> PocketBaseClient : "stores documents and embeddings"
VectorStore --> LocalEmbeddingClient : "embeds chunks"
FastAPI --> OpenRouterClient : "online chat"
```

**Diagram sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-172](file://FastAPI_services/src/vector_store.py#L125-L172)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-172](file://FastAPI_services/src/vector_store.py#L125-L172)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

## Performance Considerations
- Streaming chat reduces perceived latency by sending deltas as they arrive.
- Retrieval computes cosine similarity in Python over pre-filtered candidates; keep company/topic scopes narrow to reduce candidate set size.
- Chunking uses token-based splitting with configurable overlap; larger chunks increase embedding cost but improve context continuity.
- Embedding batching reduces API round-trips during knowledge-base builds.
- Local embedding models are cached; first use downloads and caches the model locally.
- CORS is restricted to the configured PocketBase origin and loopback aliases; avoid wildcard origins for security.
- No built-in rate limiting is implemented at the FastAPI layer; apply rate limiting at the reverse proxy or gateway if needed.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing or invalid Authorization header: ensure the browser sends the PocketBase JWT as `Authorization: Bearer <token>`.
- RAG returns no usable context: verify that the knowledge base has embeddings for the selected company/topic and that the correct embedding provider/model is used.
- Mixed embedding models in a knowledge base: rebuild the knowledge base using a single embedding provider/model.
- Tesseract OCR failure: install Tesseract and language packs; ensure images have readable text.
- Local model startup failure: confirm the GGUF path exists and llama-server can start; check logs for server errors.
- OpenRouter model validation failure: ensure the active key can see the requested model id.

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)
- [vector_store.py:36-108](file://FastAPI_services/src/vector_store.py#L36-L108)
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)
- [main.py:591-631](file://FastAPI_services/main.py#L591-L631)

## Conclusion
The DjamAI PocketBase App V1 FastAPI backend exposes a focused set of REST endpoints for chat, retrieval, knowledge-base construction, model cataloging, and settings management. Authentication is enforced via PocketBase JWTs, and real-time chat uses Server-Sent Events. The architecture cleanly separates HTTP routing, chat orchestration, retrieval, ingestion, and persistence, enabling straightforward extension and troubleshooting.

[No sources needed since this section summarizes without analyzing specific files]