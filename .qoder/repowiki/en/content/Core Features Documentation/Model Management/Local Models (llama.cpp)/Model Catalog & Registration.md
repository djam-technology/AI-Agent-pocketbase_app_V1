# Model Catalog & Registration

<cite>
**Referenced Files in This Document**
- [models.json](file://Local_llm/models.json)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [llama_config.py](file://FastAPI_services/src/llama/llama_config.py)
- [llama_runtime.py](file://FastAPI_services/src/llama_runtime.py)
- [llama_utils.py](file://FastAPI_services/src/llama/llama_utils.py)
- [main.py](file://FastAPI_services/main.py)
- [embedding_models.json](file://Local_llm/embedding_models.json)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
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
This document explains the local model catalog system that manages GGUF model registration, discovery, and switching for the application. It covers the structure of the models.json catalog, how models are added and validated, automatic discovery rules, versioning guidance, compatibility checks, and best practices for organizing model files. It also documents how the chat UI discovers available models, how online and local providers are toggled, and how vision-capable models are detected through mmproj projectors.

## Project Structure
The local model catalog is implemented as a small Python module that persists metadata to a JSON file under the Local_llm directory. The FastAPI service exposes endpoints that read and update this catalog, resolve GGUF paths safely, and start or switch a llama-server instance when a local model is selected.

```mermaid
graph TB
subgraph "App Root"
A["Local_llm/<br/>models.json"]
B["Local_llm/*.gguf"]
C["Local_llm/embedding_models.json"]
end
subgraph "FastAPI Service"
D["main.py<br/>Routes"]
E["local_models_catalog.py<br/>Catalog API"]
F["llama_runtime.py<br/>Process-wide manager"]
G["llama_config.py<br/>LlamaConfig"]
H["llama_utils.py<br/>Helpers"]
end
D --> E
D --> F
F --> G
G --> H
E --> A
E --> B
E --> C
```

**Diagram sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)

**Section sources**
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)

## Core Components
- models.json: The persistent catalog of local GGUF models and an online toggle.
- local_models_catalog.py: Functions to load, validate, add, update, and delete catalog entries; sanitize filenames; resolve GGUF and mmproj paths; and expose lists for the chat UI and settings page.
- llama_config.py: Configuration for the local llama-server binary, model path, timeouts, and validation of binaries and model files.
- llama_runtime.py: Process-wide lifecycle management for llama-server, including on-demand startup and switching between models and mmproj projectors.
- llama_utils.py: Helpers for reasoning-model detection and default token limits based on model names.
- main.py: FastAPI routes that expose model listing, settings, and chat request handling using the catalog and runtime.
- embedding_models.json and local_embedding_client.py: Separate catalog and client for sentence-transformer embedding models (not GGUF), included here for completeness.

Key responsibilities:
- Catalog persistence and validation with safe filename enforcement.
- Automatic discovery of enabled models and optional vision capability via mmproj.
- Safe resolution of GGUF and mmproj paths with traversal protection.
- Switching llama-server instances per model and projector.
- Compatibility hints for reasoning models and token defaults.

**Section sources**
- [models.json:1-27](file://Local_llm/models.json#L1-L27)
- [local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [llama_config.py:44-186](file://FastAPI_services/src/llama/llama_config.py#L44-L186)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

## Architecture Overview
The catalog is read by the FastAPI service to build the list of available models. When a user selects a local model, the service resolves the GGUF path, validates it, optionally resolves an mmproj projector, and ensures the llama-server process is running with the correct configuration. If the requested model differs from the currently loaded one, the server is restarted with the new model and projector.

```mermaid
sequenceDiagram
participant UI as "Chat UI"
participant API as "FastAPI /v1/models"
participant Catalog as "local_models_catalog.list_chat_models"
participant Runtime as "llama_runtime.ensure_model"
participant Config as "llama_config.LlamaConfig"
participant Server as "llama-server"
UI->>API : GET /v1/models
API->>Catalog : list_chat_models()
Catalog-->>API : [{id, provider, label, vision}]
API-->>UI : {object : "list", data : [...]}
UI->>API : POST /chat with provider="local", local_model_id
API->>Catalog : find_local_model(id)
Catalog-->>API : entry
API->>Catalog : resolve_model_file(filename)
Catalog-->>API : Path
API->>Runtime : ensure_model(Path, mmproj?)
Runtime->>Config : with_model_path(...).validate()
alt Need restart
Runtime->>Server : start(replace_existing=True)
else Already loaded
Runtime->>Server : keep running
end
Runtime-->>API : LlamaClient
API-->>UI : Chat response stream
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:144-186](file://FastAPI_services/src/llama/llama_config.py#L144-L186)

## Detailed Component Analysis

### models.json Structure
The catalog file contains:
- online_enabled: Boolean flag controlling whether the “Online Models” option appears in the chat picker.
- local_models: Array of model entries. Each entry includes:
  - id: Stable unique identifier used by the UI and API.
  - display_name: Human-readable name shown in the UI.
  - filename: Base name of the GGUF file stored under Local_llm/.
  - enabled: Whether the model is visible in the chat picker.
  - mmproj_filename: Optional base name of a projector GGUF (for vision models).

Validation and cleaning rules during load:
- Missing or malformed files trigger a reset to defaults.
- Non-dict items are skipped.
- Required fields id, display_name, and filename must be present and non-empty.
- enabled defaults to true if missing.
- mmproj_filename is preserved but not required.

Example entries can be found in the current catalog file.

**Section sources**
- [models.json:1-27](file://Local_llm/models.json#L1-L27)
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)

### Catalog Validation and Safety
- Filename sanitization enforces a strict pattern for GGUF basenames: only letters, digits, dots, dashes, underscores, and a .gguf extension.
- Path resolution prevents directory traversal outside Local_llm/.
- mmproj resolution allows subfolders under Local_llm/, but rejects absolute paths and parent-directory escapes. It also supports fuzzy matching by basename when multiple candidates exist.

These safeguards protect against unsafe filenames and path injection.

**Section sources**
- [local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)

### Adding a New Model
To register a new GGUF model:
- Place the GGUF file under Local_llm/ with a sanitized filename.
- Use the catalog’s add function to persist an entry with a generated id, display_name, filename, enabled=true, and empty mmproj_filename.
- The function checks for duplicate filenames and display names before writing.

For vision-capable models:
- Upload the projector GGUF separately and associate it with the model via set_local_mmproj.
- The function ensures the projector filename does not collide with any language model or other projector.
- On clear, the projector is deleted only if no other model references it and it lives directly under Local_llm/.

**Section sources**
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)
- [local_models_catalog.py:281-319](file://FastAPI_services/src/local_models_catalog.py#L281-L319)
- [local_models_catalog.py:322-355](file://FastAPI_services/src/local_models_catalog.py#L322-L355)

### Automatic Discovery and Visibility
- list_chat_models returns enabled local models plus an “Online Models” entry when online_enabled is true.
- For each local model, vision is detected by attempting to resolve and verify the mmproj file. If resolution fails or the file is missing, vision is false.
- get_settings_catalog returns full entries including disabled models and filenames for the Settings page.

**Section sources**
- [local_models_catalog.py:158-202](file://FastAPI_services/src/local_models_catalog.py#L158-L202)

### Model Switching and Version Management
- main.py resolves the GGUF path for the selected local model and validates its existence.
- llama_runtime.ensure_model starts or switches the llama-server process when:
  - No manager exists.
  - The model path changed.
  - The mmproj path changed.
  - The server is unreachable.
- It validates the server binary and model file before starting.
- LlamaConfig.from_env loads server binary path, host/port, timeouts, temperature, and max_tokens from environment variables or defaults.
- With_model_path creates a new config pointing at the selected GGUF and optional mmproj.

Versioning guidance:
- Keep stable ids across deployments.
- Change display_name or filename when replacing a model file.
- Avoid reusing filenames across different models to prevent accidental overwrites.

**Section sources**
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)

### Compatibility Checking
- Reasoning models (e.g., R1 or DeepSeek-style) are detected by substring matching on the model filename.
- Default max_tokens is chosen based on whether the model is a reasoning model.
- LlamaConfig.validate ensures the server binary exists, is not incomplete, and that the model and optional mmproj files exist when required.

**Section sources**
- [llama_utils.py:8-16](file://FastAPI_services/src/llama/llama_utils.py#L8-L16)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)

### Embedding Models Catalog (Separate System)
Although not part of the GGUF catalog, the embedding system uses a similar JSON-based approach:
- embedding_models.json stores id, label, directory, and enabled flags.
- local_embedding_client.py loads, adds, enables/disables, and deletes embedding models, caching them via lru_cache.
- The default model is intfloat/multilingual-e5-small.

**Section sources**
- [embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [local_embedding_client.py:52-147](file://FastAPI_services/src/local_embedding_client.py#L52-L147)

## Dependency Analysis
The following diagram shows how components depend on each other during model listing and chat execution.

```mermaid
graph LR
Main["main.py"] --> Catalog["local_models_catalog.py"]
Main --> Runtime["llama_runtime.py"]
Runtime --> Config["llama_config.py"]
Config --> Utils["llama_utils.py"]
Catalog --> FS["Local_llm/models.json"]
Catalog --> GGUF["Local_llm/*.gguf"]
Catalog --> MMProj["Local_llm/*mmproj*.gguf"]
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)

**Section sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [local_models_catalog.py:150-189](file://FastAPI_services/src/local_models_catalog.py#L150-L189)
- [llama_runtime.py:37-91](file://FastAPI_services/src/llama_runtime.py#L37-L91)
- [llama_config.py:92-186](file://FastAPI_services/src/llama/llama_config.py#L92-L186)

## Performance Considerations
- Smaller GGUF files (e.g., 0.5B–1.5B) load faster and use less memory, suitable for constrained environments.
- Larger models improve quality but increase startup time and memory usage.
- Vision models require an additional mmproj file; ensure it is present to enable image support.
- llama-runtime caches the process-wide manager and avoids unnecessary restarts when the same model and projector are requested again.
- Default max_tokens adapts to reasoning vs instruct models; adjust LLAMA_MAX_TOKENS if needed.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Corrupt or missing models.json: The loader resets to defaults and logs a warning. Re-add models via the catalog API or manually edit the file with valid entries.
- Invalid GGUF filename: Sanitization rejects unsafe characters or extensions. Rename the file to match the allowed pattern.
- Path escape errors: resolve_model_file and resolve_mmproj_file reject paths that escape Local_llm/. Move files into Local_llm/ or a permitted subfolder.
- Missing GGUF file: Chat requests validate the resolved path and return a 404 if absent. Ensure the file exists under Local_llm/.
- Missing mmproj: Vision is disabled for that model; upload the projector and associate it via set_local_mmproj.
- Incomplete llama-server binary: LlamaConfig.validate raises an error if the binary is too small or missing libllama-server-impl.so. Rebuild the server binary.
- Online models disabled: The chat route rejects provider=“online” when online_enabled is false. Enable it in Settings.

**Section sources**
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)
- [local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)
- [main.py:224-298](file://FastAPI_services/main.py#L224-L298)
- [llama_config.py:161-186](file://FastAPI_services/src/llama/llama_config.py#L161-L186)

## Conclusion
The local model catalog provides a safe, validated, and user-friendly way to manage GGUF models and optional vision projectors. It integrates tightly with the FastAPI service to discover models, enforce naming and path safety, and switch llama-server instances on demand. By following the guidelines for file organization, naming conventions, and metadata maintenance, teams can reliably add and operate multiple models with predictable behavior and performance.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Guidelines for Adding New Models
- Place GGUF files under Local_llm/ with a clean, lowercase-friendly name ending in .gguf.
- Use unique display names and filenames to avoid collisions.
- For vision models, upload the projector GGUF and associate it with the model.
- Keep ids stable across deployments; change display_name or filename when replacing a model.
- Validate the catalog after edits by reloading the Settings page or calling list endpoints.

**Section sources**
- [local_models_catalog.py:212-246](file://FastAPI_services/src/local_models_catalog.py#L212-L246)
- [local_models_catalog.py:281-319](file://FastAPI_services/src/local_models_catalog.py#L281-L319)

### Naming Conventions and File Organization
- Filenames must match the allowed pattern: alphanumeric, dots, dashes, underscores, and .gguf.
- Store all GGUF files under Local_llm/; mmproj files may live in subfolders but must remain within Local_llm/.
- Avoid absolute paths and parent-directory references in mmproj_filename.

**Section sources**
- [local_models_catalog.py:110-147](file://FastAPI_services/src/local_models_catalog.py#L110-L147)

### Example Catalog Entries
Current entries include Qwen 1.5B, Qwen 2.5-0.5B, and Tiny-llama 1.1b, each with id, display_name, filename, enabled=true, and empty mmproj_filename.

**Section sources**
- [models.json:1-27](file://Local_llm/models.json#L1-L27)