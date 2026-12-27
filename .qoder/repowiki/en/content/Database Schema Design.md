# Database Schema Design

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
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
This document describes the DjamAI PocketBase App V1 database schema and data model. It covers entity relationships, field definitions, primary and foreign keys, indexes, constraints, validation rules, business rules for company-based access control and multi-tenant isolation, data access patterns through PocketBaseClient, caching strategies, performance considerations, data lifecycle and retention policies, migration/version management, and security and privacy requirements.

The application uses PocketBase as the persistence layer for users, chat sessions/messages, documents, and embeddings. A FastAPI sidecar performs AI operations (chat, retrieval, knowledge-base ingestion) while delegating authentication and data access to PocketBase via a typed client.

## Project Structure
At runtime, two processes serve different responsibilities:
- PocketBase serves the web UI, authentication, and collections: users, chathistory, documents, embeddings.
- FastAPI provides endpoints for chat, retrieval, and building knowledge bases, using PocketBase for persistence and OpenRouter/local models for AI.

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase :8090<br/>Auth + Collections"]
Browser --> FA["FastAPI :8001<br/>Chat / Retrieve / Build"]
FA --> PB
FA --> OR["OpenRouter API"]
FA --> LL["llama-server (local GGUF)"]
FA --> ST["Sentence Transformers (local embeddings)"]
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [README.md:68-86](file://README.md#L68-L86)

**Section sources**
- [README.md:68-86](file://README.md#L68-L86)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)

## Core Components
The data model centers on four collections:
- users (auth collection with custom fields)
- chathistory (per-user chat messages grouped by session_id)
- documents (knowledge base source records)
- embeddings (vectorized chunks tagged by company/topic/user/document)

Access control is enforced at the API rule level in PocketBase and reinforced in FastAPI for company-scoped operations.

Key constants and behaviors are defined in the Python client:
- Collection names and text field mapping for embeddings
- Session ID generation
- CRUD methods for users, chathistory, documents, and embeddings
- Scope filters for company/topic/user scoping

**Section sources**
- [pocketbase_client.py:32-40](file://FastAPI_services/src/pocketbase_client.py#L32-L40)
- [pocketbase_client.py:43-49](file://FastAPI_services/src/pocketbase_client.py#L43-L49)
- [pocketbase_client.py:227-235](file://FastAPI_services/src/pocketbase_client.py#L227-L235)
- [pocketbase_client.py:453-522](file://FastAPI_services/src/pocketbase_client.py#L453-L522)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)

## Architecture Overview
The system enforces multi-tenant isolation by company. Users belong to a company; documents and embeddings are scoped by company and topic. Retrieval and RAG use cosine similarity computed in Python over pre-filtered candidates because PocketBase has no native vector index.

```mermaid
classDiagram
class User {
+string id
+string email
+string fullname
+string company
+string role
+string phone
}
class ChatHistory {
+string id
+string user
+string session_id
+string session_name
+string role
+string message
+datetime created
}
class Document {
+string id
+string user
+string file
+bool processed
+string company
+string topic
+string title
+string description
+datetime created
}
class Embedding {
+string id
+string document
+string user
+string company
+string topic
+int chunk_index
+string chunk_text
+json embedding
+json metadata
+datetime created
}
User "1" --> "many" ChatHistory : "user FK"
Document "1" --> "many" Embedding : "document FK"
User "1" --> "many" Document : "user FK"
User "1" --> "many" Embedding : "user FK"
```

**Diagram sources**
- [pocketbase_client.py:32-40](file://FastAPI_services/src/pocketbase_client.py#L32-L40)
- [pocketbase_client.py:453-522](file://FastAPI_services/src/pocketbase_client.py#L453-L522)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [README.md:316-360](file://README.md#L316-L360)

## Detailed Component Analysis

### users (Auth collection)
- Purpose: Authentication and tenant identity.
- Fields:
  - id: Primary key (auto)
  - email: Unique login
  - fullname: Display name
  - company: Tenant tag (exact string match)
  - role: Optional label
  - phone: Optional contact
- Validation and business rules:
  - company must be set for company-scoped features (validated in FastAPI).
  - Role is informational only.

**Section sources**
- [README.md:316-326](file://README.md#L316-L326)
- [pocketbase_client.py:139-193](file://FastAPI_services/src/pocketbase_client.py#L139-L193)
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)

### chathistory (Base collection)
- Purpose: Persist per-user chat messages grouped by session_id.
- Fields:
  - id: Primary key (auto)
  - user: Relation → users (required)
  - session_id: Groups messages into a chat
  - session_name: Optional display name
  - role: "user" or "assistant"
  - message: Message body
  - created: Timestamp used for ordering
- Indexes and constraints:
  - Filter queries commonly use user and session_id; sorting by created is frequent.
- Business rules:
  - List/View/Delete restricted to owner via API rules.
  - Create requires matching user.

**Section sources**
- [README.md:327-336](file://README.md#L327-L336)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [pocketbase_client.py:289-327](file://FastAPI_services/src/pocketbase_client.py#L289-L327)
- [pocketbase_client.py:329-376](file://FastAPI_services/src/pocketbase_client.py#L329-L376)
- [pocketbase_client.py:378-415](file://FastAPI_services/src/pocketbase_client.py#L378-L415)
- [pocketbase_client.py:417-448](file://FastAPI_services/src/pocketbase_client.py#L417-L448)

### documents (Base collection)
- Purpose: Knowledge base source records.
- Fields:
  - id: Primary key (auto)
  - user: Relation → users (owner)
  - file: Optional uploaded source file
  - processed: Bool set true after embeddings stored
  - company: Tenant tag
  - topic: KB sub-grouping (e.g., HR)
  - title: Optional
  - description: Optional
  - created: Timestamp
- Indexes and constraints:
  - Filtering by company/topic is common; Update required to mark processed.
- Business rules:
  - Company-scoped List/View/Update/Delete.
  - Create requires matching user and company.

**Section sources**
- [README.md:337-348](file://README.md#L337-L348)
- [pocketbase_client.py:453-522](file://FastAPI_services/src/pocketbase_client.py#L453-L522)
- [pocketbase_client.py:524-551](file://FastAPI_services/src/pocketbase_client.py#L524-L551)
- [pocketbase_client.py:553-590](file://FastAPI_services/src/pocketbase_client.py#L553-L590)

### embeddings (Base collection)
- Purpose: Vectorized chunks for RAG.
- Fields:
  - id: Primary key (auto)
  - document: Relation → documents (prefer cascade delete ON)
  - user: Relation → users (uploader)
  - company: Denormalized for filtering
  - topic: Denormalized for filtering
  - chunk_index: Order within document
  - chunk_text: Chunk content (column name must be chunk_text)
  - embedding: JSON array of floats
  - metadata: JSON (source, page, type, embedding_provider, embedding_model)
  - created: Timestamp
- Indexes and constraints:
  - No native vector index; similarity computed in Python.
  - Pre-filter by company/topic/user keeps candidate sets small.
- Business rules:
  - Same company-scoped rules as documents.
  - Must not mix embedding providers/models within same company/topic pair.

**Section sources**
- [README.md:349-360](file://README.md#L349-L360)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [pocketbase_client.py:692-722](file://FastAPI_services/src/pocketbase_client.py#L692-L722)
- [pocketbase_client.py:724-774](file://FastAPI_services/src/pocketbase_client.py#L724-L774)

### Data Access Patterns and Caching Strategies
- PocketBaseClient is the single persistence facade. It authenticates users and reads/writes rows in users and chathistory, plus documents and embeddings.
- In-memory caching:
  - ChatSession maintains an in-memory mirror of conversation history for fast access during a session.
  - RAG optionally loads embeddings into memory for cosine similarity ranking.
- PocketBase-side caching:
  - Static web app files are served with Cache-Control: no-store to avoid stale frontend caches.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant FA as "FastAPI"
participant PB as "PocketBaseClient"
participant DB as "PocketBase DB"
Client->>FA : POST /v1/chat/completions
FA->>PB : authenticate_with_token(token)
PB-->>FA : user record
FA->>PB : continue_session(user_id, session_id)
PB->>DB : load_chat_history(user_id, session_id)
DB-->>PB : messages
FA->>PB : save_message(user_id, session_id, "user", message)
PB->>DB : create(chathistory)
FA->>PB : save_embeddings(rows) (for build)
PB->>DB : create(embeddings)
FA-->>Client : SSE stream reply
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)

**Section sources**
- [pocketbase_client.py:1-11](file://FastAPI_services/src/pocketbase_client.py#L1-L11)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [no-cache.pb.js:8-14](file://pb_hooks/no-cache.pb.js#L8-L14)

### Validation Rules and Business Rules
- Company-based access control:
  - FastAPI validates that the requested company matches the authenticated user’s company before allowing KB operations.
  - PocketBase API rules enforce per-user and company-scoped access for chathistory, documents, and embeddings.
- Model consistency:
  - A knowledge base (company/topic) must use a single embedding provider/model; mixing is rejected.
- Processing state:
  - documents.processed is set to true only after all embedding chunks are saved; Update rule must allow this operation.

```mermaid
flowchart TD
Start(["KB Build Request"]) --> ValidateCompany["Validate company == user.company"]
ValidateCompany --> |Mismatch| Error403["Return 403 Forbidden"]
ValidateCompany --> |Match| CheckExisting["Check existing embedding metadata"]
CheckExisting --> ModelMismatch{"Provider/Model mismatch?"}
ModelMismatch --> |Yes| Conflict["Return 409 Conflict"]
ModelMismatch --> |No| Extract["Extract text from file(s)"]
Extract --> Chunk["Chunk text (token-based)"]
Chunk --> Embed["Embed chunks (batched)"]
Embed --> SaveDocs["Create documents record"]
SaveDocs --> SaveEmbeddings["Save embeddings rows"]
SaveEmbeddings --> MarkProcessed["Mark documents.processed = true"]
MarkProcessed --> Done(["Return summary"])
```

**Diagram sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [rag.py:168-190](file://FastAPI_services/src/rag.py#L168-L190)

**Section sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [rag.py:168-190](file://FastAPI_services/src/rag.py#L168-L190)

### Data Lifecycle, Retention, and Archival
- Chat sessions:
  - Messages are persisted per session; sessions can be cleared or deleted. Clearing removes messages but keeps the session id usable.
- Documents and embeddings:
  - Unprocessed documents are deleted without querying embeddings.
  - Processed documents require permission to list and delete their embedding chunks unless the document relation cascades deletes.
- Retention policy:
  - No automatic archival is implemented; retention is managed via explicit delete/clear operations.

**Section sources**
- [pocketbase_client.py:417-448](file://FastAPI_services/src/pocketbase_client.py#L417-L448)
- [pocketbase_client.py:724-774](file://FastAPI_services/src/pocketbase_client.py#L724-L774)
- [README.md:397-402](file://README.md#L397-L402)

### Data Migration Paths and Version Management
- Collections and API rules are created manually in the PocketBase Admin UI during one-time setup.
- The project does not include automated migrations; changes to collections/rules should be applied via the Admin UI and documented in release notes.
- Ensure both documents and embeddings have consistent company-scoped rules when adding new tenants.

**Section sources**
- [README.md:309-313](file://README.md#L309-L313)
- [README.md:362-410](file://README.md#L362-L410)

### Security, Privacy, and Access Control
- Authentication:
  - FastAPI validates the PocketBase JWT from the Authorization header and calls authenticate_with_token.
- Authorization:
  - PocketBase API rules restrict access to per-user and company-scoped resources.
  - FastAPI enforces company equality for KB operations.
- CORS:
  - FastAPI allows origins derived from POCKETBASE_URL and loopback aliases.
- Privacy:
  - Images attached in chat are read via OCR and not stored in PocketBase.
  - Metadata in embeddings includes source/page/type and embedding provider/model for traceability.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [README.md:362-410](file://README.md#L362-L410)
- [README.md:48-49](file://README.md#L48-L49)

## Dependency Analysis
The data flow depends on:
- PocketBaseClient for persistence
- ChatSession for conversation orchestration
- RAG for retrieval and cosine similarity
- VectorStore for ingestion and chunking
- FastAPI main routes for HTTP endpoints

```mermaid
graph LR
Main["main.py"] --> ChatSession["chat_session.py"]
Main --> RAG["rag.py"]
Main --> VectorStore["vector_store.py"]
ChatSession --> PBC["pocketbase_client.py"]
RAG --> PBC
VectorStore --> PBC
Main --> Deps["deps.py"]
Deps --> PBC
```

**Diagram sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [chat_session.py:1-19](file://FastAPI_services/src/chat_session.py#L1-L19)
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [pocketbase_client.py:1-11](file://FastAPI_services/src/pocketbase_client.py#L1-L11)
- [deps.py:1-22](file://FastAPI_services/deps.py#L1-L22)

**Section sources**
- [main.py:35-60](file://FastAPI_services/main.py#L35-L60)
- [pocketbase_client.py:1-11](file://FastAPI_services/src/pocketbase_client.py#L1-L11)

## Performance Considerations
- No native vector index in PocketBase; similarity is computed in Python over pre-filtered candidates.
- Pre-filtering by company/topic/user reduces candidate set size.
- Batched embedding saves reduce API overhead.
- In-memory history in ChatSession avoids repeated reads during a session.
- Static assets use no-store cache headers to prevent stale frontend execution.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 403 Forbidden on updates:
  - Ensure the documents Update rule is company-scoped; otherwise, chunks may exist while the document remains unprocessed.
- Deletion returns “resource not found”:
  - Verify the documents Delete rule is company-scoped; deleting processed documents also requires permission to list/delete embedding chunks unless cascade deletes are configured.
- Second user in same company cannot retrieve:
  - Ensure both documents and embeddings List rules are company-scoped; otherwise, retrieval fails with “No embeddings available.”
- Mixed embedding models:
  - A knowledge base must use a single embedding provider/model; rebuild with the correct model or create a new topic.

**Section sources**
- [pocketbase_client.py:846-896](file://FastAPI_services/src/pocketbase_client.py#L846-L896)
- [README.md:362-410](file://README.md#L362-L410)
- [rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)

## Conclusion
The DjamAI PocketBase App V1 data model is centered on users, chathistory, documents, and embeddings. Multi-tenant isolation is achieved via company tags and enforced by both PocketBase API rules and FastAPI validations. Retrieval uses cosine similarity over pre-filtered candidates due to the absence of a native vector index. Operational concerns such as processing state, deletion behavior, and model consistency are handled explicitly to maintain data integrity.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Sample Data
- users:
  - id: "usr_abc123"
  - email: "alice@company.com"
  - fullname: "Alice"
  - company: "Djam Technologies"
  - role: "analyst"
  - phone: "+1234567890"
- chathistory:
  - id: "msg_001"
  - user: "usr_abc123"
  - session_id: "session_uuid1"
  - session_name: "Q1 Planning"
  - role: "user"
  - message: "What are the Q1 targets?"
  - created: "2024-01-10T09:00:00Z"
- documents:
  - id: "doc_001"
  - user: "usr_abc123"
  - file: "Q1_plan.pdf"
  - processed: true
  - company: "Djam Technologies"
  - topic: "Planning"
  - title: "Q1 Plan"
  - description: "Quarterly planning doc"
  - created: "2024-01-10T09:05:00Z"
- embeddings:
  - id: "emb_001"
  - document: "doc_001"
  - user: "usr_abc123"
  - company: "Djam Technologies"
  - topic: "Planning"
  - chunk_index: 0
  - chunk_text: "Q1 targets include revenue growth of 10%..."
  - embedding: [0.12, -0.34, 0.56, ...]
  - metadata: {"source": "Q1_plan.pdf", "page": 1, "type": "pdf", "embedding_provider": "local", "embedding_model": "intfloat/multilingual-e5-small"}
  - created: "2024-01-10T09:06:00Z"

[No sources needed since this section provides conceptual examples]