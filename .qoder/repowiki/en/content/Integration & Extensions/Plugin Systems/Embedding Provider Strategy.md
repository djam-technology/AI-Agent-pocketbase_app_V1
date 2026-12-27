# Embedding Provider Strategy

<cite>
**Referenced Files in This Document**
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [main.py](file://FastAPI_services/main.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [embedding_models.json](file://Local_llm/embedding_models.json)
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
This document explains the embedding provider strategy pattern used to swap between local and online embedding services. The system defines a common interface for embedding providers, implements two concrete clients (local Sentence Transformers and OpenRouter embeddings), and exposes a factory that selects the correct implementation based on configuration. It also covers how RAG and knowledge-base ingestion consume the strategy, how to add new providers, performance and caching considerations, runtime switching, error handling, fallback behavior, and monitoring guidance.

## Project Structure
The embedding strategy is implemented across a small set of focused modules:
- Interface and local client live in the local embedding module.
- Online embedding client lives in the OpenRouter client module.
- A factory function in the FastAPI entrypoint wires providers into RAG and ingestion pipelines.
- RAG and VectorStore consume the strategy through dependency injection.

```mermaid
graph TB
subgraph "FastAPI Service"
Main["main.py<br/>Factory + Routes"]
RAG["src/rag.py<br/>Retriever"]
VS["src/vector_store.py<br/>Ingestion"]
end
subgraph "Embedding Providers"
Local["src/local_embedding_client.py<br/>EmbeddingClient + LocalEmbeddingClient"]
Online["src/openrouter_client.py<br/>OpenRouterClient.embed()"]
end
Main --> RAG
Main --> VS
RAG --> Local
RAG --> Online
VS --> Local
VS --> Online
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

## Core Components
- EmbeddingClient protocol: a minimal interface with an embed method and an embedding_model attribute.
- LocalEmbeddingClient: local provider backed by Sentence Transformers with model caching and catalog management.
- OpenRouterClient.embed(): online provider using OpenRouter’s OpenAI-compatible /embeddings endpoint.
- Factory _make_embedding_client: selects provider and validates parameters before returning an instance.
- RAG and VectorStore: consumers that receive an EmbeddingClient via dependency injection or factory.

Key responsibilities:
- Interface consistency: both providers expose embed(texts) -> list[list[float]].
- Configuration-driven selection: provider string plus optional model id.
- Validation and safety: reject unsupported models, enforce environment constraints, and return clear errors.
- Caching and batching: model loading cache and batched embedding calls.

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

## Architecture Overview
The embedding strategy decouples business logic from provider specifics. RAG and VectorStore depend only on the EmbeddingClient interface. The FastAPI layer decides which provider to use based on request parameters and environment configuration.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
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
class RAG {
+search(query, top_k) Hit[]
+retrieve_context(query, k) string
-_get_embedding_client(provider, model) EmbeddingClient
}
class VectorStore {
+build_and_store(...) dict
+embed_chunks(chunks) EmbeddedChunk[]
-llm EmbeddingClient
}
class Factory {
+_make_embedding_client(provider, model) EmbeddingClient
}
EmbeddingClient <|.. LocalEmbeddingClient
EmbeddingClient <|.. OpenRouterClient
RAG --> EmbeddingClient : "uses"
VectorStore --> EmbeddingClient : "uses"
Factory --> EmbeddingClient : "creates"
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)

## Detailed Component Analysis

### Strategy Interface and Implementations
- EmbeddingClient protocol defines the contract:
  - embedding_model: identifier used by the provider.
  - embed(texts): returns one vector per input text.
- LocalEmbeddingClient:
  - Uses Sentence Transformers.
  - Loads models from Local_llm directory if present; otherwise downloads and caches them.
  - Validates inputs and normalizes output shape.
- OpenRouterClient.embed():
  - Calls OpenRouter’s /embeddings endpoint.
  - Batches texts in a single request to minimize round-trips.
  - Parses response and raises typed errors on failure.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Factory as "_make_embedding_client"
participant Local as "LocalEmbeddingClient"
participant Online as "OpenRouterClient"
Caller->>Factory : provider="local", model="..."
alt provider == "local"
Factory->>Local : construct(model_id)
Factory-->>Caller : EmbeddingClient
Caller->>Local : embed(texts)
Local-->>Caller : vectors
else provider == "online"
Factory->>Online : construct(embedding_model=...)
Factory-->>Caller : EmbeddingClient
Caller->>Online : embed(texts)
Online-->>Caller : vectors
end
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### Factory and Runtime Switching
- _make_embedding_client(provider, model):
  - For "local": resolves model id from request or environment, validates against catalog, and returns LocalEmbeddingClient.
  - For "online": enforces OPENROUTER_EMBEDDING_MODEL and returns OpenRouterClient configured for embeddings.
  - Rejects unknown providers and mismatched online models.
- RAG uses the factory when it needs to create a client matching stored chunk metadata.
- VectorStore receives an EmbeddingClient directly and persists provider/model metadata with each chunk.

```mermaid
flowchart TD
Start(["Request"]) --> CheckProvider{"provider?"}
CheckProvider --> |local| ResolveLocal["Resolve model id<br/>from request or env"]
ResolveLocal --> ValidateLocal{"Model in catalog?"}
ValidateLocal --> |No| ErrLocal["Return 400: unsupported model"]
ValidateLocal --> |Yes| NewLocal["Create LocalEmbeddingClient"]
CheckProvider --> |online| EnforceOnline["Enforce OPENROUTER_EMBEDDING_MODEL"]
EnforceOnline --> Match{"Requested matches config?"}
Match --> |No| ErrOnline["Return 400: model mismatch"]
Match --> |Yes| NewOnline["Create OpenRouterClient"]
NewLocal --> Return(["Return EmbeddingClient"])
NewOnline --> Return
ErrLocal --> End(["Exit"])
ErrOnline --> End
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [main.py:183-195](file://FastAPI_services/main.py#L183-L195)

**Section sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [main.py:183-195](file://FastAPI_services/main.py#L183-L195)

### Local Embedding Client Details
- Model catalog:
  - Stored in Local_llm/embedding_models.json.
  - Supports adding, enabling/disabling, and deleting models.
  - Defaults include multilingual-e5-small and bge-micro-v2.
- Model loading:
  - First run downloads and caches under Local_llm/<directory>.
  - Subsequent runs load locally with local_files_only=True.
  - LRU cache avoids repeated instantiation.
- Input validation:
  - Non-empty texts required.
  - Output shape validated to match input length.

```mermaid
flowchart TD
Entry(["embed(texts)"]) --> Validate["Validate non-empty"]
Validate --> LoadModel["_load_model(model_id)"]
LoadModel --> Encode["model.encode(texts)"]
Encode --> Normalize["Normalize to 2D array"]
Normalize --> ShapeCheck{"Shape matches len(texts)?"}
ShapeCheck --> |No| RaiseShape["Raise RuntimeError"]
ShapeCheck --> |Yes| ReturnVec["Return list of vectors"]
```

**Diagram sources**
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)

**Section sources**
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)

### Online Embedding Client Details
- OpenRouterClient.embed():
  - Sends all texts in one request to reduce latency.
  - Requires OPENROUTER_API_KEY and OPENROUTER_EMBEDDING_MODEL.
  - Raises typed errors for network failures, non-OK status, and parse errors.

**Section sources**
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)

### RAG Integration
- RAG.search():
  - Loads chunks scoped by company/topic/user.
  - Ensures all chunks share the same embedding provider/model.
  - Creates an EmbeddingClient via factory or reuses provided OpenRouterClient.
  - Computes cosine similarity and returns top-k hits.
- retrieve_context():
  - Convenience wrapper returning concatenated context strings.

```mermaid
sequenceDiagram
participant RAG as "RAG"
participant PB as "PocketBaseClient"
participant Factory as "_make_embedding_client"
participant EC as "EmbeddingClient"
RAG->>PB : load_embeddings(company, topic, user)
PB-->>RAG : chunks
RAG->>RAG : validate uniform provider/model
RAG->>Factory : get_embedding_client(provider, model)
Factory-->>RAG : EmbeddingClient
RAG->>EC : embed([query])
EC-->>RAG : query_vec
RAG->>RAG : compute cosine similarity
RAG-->>Caller : top_k hits
```

**Diagram sources**
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)

**Section sources**
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)

### VectorStore Integration
- VectorStore.build_and_store():
  - Ingests documents, chunks them, embeds in batches, and stores rows with metadata including embedding_provider and embedding_model.
  - Uses the injected EmbeddingClient for embedding.
- embed_chunks():
  - Batches texts and calls llm.embed(texts).

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

### Adding a New Embedding Provider
To add a new provider:
- Implement a class that satisfies EmbeddingClient:
  - Provide embedding_model attribute.
  - Implement embed(texts) -> list[list[float]].
- Extend _make_embedding_client to recognize the new provider string and return your instance.
- If needed, update settings endpoints to allow configuring the new provider.
- Ensure metadata persistence includes provider/model so RAG can reconstruct the correct client.

```mermaid
flowchart TD
Define["Define new provider class<br/>implements EmbeddingClient"] --> Register["Register provider in factory"]
Register --> Configure["Expose configuration endpoints"]
Configure --> Persist["Persist provider/model in metadata"]
Persist --> Consume["Use in RAG/VectorStore"]
```

[No sources needed since this diagram shows conceptual workflow, not actual code structure]

## Dependency Analysis
- Coupling:
  - RAG and VectorStore depend only on EmbeddingClient, not on specific providers.
  - main.py owns provider selection and validation.
- External dependencies:
  - sentence-transformers for local embeddings.
  - requests for OpenRouter HTTP calls.
  - PocketBaseClient for persistence.
- Potential circular dependencies:
  - None observed; providers are leaf components.

```mermaid
graph TB
Main["main.py"] --> RAG["src/rag.py"]
Main --> VS["src/vector_store.py"]
RAG --> Local["src/local_embedding_client.py"]
RAG --> Online["src/openrouter_client.py"]
VS --> Local
VS --> Online
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

## Performance Considerations
- Local embeddings:
  - Model loading is cached with lru_cache(maxsize=8).
  - First use downloads and saves models locally to avoid repeated downloads.
  - encode() uses convert_to_numpy=True and disables progress bar for speed.
- Online embeddings:
  - Batches multiple texts in a single request to reduce round-trips.
  - Network timeouts and retries should be handled at the caller level if needed.
- Chunking and batching:
  - VectorStore.chunk_text uses token-based splitting with configurable overlap.
  - embed_chunks batches by batch_size to balance memory and throughput.
- Monitoring:
  - Log embedding counts and errors.
  - Track latency and throughput at the API layer for provider-specific metrics.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Unsupported local model:
  - Ensure the model id exists in Local_llm/embedding_models.json and is enabled.
  - Use settings endpoints to add or enable models.
- Missing API key:
  - OPENROUTER_API_KEY must be set for online embeddings.
- Model mismatch:
  - When building a knowledge base, the embedding provider/model must match existing chunks.
  - Rebuild the knowledge base if you switch providers/models.
- Errors:
  - LocalEmbeddingClient raises RuntimeError on encoding failures or shape mismatches.
  - OpenRouterClient raises OpenRouterClientError on HTTP or parse errors.
  - RAG raises RAGError when no embeddings are visible or when mixed providers exist.
  - VectorStore raises VectorStoreError on ingestion/embedding failures.

**Section sources**
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Conclusion
The embedding provider strategy cleanly separates provider concerns from business logic. The EmbeddingClient protocol ensures consistent behavior across local and online implementations. The factory centralizes configuration and validation, while RAG and VectorStore remain provider-agnostic. With careful model catalog management, caching, batching, and robust error handling, the system supports flexible, high-performance embedding generation and retrieval. Extending the strategy to additional providers requires implementing the interface and registering the provider in the factory.

[No sources needed since this section summarizes without analyzing specific files]