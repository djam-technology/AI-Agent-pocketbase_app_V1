# Vector Storage Management

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [main.py](file://FastAPI_services/main.py)
- [knowledge.js](file://pb_public/js/knowledge.js)
- [api.js](file://pb_public/js/api.js)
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
This document explains how PocketBase stores and manages vectorized knowledge-base content for the application. It focuses on:

- The `build_and_store` orchestration method that turns uploaded files into documents, chunks, and embeddings.
- Record creation with `user_id`, `company`, and `topic` for multi-tenant isolation.
- Embedding persistence with `chunk_index` tracking.
- The database schema for `documents` and `embeddings`.
- Relationship mapping between source files and embedded chunks.
- Metadata storage strategies.
- Practical workflows for building a knowledge base, scoping by company/topic, uploading files, and querying for retrieval.
- Data lifecycle management, cleanup procedures, and backup considerations for the vector store.

The system uses PocketBase as the persistence layer and FastAPI as the ingestion and retrieval service. Similarity search is performed in Python because the current PocketBase version does not provide native vector indexing.

## Project Structure
Vector storage spans three layers:

- Frontend knowledge page: collects file, company, topic, embedding provider/model, and optional description.
- FastAPI build endpoint: validates input, selects an embedding client, checks existing model metadata, and calls the ingestion pipeline.
- Persistence layer: creates `documents` records, persists embedding rows, marks documents processed, lists/embeds chunks, and deletes related data.

```mermaid
graph TB
Browser["Browser Knowledge Page"] --> FastAPI["FastAPI /build Endpoint"]
FastAPI --> VectorStore["VectorStore.build_and_store"]
VectorStore --> EmbeddingClient["Embedding Client"]
VectorStore --> PBClient["PocketBaseClient"]
PBClient --> Documents["PocketBase documents Collection"]
PBClient --> Embeddings["PocketBase embeddings Collection"]
Browser --> Retrieve["Browser /retrieve Request"]
Retrieve --> RAG["RAG.search"]
RAG --> PBClient
```

**Diagram sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

**Section sources**
- [README.md:137-147](file://README.md#L137-L147)
- [README.md:314-409](file://README.md#L314-L409)

## Core Components
- `VectorStore`: Loads supported files, extracts text, splits text into token-based chunks, embeds them in batches, and persists results to PocketBase.
- `PocketBaseClient`: Authenticates users and performs all PocketBase operations for `users`, `chathistory`, `documents`, and `embeddings`.
- `RAG`: Loads candidate embeddings scoped by company/topic/user, embeds the query, ranks chunks by cosine similarity, and returns top hits or joined context.
- FastAPI `/build` endpoint: Validates request, enforces company access, verifies existing embedding model metadata, and orchestrates ingestion.
- Frontend knowledge UI: Collects inputs, sends build requests, displays summaries, refreshes knowledge bases, and deletes documents with their chunks.

Key responsibilities:
- Ingestion: `VectorStore.build_and_store`.
- Persistence: `PocketBaseClient.create_document`, `save_embeddings`, `mark_document_processed`, `load_embeddings`, `delete_embeddings_for_document`.
- Retrieval: `RAG.load_embeddings`, `RAG.search`, `RAG.retrieve_context`.
- Scoping: Company and topic tags on both `documents` and `embeddings`, plus API rules enforcing tenant isolation.

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)

## Architecture Overview
The vector storage architecture separates ingestion, persistence, and retrieval while enforcing multi-tenant isolation through company and topic tags.

```mermaid
classDiagram
class VectorStore {
+__init__(pocketbase_client, embedding_client, chunk_size, chunk_overlap, batch_size, encoding_name, embedding_provider, embedding_model)
+load_documents(folder_path) list
+chunk_text(doc) list
+embed_chunks(chunks) list
+build_and_store(source_path, user_id, company, topic, description, upload_files) dict
}
class PocketBaseClient {
+create_document(user_id, company, topic, description, title, file_path, processed) dict
+mark_document_processed(document_id, processed) dict
+list_documents(user_id, company, topic) list
+save_embeddings(rows) int
+load_embeddings(company, topic, user_id) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
}
class RAG {
+load_embeddings(company, topic, user_id) int
+search(query, top_k) list
+retrieve_context(query, k) string
+cosine_similarity(a, b) float
}
VectorStore --> PocketBaseClient : "persists documents and embeddings"
VectorStore --> EmbeddingClient : "creates vectors"
RAG --> PocketBaseClient : "loads scoped candidates"
RAG --> EmbeddingClient : "embeds query"
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

## Detailed Component Analysis

### Build and Store Orchestration
`VectorStore.build_and_store` is the central ingestion method. It accepts a single file or folder path and produces a summary including document count, chunk count, per-file details, and the embedding provider/model used.

Processing steps:
1. Resolve `source_path` to one or more files.
2. Extract text from each file using format-specific loaders.
3. Split extracted text into overlapping, token-based chunks.
4. Embed chunks in batches via the configured embedding client.
5. Create a `documents` record with `user_id`, `company`, `topic`, optional `description`, optional `title`, and optional file upload.
6. Persist embedding rows with `document`, `user`, `company`, `topic`, `chunk_index`, `text`, `embedding`, and enriched `metadata`.
7. Mark the document as processed.
8. Return a summary; raise an error if nothing was embedded.

```mermaid
flowchart TD
Start(["build_and_store Entry"]) --> Resolve["Resolve source_path to files"]
Resolve --> ForEachFile{"For each file"}
ForEachFile --> |Extract| ExtractText["Extract text by file type"]
ExtractText --> HasText{"Has extractable text?"}
HasText --> |No| Skip["Skip file and record reason"]
HasText --> |Yes| Chunk["Token-based chunking"]
Chunk --> Embed["Batched embedding"]
Embed --> SaveDoc["Create documents record"]
SaveDoc --> SaveChunks["Persist embeddings with chunk_index"]
SaveChunks --> MarkProcessed["Mark document processed"]
MarkProcessed --> Summary["Accumulate summary"]
Summary --> NextFile{"More files?"}
NextFile --> |Yes| ForEachFile
NextFile --> |No| CheckEmpty{"Any documents embedded?"}
CheckEmpty --> |No| RaiseError["Raise 'Nothing was embedded' error"]
CheckEmpty --> |Yes| ReturnSummary["Return summary"]
```

**Diagram sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Record Creation with user_id, company, and topic
Document records are created with explicit ownership and tenant tags:

- `user_id`: Owner of the document.
- `company`: Tenant tag for shared knowledge bases.
- `topic`: Sub-grouping within the company (e.g., HR).
- Optional fields: `description`, `title`, and optional `file` upload.

The frontend pre-fills `company` from the authenticated user profile when available. The FastAPI endpoint requires `company` and `topic`, strips whitespace, and enforces that the topic is non-empty.

```mermaid
sequenceDiagram
participant UI as "Knowledge Page"
participant API as "FastAPI /build"
participant VS as "VectorStore"
participant PBC as "PocketBaseClient"
participant DB as "PocketBase"
UI->>API : POST /build (file, company, topic, description, upload_file, embedding_provider, embedding_model)
API->>API : Validate and resolve embedding client
API->>PBC : list_embedding_metadata(company, topic)
PBC-->>API : Existing metadata
API->>VS : build_and_store(source_path, user_id, company, topic, description, upload_files)
VS->>PBC : create_document(user_id, company, topic, description, title, file_path)
PBC->>DB : Insert documents row
DB-->>PBC : Document id
VS->>PBC : save_embeddings(rows with chunk_index)
PBC->>DB : Insert embeddings rows
VS->>PBC : mark_document_processed(document_id)
PBC->>DB : Update documents.processed
API-->>UI : Summary (documents, chunks, files, provider, model)
```

**Diagram sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)

**Section sources**
- [knowledge.js:35-49](file://pb_public/js/knowledge.js#L35-L49)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)

### Embedding Persistence with chunk_index Tracking
Each embedding row includes:

- `document`: Relation to the owning `documents` record.
- `user`: Uploader.
- `company` and `topic`: Denormalized tags for filtering.
- `chunk_index`: Numeric order within the document.
- `text`: Stored under the collection field `chunk_text`.
- `embedding`: JSON array of floats.
- `metadata`: Includes source, page, type, plus `embedding_provider` and `embedding_model`.

`PocketBaseClient.save_embeddings` maps the public `text` key to the actual `chunk_text` column so callers do not need to know the underlying column name. Rows are persisted one at a time, and errors are wrapped with actionable messages.

```mermaid
flowchart TD
Rows["Embedded rows"] --> MapText["Map 'text' to 'chunk_text'"]
MapText --> Persist["Create embeddings row"]
Persist --> Count["Increment created counter"]
Count --> Done["Return count"]
```

**Diagram sources**
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)

**Section sources**
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [vector_store.py:522-540](file://FastAPI_services/src/vector_store.py#L522-L540)

### Database Schema for documents and embeddings
The documented collections are:

- `documents`
  - `user`: Relation → `users`
  - `file`: File (optional)
  - `processed`: Bool
  - `company`: Text
  - `topic`: Text
  - `title`: Text (optional)
  - `description`: Text (optional)

- `embeddings`
  - `document`: Relation → `documents` (prefer cascade delete)
  - `user`: Relation → `users`
  - `company`: Text
  - `topic`: Text
  - `chunk_index`: Number
  - `chunk_text`: Text (must be named `chunk_text`)
  - `embedding`: JSON vector
  - `metadata`: JSON

Relationship mapping:
- One `documents` record can have many `embeddings` rows.
- Each `embeddings` row references its parent `documents` record and carries `chunk_index` for ordering.
- Both collections carry `company` and `topic` for tenant scoping.

**Section sources**
- [README.md:337-360](file://README.md#L337-L360)

### Relationship Mapping Between Source Files and Embedded Chunks
A source file becomes one or more pages, which become chunks. Each chunk is stored as an `embeddings` row linked to the corresponding `documents` row.

- `documents.title` defaults to the filename.
- `documents.file` optionally holds the original uploaded file.
- `embeddings.metadata.source` retains the filename.
- `embeddings.metadata.page` tracks PDF page numbers when present.
- `embeddings.metadata.type` indicates extraction strategy (e.g., `pdf`, `docx_paragraphs`, `xlsx`, `image_ocr`).
- `embeddings.chunk_index` preserves chunk order within the document.

```mermaid
erDiagram
DOCUMENTS {
uuid id PK
string user FK
file file
boolean processed
string company
string topic
string title
string description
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
DOCUMENTS ||--o{ EMBEDDINGS : "contains chunks"
```

**Diagram sources**
- [README.md:337-360](file://README.md#L337-L360)
- [vector_store.py:522-540](file://FastAPI_services/src/vector_store.py#L522-L540)

**Section sources**
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [vector_store.py:522-540](file://FastAPI_services/src/vector_store.py#L522-L540)

### Metadata Storage Strategies
Metadata is attached to each embedding row and includes:

- Extraction provenance: `source`, `page`, `type`.
- Embedding provenance: `embedding_provider`, `embedding_model`.

Retrieval uses the stored provider/model to select the correct embedding client for query embedding. If a knowledge base contains mixed models, retrieval rejects the query to avoid comparing incompatible vectors.

**Section sources**
- [vector_store.py:522-540](file://FastAPI_services/src/vector_store.py#L522-L540)
- [rag.py:168-196](file://FastAPI_services/src/rag.py#L168-L196)

### Practical Knowledge Base Construction Workflow
End-to-end workflow:

1. User signs in and navigates to the Knowledge page.
2. The page pre-fills `company` from the authenticated user profile.
3. User selects a file, enters `topic`, chooses embedding provider/model, optionally adds a description, and toggles “Also upload the file.”
4. The browser submits a multipart form to FastAPI’s `/build` endpoint.
5. FastAPI validates inputs, resolves the embedding client, and checks existing metadata for the company/topic pair.
6. `VectorStore.build_and_store` extracts text, chunks it, embeds it, persists `documents` and `embeddings`, and marks the document processed.
7. The response summary shows document count, chunk count, provider, and model. The page refreshes the knowledge list.

```mermaid
sequenceDiagram
participant User as "User"
participant KB as "Knowledge Page"
participant API as "FastAPI /build"
participant VS as "VectorStore"
participant PBC as "PocketBaseClient"
participant DB as "PocketBase"
User->>KB : Select file, enter topic, choose provider/model
KB->>API : POST /build (multipart)
API->>API : Validate and resolve embedding client
API->>PBC : Verify existing metadata
API->>VS : build_and_store(...)
VS->>PBC : create_document(...)
PBC->>DB : Insert documents
VS->>PBC : save_embeddings(...)
PBC->>DB : Insert embeddings
VS->>PBC : mark_document_processed(...)
PBC->>DB : Update documents.processed
API-->>KB : Summary
KB->>KB : Refresh knowledge list
```

**Diagram sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-551](file://FastAPI_services/src/pocketbase_client.py#L453-L551)

**Section sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)

### Company and Topic Scoping Implementation
Multi-tenant isolation relies on:

- `documents.company` and `embeddings.company`.
- `documents.topic` and `embeddings.topic`.
- PocketBase API rules that scope List/View/Create/Update/Delete to the authenticated user’s company.
- `PocketBaseClient._build_scope_filter` combining optional `user_id`, `company`, and `topic` clauses.
- `RAG.load_embeddings` and `RAG.search` using the same scope to limit candidate sets before cosine ranking.

Important rule requirements:
- Both `documents` and `embeddings` must share the same company-scoped rules.
- Delete rules must not reference `@request.body.*`.
- A second user in the same company must see both documents and embeddings; otherwise retrieval fails silently with an empty list.

**Section sources**
- [README.md:369-409](file://README.md#L369-L409)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)

### File Upload Options
The Knowledge page supports:

- Selecting a file to ingest.
- Choosing embedding provider (`local` or `online`).
- Selecting a local embedding model when `local` is chosen.
- Adding an optional description.
- Toggling “Also upload the file,” which stores the original source file in `documents.file`.

The backend treats `upload_file` as a boolean flag and passes it to `create_document`, which uploads the file only when enabled.

**Section sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [pocketbase_client.py:453-522](file://FastAPI_services/src/pocketbase_client.py#L453-L522)

### Database Query Patterns for Retrieval Operations
Retrieval patterns:

- Load candidate embeddings scoped by company/topic/user.
- Embed the query using the same provider/model recorded in chunk metadata.
- Compute cosine similarity over candidates.
- Return top-k hits or join texts into context.

```mermaid
flowchart TD
Query["Query text"] --> Load["Load embeddings scoped by company/topic/user"]
Load --> EmbedQuery["Embed query with matching provider/model"]
EmbedQuery --> Rank["Compute cosine similarity"]
Rank --> TopK["Select top-k hits"]
TopK --> Context["Join texts into context"]
```

**Diagram sources**
- [rag.py:71-229](file://FastAPI_services/src/rag.py#L71-L229)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)

**Section sources**
- [rag.py:71-229](file://FastAPI_services/src/rag.py#L71-L229)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)

## Dependency Analysis
The vector storage pipeline depends on:

- `VectorStore` for loading, chunking, embedding, and orchestration.
- `PocketBaseClient` for authentication and CRUD operations on `documents` and `embeddings`.
- `RAG` for scoped retrieval and cosine ranking.
- FastAPI `/build` for request validation, model selection, and error handling.
- Frontend knowledge UI for user interaction and result display.

```mermaid
graph LR
KBJS["knowledge.js"] --> MAIN["FastAPI main.py"]
MAIN --> VS["vector_store.py"]
VS --> PBC["pocketbase_client.py"]
VS --> EMB["Embedding Client"]
MAIN --> RAG["rag.py"]
RAG --> PBC
```

**Diagram sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [rag.py:71-229](file://FastAPI_services/src/rag.py#L71-L229)

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)

## Performance Considerations
- Token-based chunking uses tiktoken with configurable chunk size and overlap. Default values balance context continuity and vector count.
- Embedding is batched to reduce API calls and latency.
- Retrieval loads only scoped candidates and computes cosine similarity in Python. Candidate set size directly affects retrieval cost.
- Avoid mixing embedding models within a company/topic pair; retrieval rejects mixed configurations.
- Prefer cascade delete on the `embeddings.document` relation to simplify cleanup.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:

- **403 Forbidden on update**: The final `documents.processed` update may be denied by API rules. Fix the `documents` Update rule to be company-scoped, then mark the document processed in Admin without rebuilding.
- **Visible documents but zero embeddings**: Ensure both `documents` and `embeddings` List/View rules are company-scoped. A missing `embeddings` rule hides rows as an empty list rather than returning 403.
- **Delete returns “resource not found”**: Verify the `documents` Delete rule is company-scoped. Deleting a processed document also requires permission to list and delete its chunks unless cascade delete is configured.
- **Mixed embedding models**: Building with a different provider/model than existing chunks raises a conflict. Use the same model or rebuild after deleting existing chunks.
- **Tesseract OCR failures**: OCR is required for scanned PDFs and images without a text layer. Install Tesseract and language packs, or ensure the file has readable text.

Operational notes:
- Unprocessed documents are deleted without querying `embeddings`; processed documents require permissions to list and delete chunks.
- The frontend deletion logic removes visible chunks first, then deletes the document, and surfaces a helpful message if the Delete rule is incorrect.

**Section sources**
- [README.md:369-409](file://README.md#L369-L409)
- [pocketbase_client.py:846-896](file://FastAPI_services/src/pocketbase_client.py#L846-L896)
- [api.js:673-696](file://pb_public/js/api.js#L673-L696)

## Conclusion
The vector storage design cleanly separates ingestion, persistence, and retrieval while enforcing multi-tenant isolation through company and topic tags. `build_and_store` orchestrates extraction, chunking, embedding, and persistence, ensuring every chunk is tracked with `chunk_index` and linked to its parent document. Retrieval scopes candidates by tenant and ranks them with cosine similarity using the same embedding provider/model recorded in metadata. Proper API rules, consistent scoping, and careful lifecycle management are essential for reliable operation.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Data Lifecycle Management and Cleanup Procedures
Lifecycle stages:

- Create document record with owner and tenant tags.
- Persist embedding rows with `chunk_index` and metadata.
- Mark document processed after successful embedding.
- On deletion:
  - If unprocessed, delete the document directly.
  - If processed, list and delete associated embedding rows, then delete the document.
  - Cascade delete on the `embeddings.document` relation simplifies cleanup.

Backup considerations:

- Back up the PocketBase data directory alongside configuration.
- Preserve `documents` and `embeddings` together to maintain relationships.
- When restoring, ensure API rules and relations match the running application.
- Rebuild knowledge bases only after removing existing chunks to avoid duplicates.

**Section sources**
- [pocketbase_client.py:724-774](file://FastAPI_services/src/pocketbase_client.py#L724-L774)
- [api.js:673-696](file://pb_public/js/api.js#L673-L696)
- [README.md:397-409](file://README.md#L397-L409)