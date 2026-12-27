# Knowledge Base Management

<cite>
**Referenced Files in This Document**
- [knowledge.html](file://pb_public/knowledge.html)
- [knowledge.js](file://pb_public/js/knowledge.js)
- [api.js](file://pb_public/js/api.js)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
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
This document explains the knowledge base management interface for DjamAI PocketBase App V1. It covers the HTML page structure, JavaScript module behavior, backend RAG integration, file format support, chunking and embedding pipeline, and user-facing features such as browsing, building embeddings, and deleting documents. The goal is to help developers and users understand how documents are uploaded, processed into chunks, embedded, stored, and later searched through retrieval.

## Project Structure
The knowledge base feature spans three layers:
- Frontend UI: `knowledge.html` provides the browse and build sections.
- Frontend logic: `knowledge.js` handles form submission, status updates, browsing, and deletion.
- Backend services: FastAPI endpoints orchestrate ingestion via `VectorStore`, while `RAG` performs similarity search over stored embeddings.

```mermaid
graph TB
KB_HTML["knowledge.html"] --> KB_JS["knowledge.js"]
KB_JS --> API_JS["api.js"]
API_JS --> FASTAPI_BUILD["FastAPI /build"]
API_JS --> FASTAPI_RETRIEVE["FastAPI /retrieve"]
FASTAPI_BUILD --> VECTOR_STORE["VectorStore<br/>chunk + embed + store"]
FASTAPI_RETRIEVE --> RAG["RAG<br/>cosine similarity search"]
VECTOR_STORE --> POCKETBASE[("PocketBase<br/>documents + embeddings")]
RAG --> POCKETBASE
```

**Diagram sources**
- [knowledge.html:25-111](file://pb_public/knowledge.html#L25-L111)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [api.js:520-525](file://pb_public/js/api.js#L520-L525)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

**Section sources**
- [knowledge.html:25-111](file://pb_public/knowledge.html#L25-L111)
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)
- [api.js:520-696](file://pb_public/js/api.js#L520-L696)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

## Core Components
- Browse section: Lists company/topic knowledge bases, shows document counts, processed counts, and chunk counts. Supports selecting a base and viewing its documents with delete actions.
- Build section: Accepts a file, company, topic, optional description, embedding provider/model selection, and an option to upload the original file into the documents collection. Submits to the backend to extract text, chunk, embed, and persist results.
- Status and result display: Shows processing messages, errors, and a JSON summary of the build operation.

Key responsibilities:
- `knowledge.html`: Defines layout, inputs, and containers for status/results.
- `knowledge.js`: Wires events, validates input, calls API helpers, updates UI, and manages local state.
- `api.js`: Exposes knowledge base CRUD and build/retrieve methods that call the FastAPI sidecar or PocketBase collections.
- `main.py`: Implements `/build` endpoint, validates inputs, checks existing embedding model consistency, and invokes `VectorStore`.
- `vector_store.py`: Extracts text from supported formats, chunks by tokens, embeds in batches, and persists rows with metadata.
- `rag.py`: Loads scoped embeddings, computes cosine similarity, and returns ranked hits or joined context.

**Section sources**
- [knowledge.html:25-111](file://pb_public/knowledge.html#L25-L111)
- [knowledge.js:35-332](file://pb_public/js/knowledge.js#L35-L332)
- [api.js:520-696](file://pb_public/js/api.js#L520-L696)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

## Architecture Overview
The knowledge base workflow connects the browser UI to a FastAPI service and PocketBase storage.

```mermaid
sequenceDiagram
participant User as "User"
participant KBPage as "knowledge.html"
participant KBJS as "knowledge.js"
participant API as "api.js"
participant FastAPI as "FastAPI /build"
participant VS as "VectorStore"
participant PB as "PocketBase"
User->>KBPage : Select file, company, topic, options
KBPage->>KBJS : Submit form
KBJS->>API : buildKnowledgeBase(formData)
API->>FastAPI : POST /build (multipart/form-data)
FastAPI->>VS : build_and_store(source_path, user_id, company, topic, ...)
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
FastAPI-->>API : summary {documents, chunks, ...}
API-->>KBJS : summary
KBJS->>KBPage : Update status and result panel
```

**Diagram sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [api.js:520-525](file://pb_public/js/api.js#L520-L525)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

## Detailed Component Analysis

### Knowledge Page Structure
The page contains:
- Sidebar navigation with active “Knowledge” link.
- Browse section with a dropdown of knowledge bases, refresh button, status area, and details container showing summary and per-document rows.
- Build section with file input, company/topic/description fields, embedding provider/model selectors, checkbox to upload the source file, submit button, and a hidden result pre block.

```mermaid
flowchart TD
Start(["Page Load"]) --> RenderBrowse["Render Browse Section"]
RenderBrowse --> PopulateDropdown["Populate Knowledge Bases Dropdown"]
PopulateDropdown --> UserSelect{"User selects a base?"}
UserSelect --> |Yes| ShowDetails["Show Summary and Documents"]
UserSelect --> |No| Idle["Idle"]
ShowDetails --> DeleteAction{"Delete document?"}
DeleteAction --> |Yes| ConfirmDelete["Confirm and Call Delete"]
DeleteAction --> |No| Idle
Idle --> BuildForm["Build Form Inputs"]
BuildForm --> SubmitBuild["Submit Build"]
SubmitBuild --> ProcessBackend["Backend Extraction + Chunking + Embedding"]
ProcessBackend --> UpdateStatus["Update Status and Result Panel"]
```

**Diagram sources**
- [knowledge.html:32-111](file://pb_public/knowledge.html#L32-L111)
- [knowledge.js:77-241](file://pb_public/js/knowledge.js#L77-L241)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)

**Section sources**
- [knowledge.html:25-111](file://pb_public/knowledge.html#L25-L111)
- [knowledge.js:77-241](file://pb_public/js/knowledge.js#L77-L241)

### Knowledge Module Implementation
Responsibilities:
- Prefill company from user profile when available.
- Validate required fields before submission.
- Construct FormData with file, company, topic, description, embedding provider/model, and upload flag.
- Disable submit button during processing and show status messages.
- On success, display summary and refresh the knowledge base list.
- Handle errors by showing user-friendly messages.

File upload handling:
- Uses standard `<input type="file">`; no custom drag-and-drop implementation is present in this module.
- Accepted formats are documented in the UI hint and enforced by backend extraction logic.

Processing status monitoring:
- Uses a status element to show “Building embeddings...” and final success/failure messages.
- Displays a JSON result block on success for inspection.

Knowledge base CRUD operations:
- List bases scoped by company.
- Show details including document count, processed count, and chunk count.
- Delete documents and associated embedding chunks; refresh list afterward.

Embedding provider selection:
- Toggles visibility of local model selector based on provider choice.
- Dynamically loads enabled local models and sets default if available.

```mermaid
flowchart TD
Init["Initialize UI and Events"] --> PrefillCompany["Prefill Company from Profile"]
PrefillCompany --> RefreshList["Refresh Knowledge Bases"]
RefreshList --> SelectBase{"Select Base?"}
SelectBase --> |Yes| ShowDetails["Load Details and Docs"]
SelectBase --> |No| Wait["Wait"]
ShowDetails --> DeleteDoc{"Delete Document?"}
DeleteDoc --> |Yes| Confirm["Confirm Deletion"]
Confirm --> CallDelete["Call deleteDocument()"]
CallDelete --> RefreshAfterDelete["Refresh List"]
RefreshAfterDelete --> Wait
Wait --> SubmitBuild["Submit Build Form"]
SubmitBuild --> Validate["Validate Required Fields"]
Validate --> |Invalid| ShowError["Show Error"]
Validate --> |Valid| SendBuild["Send FormData to /build"]
SendBuild --> UpdateUI["Update Status and Result"]
UpdateUI --> RefreshList
```

**Diagram sources**
- [knowledge.js:35-49](file://pb_public/js/knowledge.js#L35-L49)
- [knowledge.js:77-122](file://pb_public/js/knowledge.js#L77-L122)
- [knowledge.js:124-241](file://pb_public/js/knowledge.js#L124-L241)
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [knowledge.js:308-330](file://pb_public/js/knowledge.js#L308-L330)

**Section sources**
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)

### Backend Integration and Processing Pipeline
Endpoints and flow:
- `/build` accepts multipart form data, validates company/topic/file, ensures embedding model consistency, constructs `VectorStore`, writes temporary file, runs ingestion, and returns a summary.
- `VectorStore.build_and_store` extracts text, chunks by tokens, embeds in batches, creates document record, saves embedding rows with metadata, and marks document processed.
- Retrieval uses `RAG.search` to compute cosine similarity against loaded chunks and return top-k hits.

Supported file formats:
- PDF (text layer or OCR fallback), DOCX (paragraphs and tables), TXT, JSON, XLSX, XLS, PNG/JPG/JPEG/WEBP/TIF/TIFF (OCR).

Chunking and embedding:
- Token-based chunking using tiktoken with configurable size and overlap.
- Batched embedding calls to the selected provider (local or online).
- Metadata includes embedding provider/model, source filename, page/table/sheet info, and more.

Source attribution:
- Each embedding row stores metadata such as source filename, page number, table index, sheet title, and embedding provider/model.
- The frontend displays document titles, descriptions, processed status, creation time, and IDs.

```mermaid
classDiagram
class VectorStore {
+load_documents(folder_path) list
+chunk_text(doc) list
+embed_chunks(chunks) list
+build_and_store(source_path, user_id, company, topic, description, upload_files) dict
}
class RAG {
+load_embeddings(company, topic, user_id) int
+search(query, top_k) list
+retrieve_context(query, k) string
+cosine_similarity(a, b) float
}
class PocketBaseClient {
+create_document(user_id, company, topic, description, title, file_path) dict
+save_embeddings(rows) void
+mark_document_processed(document_id) void
+list_embedding_metadata(company, topic) list
}
VectorStore --> PocketBaseClient : "persists documents + embeddings"
RAG --> PocketBaseClient : "loads scoped embeddings"
```

**Diagram sources**
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)

**Section sources**
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)

### Code Examples and Usage Patterns
- Document upload and build:
  - Construct FormData with file, company, topic, description, embedding_provider, embedding_model (if local), and upload_file flag.
  - Call `App.buildKnowledgeBase(formData)` and handle the returned summary.
  - Path reference: [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304), [api.js:520-525](file://pb_public/js/api.js#L520-L525), [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283).

- Processing status monitoring:
  - Show “Building embeddings...” message before request.
  - On success, display summary and refresh knowledge base list.
  - On error, show normalized error message.
  - Path reference: [knowledge.js:272-304](file://pb_public/js/knowledge.js#L272-L304).

- Knowledge base queries:
  - List bases scoped by company: `App.listKnowledgeBases()`.
  - Get details for a specific company/topic: `App.getKnowledgeBaseDetails(company, topic)`.
  - Delete a document and its chunks: `App.deleteDocument(documentId)`.
  - Path reference: [api.js:554-696](file://pb_public/js/api.js#L554-L696), [knowledge.js:77-241](file://pb_public/js/knowledge.js#L77-L241).

- Retrieval example:
  - Use `App.retrieveContext(query, options)` to get top-k chunk texts joined into a context string.
  - Path reference: [api.js:501-518](file://pb_public/js/api.js#L501-L518), [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229).

Note: Drag-and-drop functionality is not implemented in the current knowledge module; it relies on the native file input. Progress indicators are provided via status banners and a JSON result block rather than incremental progress bars.

**Section sources**
- [knowledge.js:249-304](file://pb_public/js/knowledge.js#L249-L304)
- [api.js:501-525](file://pb_public/js/api.js#L501-L525)
- [api.js:554-696](file://pb_public/js/api.js#L554-L696)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

## Dependency Analysis
Frontend dependencies:
- `knowledge.html` depends on `knowledge.js` and shared `api.js`.
- `knowledge.js` depends on `App` methods exposed by `api.js` for authentication, profile, knowledge base CRUD, and build/retrieve.

Backend dependencies:
- `main.py` `/build` endpoint depends on `VectorStore` for ingestion and `PocketBaseClient` for persistence.
- `rag.py` depends on `PocketBaseClient` and embedding clients (local or OpenRouter) to load and score chunks.

```mermaid
graph LR
KBHTML["knowledge.html"] --> KBJS["knowledge.js"]
KBJS --> APIJS["api.js"]
APIJS --> MAINPY["main.py /build"]
MAINPY --> VSPY["vector_store.py"]
VSPY --> PBC["PocketBaseClient"]
APIJS --> RAGPY["rag.py"]
RAGPY --> PBC
```

**Diagram sources**
- [knowledge.html:116-119](file://pb_public/knowledge.html#L116-L119)
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)
- [api.js:520-696](file://pb_public/js/api.js#L520-L696)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

**Section sources**
- [knowledge.html:116-119](file://pb_public/knowledge.html#L116-L119)
- [knowledge.js:1-332](file://pb_public/js/knowledge.js#L1-L332)
- [api.js:520-696](file://pb_public/js/api.js#L520-L696)
- [main.py:1198-1283](file://FastAPI_services/main.py#L1198-L1283)
- [vector_store.py:125-551](file://FastAPI_services/src/vector_store.py#L125-L551)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)

## Performance Considerations
- Chunk size and overlap: Default token-based chunking uses 1,000 tokens with 200-token overlap. Adjusting these values changes memory usage and retrieval granularity.
- Batch embedding: Embeddings are generated in batches to reduce API overhead. Larger batch sizes can improve throughput but increase memory pressure.
- Cosine similarity scoring: Computed in Python over candidate chunks; ensure the candidate set is appropriately scoped by company/topic/user to avoid unnecessary computation.
- OCR cost: Scanned PDFs and images require OCR, which can be slow and dependent on Tesseract availability and image quality.
- Model downloads: First use of local embedding models may trigger downloads; cache and reuse models to minimize latency.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No knowledge bases visible:
  - Ensure your profile has a company set and matches the company tag on documents.
  - Verify PocketBase List/View rules for both `documents` and `embeddings` collections are company-scoped.
  - Path reference: [api.js:554-604](file://pb_public/js/api.js#L554-L604), [knowledge.js:106-117](file://pb_public/js/knowledge.js#L106-L117).

- Documents visible but zero embedding chunks:
  - Update the `embeddings` collection List/View rule to include company scoping.
  - Path reference: [knowledge.js:148-158](file://pb_public/js/knowledge.js#L148-L158).

- Build fails with “Nothing was embedded”:
  - The file may have no extractable text. For scanned PDFs or images, ensure OCR is available and the content is readable.
  - Path reference: [knowledge.js:278-282](file://pb_public/js/knowledge.js#L278-L282), [vector_store.py:496-501](file://FastAPI_services/src/vector_store.py#L496-L501).

- Mixed embedding models in a knowledge base:
  - A knowledge base must use one embedding provider/model. Rebuild using the same model or create a new company/topic base.
  - Path reference: [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176), [main.py:1239-1252](file://FastAPI_services/main.py#L1239-L1252).

- Delete permission errors:
  - Ensure the `documents` collection Delete API rule allows company-scoped deletes.
  - Path reference: [api.js:684-696](file://pb_public/js/api.js#L684-L696).

- Tesseract OCR not installed:
  - Install tesseract-ocr and language packs (eng+fra) for OCR support.
  - Path reference: [vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76).

**Section sources**
- [knowledge.js:106-117](file://pb_public/js/knowledge.js#L106-L117)
- [knowledge.js:148-158](file://pb_public/js/knowledge.js#L148-L158)
- [knowledge.js:278-282](file://pb_public/js/knowledge.js#L278-L282)
- [api.js:684-696](file://pb_public/js/api.js#L684-L696)
- [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176)
- [main.py:1239-1252](file://FastAPI_services/main.py#L1239-L1252)
- [vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76)

## Conclusion
The knowledge base management interface provides a complete workflow for uploading documents, generating embeddings, browsing and managing knowledge bases, and retrieving relevant context for chat. The frontend focuses on user interactions and status feedback, while the backend orchestrates extraction, chunking, embedding, and persistence. Proper configuration of PocketBase rules and embedding models is essential for multi-user company scoping and consistent retrieval performance.

[No sources needed since this section summarizes without analyzing specific files]