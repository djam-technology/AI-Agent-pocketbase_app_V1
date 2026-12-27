# External Service Integrations

<cite>
**Referenced Files in This Document**
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [main.py](file://FastAPI_services/main.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [deps.py](file://FastAPI_services/deps.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [requirements.txt](file://FastAPI_services/requirements.txt)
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
10. [Appendices](#appendices)

## Introduction
This document explains how the DjamAI PocketBase App V1 integrates with external services for Large Language Models and vector embeddings:
- OpenRouter API integration for online LLM chat completions and embeddings, including authentication, request formatting, streaming responses, and error handling.
- Local embedding client using Sentence Transformers for offline vector generation, model catalog management, and caching.

It also covers configuration requirements, environment variables, setup procedures, troubleshooting, rate limiting considerations, and performance optimization tips.

## Project Structure
The FastAPI sidecar exposes endpoints that orchestrate chat, retrieval-augmented generation (RAG), and knowledge-base ingestion. The key integration points are:
- OpenRouterClient: HTTP client for OpenRouter chat-completions and embeddings.
- LocalEmbeddingClient: Offline embedding provider backed by Sentence Transformers.
- RAG and VectorStore: Use an EmbeddingClient abstraction to embed queries and documents.
- main.py: Wires providers into routes, manages settings, and enforces environment configuration.

```mermaid
graph TB
subgraph "FastAPI Service"
A["main.py<br/>Routes & Providers"]
B["openrouter_client.py<br/>OpenRouterClient"]
C["local_embedding_client.py<br/>LocalEmbeddingClient"]
D["rag.py<br/>RAG Retriever"]
E["vector_store.py<br/>VectorStore Ingestion"]
F["chat_session.py<br/>ChatSession"]
G["openrouter_keys.py<br/>Key Management"]
H["env_load.py<br/>.env Loader"]
end
A --> B
A --> C
A --> D
A --> E
A --> F
A --> G
A --> H
D --> C
D --> B
E --> C
E --> B
```

**Diagram sources**
- [main.py:35-62](file://FastAPI_services/main.py#L35-L62)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [openrouter_keys.py:15-24](file://FastAPI_services/src/openrouter_keys.py#L15-L24)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [local_embedding_client.py:1-100](file://FastAPI_services/src/local_embedding_client.py#L1-L100)

## Core Components
- OpenRouterClient: Provides generate(), stream_deltas(), and embed() methods over OpenRouter’s OpenAI-compatible APIs. It handles headers, timeouts, parsing, and errors.
- LocalEmbeddingClient: Provides embed() using a cached SentenceTransformer model, with a local model catalog and on-disk persistence.
- RAG: Loads chunks from PocketBase, chooses the correct embedding client based on metadata, computes cosine similarity, and returns top-k hits or context text.
- VectorStore: Loads documents, chunks them, embeds in batches, and persists vectors with metadata (provider/model) into PocketBase.
- ChatSession: Orchestrates conversation history, system prompt, optional RAG grounding, and calls the injected LLM backend.

**Section sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Architecture Overview
The service supports two embedding backends through a common interface:
- Online via OpenRouterClient.embed()
- Local via LocalEmbeddingClient.embed()

RAG selects the appropriate client based on stored chunk metadata. VectorStore persists both documents and embeddings with provider/model tags so retrieval can reconstruct the correct client at query time.

```mermaid
classDiagram
class OpenRouterClient {
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+embed(texts) list[list[float]]
-_headers() dict
-_chat_body(messages, stream, sampling) dict
}
class LocalEmbeddingClient {
+embedding_model str
+embed(texts) list[list[float]]
}
class EmbeddingClient {
<<Protocol>>
+embedding_model str
+embed(texts) list[list[float]]
}
class RAG {
+load_embeddings(...) int
+search(query, top_k) list[Hit]
+retrieve_context(query, k) str
-_get_embedding_client(provider, model) EmbeddingClient
}
class VectorStore {
+build_and_store(source_path, user_id, company, topic, ...) dict
+chunk_text(doc) list[Chunk]
+embed_chunks(chunks) list[EmbeddedChunk]
}
class ChatSession {
+chat(user_input) str
+begin_turn(user_input) list[dict]
+finish_turn(answer) void
}
OpenRouterClient ..|> EmbeddingClient : "implements"
LocalEmbeddingClient ..|> EmbeddingClient : "implements"
RAG --> EmbeddingClient : "uses factory or instance"
VectorStore --> EmbeddingClient : "uses instance"
ChatSession --> OpenRouterClient : "LLM backend"
```

**Diagram sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Detailed Component Analysis

### OpenRouter API Integration
Authentication and headers:
- Authorization header uses a bearer token from OPENROUTER_API_KEY.
- Optional X-OpenRouter-Title and Referer/HTTP-Referer come from environment variables.

Request formatting:
- Chat body includes model, messages, temperature, max_tokens, optional frequency_penalty, and stream flag.
- Embeddings use the OpenAI-compatible /embeddings endpoint with model and input array.

Streaming responses:
- stream_deltas() posts with stream=True, iterates Server-Sent Events lines, parses JSON deltas, deduplicates incremental content, and yields text fragments.

Error handling:
- Network errors, non-OK status codes, and malformed JSON are wrapped in OpenRouterClientError with descriptive messages.

Configuration:
- OPENROUTER_MODEL controls the default chat model.
- OPENROUTER_EMBEDDING_MODEL controls the default embedding model.
- OPENROUTER_API_KEY is required; it is managed via openrouter_keys and synced into .env.

Usage in main.py:
- _make_llm() constructs OpenRouterClient with configured model and embedding model.
- _require_api_key() ensures OPENROUTER_API_KEY is present before making requests.
- Settings endpoints validate and persist model IDs against OpenRouter’s model listing.

```mermaid
sequenceDiagram
participant Client as "Caller"
participant Main as "main.py"
participant ORC as "OpenRouterClient"
participant OR as "OpenRouter API"
Client->>Main : POST /v1/completions (or chat route)
Main->>Main : _require_api_key()
Main->>ORC : generate(messages, sampling)
ORC->>OR : POST /chat/completions (headers + body)
OR-->>ORC : JSON response
ORC-->>Main : assistant text
Main-->>Client : reply
Note over ORC,OR : For streaming, stream_deltas() iterates SSE data lines
```

**Diagram sources**
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)

**Section sources**
- [openrouter_client.py:32-63](file://FastAPI_services/src/openrouter_client.py#L32-L63)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [openrouter_keys.py:15-183](file://FastAPI_services/src/openrouter_keys.py#L15-L183)

### Local Embedding Client (Sentence Transformers)
Model catalog:
- Default models include multilingual-e5-small and bge-micro-v2.
- Catalog is persisted under Local_llm/embedding_models.json and supports add, enable/disable, delete operations.

Model loading and caching:
- _load_model() lazily loads SentenceTransformer, either from a local directory if modules.json exists or downloads and caches on first use.
- lru_cache limits concurrent model instances.

Embedding interface:
- LocalEmbeddingClient.embed() validates inputs, encodes texts, normalizes output shape, and raises runtime errors on mismatched dimensions.

Integration points:
- main.py provides settings endpoints to search, add, enable, and remove local embedding models.
- RAG and VectorStore consume EmbeddingClient via factory or instance, selecting provider/model from metadata.

```mermaid
flowchart TD
Start(["embed(texts)"]) --> Validate["Validate non-empty texts"]
Validate --> LoadModel["Load or cache SentenceTransformer"]
LoadModel --> Encode["model.encode(texts)"]
Encode --> Normalize["Normalize array shape"]
Normalize --> CheckShape{"Shape matches input count?"}
CheckShape --> |No| RaiseErr["Raise RuntimeError"]
CheckShape --> |Yes| ReturnVecs["Return list of vectors"]
RaiseErr --> End(["Exit"])
ReturnVecs --> End
```

**Diagram sources**
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)

**Section sources**
- [local_embedding_client.py:18-148](file://FastAPI_services/src/local_embedding_client.py#L18-L148)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [main.py:677-780](file://FastAPI_services/main.py#L677-L780)

### RAG Retrieval and Knowledge Base Ingestion
Retrieval:
- RAG.load_embeddings() pulls candidate chunks from PocketBase filtered by company/topic/user.
- RAG.search() embeds the query using the same provider/model as stored chunks, computes cosine similarity, sorts, and returns top-k hits.
- retrieve_context() concatenates top-k texts for injection into the system prompt.

Ingestion:
- VectorStore.load_documents() extracts text from PDF, DOCX, TXT, JSON, XLSX/XLS, and images (via OCR).
- chunk_text() splits documents into overlapping token-based chunks.
- embed_chunks() batches embedding calls and augments chunks with vectors.
- build_and_store() persists documents and embeddings with metadata including embedding_provider and embedding_model.

Provider selection:
- RAG._get_embedding_client() prefers the injected OpenRouterClient when provider=online and model matches; otherwise falls back to a factory provided by main.py.

```mermaid
sequenceDiagram
participant VS as "VectorStore"
participant EC as "EmbeddingClient"
participant PB as "PocketBase"
VS->>VS : load_documents(folder)
VS->>VS : chunk_text(doc)
VS->>EC : embed_chunks(chunks)
EC-->>VS : vectors
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(id)
```

**Diagram sources**
- [vector_store.py:176-552](file://FastAPI_services/src/vector_store.py#L176-L552)
- [rag.py:71-230](file://FastAPI_services/src/rag.py#L71-L230)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

### Chat Session Orchestration
ChatSession:
- start_new_session()/continue_session() manage session lifecycle and history.
- chat() persists user message, builds system payload (with optional RAG context), calls llm.generate(), persists assistant reply, and updates memory.
- begin_turn()/finish_turn() support streaming workflows where caller replaces last user content with multimodal parts before streaming.

Provider wiring:
- main.py’s _make_chat_llm() returns OpenRouterClient for online provider or a llama_runtime-backed client for local provider.

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)

## Dependency Analysis
- OpenRouterClient depends on requests and environment variables for auth and app identity.
- LocalEmbeddingClient depends on sentence-transformers and numpy; model catalog is persisted locally.
- RAG depends on PocketBaseClient and EmbeddingClient abstraction; it does not hardcode providers.
- VectorStore depends on tiktoken, pytesseract, and various document libraries; it persists to PocketBase.
- main.py orchestrates all components and enforces environment configuration and CORS.

```mermaid
graph LR
ORC["OpenRouterClient"] --> ENV[".env / OS Env"]
LEC["LocalEmbeddingClient"] --> ST["sentence-transformers"]
RAG["RAG"] --> PB["PocketBaseClient"]
RAG --> EC["EmbeddingClient"]
VS["VectorStore"] --> PB
VS --> EC
MAIN["main.py"] --> ORC
MAIN --> LEC
MAIN --> RAG
MAIN --> VS
MAIN --> CS["ChatSession"]
```

**Diagram sources**
- [openrouter_client.py:15-27](file://FastAPI_services/src/openrouter_client.py#L15-L27)
- [local_embedding_client.py:1-16](file://FastAPI_services/src/local_embedding_client.py#L1-L16)
- [rag.py:1-26](file://FastAPI_services/src/rag.py#L1-L26)
- [vector_store.py:1-31](file://FastAPI_services/src/vector_store.py#L1-L31)
- [main.py:35-62](file://FastAPI_services/main.py#L35-L62)

**Section sources**
- [requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

## Performance Considerations
- Streaming chat: Prefer stream_deltas() for interactive UIs to reduce perceived latency.
- Embedding batching: VectorStore.embed_chunks() batches requests; tune batch_size to balance throughput and API limits.
- Model caching: LocalEmbeddingClient uses lru_cache to avoid reloading models; keep model count reasonable.
- Token-based chunking: Adjust chunk_size and chunk_overlap to optimize retrieval quality vs. storage cost.
- Timeouts: OpenRouterClient timeout should reflect network conditions; increase for large payloads or slow networks.
- OCR preprocessing: Image enhancement and scaling improve Tesseract accuracy; ensure Tesseract binaries are installed.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing OPENROUTER_API_KEY: Ensure a key is added and activated via settings; main.py requires it for online chat and embeddings.
- Invalid model ID: Settings endpoints validate model IDs against OpenRouter’s model listing; ensure the active key has access.
- Local embedding model not found: Verify model id exists in Local_llm/embedding_models.json and is enabled; install sentence-transformers.
- Tesseract OCR errors: Install tesseract-ocr and language packs; ensure pytesseract can locate binaries.
- RAG retrieval failures: Ensure embeddings were built with a single embedding model per knowledge base; check PocketBase API rules for visibility.
- Rate limiting: Respect OpenRouter quotas; implement retries/backoff at the application layer if needed.

**Section sources**
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)
- [exceptions.py:17-35](file://FastAPI_services/src/exceptions.py#L17-L35)

## Conclusion
The DjamAI PocketBase App V1 cleanly separates concerns between online and offline embedding providers through a shared EmbeddingClient interface. OpenRouterClient provides robust chat and embedding capabilities with streaming and comprehensive error handling, while LocalEmbeddingClient offers offline vector generation with model catalog management. RAG and VectorStore integrate these providers seamlessly, enabling scalable knowledge-base workflows. Proper configuration of environment variables and careful tuning of batching, chunking, and timeouts will yield reliable performance across both online and local modes.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Configuration Requirements and Environment Variables
- OPENROUTER_API_KEY: Required for online chat and embeddings; managed via settings and synced into .env.
- OPENROUTER_MODEL: Default chat model identifier.
- OPENROUTER_EMBEDDING_MODEL: Default embedding model identifier.
- POCKETBASE_URL: Base URL for PocketBase; used for CORS and client initialization.
- LOCAL_EMBEDDING_MODEL: Preferred local embedding model id; falls back to catalog defaults.

Setup steps:
- Install dependencies from requirements.txt.
- Add and activate an OpenRouter key via settings endpoints; verify model IDs against OpenRouter’s listing.
- Optionally add local embedding models; they will be downloaded and cached on first use.
- Ensure Tesseract OCR is installed for image processing.

**Section sources**
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)