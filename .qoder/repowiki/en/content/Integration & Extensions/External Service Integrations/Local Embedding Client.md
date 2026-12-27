# Local Embedding Client

<cite>
**Referenced Files in This Document**
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [main.py](file://FastAPI_services/main.py)
- [embedding_models.json](file://Local_llm/embedding_models.json)
- [bge-micro-v2/config.json](file://Local_llm/bge-micro-v2/config.json)
- [multilingual-e5-small/config.json](file://Local_llm/multilingual-e5-small/config.json)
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
This document explains the local embedding client implementation that uses Sentence Transformers to generate vectors offline, without calling external APIs. It focuses on the LocalEmbeddingClient class, supported models (bge-micro-v2 and multilingual-e5-small), configuration files, model loading behavior, text preprocessing and inference flow, vector normalization, memory management, batch processing, and integration with the RAG system for knowledge base operations. It also provides setup instructions and troubleshooting guidance for common issues such as model loading failures or out-of-memory errors.

## Project Structure
The local embedding feature is implemented under FastAPI services and integrates with a PocketBase-backed RAG pipeline. The key components are:
- Local embedding client and catalog management
- RAG retrieval layer using cosine similarity over stored embeddings
- Vector store ingestion pipeline that chunks documents and persists embeddings
- Model catalogs and configuration files for local models

```mermaid
graph TB
subgraph "FastAPI Services"
A["main.py<br/>HTTP endpoints"] --> B["local_embedding_client.py<br/>LocalEmbeddingClient + catalog"]
A --> C["rag.py<br/>RAG retriever"]
A --> D["vector_store.py<br/>VectorStore ingestion"]
end
subgraph "Local Models"
E["Local_llm/embedding_models.json<br/>Model registry"]
F["Local_llm/bge-micro-v2/<br/>config.json + tokenizer + modules"]
G["Local_llm/multilingual-e5-small/<br/>config.json + tokenizer + modules"]
end
B --> E
B --> F
B --> G
C --> B
D --> B
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [local_embedding_client.py:18-40](file://FastAPI_services/src/local_embedding_client.py#L18-L40)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [bge-micro-v2/config.json:1-36](file://Local_llm/bge-micro-v2/config.json#L1-L36)
- [multilingual-e5-small/config.json:1-31](file://Local_llm/multilingual-e5-small/config.json#L1-L31)

**Section sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [bge-micro-v2/config.json:1-36](file://Local_llm/bge-micro-v2/config.json#L1-L36)
- [multilingual-e5-small/config.json:1-31](file://Local_llm/multilingual-e5-small/config.json#L1-L31)

## Core Components
- LocalEmbeddingClient: Provides embed(texts) returning list[list[float]] using a cached SentenceTransformer model. Supports both pre-downloaded local directories and first-use download from Hugging Face.
- Embedding catalog functions: Manage available local embedding models, enable/disable them, add/delete entries, and persist to Local_llm/embedding_models.json.
- RAG retriever: Loads candidate chunks from PocketBase, selects the correct embedding provider/model based on metadata, embeds the query, and computes cosine similarity.
- VectorStore ingestion: Loads documents, tokenizes/chunks them, calls embed_chunks() which batches via the embedding client, and persists embeddings with metadata including provider and model.

Key responsibilities:
- LocalEmbeddingClient handles model caching, validation, and vector generation.
- RAG ensures consistent provider/model usage across a knowledge base and performs similarity search.
- VectorStore orchestrates chunking and embedding at ingestion time.

**Section sources**
- [local_embedding_client.py:18-40](file://FastAPI_services/src/local_embedding_client.py#L18-L40)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)

## Architecture Overview
The embedding pipeline integrates three layers:
- HTTP/API layer: main.py exposes settings and routes that construct embedding clients via _make_embedding_client().
- Embedding layer: LocalEmbeddingClient loads and caches SentenceTransformer models, supports local directories or downloads, and returns normalized vectors.
- RAG and ingestion layer: VectorStore ingests documents and stores embeddings; RAG retrieves relevant chunks by embedding queries and computing cosine similarity.

```mermaid
sequenceDiagram
participant UI as "Frontend"
participant API as "FastAPI main.py"
participant EC as "LocalEmbeddingClient"
participant ST as "SentenceTransformer"
participant PB as "PocketBase"
participant R as "RAG"
participant VS as "VectorStore"
UI->>API : "Build knowledge base / retrieve context"
API->>EC : "_make_embedding_client('local', model_id)"
EC->>ST : "Load or cache model (local dir or HF)"
API->>VS : "embed_chunks(chunks) -> vectors"
VS->>EC : "embed(texts_batch)"
EC->>ST : "encode(texts, convert_to_numpy=True)"
ST-->>EC : "vectors"
EC-->>VS : "list[list[float]]"
VS->>PB : "save_embeddings(rows)"
UI->>API : "retrieveContext(query)"
API->>R : "search(query, top_k)"
R->>EC : "embed([query])"
EC->>ST : "encode([query])"
ST-->>EC : "query_vec"
R->>R : "cosine_similarity(query_vec, stored_vectors)"
R-->>API : "hits"
API-->>UI : "context + hits"
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)

## Detailed Component Analysis

### LocalEmbeddingClient
LocalEmbeddingClient implements a simple interface for embedding texts locally. It validates the requested model against the catalog, loads or caches the SentenceTransformer model, encodes input texts into vectors, and normalizes output shapes.

Key behaviors:
- Model validation: Rejects unsupported model IDs not present in the catalog.
- Model loading: Prefers a local directory containing modules.json; otherwise downloads from Hugging Face on first use and saves locally.
- Inference: Calls encode with convert_to_numpy=True and show_progress_bar=False for performance.
- Output normalization: Ensures 2D array shape matches input length; raises an error if mismatched.

```mermaid
classDiagram
class LocalEmbeddingClient {
+string embedding_provider
+string embedding_model
+__init__(model_id)
+embed(texts) list[]float~~
}
class EmbeddingCatalog {
+load_embedding_catalog() dict[]
+save_embedding_catalog(models) void
+embedding_model_info(model_id) dict|None
+public_embedding_models() dict[]
+add_embedding_model(model_id, label) dict[]
+set_embedding_enabled(model_id, enabled) dict[]
+delete_embedding_model(model_id) dict[]
}
class SentenceTransformer {
+encode(texts, convert_to_numpy, show_progress_bar) ndarray
+save(path) void
}
LocalEmbeddingClient --> EmbeddingCatalog : "validates & resolves model"
LocalEmbeddingClient --> SentenceTransformer : "loads/caches & encodes"
```

**Diagram sources**
- [local_embedding_client.py:18-40](file://FastAPI_services/src/local_embedding_client.py#L18-L40)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)

**Section sources**
- [local_embedding_client.py:18-40](file://FastAPI_services/src/local_embedding_client.py#L18-L40)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)

### Embedding Catalog and Configuration
The embedding catalog manages available local models and their directories. It persists to Local_llm/embedding_models.json and includes default entries for multilingual-e5-small and bge-micro-v2.

- Default models: multilingual-e5-small and TaylorAI/bge-micro-v2.
- Directory mapping: Each model has a directory name used to locate local files.
- Enable/disable: Users can toggle availability per model.
- Add/delete: New models can be added with proper validation; deletion clears the model cache and removes associated folders when safe.

Configuration files:
- Local_llm/embedding_models.json lists id, label, directory, and enabled flags.
- Local_llm/bge-micro-v2/config.json and Local_llm/multilingual-e5-small/config.json contain model architecture details consumed by Sentence Transformers.

**Section sources**
- [local_embedding_client.py:26-40](file://FastAPI_services/src/local_embedding_client.py#L26-L40)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [bge-micro-v2/config.json:1-36](file://Local_llm/bge-micro-v2/config.json#L1-L36)
- [multilingual-e5-small/config.json:1-31](file://Local_llm/multilingual-e5-small/config.json#L1-L31)

### RAG Integration
RAG loads candidate embeddings from PocketBase, enforces a single embedding provider/model per knowledge base, embeds the query using the appropriate client, and ranks chunks by cosine similarity.

Key points:
- Provider selection: Uses metadata.embedding_provider and metadata.embedding_model to choose the right client.
- Query embedding: Calls client.embed([query]) and takes the first vector.
- Similarity computation: Computes cosine similarity between query vector and stored vectors.
- Error handling: Raises RAGError if no embeddings are visible or if multiple providers/models exist within the same knowledge base.

```mermaid
flowchart TD
Start(["RAG.search(query)"]) --> LoadChunks["Load chunks from PocketBase"]
LoadChunks --> CheckEmpty{"Any chunks?"}
CheckEmpty --> |No| RaiseError["Raise RAGError"]
CheckEmpty --> |Yes| ValidateConfig["Validate embedding config consistency"]
ValidateConfig --> ConfigOK{"Single provider/model?"}
ConfigOK --> |No| RaiseError
ConfigOK --> |Yes| GetClient["_get_embedding_client(provider, model)"]
GetClient --> EmbedQuery["client.embed([query])"]
EmbedQuery --> ComputeSimilarity["Compute cosine similarity vs stored vectors"]
ComputeSimilarity --> SortHits["Sort by score descending"]
SortHits --> ReturnTopK["Return top_k hits"]
```

**Diagram sources**
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)

**Section sources**
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)

### Vector Store Ingestion
VectorStore handles document loading, token-based chunking, batching embeddings, and persistence to PocketBase. It records embedding_provider and embedding_model in metadata for later retrieval.

Key points:
- Chunking: Tokenizes text using tiktoken and splits into overlapping chunks.
- Batch embedding: Calls embed_chunks(), which iterates in batch_size increments and invokes the embedding client.
- Persistence: Saves rows with fields like document, user, company, topic, chunk_index, text, embedding, and metadata.

```mermaid
flowchart TD
Start(["build_and_store(source_path)"]) --> LoadDocs["Load documents from file/folder"]
LoadDocs --> ExtractText["Extract text per page/file"]
ExtractText --> Chunk["chunk_text(doc) -> list[Chunk]"]
Chunk --> BatchLoop{"For each batch"}
BatchLoop --> EmbedBatch["llm.embed(batch_texts)"]
EmbedBatch --> BuildRows["Build rows with metadata"]
BuildRows --> SaveRows["pb.save_embeddings(rows)"]
SaveRows --> MarkDone["pb.mark_document_processed(document_id)"]
MarkDone --> NextFile{"More files?"}
NextFile --> |Yes| LoadDocs
NextFile --> |No| ReturnSummary["Return summary"]
```

**Diagram sources**
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

## Dependency Analysis
- LocalEmbeddingClient depends on:
  - sentence_transformers.SentenceTransformer for model loading and encoding.
  - numpy for vector conversion and shape checks.
  - embedding catalog functions for model validation and persistence.
- RAG depends on:
  - EmbeddingClient factory to select online or local embedding provider.
  - PocketBaseClient for loading stored embeddings.
- VectorStore depends on:
  - EmbeddingClient for embedding chunks.
  - PocketBaseClient for storing embeddings and marking documents processed.
- main.py wires everything together via _make_embedding_client and exposes endpoints for settings and retrieval.

```mermaid
graph LR
Main["main.py"] --> LEC["LocalEmbeddingClient"]
Main --> RAG["RAG"]
Main --> VS["VectorStore"]
LEC --> ST["SentenceTransformer"]
LEC --> Catalog["embedding_models.json"]
RAG --> PB["PocketBaseClient"]
VS --> PB
VS --> LEC
```

**Diagram sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

**Section sources**
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [rag.py:35-213](file://FastAPI_services/src/rag.py#L35-L213)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

## Performance Considerations
- Model caching: SentenceTransformer instances are cached via lru_cache(maxsize=8), reducing repeated load overhead.
- Batch processing: VectorStore embeds chunks in configurable batch_size increments to balance throughput and memory usage.
- Numpy conversion: Using convert_to_numpy=True avoids Python object overhead during encoding.
- Progress bar disabled: show_progress_bar=False reduces I/O overhead during large batches.
- Memory management: Avoid excessively large batch sizes; tune batch_size based on available RAM and GPU/CPU capacity.
- Comparison to online alternatives: Local embeddings eliminate network latency and API quotas but require sufficient local compute resources. Online embeddings offload compute to remote services but incur network costs and potential rate limits.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing sentence-transformers dependency:
  - Symptom: RuntimeError indicating local embeddings require sentence-transformers.
  - Resolution: Install the FastAPI_services requirements and restart the service.
- Unsupported local embedding model:
  - Symptom: ValueError for unsupported model ID.
  - Resolution: Ensure the model ID exists in Local_llm/embedding_models.json and is enabled.
- Model loading failure:
  - Symptom: RuntimeError wrapping underlying exception during encode().
  - Resolution: Verify the local directory contains required files (modules.json, tokenizer files). If missing, allow first-use download or place a valid local copy.
- Out-of-memory errors:
  - Symptom: Exceptions during encode() due to insufficient memory.
  - Resolution: Reduce batch_size in VectorStore initialization; ensure adequate RAM/GPU; avoid overly large inputs.
- Mismatched vector count:
  - Symptom: RuntimeError stating returned vector count differs from input texts length.
  - Resolution: Inspect input texts for empty strings or unexpected preprocessing; ensure consistent model usage across the knowledge base.
- Knowledge base provider/model inconsistency:
  - Symptom: RAGError indicating mixed embedding providers/models.
  - Resolution: Rebuild the knowledge base using a single embedding model/provider.

**Section sources**
- [local_embedding_client.py:154-215](file://FastAPI_services/src/local_embedding_client.py#L154-L215)
- [rag.py:139-213](file://FastAPI_services/src/rag.py#L139-L213)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)

## Conclusion
The LocalEmbeddingClient provides a robust, offline embedding solution integrated with the RAG pipeline. It supports two curated models, manages model catalogs, and offers efficient batch processing with careful memory considerations. By validating models, caching SentenceTransformer instances, and enforcing consistent provider/model usage across knowledge bases, it ensures reliable retrieval performance comparable to online alternatives while avoiding external API dependencies.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Setup Instructions
- Download or prepare local models:
  - Place model directories under Local_llm/ with names matching the catalog entries (e.g., multilingual-e5-small, bge-micro-v2).
  - Ensure each directory contains modules.json and tokenizer files required by Sentence Transformers.
- Configure embedding models:
  - Edit Local_llm/embedding_models.json to include id, label, directory, and enabled flags.
  - Use provided functions to add, enable, disable, or delete models programmatically.
- Initialize the client:
  - Construct LocalEmbeddingClient with a valid model_id from the catalog.
  - For RAG integration, pass a factory that creates LocalEmbeddingClient when provider is "local".
- Generate embeddings:
  - Call embed(texts) for single or batched inputs; ensure non-empty lists.
  - For ingestion, configure VectorStore with desired chunk_size, overlap, and batch_size.

**Section sources**
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)