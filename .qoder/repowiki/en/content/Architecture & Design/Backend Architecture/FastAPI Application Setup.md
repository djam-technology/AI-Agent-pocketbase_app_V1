# FastAPI Application Setup

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [env_load.py](file://FastAPI_services/src/env_load.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [prompts.json](file://FastAPI_services/prompts.json)
- [requirements.txt](file://FastAPI_services/requirements.txt)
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
This document explains how the FastAPI application is initialized and configured, focusing on:
- App lifecycle management using async context managers
- Middleware configuration including CORS with dynamic origin detection from POCKETBASE_URL
- Environment variable loading
- Dependency injection for authentication context handling
- Lifespan events for OpenRouter key synchronization and local model runtime cleanup
- Error handling, logging setup, and security considerations
- The relationship between main.py routes and business logic classes

## Project Structure
The FastAPI service lives under FastAPI_services and depends on modules under src/. Key files include:
- main.py: FastAPI app definition, lifespan, middleware, routes, request/response models, and orchestration helpers
- deps.py: Authentication dependency that validates PocketBase JWTs and returns an AuthContext
- src/env_load.py: Loads .env into process environment
- src/openrouter_keys.py: Manages named OpenRouter keys and syncs active key to .env
- src/llama_runtime.py: Process-wide llama-server lifecycle manager for local models
- src/local_models_catalog.py: Catalog of local GGUF models and online model visibility
- src/chat_session.py: Conversation orchestration and memory management
- src/exceptions.py: Custom exception hierarchy
- prompts.json: System prompt and OCR instructions
- requirements.txt: Python dependencies

```mermaid
graph TB
subgraph "FastAPI Services"
A["main.py<br/>App, lifespan, CORS, routes"]
B["deps.py<br/>Auth dependency"]
C["src/env_load.py<br/>.env loader"]
D["src/openrouter_keys.py<br/>Key store + env sync"]
E["src/llama_runtime.py<br/>Local LLM runtime"]
F["src/local_models_catalog.py<br/>Models catalog"]
G["src/chat_session.py<br/>Chat session"]
H["src/exceptions.py<br/>Custom exceptions"]
I["prompts.json<br/>System prompts"]
end
A --> C
A --> D
A --> E
A --> F
A --> G
A --> H
A --> I
B --> H
B --> G
```

**Diagram sources**
- [main.py:60-116](file://FastAPI_services/main.py#L60-L116)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [exceptions.py:1-35](file://FastAPI_services/src/exceptions.py#L1-L35)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

**Section sources**
- [main.py:1-116](file://FastAPI_services/main.py#L1-L116)
- [requirements.txt:1-16](file://FastAPI_services/requirements.txt#L1-L16)

## Core Components
- FastAPI app initialization and lifespan:
  - The app is created with a lifespan that synchronizes the active OpenRouter key into .env at startup and stops the local llama-server on shutdown.
- CORS middleware:
  - Origins are derived from POCKETBASE_URL and extended with localhost variants and optional CORS_ORIGINS.
- Environment loading:
  - .env is loaded early via load_app_env; secrets can be written back to .env by settings endpoints.
- Authentication dependency:
  - get_auth_context extracts and validates the Bearer token, authenticates against PocketBase, and returns an AuthContext.
- Business logic integration:
  - Routes construct ChatSession, RAG, EmbeddingClient, and LLM clients based on request parameters and inject them into business logic classes.

**Section sources**
- [main.py:60-116](file://FastAPI_services/main.py#L60-L116)
- [main.py:119-196](file://FastAPI_services/main.py#L119-L196)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

## Architecture Overview
The FastAPI service acts as an AI sidecar for the PocketBase webapp. It owns chat, retrieval, and knowledge-base build workflows while delegating user/session persistence to PocketBase.

```mermaid
sequenceDiagram
participant Client as "Browser / Client"
participant FastAPI as "FastAPI (main.py)"
participant Deps as "deps.get_auth_context"
participant PB as "PocketBaseClient"
participant Session as "ChatSession"
participant LLM as "OpenRouterClient / LlamaClient"
participant RAG as "RAG"
participant Store as "VectorStore"
Client->>FastAPI : HTTP request (e.g., /v1/chat/completions)
FastAPI->>Deps : Depends(get_auth_context)
Deps->>PB : authenticate_with_token(token)
PB-->>Deps : user record
Deps-->>FastAPI : AuthContext(pb, user_id, user)
FastAPI->>LLM : _make_chat_llm(provider, local_model_id)
alt RAG enabled
FastAPI->>RAG : construct with embedding client factory
RAG->>Store : search(query, top_k)
Store-->>RAG : hits
RAG-->>FastAPI : context
end
FastAPI->>Session : begin_turn(user_input)
Session->>LLM : generate(payload) or stream_deltas(...)
LLM-->>Session : reply deltas / full text
Session->>PB : save_message(...)
Session-->>FastAPI : reply
FastAPI-->>Client : SSE stream or JSON response
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)

## Detailed Component Analysis

### App Lifecycle and Configuration
- Async context manager lifespan:
  - On startup: sync_active_key_to_env writes the active OpenRouter API key into .env.
  - On shutdown: stop_runtime ensures the managed llama-server is stopped.
- Logging:
  - Basic logging is configured at INFO level with timestamps and module names.
- CORS:
  - Allowed origins are computed from POCKETBASE_URL, plus localhost variants and optional CORS_ORIGINS.
  - allow_origin_regex restricts to the same port as POCKETBASE_URL to avoid wildcard exposure.
- Environment variables:
  - load_app_env loads .env from the app root; missing file leaves environment unchanged.
  - Settings endpoints write OPENROUTER_MODEL, OPENROUTER_EMBEDDING_MODEL, and OPENROUTER_API_KEY into .env safely.

```mermaid
flowchart TD
Start(["Process start"]) --> LoadEnv["load_app_env(app_root)"]
LoadEnv --> InitApp["Create FastAPI(app, lifespan=lifespan)"]
InitApp --> CORS["Add CORSMiddleware with dynamic origins"]
CORS --> SyncKeys["lifespan: sync_active_key_to_env()"]
SyncKeys --> Ready(["Server ready"])
Ready --> Shutdown["lifespan exit"]
Shutdown --> StopRuntime["stop_runtime()"]
```

**Diagram sources**
- [main.py:60-116](file://FastAPI_services/main.py#L60-L116)
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)
- [openrouter_keys.py:118-121](file://FastAPI_services/src/openrouter_keys.py#L118-L121)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

**Section sources**
- [main.py:60-116](file://FastAPI_services/main.py#L60-L116)
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [env_load.py:15-20](file://FastAPI_services/src/env_load.py#L15-L20)

### Authentication Dependency Injection
- get_auth_context:
  - Extracts Authorization header, validates Bearer format, constructs PocketBaseClient with POCKETBASE_URL, authenticates with token, and returns AuthContext containing pb, user_id, and user dict.
- Security:
  - Missing or malformed Authorization header yields 401.
  - Invalid tokens raise AuthenticationError which is mapped to 401.

```mermaid
classDiagram
class AuthContext {
+pb : PocketBaseClient
+user_id : str
+user : dict
}
class deps_get_auth_context {
+get_auth_context(authorization) AuthContext
}
class PocketBaseClient {
+authenticate_with_token(token) dict
}
deps_get_auth_context --> AuthContext : "returns"
deps_get_auth_context --> PocketBaseClient : "creates"
```

**Diagram sources**
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)

### OpenRouter Keys Synchronization
- Key storage:
  - Named keys are stored in openrouter_keys.json; only id, name, and active flag are exposed publicly.
- Active key sync:
  - sync_active_key_to_env rewrites OPENROUTER_API_KEY in .env from the currently active key.
- Validation:
  - When saving models, the service checks the model list on OpenRouter using the active key before persisting model ids.

```mermaid
sequenceDiagram
participant Main as "main.lifespan"
participant Keys as "openrouter_keys"
participant Env as ".env"
Main->>Keys : sync_active_key_to_env()
Keys->>Keys : _load()
Keys->>Keys : _apply_env(items)
Keys->>Env : write OPENROUTER_API_KEY
Env-->>Keys : updated
Keys-->>Main : done
```

**Diagram sources**
- [main.py:71-86](file://FastAPI_services/main.py#L71-L86)
- [openrouter_keys.py:118-121](file://FastAPI_services/src/openrouter_keys.py#L118-L121)
- [openrouter_keys.py:104-116](file://FastAPI_services/src/openrouter_keys.py#L104-L116)

**Section sources**
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)

### Local Model Runtime Cleanup
- ensure_model:
  - Starts or switches llama-server to the requested model path and optional mmproj.
  - Restarts if the process is down, model changes, or mmproj changes.
- stop_runtime:
  - Called during lifespan exit to stop the managed llama-server and reset state.

```mermaid
flowchart TD
Call(["ensure_model(model_path, mmproj_path)"]) --> Validate["Validate paths"]
Validate --> CheckManager{"Manager exists and reachable?"}
CheckManager --> |No| StartNew["Start new LlamaServerManager"]
CheckManager --> |Yes| UpdateConfig["Update config"]
StartNew --> ReturnClient["Return LlamaClient"]
UpdateConfig --> ReturnClient
ReturnClient --> End(["Done"])
```

**Diagram sources**
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_runtime.py:94-107](file://FastAPI_services/src/llama_runtime.py#L94-L107)

**Section sources**
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)

### Chat Flow and Business Logic Integration
- Route v1/chat/completions:
  - Validates inputs, optionally performs OCR on images, constructs ChatSession and RAG when enabled, streams SSE responses, and persists turns.
- Route /chat:
  - Non-streaming chat using ChatSession.chat.
- Route /retrieve:
  - Builds RAG and returns retrieved context and hits.
- Route /build:
  - Builds vector store entries from uploaded documents and stores metadata.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Route as "stream_chat_completions"
participant Factory as "_make_chat_llm/_make_embedding_client"
participant Session as "ChatSession"
participant LLM as "LLM Client"
participant PB as "PocketBaseClient"
Client->>Route : POST /v1/chat/completions
Route->>Factory : provider, local_model_id
alt RAG enabled
Route->>Session : construct with RAG
else No RAG
Route->>Session : construct without RAG
end
Route->>Session : begin_turn(user_text_or_image)
Session->>LLM : generate or stream_deltas
LLM-->>Session : deltas/full reply
Session->>PB : save_message(user/assistant)
Session-->>Route : reply parts
Route-->>Client : SSE events
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [chat_session.py:131-216](file://FastAPI_services/src/chat_session.py#L131-L216)

**Section sources**
- [main.py:950-1284](file://FastAPI_services/main.py#L950-L1284)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)

### Models Catalog and Settings
- List and manage local models:
  - Upload GGUF files, set mmproj, toggle enabled, delete models.
- Online models:
  - Toggle visibility and validate model ids against OpenRouter API.
- Persistence:
  - Catalog saved atomically to Local_llm/models.json.

```mermaid
flowchart TD
Upload["POST /settings/models/local"] --> SaveFile["Write GGUF to Local_llm/"]
SaveFile --> Catalog["Append entry to models.json"]
Catalog --> Response["Return LocalModelSettings"]
```

**Diagram sources**
- [main.py:835-861](file://FastAPI_services/main.py#L835-L861)
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [main.py:810-947](file://FastAPI_services/main.py#L810-L947)

## Dependency Analysis
- main.py depends on:
  - deps.get_auth_context for authentication
  - src.openrouter_keys for key management
  - src.llama_runtime for local model lifecycle
  - src.local_models_catalog for model catalog operations
  - src.chat_session for conversation orchestration
  - src.exceptions for custom error types
  - src.env_load for .env loading
- deps.py depends on:
  - src.pocketbase_client for authentication
  - src.exceptions for AuthenticationError
- Business logic classes are constructed inside route handlers and passed to ChatSession/RAG/VectorStore as needed.

```mermaid
graph LR
main["main.py"] --> deps["deps.py"]
main --> openrouter_keys["src/openrouter_keys.py"]
main --> llama_runtime["src/llama_runtime.py"]
main --> catalog["src/local_models_catalog.py"]
main --> chat_session["src/chat_session.py"]
main --> exceptions["src/exceptions.py"]
main --> env_load["src/env_load.py"]
deps --> pocketbase["src/pocketbase_client.py"]
deps --> exceptions
```

**Diagram sources**
- [main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [deps.py:1-13](file://FastAPI_services/deps.py#L1-L13)

**Section sources**
- [main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [deps.py:1-13](file://FastAPI_services/deps.py#L1-L13)

## Performance Considerations
- Streaming responses:
  - /v1/chat/completions uses Server-Sent Events to reduce latency and improve UX.
- Local model runtime:
  - ensure_model avoids unnecessary restarts by checking manager reachability and model/mmproj identity.
- File uploads:
  - Temporary directories are used for processing large documents; files are closed in finally blocks.
- CORS:
  - Narrow allow_origin_regex prevents broad wildcard exposure and reduces overhead.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Missing OPENROUTER_API_KEY:
  - Ensure an active key is set via Settings → Online models; sync happens at startup.
- Invalid Authorization header:
  - Send Bearer <pocketbase_token>; check POCKETBASE_URL and token validity.
- Local model not found:
  - Verify GGUF filename and presence in Local_llm/; ensure model is enabled in catalog.
- RAG retrieval failures:
  - Check embedding provider/model consistency and network access to Hugging Face/OpenRouter.
- CORS issues:
  - Confirm POCKETBASE_URL matches the browser origin; add CORS_ORIGINS if behind a reverse proxy.

**Section sources**
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [main.py:1086-1153](file://FastAPI_services/main.py#L1086-L1153)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)

## Conclusion
The FastAPI application is structured around a clear separation of concerns:
- main.py orchestrates requests, lifecycle, middleware, and business logic composition
- deps.py centralizes authentication and exposes AuthContext
- src modules encapsulate domain logic (keys, runtime, catalog, sessions, exceptions)
- Lifespan events ensure secure key synchronization and clean resource teardown
- Robust error handling and logging provide operational clarity

[No sources needed since this section summarizes without analyzing specific files]