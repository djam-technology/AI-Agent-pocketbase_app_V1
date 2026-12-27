# System Architecture Overview

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
- [main.py](file://FastAPI_services/main.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
- [api.js](file://pb_public/js/api.js)
- [chat.js](file://pb_public/js/chat.js)
- [index.html](file://pb_public/index.html)
- [chat.html](file://pb_public/chat.html)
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
This document describes the system architecture for DjamAI PocketBase App V1. The application is a self-contained AI chat app with a static web UI served by PocketBase, an AI sidecar built with FastAPI, and optional integration with OpenRouter and a local llama.cpp runtime. Data persistence and authentication are handled by PocketBase, while LLM processing, retrieval-augmented generation (RAG), knowledge-base ingestion, and model management live in FastAPI.

The design separates concerns clearly:
- Presentation layer: HTML/JS pages served by PocketBase.
- Application layer: FastAPI endpoints orchestrating chat, RAG, and knowledge-base operations.
- Data persistence layer: PocketBase collections for users, chat history, documents, and embeddings.
- External integration layer: OpenRouter API for online models and embeddings; local llama-server for GGUF-based chat models; Tesseract OCR for image text extraction; Sentence Transformers for local embeddings.

## Project Structure
The repository contains four main areas:
- `pb_public/`: Static UI files and client-side JavaScript.
- `pb_hooks/`: PocketBase hooks that control caching behavior.
- `FastAPI_services/`: Python FastAPI service and supporting modules.
- `Local_llm/`: Local embedding models and model catalogs.

```mermaid
graph TB
Browser["Browser"] --> PB["PocketBase :8090<br/>Static UI + Auth + Collections"]
Browser --> FA["FastAPI :8001<br/>Chat / Retrieve / Build"]
FA --> PB
FA --> OR["OpenRouter API<br/>Online Chat & Embeddings"]
FA --> LLAMA["llama-server<br/>Local GGUF Chat"]
FA --> ST["Sentence Transformers<br/>Local Embeddings"]
FA --> OCR["Tesseract OCR<br/>Image Text Extraction"]
```

**Diagram sources**
- [start_pocketbase_app.sh:138-183](file://start_pocketbase_app.sh#L138-L183)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [vector_store.py:36-107](file://FastAPI_services/src/vector_store.py#L36-L107)

**Section sources**
- [README.md:68-86](file://README.md#L68-L86)
- [start_pocketbase_app.sh:1-196](file://start_pocketbase_app.sh#L1-L196)

## Core Components
- PocketBase serves the static UI, handles user authentication, and persists chat sessions and knowledge-base metadata.
- FastAPI exposes endpoints for chat, retrieval, and knowledge-base build. It validates requests, manages sessions, performs RAG, and calls external LLM providers or local runtimes.
- OpenRouterClient provides online chat completions and embeddings through OpenRouter.
- LlamaRuntime manages the lifecycle of a local llama-server process for GGUF chat models.
- VectorStore ingests documents, chunks them, embeds them, and stores vectors in PocketBase.
- RAG loads candidate embeddings, embeds queries, computes cosine similarity, and returns ranked hits or context strings.
- ChatSession orchestrates conversation memory, retrieval, and LLM calls.

**Section sources**
- [pocketbase_client.py:1-11](file://FastAPI_services/src/pocketbase_client.py#L1-L11)
- [main.py:1-13](file://FastAPI_services/main.py#L1-L13)
- [openrouter_client.py:1-13](file://FastAPI_services/src/openrouter_client.py#L1-L13)
- [llama_runtime.py:1-13](file://FastAPI_services/src/llama_runtime.py#L1-L13)
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [chat_session.py:1-19](file://FastAPI_services/src/chat_session.py#L1-L19)

## Architecture Overview
The system follows a layered architecture:
- Presentation Layer: HTML/JS pages served by PocketBase. The browser authenticates via PocketBase and forwards the JWT to FastAPI for AI operations.
- Application Layer: FastAPI routes handle chat, retrieval, and knowledge-base build. They validate inputs, manage sessions, perform RAG, and call LLM backends.
- Data Persistence Layer: PocketBase collections store users, chat history, documents, and embeddings.
- External Integration Layer: OpenRouter API for online models/embeddings; local llama-server for GGUF chat; Tesseract OCR for images; Sentence Transformers for local embeddings.

```mermaid
graph TB
subgraph "Presentation Layer"
UI["HTML/JS Pages"]
Hooks["PocketBase Hooks<br/>no-cache.pb.js"]
end
subgraph "Application Layer"
Routes["FastAPI Routes<br/>/health, /chat, /retrieve, /build"]
Session["ChatSession"]
RAG["RAG Retriever"]
VS["VectorStore"]
ORC["OpenRouterClient"]
LR["LlamaRuntime"]
PBC["PocketBaseClient"]
end
subgraph "Data Persistence Layer"
PBDB["PocketBase DB<br/>users, chathistory,<br/>documents, embeddings"]
end
subgraph "External Integration Layer"
ORAPI["OpenRouter API"]
LLAMASRV["llama-server"]
STMOD["Sentence Transformers"]
TESS["Tesseract OCR"]
end
UI --> PBDB
UI --> Routes
Hooks --> UI
Routes --> Session
Session --> RAG
RAG --> PBC
RAG --> ORC
RAG --> STMOD
Session --> ORC
Session --> LR
LR --> LLAMASRV
VS --> PBC
PBC --> PBDB
ORC --> ORAPI
TESS --> VS
```

**Diagram sources**
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [vector_store.py:125-165](file://FastAPI_services/src/vector_store.py#L125-L165)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Detailed Component Analysis

### Frontend Presentation Layer
The frontend consists of static HTML pages and JavaScript modules. The login page authenticates users against PocketBase. The chat page manages sessions, streaming replies, RAG toggles, and image attachments. Shared API helpers forward authenticated requests to FastAPI and interact directly with PocketBase for session CRUD.

```mermaid
sequenceDiagram
participant User as "User"
participant Browser as "Browser"
participant PB as "PocketBase"
participant FA as "FastAPI"
participant OR as "OpenRouter"
participant LL as "llama-server"
User->>Browser : Open chat page
Browser->>PB : Load static UI
Browser->>PB : Login (JWT)
Browser->>FA : POST /v1/chat/completions (stream)
FA->>FA : Validate auth, build payload
alt Online model
FA->>OR : Stream chat deltas
OR-->>FA : Token stream
else Local model
FA->>LL : Generate via local GGUF
LL-->>FA : Token stream
end
FA-->>Browser : SSE token stream
Browser->>PB : Save messages (chathistory)
```

**Diagram sources**
- [index.html:1-77](file://pb_public/index.html#L1-L77)
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [api.js:103-131](file://pb_public/js/api.js#L103-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)

**Section sources**
- [index.html:1-77](file://pb_public/index.html#L1-L77)
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [chat.js:341-355](file://pb_public/js/chat.js#L341-L355)

### Application Layer: FastAPI Endpoints and Orchestration
FastAPI owns all LLM and RAG work. Endpoints include health checks, model listing, settings management, chat, retrieval, and knowledge-base build. Authentication is enforced by passing the PocketBase JWT from the browser. The lifespan hook syncs OpenRouter keys and stops the local llama-server on shutdown.

```mermaid
flowchart TD
Start([Request Received]) --> Validate["Validate Request & Auth"]
Validate --> Route{"Route Type?"}
Route --> |Chat| ChatFlow["Build Payload<br/>System Prompt + History"]
Route --> |Retrieve| RetrieveFlow["Embed Query<br/>Cosine Similarity"]
Route --> |Build| BuildFlow["Ingest Docs<br/>Chunk + Embed + Store"]
ChatFlow --> Provider{"Provider?"}
Provider --> |Online| CallOR["Call OpenRouter"]
Provider --> |Local| CallLLM["Start/Use llama-server"]
CallOR --> Persist["Save Assistant Reply"]
CallLLM --> Persist
RetrieveFlow --> ReturnHits["Return Ranked Hits"]
BuildFlow --> MarkProcessed["Mark Document Processed"]
Persist --> End([Response Sent])
ReturnHits --> End
MarkProcessed --> End
```

**Diagram sources**
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [main.py:1-13](file://FastAPI_services/main.py#L1-L13)
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)

### Data Persistence Layer: PocketBase Client
PocketBaseClient is the single point of interaction with PocketBase. It handles authentication, user registration, chat session CRUD, and knowledge-base document and embedding operations. It abstracts collection names and field mappings, isolating storage details from business logic.

```mermaid
classDiagram
class PocketBaseClient {
+login(email, password) dict
+authenticate_with_token(token) dict
+create_user(fullname, email, password, ...) dict
+get_user() dict
+logout() void
+save_message(user_id, session_id, role, message, session_name) dict
+load_chat_history(user_id, session_id) list
+list_sessions(user_id) list
+get_session_name(user_id, session_id) str
+delete_session(session_id) int
+clear_history(session_id) int
+create_document(user_id, company, topic, ...) dict
+mark_document_processed(document_id, processed) dict
+list_documents(user_id, company, topic) list
+save_embeddings(rows) int
+load_embeddings(company, topic, user_id) list
+list_embedding_metadata(company, topic) list
+delete_embeddings_for_document(document_id) int
}
```

**Diagram sources**
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [pocketbase_client.py:66-137](file://FastAPI_services/src/pocketbase_client.py#L66-L137)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)

**Section sources**
- [pocketbase_client.py:1-11](file://FastAPI_services/src/pocketbase_client.py#L1-L11)
- [pocketbase_client.py:43-61](file://FastAPI_services/src/pocketbase_client.py#L43-L61)
- [pocketbase_client.py:66-137](file://FastAPI_services/src/pocketbase_client.py#L66-L137)
- [pocketbase_client.py:236-448](file://FastAPI_services/src/pocketbase_client.py#L236-L448)
- [pocketbase_client.py:453-774](file://FastAPI_services/src/pocketbase_client.py#L453-L774)

### External Integration Layer: OpenRouter and Local Runtime
OpenRouterClient encapsulates chat completions and embeddings via OpenRouter. It supports both non-streaming and streaming responses. LlamaRuntime manages the lifecycle of a local llama-server process, starting or switching models on demand and ensuring process reachability.

```mermaid
classDiagram
class OpenRouterClient {
-_api_key string
-model string
-temperature float
-max_tokens int
-_timeout float
-embedding_model string
+generate(messages, sampling) string
+stream_deltas(messages, sampling) Iterator
+embed(texts) list
}
class LlamaRuntime {
-_manager LlamaServerManager
-_loaded_model Path
-_loaded_mmproj Path
-_base_config LlamaConfig
+ensure_model(model_path, mmproj_path) LlamaClient
+stop_runtime() void
}
```

**Diagram sources**
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

**Section sources**
- [openrouter_client.py:1-13](file://FastAPI_services/src/openrouter_client.py#L1-L13)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [openrouter_client.py:174-221](file://FastAPI_services/src/openrouter_client.py#L174-L221)
- [openrouter_client.py:223-281](file://FastAPI_services/src/openrouter_client.py#L223-L281)
- [llama_runtime.py:1-13](file://FastAPI_services/src/llama_runtime.py#L1-L13)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

### RAG Pipeline: Retrieval and Context Injection
RAG loads candidate embeddings scoped by company/topic/user, embeds the query using the correct provider/model, computes cosine similarity, and returns ranked hits or a concatenated context string. ChatSession uses this context to ground replies without altering stored history.

```mermaid
flowchart TD
Start([Query Input]) --> Load["Load Candidate Chunks"]
Load --> Check{"Chunks Loaded?"}
Check --> |No| Error["Raise RAGError"]
Check --> |Yes| Embed["Embed Query"]
Embed --> Score["Compute Cosine Similarity"]
Score --> Rank["Sort by Score"]
Rank --> TopK["Select Top-K Hits"]
TopK --> Context["Join Chunk Texts"]
Context --> Return([Return Context or Hits])
```

**Diagram sources**
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

**Section sources**
- [rag.py:1-13](file://FastAPI_services/src/rag.py#L1-L13)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Knowledge Base Ingestion: VectorStore
VectorStore ingests documents, extracts text, chunks content by tokens, embeds chunks in batches, and stores vectors in PocketBase. It supports multiple file formats and OCR for scanned PDFs and images. After successful embedding, it marks the document as processed.

```mermaid
flowchart TD
Start([Source Path]) --> Extract["Extract Text by Format"]
Extract --> Chunk["Token-Based Chunking"]
Chunk --> Embed["Batch Embedding"]
Embed --> Store["Persist Documents + Embeddings"]
Store --> Mark["Mark Document Processed"]
Mark --> Summary([Return Summary])
```

**Diagram sources**
- [vector_store.py:125-165](file://FastAPI_services/src/vector_store.py#L125-L165)
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [vector_store.py:1-16](file://FastAPI_services/src/vector_store.py#L1-L16)
- [vector_store.py:125-165](file://FastAPI_services/src/vector_store.py#L125-L165)
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Conversation Orchestration: ChatSession
ChatSession manages session lifecycle, conversation memory, and LLM calls. It integrates RAG by injecting retrieved context into the current turn's system message. It persists user and assistant messages and maintains an in-memory mirror for fast access.

```mermaid
classDiagram
class ChatSession {
-pb PocketBaseClient
-llm ChatLLM
-system_prompt string
-rag RAG
-rag_top_k int
-user_id string
-session_id string
-session_name string
-_history list
+start_new_session(user_id, session_name) string
+continue_session(user_id, session_id) list
+chat(user_input) string
+begin_turn(user_input) list
+finish_turn(answer) void
+get_history() list
+print_history() void
+clear_history() int
}
```

**Diagram sources**
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [chat_session.py:256-292](file://FastAPI_services/src/chat_session.py#L256-L292)

**Section sources**
- [chat_session.py:1-19](file://FastAPI_services/src/chat_session.py#L1-L19)
- [chat_session.py:44-76](file://FastAPI_services/src/chat_session.py#L44-L76)
- [chat_session.py:85-126](file://FastAPI_services/src/chat_session.py#L85-L126)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:177-216](file://FastAPI_services/src/chat_session.py#L177-L216)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [chat_session.py:256-292](file://FastAPI_services/src/chat_session.py#L256-L292)

## Dependency Analysis
The FastAPI service depends on several internal modules and external services. The dependency graph shows clear separation between orchestration, persistence, retrieval, and external integrations.

```mermaid
graph TB
Main["main.py"] --> ChatSession["chat_session.py"]
Main --> RAG["rag.py"]
Main --> VectorStore["vector_store.py"]
Main --> PocketBaseClient["pocketbase_client.py"]
Main --> OpenRouterClient["openrouter_client.py"]
Main --> LlamaRuntime["llama_runtime.py"]
ChatSession --> PocketBaseClient
ChatSession --> RAG
RAG --> PocketBaseClient
RAG --> OpenRouterClient
VectorStore --> PocketBaseClient
LlamaRuntime --> LlamaClient["llama_client.py"]
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [rag.py:20-26](file://FastAPI_services/src/rag.py#L20-L26)
- [vector_store.py:20-30](file://FastAPI_services/src/vector_store.py#L20-L30)
- [llama_runtime.py:10-12](file://FastAPI_services/src/llama_runtime.py#L10-L12)

**Section sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [chat_session.py:21-31](file://FastAPI_services/src/chat_session.py#L21-L31)
- [rag.py:20-26](file://FastAPI_services/src/rag.py#L20-L26)
- [vector_store.py:20-30](file://FastAPI_services/src/vector_store.py#L20-L30)
- [llama_runtime.py:10-12](file://FastAPI_services/src/llama_runtime.py#L10-L12)

## Performance Considerations
- No native vector index in PocketBase; similarity is computed in Python over pre-filtered candidates. Keep candidate sets small by scoping queries to company/topic/user.
- Streaming chat reduces perceived latency by delivering tokens incrementally.
- Local llama-server is managed per-process; switching models may restart the server. Use smaller GGUF models for CPU performance.
- Batching embeddings reduces API round-trips. Tune chunk size and overlap to balance retrieval quality and processing time.
- CORS is restricted to derived origins from POCKETBASE_URL to prevent unnecessary cross-origin overhead.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and their causes:
- Missing OPENROUTER_API_KEY: Online chat and embeddings require a configured key. Add it under Settings → Online models.
- Invalid or missing local model file: Ensure the GGUF file exists and is reachable.
- RAG retrieval failures: Verify embeddings exist for the selected company/topic and that API rules allow visibility.
- Tesseract not installed: Install tesseract-ocr and language packs for OCR support.
- CORS errors: Confirm POCKETBASE_URL and CORS_ORIGINS match the deployed origin.

**Section sources**
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:252-293](file://FastAPI_services/main.py#L252-L293)
- [rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)
- [vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Conclusion
DjamAI PocketBase App V1 implements a clean separation of concerns across presentation, application, persistence, and external integration layers. PocketBase handles authentication and data persistence, while FastAPI orchestrates chat, RAG, and knowledge-base operations. The system supports both online and local LLM backends, with robust error handling and configuration management. Scalability considerations include streaming responses, batching embeddings, and careful scoping of retrieval queries. Deployment options range from local development to reverse-proxy setups with explicit CORS configuration.

[No sources needed since this section summarizes without analyzing specific files]