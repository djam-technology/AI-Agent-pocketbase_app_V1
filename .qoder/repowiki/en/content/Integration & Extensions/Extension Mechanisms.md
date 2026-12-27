# Extension Mechanisms

<cite>
**Referenced Files in This Document**
- [prompts.json](file://FastAPI_services/prompts.json)
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [models.json](file://Local_llm/models.json)
- [embedding_models.json](file://Local_llm/embedding_models.json)
- [no-cache.pb.js](file://pb_hooks/no-cache.pb.js)
- [README.md (pb_hooks)](file://pb_hooks/README.md)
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
This document explains how to extend the DjamAI PocketBase App V1 without changing core code paths. It covers:
- Prompt customization via prompts.json to alter system behavior at runtime.
- Dynamic model registration through the models catalog system for adding new AI models on demand.
- Middleware development capabilities for adding custom processing layers to the FastAPI application.
- PocketBase hooks implementation for server-side customizations and data validation.
- Practical examples, configuration patterns, and deployment considerations for custom extensions.

## Project Structure
The extension mechanisms span three areas:
- FastAPI sidecar service for AI features (chat, RAG, embeddings).
- Local model catalogs under Local_llm for GGUF chat models and embedding models.
- PocketBase JS hooks for server-side behaviors such as caching control.

```mermaid
graph TB
subgraph "FastAPI Service"
A["main.py<br/>Routes & Middleware"]
B["deps.py<br/>Auth Dependency"]
C["src/local_models_catalog.py<br/>Chat Models Catalog"]
D["src/local_embedding_client.py<br/>Embeddings Catalog"]
E["src/llama_runtime.py<br/>Local Llama Server Lifecycle"]
F["prompts.json<br/>Prompt Customization"]
end
subgraph "Local Model Stores"
G["Local_llm/models.json<br/>GGUF Chat Models"]
H["Local_llm/embedding_models.json<br/>Embedding Models"]
end
subgraph "PocketBase Hooks"
I["pb_hooks/no-cache.pb.js<br/>Cache-Control Hook"]
end
A --> C
A --> D
A --> E
A --> F
C --> G
D --> H
I -.->|"Static responses"| A
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [local_models_catalog.py:1-34](file://FastAPI_services/src/local_models_catalog.py#L1-L34)
- [local_embedding_client.py:44-86](file://FastAPI_services/src/local_embedding_client.py#L44-L86)
- [llama_runtime.py:1-34](file://FastAPI_services/src/llama_runtime.py#L1-L34)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

**Section sources**
- [main.py:1-120](file://FastAPI_services/main.py#L1-L120)
- [local_models_catalog.py:1-34](file://FastAPI_services/src/local_models_catalog.py#L1-L34)
- [local_embedding_client.py:1-86](file://FastAPI_services/src/local_embedding_client.py#L1-L86)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

## Core Components
- Prompt customization system: prompts.json defines system-level instructions used by chat and image OCR flows. The FastAPI app reads this file at request time to apply updated prompts without restarts.
- Dynamic model registration: local_models_catalog.py manages a JSON-backed catalog of GGUF chat models and their optional vision projectors. The catalog is exposed via settings endpoints and drives runtime model selection.
- Embedding model registry: local_embedding_client.py maintains a list of sentence-transformer models with enable/disable flags and lazy loading from Local_llm directories.
- Middleware layering: main.py registers CORS middleware and demonstrates how additional middlewares can be added to process requests before they reach routes.
- PocketBase hooks: pb_hooks/no-cache.pb.js shows how to inject server-side logic into PocketBase’s router pipeline using routerUse to modify response headers.

**Section sources**
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [local_models_catalog.py:47-108](file://FastAPI_services/src/local_models_catalog.py#L47-L108)
- [local_embedding_client.py:52-131](file://FastAPI_services/src/local_embedding_client.py#L52-L131)
- [main.py:107-116](file://FastAPI_services/main.py#L107-L116)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

## Architecture Overview
The extension architecture integrates prompt-driven behavior, dynamic model catalogs, and hook-based server customizations.

```mermaid
sequenceDiagram
participant UI as "Web UI"
participant PB as "PocketBase"
participant API as "FastAPI /v1/models"
participant Cat as "local_models_catalog"
participant FS as "Local_llm/models.json"
participant RT as "llama_runtime"
participant LLM as "llama-server"
UI->>PB : "Open chat page"
PB-->>UI : "Serve static assets"
UI->>API : "GET /v1/models"
API->>Cat : "list_chat_models()"
Cat->>FS : "load_catalog()"
FS-->>Cat : "catalog JSON"
Cat-->>API : "models list"
API-->>UI : "models payload"
UI->>API : "POST /chat {provider=local, local_model_id}"
API->>Cat : "find_local_model(id)"
Cat-->>API : "entry + filename"
API->>RT : "ensure_model(path, mmproj?)"
RT->>LLM : "start or switch model"
LLM-->>RT : "ready"
RT-->>API : "client"
API-->>UI : "streamed completion"
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Detailed Component Analysis

### Prompt Customization System (prompts.json)
Purpose:
- Modify system behavior for chat and image OCR without code changes.
- Apply updates immediately; no restart required because prompts are read per request.

Key behaviors:
- The FastAPI app loads prompts.json and exposes helper functions to retrieve the chat system prompt and image OCR prompt.
- If keys are missing, sensible defaults are applied.

Extension pattern:
- Edit prompts.json to change tone, constraints, formatting rules, or domain-specific guidance.
- Use distinct keys for different flows (e.g., chat_system_prompt, image_ocr_prompt).

Operational notes:
- Keep values as single-line strings where appropriate; multi-line content is supported but must remain valid JSON.
- Validate JSON structure; invalid files result in HTTP 500 errors when reading prompts.

```mermaid
flowchart TD
Start(["Request arrives"]) --> ReadPrompts["Read prompts.json"]
ReadPrompts --> Valid{"Valid JSON object?"}
Valid --> |No| Error500["HTTP 500: Could not read prompts.json"]
Valid --> |Yes| ExtractKeys["Extract 'chat_system_prompt' and 'image_ocr_prompt'"]
ExtractKeys --> Defaults{"Keys present?"}
Defaults --> |No| UseDefaults["Apply default prompts"]
Defaults --> |Yes| UseCustom["Use custom prompts"]
UseDefaults --> End(["Proceed with generation"])
UseCustom --> End
Error500 --> End
```

**Diagram sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

**Section sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)

### Dynamic Model Registration (Models Catalog)
Purpose:
- Add, update, enable/disable, and delete local GGUF chat models at runtime.
- Manage optional vision projectors (mmproj) for multimodal support.
- Expose a unified model list to the UI and OpenAI-shaped endpoints.

Key components:
- Catalog storage: Local_llm/models.json holds online_enabled flag and an array of local model entries.
- Catalog operations: load/save, sanitize filenames, resolve paths safely, add/update/delete models, set/clear mmproj.
- Runtime integration: ensure_model starts or switches llama-server to the selected GGUF and projector.

Extension workflow:
- Upload a GGUF file via the settings endpoint to register a new local model.
- Optionally attach an mmproj GGUF to enable vision capabilities.
- Toggle enabled state to include/exclude models from the chat picker.

```mermaid
classDiagram
class LocalModelsCatalog {
+load_catalog() dict
+save_catalog(data) void
+sanitize_gguf_filename(name) str
+resolve_model_file(filename) Path
+resolve_mmproj_file(filename) Path
+find_local_model(model_id) dict
+list_chat_models() list
+get_settings_catalog() dict
+set_online_enabled(enabled) dict
+add_local_model(display_name, filename, file_bytes) dict
+update_local_model(model_id, display_name?, enabled?) dict
+set_local_mmproj(model_id, filename, file_bytes) dict
+clear_local_mmproj(model_id) dict
+delete_local_model(model_id) void
}
class LlamaRuntime {
+ensure_model(model_path, mmproj_path?) LlamaClient
+stop_runtime() void
}
LocalModelsCatalog --> LlamaRuntime : "provides paths"
```

**Diagram sources**
- [local_models_catalog.py:47-108](file://FastAPI_services/src/local_models_catalog.py#L47-L108)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)
- [local_models_catalog.py:249-278](file://FastAPI_services/src/local_models_catalog.py#L249-L278)
- [local_models_catalog.py:281-319](file://FastAPI_services/src/local_models_catalog.py#L281-L319)
- [local_models_catalog.py:322-355](file://FastAPI_services/src/local_models_catalog.py#L322-L355)
- [local_models_catalog.py:358-389](file://FastAPI_services/src/local_models_catalog.py#L358-L389)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [llama_runtime.py:1-107](file://FastAPI_services/src/llama_runtime.py#L1-L107)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

### Embedding Model Registry (Local Embeddings)
Purpose:
- Register and manage local sentence-transformer embedding models.
- Enable/disable models and lazily download/load them from Local_llm directories.

Key behaviors:
- Catalog stored in Local_llm/embedding_models.json.
- Functions to add, enable/disable, and delete embedding models.
- LocalEmbeddingClient provides embed() using cached SentenceTransformer instances.

Extension workflow:
- Add a Hugging Face model id via the settings endpoint.
- On first use, the model is downloaded and saved under Local_llm/<directory>.
- Disable or remove models as needed.

```mermaid
flowchart TD
Start(["Add embedding model"]) --> ValidateId["Validate HF model id format"]
ValidateId --> Exists{"Already exists?"}
Exists --> |Yes| ErrorDup["Raise ValueError: already exists"]
Exists --> |No| Append["Append entry to catalog"]
Append --> Save["Save embedding_models.json"]
Save --> ReturnList["Return public models list"]
ReturnList --> End(["Done"])
ErrorDup --> End
```

**Diagram sources**
- [local_embedding_client.py:102-118](file://FastAPI_services/src/local_embedding_client.py#L102-L118)
- [local_embedding_client.py:121-147](file://FastAPI_services/src/local_embedding_client.py#L121-L147)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)

**Section sources**
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)

### Middleware Development (FastAPI)
Purpose:
- Add cross-cutting processing layers (CORS, logging, auth, rate limiting) around route handlers.

Current setup:
- CORS middleware configured with origins derived from POCKETBASE_URL and optional CORS_ORIGINS environment variable.
- Authentication dependency validates PocketBase JWT tokens and binds user context to requests.

Extension pattern:
- Register additional middlewares via app.add_middleware(...) to implement custom processing (e.g., request ID injection, structured logging, security headers).
- Use dependencies like get_auth_context to enforce authentication and extract user info for downstream logic.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant MW as "CORSMiddleware"
participant Dep as "get_auth_context"
participant Route as "Route Handler"
Client->>MW : "HTTP Request"
MW-->>Client : "CORS headers"
MW->>Dep : "Forward request"
Dep->>Dep : "Validate Bearer token"
Dep-->>Route : "AuthContext(pb, user_id, user)"
Route-->>Client : "Response"
```

**Diagram sources**
- [main.py:107-116](file://FastAPI_services/main.py#L107-L116)
- [deps.py:39-61](file://FastAPI_services/deps.py#L39-L61)

**Section sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)

### PocketBase Hooks Implementation
Purpose:
- Inject server-side logic into PocketBase’s routing pipeline for customizations such as header manipulation, access control, or data validation.

Example:
- no-cache.pb.js uses routerUse to set Cache-Control: no-store for non-API/admin routes, ensuring browsers revalidate static assets.

Extension pattern:
- Place JavaScript hooks in pb_hooks directory.
- Use routerUse to intercept requests/responses and mutate behavior.
- Reference types.d.ts for type hints and editor support.

```mermaid
flowchart TD
Req(["Incoming request"]) --> CheckPath["Check path prefix"]
CheckPath --> IsApiOrAdmin{"Starts with /api/ or /_/ ?"}
IsApiOrAdmin --> |Yes| Next["Call e.next() unchanged"]
IsApiOrAdmin --> |No| SetHeader["Set Cache-Control: no-store"]
SetHeader --> Next
Next --> Res(["Send response"])
```

**Diagram sources**
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

**Section sources**
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)
- [README.md (pb_hooks):1-22](file://pb_hooks/README.md#L1-L22)

## Dependency Analysis
High-level relationships among extension components:

```mermaid
graph LR
Prompts["prompts.json"] --> Main["main.py"]
Main --> ModelsAPI["/v1/models, /models"]
Main --> SettingsAPI["/settings/*"]
ModelsAPI --> Catalog["local_models_catalog.py"]
SettingsAPI --> Catalog
SettingsAPI --> Embeddings["local_embedding_client.py"]
Catalog --> ModelsJSON["Local_llm/models.json"]
Embeddings --> EmbedJSON["Local_llm/embedding_models.json"]
Main --> Runtime["llama_runtime.py"]
Runtime --> LlamaServer["llama-server"]
PBHooks["pb_hooks/*.pb.js"] --> PB["PocketBase Router"]
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [local_embedding_client.py:95-118](file://FastAPI_services/src/local_embedding_client.py#L95-L118)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

**Section sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [local_embedding_client.py:95-118](file://FastAPI_services/src/local_embedding_client.py#L95-L118)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

## Performance Considerations
- Prompt loading: Reading prompts.json per request is lightweight; avoid large payloads and keep JSON minimal.
- Model switching: ensure_model restarts llama-server only when necessary (model or projector changed, or server unreachable). Frequent switching may incur startup latency.
- Embedding models: First-use downloads and saves models locally; subsequent calls are fast due to caching.
- Middleware overhead: Each middleware adds processing time; keep custom middlewares efficient and scoped.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Invalid prompts.json: Results in HTTP 500 when reading prompts. Ensure valid JSON object and correct keys.
- Missing OPENROUTER_API_KEY: Online provider requires a key; configure via Settings → Online models.
- Local model not found or disabled: Verify catalog entries and enabled flags; confirm GGUF file presence.
- mmproj missing: Vision features will be disabled if projector file is absent; upload or clear mmproj accordingly.
- CORS errors: Confirm POCKETBASE_URL and CORS_ORIGINS match your frontend origin and port.
- Stale frontend cache: The no-cache hook sets Cache-Control: no-store for non-API routes; verify hook is loaded.

**Section sources**
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [main.py:173-180](file://FastAPI_services/main.py#L173-L180)
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)
- [local_models_catalog.py:281-319](file://FastAPI_services/src/local_models_catalog.py#L281-L319)
- [main.py:107-116](file://FastAPI_services/main.py#L107-L116)
- [no-cache.pb.js:1-14](file://pb_hooks/no-cache.pb.js#L1-L14)

## Conclusion
DjamAI PocketBase App V1 offers robust extension points:
- Customize behavior instantly via prompts.json.
- Dynamically register and manage local chat and embedding models through JSON-backed catalogs.
- Extend request/response processing with FastAPI middlewares and dependencies.
- Implement server-side customizations with PocketBase JS hooks.

These mechanisms allow you to tailor the application to specific needs without modifying core logic, while maintaining clear separation between configuration, models, and server-side behaviors.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Examples and Configuration Patterns

- Prompt customization example:
  - Update chat_system_prompt to enforce concise answers and strict formatting.
  - Adjust image_ocr_prompt to instruct the model to preserve identifiers and avoid calculations unless requested.

- Adding a new local chat model:
  - Upload a GGUF file via the settings endpoint to register it.
  - Optionally attach an mmproj GGUF to enable vision.
  - Toggle enabled state to include it in the chat picker.

- Managing embedding models:
  - Add a Hugging Face sentence-transformer model id.
  - On first use, the model is downloaded and saved under Local_llm/<directory>.
  - Disable or remove models as needed.

- Developing FastAPI middleware:
  - Register a custom middleware to add request IDs or structured logging.
  - Use get_auth_context to enforce authentication and pass user context downstream.

- Writing PocketBase hooks:
  - Use routerUse to modify headers or enforce policies.
  - Example: disable caching for static assets to prevent stale frontend execution.

- Deployment considerations:
  - Ensure Local_llm directories exist and are writable for model uploads and downloads.
  - Configure POCKETBASE_URL and CORS_ORIGINS appropriately for reverse proxies.
  - Monitor llama-server lifecycle logs during model switches.
  - Validate prompts.json after edits to avoid runtime errors.

[No sources needed since this section provides general guidance]