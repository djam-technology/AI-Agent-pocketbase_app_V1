# Knowledge Base API

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [knowledge.js](file://pb_public/js/knowledge.js)
- [api.js](file://pb_public/js/api.js)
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
This document provides comprehensive API documentation for knowledge base operations, focusing on:
- Vector similarity search via /retrieve
- Knowledge base construction via /build
- Request/response schemas for semantic search and document ingestion
- Embedding generation and storage patterns
- Company/topic scoping, multi-tenant isolation, and access control
- Supported file formats, text extraction methods, chunking strategies
- Parameter validation for top_k and metadata filtering
- Examples for setup, query optimization, and performance tuning for large-scale deployments

The FastAPI service exposes the endpoints used by the web UI to build and query company-scoped knowledge bases backed by PocketBase collections.

## Project Structure
The knowledge base feature spans the FastAPI service, the PocketBase persistence layer, and the browser-side JavaScript that calls these APIs.

```mermaid
graph TB
Browser["Browser (Knowledge page)"] --> FastAPI["FastAPI Service<br/>main.py"]
FastAPI --> RAG["RAG Retriever<br/>src/rag.py"]
FastAPI --> VS["VectorStore Ingestion<br/>src/vector_store.py"]
FastAPI --> PB["PocketBaseClient<br/>src/pocketbase_client.py"]
PB --> PBDB[("PocketBase DB<br/>documents + embeddings")]
FastAPI --> LEC["LocalEmbeddingClient<br/>src/local_embedding_client.py"]
FastAPI --> ORC["OpenRouterClient (online embeddings)<br/>src/openrouter_client.py"]
```

**Diagram sources**
- [main.py:1156-1284](file://FastAPI_services/main.py#L1156-L1284)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [README.md:105-147](file://README.md#L105-L147)
- [README_fastapi.md:18-34](file://FastAPI_services/README_fastapi.md#L18-L34)

## Core Components
- Retrieval endpoint: POST /retrieve returns cosine-similarity hits over a scoped set of embedding chunks.
- Build endpoint: POST /build ingests files, extracts text, chunks, embeds, and persists vectors under documents and embeddings collections.
- RAG retriever: Computes cosine similarity in Python against pre-filtered candidates from PocketBase.
- Vector store ingestion: Handles supported formats, OCR fallback, token-based chunking, batched embedding, and metadata tagging.
- PocketBase client: Persists documents and embeddings with company/topic/user scoping and enforces scope filters.
- Embedding providers: Local Sentence Transformers or OpenRouter online embeddings.

Key responsibilities:
- /retrieve validates company/topic, scopes retrieval, embeds the query, ranks chunks, and returns context plus hits.
- /build validates provider/model consistency, extracts text, chunks, embeds, stores rows, and marks documents processed.

**Section sources**
- [main.py:1156-1284](file://FastAPI_services/main.py#L1156-L1284)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:453-800](file://FastAPI_services/src/pocketbase_client.py#L453-L800)

## Architecture Overview
The knowledge base flow is split into two phases: build-time ingestion and query-time retrieval.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant API as "FastAPI main.py"
participant VS as "VectorStore"
participant PB as "PocketBaseClient"
participant EMB as "Embedding Provider"
Note over Client,PB : Build phase
Client->>API : POST /build (file, company, topic, provider, model)
API->>PB : list_embedding_metadata(company, topic)
API->>EMB : _make_embedding_client(provider, model)
API->>VS : build_and_store(source_path, user_id, company, topic, ...)
VS->>VS : load_documents() -> extract_file() -> chunk_text()
VS->>EMB : embed_chunks(batches)
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
API-->>Client : summary {documents, chunks, files, embedding_provider, embedding_model}
Note over Client,PB : Retrieve phase
Client->>API : POST /retrieve {query, company, topic, top_k}
API->>PB : load_embeddings(company, topic)
API->>EMB : embed([query])
API->>API : cosine_similarity(query_vec, each_chunk.embedding)
API-->>Client : {context, hits[{score,text,metadata}]}
```

**Diagram sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [pocketbase_client.py:637-722](file://FastAPI_services/src/pocketbase_client.py#L637-L722)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

## Detailed Component Analysis

### Endpoint: POST /retrieve
Purpose: Perform semantic search over a company/topic-scoped knowledge base and return ranked hits plus concatenated context.

Request schema
- Body type: JSON
- Fields:
  - query: string (required; must not be empty after trimming)
  - company: string (required; must match authenticated user’s company)
  - topic: string (required; must not be empty after trimming)
  - top_k: integer (default 5; validated 1 ≤ top_k ≤ 20)

Response schema
- context: string (top-k chunk texts joined by double newlines)
- hits: array of objects
  - score: float (cosine similarity)
  - text: string (chunk content)
  - metadata: object (source, page/type info, embedding_provider, embedding_model, etc.)

Validation and behavior
- Empty query or missing company/topic results in HTTP 400.
- Company access is enforced against the authenticated user’s profile; mismatch yields HTTP 403.
- If no embeddings are visible for the scope, an error is returned.
- All chunks must share the same embedding provider/model; otherwise, an error is raised.
- The query is embedded using the same provider/model as stored chunks.
- Similarity is computed in Python using cosine similarity over numpy arrays.

Error handling
- RAG errors are mapped to HTTP 502 with details.

Example usage
- The browser constructs a JSON body with query, company, topic, and optional top_k, then calls /retrieve.

**Section sources**
- [main.py:374-390](file://FastAPI_services/main.py#L374-L390)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

### Endpoint: POST /build
Purpose: Ingest a file or folder into the knowledge base, producing documents and embedding chunks tagged by company/topic/user.

Request schema
- Content-Type: multipart/form-data
- Fields:
  - file: file (required)
  - company: string (required; must match authenticated user’s company)
  - topic: string (required; must not be empty after trimming)
  - description: string (optional)
  - upload_file: string ("true"/"false", default "false")
  - embedding_provider: string ("local" or "online", default "local")
  - embedding_model: string (optional; defaults based on provider)

Response schema
- documents: integer (number of documents created)
- chunks: integer (total embedding chunks created)
- files: array of objects
  - file: string (filename)
  - document_id: string
  - chunks: integer
- embedding_provider: string
- embedding_model: string

Validation and behavior
- Company access is enforced against the authenticated user’s profile; mismatch yields HTTP 403.
- Topic must not be empty after trimming.
- File must have a filename.
- Existing knowledge base chunks’ metadata are checked; adding a different provider/model to the same company/topic is rejected with HTTP 409.
- For local provider, model must be registered; for online provider, model must match OPENROUTER_EMBEDDING_MODEL.
- Text extraction supports PDF, DOCX, TXT, JSON, XLSX, XLS, and images (PNG/JPG/JPEG/WEBP/TIF/TIFF). Scanned PDFs/images fall back to OCR.
- Chunking uses token-based splitting with configurable size and overlap.
- Embeddings are saved in batches; document records are created and marked processed after successful embedding.

Supported formats and extraction
- PDF: PyMuPDF first, pypdf fallback; OCR fallback if no text layer.
- DOCX: paragraphs and tables.
- TXT: raw UTF-8 text.
- JSON: serialized to string.
- XLSX/XLS: sheet rows flattened to text lines.
- Images: Tesseract OCR with language pack eng+fra; low-confidence words filtered; repeated line collapse.

Chunking strategy
- Token-based splitting using tiktoken encoding (default cl100k_base).
- Default chunk_size = 1000 tokens; default chunk_overlap = 200 tokens.
- Step between chunks is max(1, chunk_size - chunk_overlap).

Embedding generation
- Batches of chunks are embedded via the selected provider.
- Metadata includes source, page/type, and embedding_provider/embedding_model.

Storage pattern
- Documents collection: owner, company, topic, title, description, processed flag, optional file.
- Embeddings collection: document relation, user, company, topic, chunk_index, chunk_text, embedding vector, metadata.
- Scope filters ensure only the authenticated user’s company can list/view/update/delete.

Error handling
- Invalid source path or unsupported format raises VectorStoreError.
- Embedding failures raise VectorStoreError.
- PocketBase errors map to HTTP 502.

Example usage
- The Knowledge page submits FormData with file, company, topic, embedding_provider, optional embedding_model, description, and upload_file.

**Section sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:176-317](file://FastAPI_services/src/vector_store.py#L176-L317)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)

### Retrieval Algorithm and Cosine Similarity
The retriever loads candidate chunks scoped by company/topic/user, ensures all chunks use the same embedding provider/model, embeds the query, computes cosine similarity for each chunk, sorts descending by score, and returns top_k hits.

```mermaid
flowchart TD
Start(["search(query, top_k)"]) --> Load["Load embeddings scoped by company/topic/user"]
Load --> HasChunks{"Any chunks?"}
HasChunks --> |No| ErrorNoData["Raise RAGError: No embeddings visible"]
HasChunks --> |Yes| CheckConfig["Check embedding config across chunks"]
CheckConfig --> SameConfig{"All same provider/model?"}
SameConfig --> |No| ErrorMix["Raise RAGError: Mixed embedding models"]
SameConfig --> |Yes| EmbedQuery["Embed query via matching provider/model"]
EmbedQuery --> ScoreLoop["For each chunk: compute cosine similarity"]
ScoreLoop --> Sort["Sort hits by score descending"]
Sort --> ReturnTopK["Return top_k hits"]
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

**Section sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

### Data Models and Storage Schema
Documents and embeddings are persisted in PocketBase with explicit scoping fields.

```mermaid
erDiagram
DOCUMENTS {
uuid id PK
string user FK
string company
string topic
bool processed
string title
string description
file file
}
EMBEDDINGS {
uuid id PK
string document FK
string user FK
string company
string topic
number chunk_index
text chunk_text
json embedding
json metadata
}
DOCUMENTS ||--o{ EMBEDDINGS : "contains"
```

Notes
- chunk_text is the actual column name used by PocketBase; the client maps the public key "text" to this field.
- metadata typically includes source, page/type, and embedding_provider/embedding_model.
- API rules enforce company-scoped List/View/Create/Update/Delete for both collections.

**Diagram sources**
- [pocketbase_client.py:453-552](file://FastAPI_services/src/pocketbase_client.py#L453-L552)
- [pocketbase_client.py:595-722](file://FastAPI_services/src/pocketbase_client.py#L595-L722)

**Section sources**
- [pocketbase_client.py:453-552](file://FastAPI_services/src/pocketbase_client.py#L453-L552)
- [pocketbase_client.py:595-722](file://FastAPI_services/src/pocketbase_client.py#L595-L722)

### Company/Topic Scoping and Multi-Tenant Isolation
- Users carry a company string; the API enforces that requests target only the authenticated user’s company.
- Both documents and embeddings are tagged with company and topic; queries filter by these fields.
- PocketBase API rules restrict List/View/Create/Update/Delete to the current user’s company.
- A second user in the same company must have identical company strings and correct API rules on both collections; otherwise, retrieval may fail even if documents are visible.

Access control checks
- _require_company_access validates user.company vs requested company and returns 403 on mismatch.
- PocketBaseClient._build_scope_filter composes AND clauses for user/company/topic when loading embeddings/documents.

**Section sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)
- [README.md:362-403](file://README.md#L362-L403)

### Embedding Providers and Model Management
Providers
- Local: Uses Sentence Transformers cached under Local_llm; default model intfloat/multilingual-e5-small; TaylorAI/bge-micro-v2 available.
- Online: Uses OpenRouter embeddings configured by OPENROUTER_EMBEDDING_MODEL; defaults to openai/text-embedding-3-small.

Model selection and validation
- For local provider, model must be registered in the embedding catalog; otherwise, HTTP 400.
- For online provider, model must match OPENROUTER_EMBEDDING_MODEL; otherwise, HTTP 400.
- During build, existing embedding metadata is checked; mixing providers/models within the same company/topic is rejected with HTTP 409.

Provider resolution
- _make_embedding_client selects LocalEmbeddingClient or OpenRouterClient based on provider and model constraints.

**Section sources**
- [local_embedding_client.py:18-40](file://FastAPI_services/src/local_embedding_client.py#L18-L40)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [main.py:198-221](file://FastAPI_services/main.py#L198-L221)
- [main.py:1224-1252](file://FastAPI_services/main.py#L1224-L1252)

### Frontend Integration
The Knowledge page builds and manages knowledge bases:
- Prefills company from the user profile.
- Submits FormData to /build with file, company, topic, embedding_provider, optional embedding_model, description, and upload_file.
- Displays summary including documents, chunks, and embedding provider/model.
- Lists knowledge bases scoped by company and shows details including document count, processed count, and chunk count.

**Section sources**
- [knowledge.js:35-49](file://pb_public/js/knowledge.js#L35-L49)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [api.js:501-525](file://pb_public/js/api.js#L501-L525)

## Dependency Analysis
High-level dependencies among components involved in knowledge base operations:

```mermaid
graph LR
Main["FastAPI main.py"] --> RAG["RAG (src/rag.py)"]
Main --> VS["VectorStore (src/vector_store.py)"]
Main --> PB["PocketBaseClient (src/pocketbase_client.py)"]
Main --> LEC["LocalEmbeddingClient (src/local_embedding_client.py)"]
Main --> ORC["OpenRouterClient (src/openrouter_client.py)"]
VS --> PB
RAG --> PB
RAG --> LEC
RAG --> ORC
```

**Diagram sources**
- [main.py:1156-1284](file://FastAPI_services/main.py#L1156-L1284)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [main.py:1156-1284](file://FastAPI_services/main.py#L1156-L1284)

## Performance Considerations
- Vector search is performed in Python over company/topic-filtered candidates because PocketBase lacks native vector indexing. Keep candidate sets small by scoping aggressively.
- Use appropriate chunk_size and chunk_overlap to balance recall and cost. Defaults are 1000 tokens with 200-token overlap.
- Batch embedding reduces API calls and improves throughput; adjust batch_size as needed.
- Prefer local embeddings for offline operation; online embeddings require OpenRouter keys and network latency.
- For large corpora, consider splitting topics to reduce per-query candidate sets and improve ranking speed.
- Ensure OCR is optimized: images should be clear; Tesseract requires eng+fra languages installed.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Missing company or topic:
  - /retrieve requires both company and topic; /build requires non-empty topic.
  - Ensure users have a company set in their profile and that it matches the request.
- Mixed embedding models:
  - All chunks in a company/topic must share the same embedding provider/model. Adding a different model yields HTTP 409.
- No embeddings visible:
  - Verify PocketBase API rules on both documents and embeddings collections are company-scoped.
  - If documents exist but chunk_count is 0, update the embeddings List rule to include company filtering.
- OCR failures:
  - Install tesseract-ocr and language packs (eng+fra). Low-confidence words are filtered; blurry images may yield no text.
- Local embedding model not found:
  - Ensure the model is registered in the embedding catalog and enabled.
- Online embedding model mismatch:
  - The requested online model must match OPENROUTER_EMBEDDING_MODEL.

**Section sources**
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [README.md:362-403](file://README.md#L362-L403)

## Conclusion
The knowledge base API provides robust semantic search and ingestion capabilities:
- /retrieve performs cosine similarity search over company/topic-scoped embeddings and returns ranked hits with context.
- /build ingests multiple file formats, applies OCR where needed, chunks text, generates embeddings, and persists structured metadata.
- Access control and scoping ensure multi-tenant isolation through user/company/topic tags and PocketBase API rules.
- Embedding providers support both local and online modes with strict model validation and conflict prevention.
- For large-scale deployments, tune chunking, batching, and topic scoping to optimize retrieval performance and accuracy.

[No sources needed since this section summarizes without analyzing specific files]