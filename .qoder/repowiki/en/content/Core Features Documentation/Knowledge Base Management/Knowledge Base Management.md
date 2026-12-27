# Knowledge Base Management

<cite>
**Referenced Files in This Document**
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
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
This document explains the knowledge base management functionality used to ingest documents, extract text, chunk content, generate embeddings, and store results for retrieval. The system supports multiple input formats, automatic token-based chunking, local or online embedding providers, and multi-tenant scoping by company and topic. PocketBase is used as the persistence layer for both document metadata and vector embeddings.

The implementation centers on:
- A document ingestion pipeline that reads files, extracts text, chunks content, embeds chunks, and persists them with tenant context.
- A retrieval engine that loads scoped embeddings, embeds queries, ranks candidates by cosine similarity, and returns context.
- Two embedding backends: a local Sentence Transformers client and an OpenRouter-backed client.
- A PocketBase client that handles authentication, document records, and embedding rows.

## Project Structure
The knowledge base logic lives under `FastAPI_services/src`. The most relevant modules are:
- `vector_store.py`: Ingestion pipeline, OCR, chunking, embedding orchestration, and PocketBase persistence calls.
- `rag.py`: Retrieval pipeline with cosine similarity ranking and scope-aware loading.
- `local_embedding_client.py`: Local Sentence Transformers embedding provider and model catalog management.
- `openrouter_client.py`: Online embedding provider via OpenRouter’s OpenAI-compatible `/embeddings` endpoint.
- `pocketbase_client.py`: PocketBase wrapper for users, documents, and embeddings collections.

```mermaid
graph TB
VS["VectorStore<br/>Ingestion"] --> PB["PocketBaseClient<br/>Documents + Embeddings"]
VS --> EC["EmbeddingClient<br/>Local or Online"]
RAG["RAG<br/>Retrieval"] --> PB
RAG --> EC
EC_L["LocalEmbeddingClient"] --> |implements| EC
EC_O["OpenRouterClient.embed()"] --> |implements| EC
```

**Diagram sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)

**Section sources**
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)

## Core Components
- VectorStore: Loads documents from a folder or single file, extracts text, performs token-based chunking, generates embeddings in batches, and stores results in PocketBase with company/topic/user scoping. It also integrates OCR for images and scanned PDFs.
- RAG: Loads candidate embeddings scoped by company/topic/user, embeds the query using the same provider/model recorded in chunk metadata, computes cosine similarity, and returns ranked hits or joined context.
- LocalEmbeddingClient: Implements the shared `EmbeddingClient` protocol using Sentence Transformers. Supports a local model catalog, caching, and optional download-and-save behavior.
- OpenRouterClient: Implements the shared `EmbeddingClient` protocol via OpenRouter’s OpenAI-compatible embeddings endpoint. Reuses the chat API key for embeddings.
- PocketBaseClient: Thin SDK wrapper handling user authentication, document CRUD, embedding batch save/load, and scope filters for multi-tenant isolation.

Key responsibilities:
- Text extraction: PDF (PyMuPDF with pypdf fallback), DOCX paragraphs and tables, TXT, JSON, XLSX/XLS, and image OCR.
- Chunking: Token-based splitting with configurable size and overlap using tiktoken.
- Embedding: Batched embedding calls through either local or online provider.
- Storage: Documents and embeddings persisted in PocketBase with metadata including provider and model identifiers.

**Section sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)

## Architecture Overview
The knowledge base has two main phases: ingestion and retrieval.

Ingestion flow:
- `VectorStore.build_and_store` validates the source path, extracts pages, chunks each page, embeds chunks in batches, creates a document record, saves embedding rows, and marks the document processed.
- OCR is applied when text cannot be extracted directly from PDFs or images.
- Embeddings are stored with `document`, `user`, `company`, `topic`, `chunk_index`, `text`, `embedding`, and `metadata` fields.

Retrieval flow:
- `RAG.load_embeddings` fetches candidate chunks filtered by company/topic/user.
- `RAG.search` embeds the query using the same provider/model recorded in chunk metadata, computes cosine similarity, sorts by score, and returns top-k hits.
- `RAG.retrieve_context` joins the top-k texts into a context string for downstream LLM use.

```mermaid
sequenceDiagram
participant Client as "Caller"
participant VS as "VectorStore"
participant PB as "PocketBaseClient"
participant EC as "EmbeddingClient"
Client->>VS : build_and_store(source_path, user_id, company, topic)
VS->>VS : _extract_file(file_path)
alt PDF without text
VS->>VS : _ocr_pixmap(page)
else Image
VS->>VS : ocr_image_bytes(image_bytes)
end
VS->>VS : chunk_text(doc)
VS->>EC : embed(chunks_batch)
EC-->>VS : vectors
VS->>PB : create_document(user_id, company, topic, ...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
VS-->>Client : summary
Client->>RAG : search(query, top_k)
RAG->>PB : load_embeddings(company, topic, user_id)
RAG->>EC : embed([query])
EC-->>RAG : query_vector
RAG->>RAG : cosine_similarity(query_vector, chunk_vectors)
RAG-->>Client : ranked_hits
```

**Diagram sources**
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [rag.py:71-230](file://FastAPI_services/src/rag.py#L71-L230)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)

## Detailed Component Analysis

### VectorStore: Ingestion Pipeline
Responsibilities:
- Load supported files from a folder or single file.
- Extract text from PDFs (with PyMuPDF first, then pypdf fallback), DOCX (paragraphs and tables), TXT, JSON, XLSX/XLS, and images via OCR.
- Perform token-based chunking with configurable size and overlap.
- Generate embeddings in batches using the injected embedding client.
- Persist document metadata and embedding rows in PocketBase with tenant scoping.

OCR integration:
- `ocr_image_bytes` uses Tesseract via pytesseract, resizes small images, enhances contrast, groups words into lines, and collapses repeated OCR artifacts.
- PDF pages without text are rendered at approximately 200 DPI and passed through OCR.

Chunking strategy:
- Uses tiktoken encoding to split text into overlapping chunks. Step size is computed as `max(1, chunk_size - chunk_overlap)`.

Embedding storage:
- Each embedding row includes `document`, `user`, `company`, `topic`, `chunk_index`, `text`, `embedding`, and `metadata` with `embedding_provider` and `embedding_model`.

Error handling:
- Skips unreadable files during folder scanning.
- Raises `VectorStoreError` for unsupported operations, missing Tesseract, or embedding failures.

```mermaid
flowchart TD
Start(["build_and_store"]) --> Validate["Validate source_path"]
Validate --> Extract["_extract_file(file_path)"]
Extract --> HasText{"Extracted text?"}
HasText --> |No| Skip["Skip file and log reason"]
HasText --> |Yes| Chunk["chunk_text(doc)"]
Chunk --> Embed["embed_chunks(all_chunks)"]
Embed --> SaveDoc["create_document(...)"]
SaveDoc --> SaveEmb["save_embeddings(rows)"]
SaveEmb --> Mark["mark_document_processed(document_id)"]
Mark --> Summary["Update summary and continue"]
Skip --> NextFile["Next file"]
Summary --> NextFile
NextFile --> End(["Return summary"])
```

**Diagram sources**
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:176-373](file://FastAPI_services/src/vector_store.py#L176-L373)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

### RAG: Retrieval Engine
Responsibilities:
- Load candidate embeddings scoped by company/topic/user.
- Detect the embedding provider/model from chunk metadata and select the correct client.
- Embed the query and compute cosine similarity against all loaded chunks.
- Return top-k hits or join their texts into a context string.

Scoping:
- Constructor accepts optional `company`, `topic`, and `user_id`. These values can be overridden per call to `load_embeddings`.

Provider selection:
- If chunks were created with different models, retrieval raises an error instructing rebuild with one model.
- Falls back to `embedding_client_factory` if configured; otherwise uses the backward-compatible `openrouter_client` when provider is `"online"`.

```mermaid
classDiagram
class RAG {
+load_embeddings(company, topic, user_id) int
+search(query, top_k) Hit[]
+retrieve_context(query, k) str
+cosine_similarity(a, b) float
-_embedding_config(metadata) tuple
-_get_embedding_client(provider, model) EmbeddingClient
}
class EmbeddingClient {
<<protocol>>
+embedding_model : str
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider : str
+embedding_model : str
+embed(texts) list[]float~~
}
class OpenRouterClient {
+embedding_model : str
+embed(texts) list[]float~~
}
RAG --> EmbeddingClient : "uses"
LocalEmbeddingClient ..|> EmbeddingClient
OpenRouterClient ..|> EmbeddingClient
```

**Diagram sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

### LocalEmbeddingClient: Local Sentence Transformers Provider
Responsibilities:
- Implement the shared `EmbeddingClient` protocol.
- Manage a local model catalog under `Local_llm/embedding_models.json`.
- Cache loaded models via `lru_cache`.
- Download and save models on first use if not present locally.

Model catalog:
- Default models include multilingual E5 Small and BGE Micro v2.
- Public APIs allow adding, enabling/disabling, and deleting models. Deleting a model removes its cached directory when safe.

Embedding generation:
- Validates non-empty input, encodes texts, normalizes array shape, and ensures output length matches input length.

```mermaid
classDiagram
class EmbeddingClient {
<<protocol>>
+embedding_model : str
+embed(texts) list[]float~~
}
class LocalEmbeddingClient {
+embedding_provider : str
+embedding_model : str
+embed(texts) list[]float~~
}
class Catalog {
+load_embedding_catalog() list
+save_embedding_catalog(models) void
+add_embedding_model(model_id, label) list
+set_embedding_enabled(model_id, enabled) list
+delete_embedding_model(model_id) list
+public_embedding_models() list
}
LocalEmbeddingClient ..|> EmbeddingClient
LocalEmbeddingClient --> Catalog : "reads/writes"
```

**Diagram sources**
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

**Section sources**
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)

### OpenRouterClient: Online Embedding Provider
Responsibilities:
- Implement the shared `EmbeddingClient` protocol via OpenRouter’s OpenAI-compatible `/embeddings` endpoint.
- Reuse the chat API key for embeddings.
- Validate non-empty input, send a single request with all texts, parse response, and return vectors in order.

Configuration:
- Accepts `api_key`, `model`, `temperature`, `max_tokens`, `timeout`, and `embedding_model`.
- Headers include authorization and app tracking fields.

Error handling:
- Wraps network errors, non-OK status codes, and parsing failures in `OpenRouterClientError`.

**Section sources**
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

### PocketBaseClient: Persistence Layer
Responsibilities:
- Authenticate users and manage sessions.
- Create, update, and list document records with company/topic/user scoping.
- Save and load embedding rows, including mapping internal `text` key to the collection’s `chunk_text` column.
- Provide scope filters for multi-tenant isolation.

Document metadata:
- Fields include `user`, `company`, `topic`, `description`, `title`, `file`, and `processed`.

Embedding rows:
- Fields include `document`, `user`, `company`, `topic`, `chunk_index`, `chunk_text`, `embedding`, and `metadata`.

Multi-tenant scoping:
- `_build_scope_filter` combines optional user/company/topic clauses.
- List and load methods accept optional scopes and apply them to queries.

Error guidance:
- `_describe_error` provides actionable messages for 403 responses, especially for embedding updates, guiding users to set appropriate API rules in PocketBase Admin.

**Section sources**
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [pocketbase_client.py:779-913](file://FastAPI_services/src/pocketbase_client.py#L779-L913)

## Dependency Analysis
Component relationships:
- `VectorStore` depends on `PocketBaseClient` for persistence and an `EmbeddingClient` for embedding generation.
- `RAG` depends on `PocketBaseClient` for loading embeddings and an `EmbeddingClient` for query embedding.
- `LocalEmbeddingClient` and `OpenRouterClient` both implement `EmbeddingClient`.
- `PocketBaseClient` encapsulates all PocketBase interactions, isolating storage details from business logic.

```mermaid
graph LR
VectorStore --> PocketBaseClient
VectorStore --> EmbeddingClient
RAG --> PocketBaseClient
RAG --> EmbeddingClient
LocalEmbeddingClient --> |implements| EmbeddingClient
OpenRouterClient --> |implements| EmbeddingClient
```

**Diagram sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)

**Section sources**
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [pocketbase_client.py:1-913](file://FastAPI_services/src/pocketbase_client.py#L1-L913)

## Performance Considerations
- Chunk size and overlap: Larger chunks reduce embedding calls but may dilute relevance; smaller chunks increase calls and memory usage. Tune `chunk_size` and `chunk_overlap` based on average document length and retrieval needs.
- Batch size: Increasing `batch_size` reduces API round-trips but increases payload size and latency. Choose a value that balances throughput and provider limits.
- Local vs online embeddings: Local models avoid network latency and costs but require GPU/CPU resources and model downloads. Online embeddings offload computation but incur network overhead and potential rate limits.
- OCR cost: Scanned PDFs and images trigger OCR, which is slower and more resource-intensive than direct text extraction. Prefer documents with embedded text layers where possible.
- Cosine similarity: Computed in Python over the candidate set. Keep candidate sets small by scoping to company/topic/user to minimize memory and CPU usage.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Tesseract not installed: When OCR fails due to missing Tesseract, install `tesseract-ocr`, `tesseract-ocr-eng`, and `tesseract-ocr-fra`, then retry ingestion.
- No extractable text: Scanned PDFs without a text layer will be skipped unless OCR succeeds. Ensure OCR is available or add a text layer to the PDF.
- Mixed embedding models: Retrieval raises an error if chunks were created with different embedding models. Rebuild the knowledge base using a single embedding model.
- PocketBase 403 Forbidden: Update API rules in PocketBase Admin for the affected collection. For embedding updates, ensure the rule allows the authenticated user’s company. After fixing the rule, mark the document processed manually if chunks were already saved.
- Empty retrieval results: Verify that embeddings exist for the current company/topic/user scope and that PocketBase List/View rules expose the rows.

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)
- [pocketbase_client.py:846-896](file://FastAPI_services/src/pocketbase_client.py#L846-L896)

## Conclusion
The knowledge base management system provides a robust ingestion and retrieval pipeline with flexible format support, automatic chunking, pluggable embedding providers, and strong multi-tenant isolation. By scoping embeddings to company/topic/user and persisting provider/model metadata, the system ensures consistent retrieval behavior and clear operational guidance. Proper configuration of chunking, batching, and OCR, along with careful PocketBase API rules, leads to reliable performance and maintainability.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Examples

- Document ingestion:
  - Call `VectorStore.build_and_store` with a single file or folder path, passing `user_id`, `company`, and `topic`. Optionally enable `upload_files` to attach source files to document records.
  - The method returns a summary with document count, chunk count, file details, and the embedding provider/model used.

- Chunk configuration:
  - Adjust `chunk_size` and `chunk_overlap` when constructing `VectorStore` to balance relevance and embedding cost.
  - Use `tiktoken` encoding name to match the embedding model’s tokenizer expectations.

- Embedding model selection:
  - For local models, construct `LocalEmbeddingClient` with a model ID from the catalog. Models are cached and optionally downloaded on first use.
  - For online models, construct `OpenRouterClient` with an API key and desired `embedding_model`. The same key covers chat and embeddings.

- Retrieval testing:
  - Construct `RAG` with a `PocketBaseClient` and optional `OpenRouterClient` or `embedding_client_factory`.
  - Call `load_embeddings` with company/topic/user scopes, then `search` with a query and `top_k`.
  - Use `retrieve_context` to get a joined context string for downstream LLM prompts.

- Multi-tenant scoping:
  - Always pass `company` and `topic` during ingestion and retrieval to isolate data across tenants.
  - Ensure PocketBase API rules restrict access by company so only authorized users can view or modify records.

[No sources needed since this section provides general guidance]