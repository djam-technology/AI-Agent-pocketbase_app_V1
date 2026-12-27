# Dynamic Model Switching

<cite>
**Referenced Files in This Document**
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
- [prompts.json](file://FastAPI_services/prompts.json)
- [models.json](file://Local_llm/models.json)
- [embedding_models.json](file://Local_llm/embedding_models.json)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [llama_client.py](file://FastAPI_services/src/llama/llama_client.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [main.py](file://FastAPI_services/main.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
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
This document explains how the application switches between online and local models at runtime, while keeping the chat interface unchanged. It covers:
- The ChatLLM protocol that unifies different model providers behind a single interface
- The local model catalog for registering GGUF models and vision projectors
- How chat sessions select and use models based on conversation context
- Prompt templates for chat and image OCR
- Vision support via mmproj files
- Embedding selection for RAG operations
- Fallback behavior when primary models are unavailable
- Programmatic switching patterns and configuration-based routing
- Performance considerations across model types

## Project Structure
The dynamic model switching spans several modules:
- FastAPI routes orchestrate provider selection and session creation
- A catalog manages local GGUF models and visibility flags
- Two LLM clients implement the same ChatLLM protocol (OpenRouter and llama-server)
- An embedding layer supports both online and local embeddings
- RAG uses the selected embedding client to ground answers
- Prompts define system instructions and OCR guidance

```mermaid
graph TB
Client["Client App"] --> API["FastAPI Routes<br/>main.py"]
API --> Catalog["Local Models Catalog<br/>local_models_catalog.py"]
API --> Session["ChatSession<br/>chat_session.py"]
Session --> ChatLLM["ChatLLM Protocol"]
ChatLLM --> OpenRouter["OpenRouterClient<br/>openrouter_client.py"]
ChatLLM --> Llama["LlamaClient<br/>llama_client.py"]
API --> Runtime["Llama Runtime Manager<br/>llama_runtime.py"]
Session --> RAG["RAG Retriever<br/>rag.py"]
RAG --> Embedding["Embedding Layer<br/>local_embedding_client.py / openrouter_client.embed()"]
API --> Prompts["Prompt Templates<br/>prompts.json"]
API --> VectorStore["Vector Store Ingestion<br/>vector_store.py"]
```

**Diagram sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [chat_session.py:1-293](file://FastAPI_services/src/chat_session.py#L1-L293)
- [openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [llama_client.py:1-176](file://FastAPI_services/src/llama/llama_client.py#L1-L176)
- [local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [rag.py:1-230](file://FastAPI_services/src/rag.py#L1-L230)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)

## Core Components
- ChatLLM protocol: A minimal interface with generate(messages) used by both OpenRouterClient and LlamaClient so ChatSession can switch providers without changes.
- Local model catalog: Persists available GGUF models, their enabled state, and optional mmproj filenames; exposes lists for UI and settings.
- Chat session: Manages conversation history, persists messages, builds system content (with optional RAG grounding), and calls the injected ChatLLM.
- Prompt templates: JSON file holding chat system prompt and image OCR instructions.
- Embedding layer: Supports online embeddings via OpenRouter and local embeddings via sentence-transformers, with a catalog and factory selection.
- RAG retriever: Loads chunks from storage, embeds queries using the correct embedding client, ranks by cosine similarity, and returns context strings.
- Llama runtime manager: Ensures a process-wide llama-server is running with the requested GGUF and optional mmproj, restarting as needed.

**Section sources**
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)

## Architecture Overview
At runtime, the FastAPI routes decide which provider to use based on request parameters and settings. For local models, the runtime manager starts or reuses a llama-server instance with the specified GGUF and optional mmproj. For online models, requests go through OpenRouter. ChatSession remains provider-agnostic, calling ChatLLM.generate or stream_deltas. RAG selects an embedding client based on stored chunk metadata and configured provider/model.

```mermaid
sequenceDiagram
participant C as "Client"
participant M as "FastAPI main.py"
participant S as "ChatSession"
participant P as "Provider Selection"
participant O as "OpenRouterClient"
participant L as "LlamaRuntime/LlamaClient"
participant R as "RAG"
participant E as "Embedding Client"
C->>M : POST /v1/chat/completions {provider, local_model_id, rag, ...}
M->>P : _make_chat_llm(provider, local_model_id)
alt provider == "online"
P-->>M : OpenRouterClient
else provider == "local"
P->>L : ensure_model(gguf, mmproj)
L-->>P : LlamaClient
end
M->>S : Create ChatSession(llm=selected_provider)
opt RAG enabled
M->>R : RAG(embedding_client_factory=_make_embedding_client)
R->>E : embed(query)
E-->>R : vector
R-->>S : context string
end
S->>S : begin_turn(user_input)
S->>O : generate(payload) or stream_deltas(payload)
O-->>S : reply text
S->>S : finish_turn(reply)
S-->>M : reply
M-->>C : SSE deltas or final reply
```

**Diagram sources**
- [main.py:950-1083](file://FastAPI_services/main.py#L950-L1083)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

## Detailed Component Analysis

### ChatLLM Protocol and Provider Implementations
The ChatLLM protocol defines a minimal interface for generating replies from a list of messages. Both OpenRouterClient and LlamaClient implement this interface, enabling seamless switching.

```mermaid
classDiagram
class ChatLLM {
<<protocol>>
+generate(messages) str
}
class OpenRouterClient {
-_api_key str
-model str
-temperature float
-max_tokens int
-_timeout float
-embedding_model str
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+embed(texts) list[list[float]]
}
class LlamaClient {
-base_url str
-temperature float
-max_tokens int
-_timeout float
+generate(messages, **sampling) str
+stream_deltas(messages, **sampling) Iterator[str]
+chat_completion(messages, **sampling) dict
}
ChatLLM <|.. OpenRouterClient : "implements"
ChatLLM <|.. LlamaClient : "implements"
```

**Diagram sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

**Section sources**
- [chat_session.py:37-42](file://FastAPI_services/src/chat_session.py#L37-L42)
- [openrouter_client.py:65-172](file://FastAPI_services/src/openrouter_client.py#L65-L172)
- [llama_client.py:24-123](file://FastAPI_services/src/llama/llama_client.py#L24-L123)

### Local Models Catalog
The catalog persists local GGUF models and their visibility. It also tracks optional mmproj filenames for vision-capable models. Functions include loading/saving, sanitizing filenames, resolving paths safely, listing visible models, and managing mmproj attachments.

Key behaviors:
- Online models toggle via online_enabled flag
- Only enabled local models appear in chat picker
- Vision detection checks if mmproj exists
- Safe path resolution prevents directory traversal

```mermaid
flowchart TD
Start(["Catalog Load"]) --> EnsureDir["Ensure Local_llm dir"]
EnsureDir --> ReadJSON["Read models.json"]
ReadJSON --> Valid{"Valid JSON?"}
Valid --> |No| ResetDefault["Reset to defaults and save"]
Valid --> |Yes| CleanItems["Clean and validate items"]
CleanItems --> ListModels["list_chat_models()"]
ListModels --> CheckOnline{"online_enabled?"}
CheckOnline --> |Yes| AddOnline["Add 'online' entry"]
CheckOnline --> |No| SkipOnline["Skip online entry"]
AddOnline --> IterateLocal["Iterate local_models"]
SkipOnline --> IterateLocal
IterateLocal --> EnabledCheck{"enabled?"}
EnabledCheck --> |No| NextItem["Skip item"]
EnabledCheck --> |Yes| VisionCheck["Resolve mmproj and detect vision"]
VisionCheck --> AppendModel["Append model info"]
AppendModel --> NextItem
NextItem --> End(["Return models"])
```

**Diagram sources**
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

### Chat Session Integration and Context-Aware Selection
ChatSession orchestrates persistence, message building, and LLM calls. When RAG is enabled, it injects retrieved context into the current turn’s system message without altering stored history. It raises explicit errors if no active session exists or retrieval fails.

```mermaid
sequenceDiagram
participant S as "ChatSession"
participant PB as "PocketBaseClient"
participant R as "RAG"
participant L as "ChatLLM"
S->>PB : save_message(user, session, "user", input)
S->>S : _build_system_content(input)
alt RAG enabled
S->>R : retrieve_context(input, k)
R-->>S : context string
else No RAG
S-->>S : base system_prompt
end
S->>L : generate([system, history..., user])
L-->>S : assistant reply
S->>PB : save_message(user, session, "assistant", reply)
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:215-229](file://FastAPI_services/src/rag.py#L215-L229)

**Section sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)

### Prompt Templates
Prompts are loaded from prompts.json and used to build system messages. The chat system prompt guides general behavior, while the image OCR prompt instructs the model to interpret extracted text strictly.

Usage:
- System prompt is applied per turn
- Image OCR prompt is appended when images are present
- Missing keys fall back to safe defaults

**Section sources**
- [prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [main.py:301-327](file://FastAPI_services/main.py#L301-L327)

### Vision Model Support
Vision capability is detected by checking whether an mmproj file exists for a local model. If present, the model is marked as vision-capable in the catalog list. During chat, images are OCR’d and included alongside text; sampling parameters are adjusted for OCR tasks.

Key points:
- mmproj filename stored per model entry
- resolve_mmproj_file validates and locates projector
- Vision flag set in list_chat_models
- OCR text appended to user message when images are attached

**Section sources**
- [local_models_catalog.py:131-147](file://FastAPI_services/src/local_models_catalog.py#L131-L147)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [main.py:973-1037](file://FastAPI_services/main.py#L973-L1037)
- [vector_store.py:36-107](file://FastAPI_services/src/vector_store.py#L36-L107)

### Embedding Model Selection for RAG
RAG determines the embedding provider and model from stored chunk metadata. It prefers the configured online client if provider matches, otherwise uses the provided factory to create a matching client (local or online). If no client is configured, it raises an error rather than silently degrading.

```mermaid
flowchart TD
Start(["RAG.search(query)"]) --> LoadChunks["Load chunks from PocketBase"]
LoadChunks --> ConfigCheck{"All chunks same config?"}
ConfigCheck --> |No| ErrorMix["Raise RAGError: mixed configs"]
ConfigCheck --> |Yes| GetConfig["Extract provider, model"]
GetConfig --> SelectClient{"Provider == 'online' and client available?"}
SelectClient --> |Yes| UseOnline["Use OpenRouterClient.embed()"]
SelectClient --> |No| FactoryCall["Call embedding_client_factory(provider, model)"]
FactoryCall --> LocalOrOnline{"provider == 'local'?"}
LocalOrOnline --> |Yes| LocalClient["LocalEmbeddingClient(model_id)"]
LocalOrOnline --> |No| OnlineClient["OpenRouterClient(embedding_model)"]
UseOnline --> EmbedQuery["embed(query)"]
LocalClient --> EmbedQuery
OnlineClient --> EmbedQuery
EmbedQuery --> Rank["Cosine similarity ranking"]
Rank --> ReturnHits["Return top_k hits"]
```

**Diagram sources**
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)

**Section sources**
- [rag.py:139-229](file://FastAPI_services/src/rag.py#L139-L229)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)

### Fallback Mechanisms
- Online disabled: Requests specifying provider "online" return a 400 error if online models are disabled in settings.
- Missing local GGUF: Returns 404 if the GGUF file is not found.
- Missing mmproj: Logs a warning and proceeds without vision; model still usable for text.
- RAG retrieval failure: Raises RAGError instead of returning ungrounded answers.
- Mixed embedding configs: Raises RAGError to prevent inconsistent similarity computation.

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:168-182](file://FastAPI_services/src/rag.py#L168-L182)

### Programmatic Model Switching Examples
- Switch provider per request: Include provider ("online" or "local") and local_model_id when provider is "local".
- Configuration-based routing: Set OPENROUTER_MODEL and OPENROUTER_EMBEDDING_MODEL environment variables; update via settings endpoints.
- Programmatic selection: Call _make_chat_llm(provider, local_model_id) to obtain a ChatLLM instance; construct ChatSession with that instance.

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [main.py:187-221](file://FastAPI_services/main.py#L187-L221)

## Dependency Analysis
The following diagram shows key dependencies among components involved in dynamic model switching.

```mermaid
graph TB
Main["main.py"] --> Catalog["local_models_catalog.py"]
Main --> Session["chat_session.py"]
Main --> Runtime["llama_runtime.py"]
Main --> Prompts["prompts.json"]
Session --> ChatLLM["ChatLLM Protocol"]
ChatLLM --> OpenRouter["openrouter_client.py"]
ChatLLM --> Llama["llama_client.py"]
Session --> RAG["rag.py"]
RAG --> Embedding["local_embedding_client.py"]
RAG --> OpenRouterEmbed["openrouter_client.embed()"]
Main --> VectorStore["vector_store.py"]
```

**Diagram sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [chat_session.py:37-76](file://FastAPI_services/src/chat_session.py#L37-L76)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [rag.py:35-229](file://FastAPI_services/src/rag.py#L35-L229)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)

## Performance Considerations
- Local models: llama-server startup cost is amortized by process-wide reuse; switching GGUF/mmproj triggers restart only when necessary.
- Streaming: Both OpenRouterClient and LlamaClient support streaming deltas for faster perceived latency.
- Embeddings: Batch embedding reduces round-trips; local embeddings cache models via lru_cache to avoid repeated downloads.
- RAG: Cosine similarity computed in-memory; keep top_k small to limit scoring overhead.
- OCR: Tesseract preprocessing scales image size and enhances contrast; large images may increase processing time.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Online models disabled: Ensure online_enabled is true in settings before selecting provider "online".
- Missing GGUF: Verify the GGUF file exists under Local_llm and the catalog entry is enabled.
- Missing mmproj: Attach an mmproj file via settings; absence disables vision but does not break text chat.
- RAG retrieval failures: Confirm knowledge base has chunks and embedding provider/model consistency; check PocketBase rules for visibility.
- Mixed embedding configs: Rebuild knowledge bases using a single embedding provider/model.

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:168-182](file://FastAPI_services/src/rag.py#L168-L182)

## Conclusion
The application achieves robust dynamic model switching through a clean ChatLLM protocol, a persistent local model catalog, and configurable embedding selection. ChatSession remains provider-agnostic, while FastAPI routes handle provider decisions and runtime management. Vision support is integrated via mmproj detection and OCR, and RAG ensures grounded answers with strict fallback behavior. This design enables seamless switching between online and local models without code changes, supporting both programmatic and configuration-based routing strategies.

[No sources needed since this section summarizes without analyzing specific files]