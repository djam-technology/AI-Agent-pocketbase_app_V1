# Embedding Generation

<cite>
**Referenced Files in This Document**
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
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
This document explains the embedding generation functionality used to build and query a knowledge base. It focuses on:
- The batch processing implementation in `embed_chunks`.
- Integration with the shared `EmbeddingClient` interface for both local Sentence Transformers and OpenRouter embeddings.
- Batching strategy, vector dimension handling, and metadata augmentation with provider and model information.
- Error handling, retry behavior, and performance optimization techniques.
- Practical workflows, provider selection criteria, cost considerations, and troubleshooting guidance.

## Project Structure
The embedding pipeline is implemented across a small set of focused modules:
- `local_embedding_client.py`: Local embedding client using Sentence Transformers and an `EmbeddingClient` protocol.
- `openrouter_client.py`: Online embedding client that calls OpenRouter’s OpenAI-compatible `/embeddings` endpoint.
- `vector_store.py`: Ingestion pipeline including chunking, batching, embedding, and storage into PocketBase.
- `rag.py`: Retrieval logic that loads stored chunks, selects the correct embedding client based on metadata, and computes similarity.
- `exceptions.py`: Custom exception types used throughout the embedding and retrieval layers.

```mermaid
graph TB
VS["VectorStore<br/>chunk + embed + store"] --> EC["EmbeddingClient Interface"]
EC --> LEC["LocalEmbeddingClient<br/>Sentence Transformers"]
EC --> ORC["OpenRouterClient<br/>Online /embeddings"]
VS --> PB["PocketBaseClient<br/>embeddings collection"]
RAG["RAG Retriever"] --> PB
RAG --> EC
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)

**Section sources**
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [local_embedding_client.py:1-25](file://FastAPI_services/src/local_embedding_client.py#L1-L25)
- [openrouter_client.py:1-13](file://FastAPI_services/src/openrouter_client.py#L1-L13)
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)

## Core Components
- EmbeddingClient Protocol: A minimal interface requiring `embedding_model` and `embed(texts)` returning a list of vectors. Both local and online clients implement this contract.
- LocalEmbeddingClient: Uses cached Sentence Transformers models from `Local_llm`, validates outputs, and raises clear errors on failures or shape mismatches.
- OpenRouterClient: Calls OpenRouter’s OpenAI-compatible `/embeddings` endpoint with robust error handling and logging.
- VectorStore: Orchestrates loading, token-based chunking, batched embedding via `embed_chunks`, and persistence to PocketBase with metadata augmentation.
- RAG: Loads stored chunks, infers provider/model from metadata, selects the appropriate embedding client, and performs cosine similarity search.

Key responsibilities:
- Batching: `VectorStore.embed_chunks` splits chunks by `batch_size` and calls the underlying client once per batch.
- Metadata augmentation: Each embedded chunk stores `embedding_provider` and `embedding_model` in its metadata.
- Provider selection: `RAG._get_embedding_client` chooses between online and local clients based on stored metadata and configuration.

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

## Architecture Overview
The embedding architecture separates concerns cleanly:
- Ingestion: `VectorStore` handles document extraction, token-based chunking, and batched embedding.
- Storage: Embedded rows are persisted to PocketBase with rich metadata.
- Retrieval: `RAG` reads chunks, determines the embedding provider/model from metadata, and uses the matching client to embed queries and compute similarity.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant VS as "VectorStore"
participant EC as "EmbeddingClient"
participant PB as "PocketBaseClient"
Caller->>VS : build_and_store(source_path, user_id, company, topic)
VS->>VS : load_documents(folder_path)
VS->>VS : chunk_text(doc)
VS->>VS : embed_chunks(chunks)
VS->>EC : embed(texts_batch)
EC-->>VS : vectors_batch
VS->>PB : save_embeddings(rows_with_metadata)
PB-->>VS : success
VS-->>Caller : summary(embedding_provider, embedding_model, counts)
```

**Diagram sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

## Detailed Component Analysis

### EmbeddingClient Interface and Implementations
The `EmbeddingClient` protocol defines a uniform API for embedding providers:
- `embedding_model`: Identifier string used by the provider.
- `embed(texts)`: Returns a list of vectors, one per input text.

Two implementations exist:
- `LocalEmbeddingClient`: Uses Sentence Transformers with a cached model loader. It validates output shapes and wraps errors in a runtime exception.
- `OpenRouterClient`: Calls OpenRouter’s OpenAI-compatible `/embeddings` endpoint. It validates inputs, logs errors, and raises a dedicated client error on HTTP or parsing failures.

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
EmbeddingClient <|.. LocalEmbeddingClient : "implements"
EmbeddingClient <|.. OpenRouterClient : "implements"
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

**Section sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)

### Batch Processing in embed_chunks
`VectorStore.embed_chunks` implements efficient batch processing:
- Splits the input chunk list into windows of size `batch_size`.
- Extracts text from each chunk and calls the embedding client once per batch.
- Zips returned vectors back to their original chunks and augments metadata.
- Wraps any failure in `VectorStoreError` for consistent error handling.

```mermaid
flowchart TD
Start(["embed_chunks(chunks)"]) --> Init["Initialize empty embedded list"]
Init --> Loop{"More batches?"}
Loop --> |Yes| Slice["Slice next batch of size batch_size"]
Slice --> Texts["Extract texts from batch"]
Texts --> Call["Call llm.embed(texts)"]
Call --> Zip["Zip batch with returned vectors"]
Zip --> Augment["Augment each item with embedding and metadata"]
Augment --> Append["Append to embedded list"]
Append --> Loop
Loop --> |No| Return(["Return embedded chunks"])
```

**Diagram sources**
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)

**Section sources**
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)

### Metadata Augmentation and Provider Selection
During ingestion, each embedded row includes:
- `embedding_provider`: Label indicating the provider (e.g., `"local"` or `"online"`).
- `embedding_model`: Model identifier used to generate the vectors.

At retrieval time, `RAG` inspects chunk metadata to determine the provider and model, then selects the appropriate embedding client:
- If the provider is `"online"` and an `OpenRouterClient` is configured with a matching model, it reuses that client.
- Otherwise, it uses the provided factory to create a matching client.
- If no client can be resolved, it raises a `RAGError`.

```mermaid
sequenceDiagram
participant RAG as "RAG.search"
participant Meta as "Chunk Metadata"
participant Factory as "EmbeddingClientFactory"
participant Client as "EmbeddingClient"
RAG->>Meta : Read embedding_provider and embedding_model
RAG->>RAG : Validate all chunks use same config
alt Online client available and matches model
RAG->>Client : Use existing OpenRouterClient
else Factory available
RAG->>Factory : Create(provider, model)
Factory-->>RAG : EmbeddingClient
else No client configured
RAG-->>RAG : Raise RAGError
end
RAG->>Client : embed([query])
Client-->>RAG : Query vector
```

**Diagram sources**
- [rag.py:168-213](file://FastAPI_services/src/rag.py#L168-L213)
- [vector_store.py:522-539](file://FastAPI_services/src/vector_store.py#L522-L539)

**Section sources**
- [rag.py:168-213](file://FastAPI_services/src/rag.py#L168-L213)
- [vector_store.py:522-539](file://FastAPI_services/src/vector_store.py#L522-L539)

### Vector Dimension Handling
- Local client ensures the returned array has the expected number of rows equal to the number of input texts. If not, it raises a runtime error.
- Single-vector outputs are reshaped to 2D before conversion to lists.
- Online client returns vectors directly from the API response; callers should ensure consistent model usage so dimensions match across chunks.

Best practices:
- Keep a single embedding model per knowledge base to avoid dimension mismatch during retrieval.
- Validate that the model’s output dimension matches expectations when switching models.

**Section sources**
- [local_embedding_client.py:190-215](file://FastAPI_services/src/local_embedding_client.py#L190-L215)
- [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176)

### Error Handling and Retry Behavior
- Local client wraps model errors in a runtime exception and validates input/output shapes.
- OpenRouter client logs and raises `OpenRouterClientError` for network errors, non-OK status codes, and JSON parsing issues.
- `VectorStore.embed_chunks` catches exceptions from the embedding client and raises `VectorStoreError` with context.
- `RAG.search` wraps query embedding failures in `RAGError`.

Retry mechanisms:
- There is no built-in retry logic in the current implementation. Callers should implement retries around `embed_chunks` or individual embedding calls if needed.
- For transient network issues with OpenRouter, consider wrapping calls with exponential backoff at the caller layer.

**Section sources**
- [local_embedding_client.py:190-215](file://FastAPI_services/src/local_embedding_client.py#L190-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [rag.py:139-182](file://FastAPI_services/src/rag.py#L139-L182)
- [exceptions.py:17-35](file://FastAPI_services/src/exceptions.py#L17-L35)

## Dependency Analysis
Embedding components depend on:
- `tiktoken` for token-based chunking.
- `sentence_transformers` for local embeddings (loaded lazily).
- `requests` for OpenRouter HTTP calls.
- `numpy` for vector operations in local client and RAG similarity computation.
- `PocketBaseClient` for persistence.

```mermaid
graph LR
VS["VectorStore"] --> TK["tiktoken"]
VS --> PB["PocketBaseClient"]
VS --> EC["EmbeddingClient"]
EC --> ST["sentence_transformers"]
EC --> REQ["requests"]
RAG["RAG"] --> NP["numpy"]
RAG --> PB
```

**Diagram sources**
- [vector_store.py:18-31](file://FastAPI_services/src/vector_store.py#L18-L31)
- [local_embedding_client.py:1-15](file://FastAPI_services/src/local_embedding_client.py#L1-L15)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [openrouter_client.py:15-27](file://FastAPI_services/src/openrouter_client.py#L15-L27)
- [rag.py:15-27](file://FastAPI_services/src/rag.py#L15-L27)

**Section sources**
- [vector_store.py:18-31](file://FastAPI_services/src/vector_store.py#L18-L31)
- [local_embedding_client.py:1-15](file://FastAPI_services/src/local_embedding_client.py#L1-L15)
- [openrouter_client.py:15-27](file://FastAPI_services/src/openrouter_client.py#L15-L27)
- [rag.py:15-27](file://FastAPI_services/src/rag.py#L15-L27)

## Performance Considerations
- Batching: Tune `batch_size` to balance throughput and latency. Larger batches reduce round-trips but increase memory and request size. Default is 16.
- Tokenization: Chunking uses `tiktoken` with a configurable encoding name. Adjust `chunk_size` and `chunk_overlap` to control chunk granularity and overlap.
- Local models: Sentence Transformers models are cached via `lru_cache`. First use downloads and saves the model locally for reuse.
- Online embeddings: Sending all texts in a single request minimizes round-trips. Ensure `batch_size` aligns with provider limits and cost constraints.
- Similarity computation: Cosine similarity is computed in Python using numpy over pre-filtered candidates. Keep candidate sets scoped by company/topic/user to minimize computation.

Recommendations:
- Start with default `batch_size=16` and adjust based on observed latency and memory usage.
- Prefer local embeddings for high-volume, low-latency scenarios where models fit in memory.
- Use online embeddings for specialized models or when local resources are constrained.
- Monitor provider quotas and costs; batch requests efficiently and avoid unnecessary re-embedding.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Empty or invalid input:
  - Local and online clients require non-empty text lists. Ensure chunks are not empty before embedding.
- Shape mismatch:
  - Local client raises an error if the number of returned vectors does not match the number of input texts. Verify model output and input alignment.
- Unsupported model:
  - Local client requires a valid Hugging Face model id present in the catalog. Add or enable models through the catalog functions.
- Network or API errors:
  - OpenRouter client raises `OpenRouterClientError` for HTTP failures or bad responses. Check API key, referer/title headers, and endpoint availability.
- Mixed embedding models:
  - Retrieval enforces a single embedding model per knowledge base. Rebuild the knowledge base using one model to avoid `RAGError`.
- Missing embedding client:
  - If no client is configured for the provider/model combination, `RAG` raises an error. Provide a factory or configure the online client accordingly.

Actionable steps:
- Validate inputs and chunk sizes before calling `embed_chunks`.
- Inspect logs for detailed error messages from local and online clients.
- Confirm PocketBase rules allow listing/viewing embeddings for the current user scope.
- If retries are required, wrap embedding calls with exponential backoff at the caller layer.

**Section sources**
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [rag.py:168-213](file://FastAPI_services/src/rag.py#L168-L213)
- [exceptions.py:17-35](file://FastAPI_services/src/exceptions.py#L17-L35)

## Conclusion
The embedding generation system provides a clean, extensible pipeline for building and querying knowledge bases:
- `embed_chunks` offers efficient batch processing with configurable `batch_size`.
- The `EmbeddingClient` interface unifies local and online providers.
- Metadata augmentation enables robust provider selection at retrieval time.
- Clear error handling and logging aid debugging, while performance tuning centers on batching, chunking, and provider choice.

For production use:
- Choose local embeddings for cost efficiency and low latency when models fit in memory.
- Use online embeddings for specialized capabilities or constrained environments.
- Maintain a single embedding model per knowledge base and tune batching parameters to meet performance and cost targets.

[No sources needed since this section summarizes without analyzing specific files]