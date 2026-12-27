# RAG Engine

<cite>
**Referenced Files in This Document**
- [rag.py](file://FastAPI_services/src/rag.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [main.py](file://FastAPI_services/main.py)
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
This document explains the Retrieval-Augmented Generation engine implemented in this repository. The retrieval half is centered on a `RAG` class that loads candidate embedding chunks from PocketBase, embeds the user query, ranks candidates by cosine similarity, and returns either ranked hits or a context string for grounding responses. Context is injected into the active turn’s system prompt through `ChatSession`, without altering stored conversation history. An embedding client factory supports both local sentence-transformer models and online OpenRouter embeddings. The documentation covers algorithms, configuration, source attribution, error handling, and performance tuning.

## Project Structure
The RAG engine lives under `FastAPI_services/src`. Key files:
- `rag.py`: Retrieval logic, cosine similarity, search, and context assembly.
- `chat_session.py`: Conversation orchestration and per-turn system prompt injection.
- `local_embedding_client.py`: Local embedding provider and model catalog.
- `openrouter_client.py`: Online embedding and chat client.
- `pocketbase_client.py`: Persistence layer for documents, embeddings, and chat history.
- `vector_store.py`: Knowledge-base ingestion pipeline producing embeddings.
- `exceptions.py`: Custom exception types used across components.
- `main.py`: FastAPI routes, request/response models, and embedding client factory wiring.

```mermaid
graph TB
Client["Web UI / API Caller"] --> Routes["FastAPI Routes<br/>main.py"]
Routes --> ChatSession["ChatSession<br/>chat_session.py"]
Routes --> Retrieve["Retrieve Endpoint<br/>main.py"]
ChatSession --> RAG["RAG Retriever<br/>rag.py"]
RAG --> PB["PocketBaseClient<br/>pocketbase_client.py"]
RAG --> EmbedFactory["Embedding Client Factory<br/>main.py"]
EmbedFactory --> LocalEmbed["LocalEmbeddingClient<br/>local_embedding_client.py"]
EmbedFactory --> OnlineEmbed["OpenRouterClient.embed()<br/>openrouter_client.py"]
VectorStore["VectorStore Ingestion<br/>vector_store.py"] --> PB
```

**Diagram sources**
- [main.py:358-389](file://FastAPI_services/main.py#L358-L389)
- [chat_session.py:44-75](file://FastAPI_services/src/chat_session.py#L44-L75)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [chat_session.py:1-19](file://FastAPI_services/src/chat_session.py#L1-L19)
- [main.py:1-13](file://FastAPI_services/main.py#L1-L13)

## Core Components
- `RAG`: Cosine-similarity retriever over PocketBase-stored embeddings. It lazily loads chunks, validates embedding model consistency, embeds queries via an embedding client, computes similarity, sorts results, and exposes `search` and `retrieve_context`.
- `ChatSession`: Manages sessions, persists messages, builds per-turn system content with optional RAG context, and calls the LLM. Retrieval failures are surfaced rather than silently degrading.
- `LocalEmbeddingClient`: Local embedding provider backed by cached Sentence Transformers models; implements the shared `EmbeddingClient` protocol.
- `OpenRouterClient`: Online embedding provider using OpenRouter’s OpenAI-compatible `/embeddings` endpoint; also provides chat generation.
- `PocketBaseClient`: Persistence layer for documents, embeddings, and chat history; scopes embeddings by company/topic/user.
- `VectorStore`: Ingestion pipeline that loads documents, chunks them, embeds them, and stores rows in PocketBase with metadata including embedding provider/model.
- `exceptions.py`: Defines `RAGError`, `VectorStoreError`, `ChatSessionError`, and others for structured error handling.

**Section sources**
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [chat_session.py:44-251](file://FastAPI_services/src/chat_session.py#L44-L251)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-281](file://FastAPI_services/src/openrouter_client.py#L65-L281)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)

## Architecture Overview
The RAG engine integrates retrieval into chat turns while preserving stored conversation history. On each turn, `ChatSession` optionally retrieves knowledge-base context and appends it to the current system message only. The `RAG` class uses cosine similarity computed in Python because PocketBase lacks native vector search. Embedding providers are selected via a factory based on chunk metadata.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Routes as "FastAPI Routes<br/>main.py"
participant Session as "ChatSession<br/>chat_session.py"
participant RAG as "RAG<br/>rag.py"
participant PB as "PocketBaseClient<br/>pocketbase_client.py"
participant Embed as "Embedding Client<br/>local or online"
participant LLM as "LLM Client<br/>openrouter_client.py"
Caller->>Routes : POST /v1/chat (rag=true, rag_top_k)
Routes->>Session : chat(user_input)
Session->>PB : save_message(user, session, role="user")
Session->>RAG : retrieve_context(query, k=rag_top_k)
RAG->>PB : load_embeddings(company/topic/user)
PB-->>RAG : candidate chunks
RAG->>Embed : embed([query])
Embed-->>RAG : query vector
RAG->>RAG : cosine_similarity(query_vec, chunk.embedding)
RAG-->>Session : context string
Session->>LLM : generate(system + history + user)
LLM-->>Session : assistant reply
Session->>PB : save_message(role="assistant")
Session-->>Routes : reply
Routes-->>Caller : response
```

**Diagram sources**
- [main.py:358-389](file://FastAPI_services/main.py#L358-L389)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

## Detailed Component Analysis

### RAG Class Implementation
- Responsibilities:
  - Load candidate chunks from PocketBase scoped by company/topic/user.
  - Validate that all chunks use the same embedding provider/model.
  - Embed the query using the appropriate embedding client.
  - Compute cosine similarity between query vector and each chunk embedding.
  - Sort by score descending and return top-k hits or a joined context string.
- Key methods:
  - `load_embeddings`: Loads chunks and logs counts.
  - `cosine_similarity`: Computes normalized dot product; returns 0.0 if either vector is zero.
  - `search`: Lazy loading, validation, embedding, scoring, sorting, slicing.
  - `retrieve_context`: Joins top-k texts for prompt injection.
- Error handling:
  - Wraps storage and embedding errors in `RAGError`.
  - Raises when no embeddings are visible or when multiple embedding models are mixed.

```mermaid
flowchart TD
Start(["search(query, top_k)"]) --> CheckLoaded{"Chunks loaded?"}
CheckLoaded --> |No| Load["load_embeddings()"]
CheckLoaded --> |Yes| ValidateModel["Validate single embedding config"]
Load --> ValidateModel
ValidateModel --> ModelOK{"Single model?"}
ModelOK --> |No| RaiseMix["Raise RAGError(mixed models)"]
ModelOK --> |Yes| EmbedQuery["Embed query via chosen client"]
EmbedQuery --> ScoreLoop["For each chunk:<br/>compute cosine_similarity"]
ScoreLoop --> Sort["Sort scores descending"]
Sort --> Slice["Return top_k hits"]
Slice --> End(["Hits list"])
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

**Section sources**
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

### Vector Similarity Search Algorithms
- Algorithm: Cosine similarity between normalized vectors.
- Implementation details:
  - Converts inputs to float arrays.
  - Computes norms; if denominator is zero, returns 0.0.
  - Returns dot product divided by product of norms.
- Complexity:
  - Per-chunk similarity: O(d), where d is embedding dimension.
  - Total for n chunks: O(n·d).
  - Sorting: O(n log n).
- Optimization opportunities:
  - Pre-normalize stored embeddings to avoid repeated norm computation.
  - Use vectorized operations for batched similarity.
  - Reduce candidate set via stronger scoping filters.

**Section sources**
- [rag.py:122-137](file://FastAPI_services/src/rag.py#L122-L137)

### Context Retrieval Mechanisms
- Scoping:
  - Chunks are filtered by company/topic/user at load time.
  - Scope can be overridden per call and persisted on the instance.
- Provider selection:
  - Reads `embedding_provider` and `embedding_model` from chunk metadata.
  - Ensures all chunks share one embedding configuration.
- Client resolution:
  - Prefers provided `OpenRouterClient` if provider is "online" and model matches.
  - Falls back to `embedding_client_factory` if available.
  - Otherwise raises `RAGError` if no client is configured.
- Output:
  - `retrieve_context` joins top-k chunk texts with double newlines.

**Section sources**
- [rag.py:168-213](file://FastAPI_services/src/rag.py#L168-L213)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

### Integration with ChatSession for Grounding Responses
- Injection point:
  - `_build_system_content` appends retrieved context to the current turn’s system message.
  - Stored history remains unchanged; only the payload sent to the LLM includes context.
- Failure policy:
  - Retrieval exceptions are logged and re-raised as `RAGError`; no ungrounded fallback.
  - Empty context after retrieval also raises `RAGError`.
- Configuration:
  - `rag_top_k` controls how many chunks are included per turn.

```mermaid
sequenceDiagram
participant Session as "ChatSession"
participant RAG as "RAG"
participant LLM as "LLM Client"
Session->>Session : _build_system_content(user_input)
alt RAG enabled
Session->>RAG : retrieve_context(user_input, k=rag_top_k)
RAG-->>Session : context string
Session->>Session : append context to system prompt
else No RAG
Session->>Session : use base system_prompt
end
Session->>LLM : generate(system + history + user)
LLM-->>Session : reply
```

**Diagram sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

**Section sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Embedding Client Factory Pattern
- Purpose:
  - Selects the correct embedding provider based on chunk metadata and runtime configuration.
- Behavior:
  - For "local", constructs `LocalEmbeddingClient` with a validated model id.
  - For "online", constructs `OpenRouterClient` with the configured embedding model.
  - Validates model availability and settings before construction.
- Usage:
  - Used by `RAG._get_embedding_client` and exposed via FastAPI endpoints for settings.

```mermaid
classDiagram
class EmbeddingClient {
+string embedding_model
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+string embedding_provider
+string embedding_model
+embed(texts) list[]float~~
}
class OpenRouterClient {
+string embedding_model
+embed(texts) list[]float~~
}
EmbeddingClient <|.. LocalEmbeddingClient
EmbeddingClient <|.. OpenRouterClient
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:198-213](file://FastAPI_services/src/rag.py#L198-L213)

### Top-k Parameter Configuration
- Query-time control:
  - `RAG.search(top_k)` returns up to `top_k` hits.
  - `ChatSession.rag_top_k` controls how many chunks are included per turn.
- API-level constraints:
  - `rag_top_k` is bounded between 1 and 20 in request models.
- Recommendations:
  - Start with small values (e.g., 3–5) and increase if recall is insufficient.
  - Combine with better chunking and scoping to improve precision.

**Section sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [chat_session.py:47-75](file://FastAPI_services/src/chat_session.py#L47-L75)
- [main.py:358-389](file://FastAPI_services/main.py#L358-L389)

### Source Attribution Display
- Metadata preservation:
  - Each hit includes `metadata` from the embedding row.
  - `VectorStore` writes `embedding_provider` and `embedding_model` into metadata during ingestion.
- Display guidance:
  - Frontend can render `metadata.source`, `metadata.page`, `metadata.sheet`, etc., alongside each hit.
  - When building context strings, only text is joined; metadata is available in the hits list for attribution.

**Section sources**
- [vector_store.py:522-538](file://FastAPI_services/src/vector_store.py#L522-L538)
- [rag.py:184-190](file://FastAPI_services/src/rag.py#L184-L190)

### Error Handling for Retrieval Failures
- Exceptions:
  - `RAGError` wraps storage and embedding failures.
  - `ChatSessionError` indicates misuse of session lifecycle.
  - `VectorStoreError` indicates ingestion failures.
- Policies:
  - `RAG.search` raises when no embeddings are visible or when embedding models differ.
  - `ChatSession._build_system_content` refuses ungrounded chat on retrieval failure or empty context.
  - `PocketBaseClient` methods raise typed errors for network/validation issues.

**Section sources**
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)
- [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182)
- [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)

### How Retrieved Context Is Injected Without Altering History
- Mechanism:
  - `ChatSession.chat` persists the user message and appends it to in-memory history.
  - System content is built per turn with optional RAG context appended.
  - The LLM receives system + history + user; assistant reply is persisted afterward.
  - Stored history contains only user and assistant messages; context is transient.

**Section sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Examples of Query Processing, Similarity Threshold Tuning, and Performance Optimization
- Query processing flow:
  - User input → `ChatSession.chat` → `RAG.retrieve_context` → `RAG.search` → cosine similarity → top-k → context string → LLM generation.
- Similarity threshold tuning:
  - The implementation does not apply a hard threshold; ranking is by score descending.
  - To enforce thresholds, callers can filter hits by score before joining context.
- Performance optimization techniques:
  - Reduce candidate set via tighter company/topic/user scoping.
  - Pre-normalize embeddings to speed up cosine similarity.
  - Batch embedding requests for ingestion; keep `batch_size` reasonable.
  - Cache local embedding models via `lru_cache`.
  - Tune `chunk_size` and `chunk_overlap` to balance recall and token budget.
  - Limit `rag_top_k` to reduce prompt size and latency.

**Section sources**
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [main.py:358-389](file://FastAPI_services/main.py#L358-L389)

## Dependency Analysis
- Coupling:
  - `RAG` depends on `PocketBaseClient` and an embedding client (local or online).
  - `ChatSession` depends on `PocketBaseClient` and any `ChatLLM` implementing `generate`.
  - `VectorStore` depends on `PocketBaseClient` and an `EmbeddingClient`.
- Cohesion:
  - Each module has a clear responsibility: persistence, retrieval, ingestion, chat orchestration, embedding providers.
- External dependencies:
  - PocketBase SDK for storage.
  - Requests for OpenRouter HTTP calls.
  - Sentence Transformers for local embeddings.
  - tiktoken for token-based chunking.

```mermaid
graph LR
RAG["RAG"] --> PB["PocketBaseClient"]
RAG --> EC["EmbeddingClient"]
EC --> Local["LocalEmbeddingClient"]
EC --> Online["OpenRouterClient"]
Chat["ChatSession"] --> PB
Chat --> LLM["ChatLLM"]
Store["VectorStore"] --> PB
Store --> EC
```

**Diagram sources**
- [rag.py:22-26](file://FastAPI_services/src/rag.py#L22-L26)
- [chat_session.py:26-31](file://FastAPI_services/src/chat_session.py#L26-L31)
- [vector_store.py:27-29](file://FastAPI_services/src/vector_store.py#L27-L29)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)

**Section sources**
- [rag.py:22-26](file://FastAPI_services/src/rag.py#L22-L26)
- [chat_session.py:26-31](file://FastAPI_services/src/chat_session.py#L26-L31)
- [vector_store.py:27-29](file://FastAPI_services/src/vector_store.py#L27-L29)

## Performance Considerations
- Cosine similarity cost scales linearly with embedding dimension and candidate count.
- Candidate filtering reduces memory and compute usage.
- Local embedding model caching avoids repeated downloads and initialization.
- Batching embeddings during ingestion minimizes HTTP round-trips.
- Prompt size grows with `rag_top_k`; tune to balance relevance and latency.
- Consider pre-normalizing stored embeddings to avoid repeated norm calculations.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- No embeddings visible:
  - Ensure PocketBase List/View rules allow the authenticated user to see rows.
  - Verify company/topic/user scoping matches stored chunks.
- Mixed embedding models:
  - Rebuild the knowledge base using a single embedding provider/model.
- Retrieval failures:
  - Check network connectivity and API keys for online embeddings.
  - Validate local model installation and catalog entries.
- Empty context:
  - Increase `rag_top_k` or adjust chunking parameters.
  - Confirm chunks contain relevant text and proper metadata.

**Section sources**
- [rag.py:155-182](file://FastAPI_services/src/rag.py#L155-L182)
- [chat_session.py:234-241](file://FastAPI_services/src/chat_session.py#L234-L241)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)

## Conclusion
The RAG engine provides a robust, configurable retrieval layer integrated into chat sessions. It uses cosine similarity over PocketBase-stored embeddings, supports both local and online embedding providers via a factory pattern, and injects context into per-turn system prompts without altering stored history. Proper scoping, thresholding strategies, and performance tuning ensure reliable grounding of responses while maintaining clear error handling and source attribution.

[No sources needed since this section summarizes without analyzing specific files]