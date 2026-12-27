# RAG Context Integration

<cite>
**Referenced Files in This Document**
- [rag.py](file://FastAPI_services/src/rag.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [main.py](file://FastAPI_services/main.py)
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
10. [Appendices](#appendices)

## Introduction
This document explains how Retrieval-Augmented Generation (RAG) is integrated into the chat system. It covers:
- How the RAG retriever is injected into ChatSession during initialization
- The rag_top_k parameter for controlling context retrieval depth
- How knowledge base context is dynamically appended to system messages per turn
- The _build_system_content() method’s RAG-aware logic
- Context validation and error handling when retrieval fails
- How RAG grounding preserves conversation memory while enhancing responses
- Examples of RAG-enabled chat flows, troubleshooting retrieval failures, and performance considerations for context injection

## Project Structure
The RAG integration spans three main layers:
- Ingestion: VectorStore builds and stores embeddings from documents into PocketBase
- Retrieval: RAG loads candidate chunks, embeds queries, ranks by cosine similarity, and returns top-k hits or a concatenated context string
- Orchestration: ChatSession composes the per-turn system message with optional RAG context and manages conversation memory

```mermaid
graph TB
subgraph "Ingestion"
VS["VectorStore<br/>load_documents()<br/>chunk_text()<br/>embed_chunks()<br/>build_and_store()"]
end
subgraph "Retrieval"
RAG["RAG<br/>load_embeddings()<br/>search()<br/>retrieve_context()"]
end
subgraph "Orchestration"
CS["ChatSession<br/>__init__(rag, rag_top_k)<br/>_build_system_content()<br/>begin_turn()/chat()"]
end
subgraph "API Layer"
API["FastAPI endpoints<br/>/v1/chat/completions<br/>/chat<br/>/retrieve<br/>/build"]
end
PB["PocketBaseClient<br/>embeddings collection"]
VS --> PB
RAG --> PB
API --> CS
CS --> RAG
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

**Section sources**
- [vector_store.py:1-171](file://FastAPI_services/src/vector_store.py#L1-L171)
- [rag.py:1-70](file://FastAPI_services/src/rag.py#L1-L70)
- [chat_session.py:1-80](file://FastAPI_services/src/chat_session.py#L1-L80)
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)

## Core Components
- RAG retriever: Loads embedding chunks scoped by company/topic/user, embeds the query, computes cosine similarity, and returns ranked hits or a joined context string.
- ChatSession orchestrator: Accepts an optional RAG instance and rag_top_k; builds per-turn system content that may include retrieved context; persists user and assistant messages without altering stored history.
- VectorStore ingestion: Extracts text from files, splits into overlapping token-based chunks, embeds them, and stores rows tagged with company/topic/user/document metadata.

Key responsibilities:
- RAG.retrieve_context(query, k) provides the grounded context used by ChatSession._build_system_content().
- ChatSession.__init__(..., rag=None, rag_top_k=5) injects the retriever and controls retrieval depth.
- VectorStore.build_and_store(...) populates the embeddings collection consumed by RAG.load_embeddings().

**Section sources**
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

## Architecture Overview
End-to-end flow for a RAG-enabled chat request:
- API validates inputs and constructs a RAG instance scoped by company/topic
- ChatSession is initialized with the RAG retriever and rag_top_k
- On each turn, ChatSession._build_system_content() retrieves context and appends it to the system message
- LLM generates a reply grounded on the provided context
- User and assistant messages are persisted; conversation memory remains intact

```mermaid
sequenceDiagram
participant Client as "Client App"
participant API as "FastAPI /v1/chat/completions"
participant Session as "ChatSession"
participant Retriever as "RAG"
participant PB as "PocketBaseClient"
participant LLM as "ChatLLM"
Client->>API : POST /v1/chat/completions {session_id, message, rag=true, company, topic, rag_top_k}
API->>API : Validate auth and company access
API->>Retriever : Construct RAG(company, topic, auto_load=True)
API->>Session : Initialize ChatSession(rag, rag_top_k)
API->>Session : continue_session(user_id, session_id)
API->>Session : begin_turn(stored_text)
Session->>Session : _build_system_content(user_input)
Session->>Retriever : retrieve_context(user_input, k=rag_top_k)
Retriever->>PB : load_embeddings(company, topic)
Retriever-->>Session : context string
Session-->>API : payload = [system + history]
API->>LLM : stream_deltas(payload) or generate(payload)
LLM-->>API : deltas/reply
API->>Session : finish_turn(reply)
API-->>Client : SSE events + [DONE]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

## Detailed Component Analysis

### RAG Retriever Injection and rag_top_k Control
- Injection: ChatSession accepts an optional RAG instance via its constructor. When present, every turn uses it to ground replies.
- rag_top_k: Controls how many chunks are retrieved per turn. It is passed through to RAG.retrieve_context(query, k=rag_top_k).
- Scope: RAG is constructed with company and topic (and optionally user_id), ensuring only relevant knowledge-base chunks are considered.

```mermaid
classDiagram
class ChatSession {
-pb : PocketBaseClient
-llm : ChatLLM
-system_prompt : str
-rag : Optional[RAG]
-rag_top_k : int
+__init__(pocketbase_client, llm_client, system_prompt, rag=None, rag_top_k=5)
+begin_turn(user_input) list[dict]
+chat(user_input) str
+finish_turn(answer) void
+_build_system_content(user_input) str
}
class RAG {
-pb : PocketBaseClient
-company : Optional[str]
-topic : Optional[str]
-user_id : Optional[str]
-_chunks : list[dict]
+load_embeddings(company?, topic?, user_id?) int
+search(query, top_k=5) list[Hit]
+retrieve_context(query, k=5) str
}
ChatSession --> RAG : "uses for grounding"
```

**Diagram sources**
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

**Section sources**
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [main.py:992-1014](file://FastAPI_services/main.py#L992-L1014)
- [main.py:1100-1123](file://FastAPI_services/main.py#L1100-L1123)

### _build_system_content(): RAG-Aware Logic
- Without RAG: Returns the base system prompt unchanged.
- With RAG: Retrieves context using RAG.retrieve_context(user_input, k=rag_top_k). If retrieval fails or returns empty context, raises RAGError to prevent ungrounded answers.
- Grounding instruction: Appends explicit instructions to answer only from the provided knowledge base context and to respond in the user’s language.

```mermaid
flowchart TD
Start(["_build_system_content(user_input)"]) --> CheckRAG{"self.rag is None?"}
CheckRAG --> |Yes| ReturnBase["Return self.system_prompt"]
CheckRAG --> |No| Retrieve["context = self.rag.retrieve_context(user_input, k=self.rag_top_k)"]
Retrieve --> ErrorCheck{"Exception raised?"}
ErrorCheck --> |Yes| RaiseErr["Raise RAGError('RAG retrieval failed...')"]
ErrorCheck --> |No| EmptyCheck{"context.strip() empty?"}
EmptyCheck --> |Yes| RaiseEmpty["Raise RAGError('RAG returned no usable context...')"]
EmptyCheck --> |No| BuildMsg["Compose system message:<br/>system_prompt + grounding instructions + context"]
BuildMsg --> End(["Return composed system content"])
```

**Diagram sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

**Section sources**
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Knowledge Base Context Appended Per Turn
- Each turn’s system message includes the retrieved context block delimited by markers.
- Stored history and persisted messages remain unchanged; only the current turn’s system message is augmented.

```mermaid
sequenceDiagram
participant Session as "ChatSession"
participant Retriever as "RAG"
participant LLM as "ChatLLM"
Session->>Retriever : retrieve_context(user_input, k=rag_top_k)
Retriever-->>Session : context string
Session->>Session : build system message with context
Session->>LLM : generate/stream with [system+history]
LLM-->>Session : reply
```

**Diagram sources**
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

**Section sources**
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### RAG Grounding Preserves Conversation Memory
- Persistence: User and assistant messages are saved to PocketBase as usual.
- History: In-memory history mirrors persisted messages.
- Grounding: Only the current turn’s system message is augmented with RAG context; prior turns and stored history are untouched.

```mermaid
flowchart TD
A["User sends message"] --> B["Persist user message"]
B --> C["Build system content (with optional RAG context)"]
C --> D["Send [system + history] to LLM"]
D --> E["Receive reply"]
E --> F["Persist assistant reply"]
F --> G["Update in-memory history"]
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:199-215](file://FastAPI_services/src/chat_session.py#L199-L215)

**Section sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:199-215](file://FastAPI_services/src/chat_session.py#L199-L215)

### RAG-Enabled Chat Flow Examples
- Streaming endpoint (/v1/chat/completions):
  - Validates inputs and images (OCR if present)
  - Constructs RAG with company/topic scope and auto_load=True
  - Initializes ChatSession with rag and rag_top_k
  - Calls begin_turn() to persist user row and build payload with RAG-grounded system message
  - Streams deltas and finishes turn
- Non-streaming endpoint (/chat):
  - Similar construction and invocation, but returns a single response

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "FastAPI"
participant Session as "ChatSession"
participant Retriever as "RAG"
participant LLM as "ChatLLM"
Note over Client,LLM : Streaming path
Client->>API : POST /v1/chat/completions
API->>Retriever : RAG(company, topic, auto_load=True)
API->>Session : ChatSession(..., rag, rag_top_k)
API->>Session : continue_session(...)
API->>Session : begin_turn(stored_text)
Session->>Retriever : retrieve_context(...)
Retriever-->>Session : context
Session-->>API : payload
API->>LLM : stream_deltas(payload)
LLM-->>API : deltas
API->>Session : finish_turn(reply)
API-->>Client : SSE + [DONE]
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

**Section sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)

## Dependency Analysis
- ChatSession depends on:
  - PocketBaseClient for persistence
  - ChatLLM protocol for generation
  - Optional RAG for grounding
- RAG depends on:
  - PocketBaseClient for loading embeddings
  - Embedding client factory for query embedding
  - numpy for cosine similarity
- VectorStore depends on:
  - PocketBaseClient for storage
  - Embedding client for vector creation
  - tiktoken for chunking

```mermaid
graph LR
CS["ChatSession"] --> PB["PocketBaseClient"]
CS --> LLM["ChatLLM"]
CS -.optional.-> RAG["RAG"]
RAG --> PB
RAG --> EC["EmbeddingClientFactory"]
VS["VectorStore"] --> PB
VS --> EC
```

**Diagram sources**
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

**Section sources**
- [chat_session.py:44-80](file://FastAPI_services/src/chat_session.py#L44-L80)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)

## Performance Considerations
- Chunking and overlap: VectorStore.chunk_text uses token-based splitting with configurable chunk_size and chunk_overlap. Larger overlaps improve recall at the cost of more chunks and higher storage/embedding costs.
- Batch embedding: VectorStore.embed_chunks processes chunks in batches to reduce API calls and latency.
- Lazy vs eager loading: RAG can lazily load embeddings on first search or eagerly via auto_load=True. For interactive chat, eager loading reduces first-turn latency.
- Cosine similarity computation: RAG computes similarity in Python over pre-filtered candidates. Keep candidate sets reasonably sized by scoping with company/topic/user.
- rag_top_k tuning: Higher k increases context richness but also prompt size and model cost. Tune based on accuracy needs and budget.
- OCR overhead: Image attachments trigger OCR before chat; ensure Tesseract is installed and images are legible to avoid delays and errors.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common failure modes and remedies:
- No embeddings visible for company/topic:
  - Symptom: RAG.search raises RAGError indicating no embeddings visible.
  - Cause: PocketBase List/View rules hide rows or wrong company/topic scope.
  - Fix: Verify PocketBase API Rules for embeddings collection allow listing for authenticated users within their company.
- Mixed embedding models in one knowledge base:
  - Symptom: RAG.search raises RAGError about different embedding models.
  - Cause: Chunks created with different providers/models.
  - Fix: Rebuild the knowledge base using a single embedding provider/model.
- Query embedding failure:
  - Symptom: RAG.search raises RAGError when embedding the query.
  - Cause: Misconfigured embedding client or network issues.
  - Fix: Ensure correct embedding provider/model configuration and connectivity.
- Empty retrieved context:
  - Symptom: ChatSession._build_system_content raises RAGError because context is empty.
  - Cause: No matching chunks or overly strict filters.
  - Fix: Adjust company/topic scope, increase rag_top_k, or add relevant documents.
- Company access mismatch:
  - Symptom: HTTP 403 when requesting another company’s knowledge base.
  - Cause: Authenticated user’s company differs from requested company.
  - Fix: Use the correct company associated with the user profile.

Operational checks:
- Confirm embeddings exist for the target company/topic via the /retrieve endpoint.
- Validate that the same embedding provider/model is used across all chunks in a knowledge base.
- Inspect logs for RAG retrieval exceptions and adjust scopes or data accordingly.

**Section sources**
- [rag.py:155-190](file://FastAPI_services/src/rag.py#L155-L190)
- [chat_session.py:234-251](file://FastAPI_services/src/chat_session.py#L234-L251)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [main.py:1239-1252](file://FastAPI_services/main.py#L1239-L1252)
- [exceptions.py:33-35](file://FastAPI_services/src/exceptions.py#L33-L35)

## Conclusion
RAG integration augments each chat turn with targeted knowledge-base context while preserving full conversation memory. The design cleanly separates ingestion (VectorStore), retrieval (RAG), and orchestration (ChatSession), enabling flexible scoping by company/topic/user and tunable retrieval depth via rag_top_k. Robust error handling ensures grounded responses and clear diagnostics when retrieval fails.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### API Reference Summary (RAG-related)
- POST /v1/chat/completions
  - Purpose: Stream chat completions with optional RAG grounding
  - Key fields: session_id, message(s), rag, company, topic, rag_top_k, provider, local_model_id
- POST /chat
  - Purpose: Non-streaming chat with optional RAG grounding
  - Key fields: session_id, message, rag, company, topic, rag_top_k, provider, local_model_id
- POST /retrieve
  - Purpose: Directly retrieve top-k chunks and concatenated context for a query
  - Key fields: query, company, topic, top_k
- POST /build
  - Purpose: Ingest a file/folder into the knowledge base (documents + embeddings)
  - Key fields: company, topic, description, upload_file, embedding_provider, embedding_model

**Section sources**
- [main.py:358-390](file://FastAPI_services/main.py#L358-L390)
- [main.py:460-471](file://FastAPI_services/main.py#L460-L471)
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)