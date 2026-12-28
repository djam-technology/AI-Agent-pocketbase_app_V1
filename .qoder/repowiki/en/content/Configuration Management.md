# Configuration Management

<cite>
**Referenced Files in This Document**
- [FastAPI_services/main.py](file://FastAPI_services/main.py)
- [FastAPI_services/src/env_load.py](file://FastAPI_services/src/env_load.py)
- [FastAPI_services/src/openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [FastAPI_services/src/openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [FastAPI_services/src/local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [FastAPI_services/src/local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [FastAPI_services/prompts.json](file://FastAPI_services/prompts.json)
- [Local_llm/models.json](file://Local_llm/models.json)
- [Local_llm/embedding_models.json](file://Local_llm/embedding_models.json)
- [pb_public/js/api.js](file://pb_public/js/api.js)
- [pb_public/js/settings.js](file://pb_public/js/settings.js)
- [start_pocketbase_app.sh](file://start_pocketbase_app.sh)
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
This document explains how configuration is managed across the DjamAI PocketBase App V1. It covers environment variables, prompt customization, local GGUF model registration, embedding provider configuration, and dynamic settings endpoints. It also documents validation rules, default values, security considerations, common scenarios, and troubleshooting steps.

The application uses:
- A `.env` file for secrets and runtime overrides.
- `prompts.json` for chat system prompts and image OCR instructions.
- `Local_llm/models.json` for local GGUF models and online-model visibility.
- `Local_llm/embedding_models.json` for local sentence-transformer embedding models.
- FastAPI settings endpoints for secure, authenticated updates to OpenRouter keys, model names, and local model catalogs.

## Project Structure
Configuration spans both the Python sidecar and static browser assets:

```mermaid
graph TB
Env[".env"] --> Main["FastAPI main.py"]
Prompts["prompts.json"] --> Main
ModelsJson["Local_llm/models.json"] --> Catalog["local_models_catalog.py"]
EmbeddingJson["Local_llm/embedding_models.json"] --> EmbedClient["local_embedding_client.py"]
SettingsUI["pb_public/js/settings.js"] --> ApiJs["pb_public/js/api.js"]
ApiJs --> Main
OpenRouterKeys["openrouter_keys.py"] --> Main
OpenRouterClient["openrouter_client.py"] --> Main
StartScript["start_pocketbase_app.sh"] --> Env
```

**Diagram sources**
- [FastAPI_services/main.py:62-120](file://FastAPI_services/main.py#L62-L120)
- [FastAPI_services/prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [FastAPI_services/src/local_models_catalog.py:23-44](file://FastAPI_services/src/local_models_catalog.py#L23-L44)
- [FastAPI_services/src/local_embedding_client.py:44-85](file://FastAPI_services/src/local_embedding_client.py#L44-L85)
- [pb_public/js/api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [pb_public/js/settings.js:1-52](file://pb_public/js/settings.js#L1-L52)
- [start_pocketbase_app.sh:17-28](file://start_pocketbase_app.sh#L17-L28)

**Section sources**
- [FastAPI_services/main.py:62-120](file://FastAPI_services/main.py#L62-L120)
- [FastAPI_services/src/env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [FastAPI_services/prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [Local_llm/models.json:1-27](file://Local_llm/models.json#L1-L27)
- [Local_llm/embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [pb_public/js/api.js:10-24](file://pb_public/js/api.js#L10-L24)
- [pb_public/js/settings.js:1-52](file://pb_public/js/settings.js#L1-L52)
- [start_pocketbase_app.sh:17-28](file://start_pocketbase_app.sh#L17-L28)

## Core Components
- Environment loading: The FastAPI service loads `.env` at startup so that secrets and runtime options are available as process environment variables.
- Prompts: Chat system prompts and image OCR instructions are loaded from `prompts.json`.
- Local models: `Local_llm/models.json` registers GGUF files and toggles visibility of online and local models.
- Embeddings: `Local_llm/embedding_models.json` lists local embedding models; defaults are applied when missing or invalid.
- Dynamic settings: Authenticated API endpoints update OpenRouter keys, selected models, and local model catalog entries.
- CORS configuration: Enhanced CORS system dynamically derives allowed origins from `POCKETBASE_URL` with support for custom `CORS_ORIGINS`.

**Section sources**
- [FastAPI_services/src/env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [FastAPI_services/main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [FastAPI_services/src/local_models_catalog.py:37-94](file://FastAPI_services/src/local_models_catalog.py#L37-L94)
- [FastAPI_services/src/local_embedding_client.py:52-85](file://FastAPI_services/src/local_embedding_client.py#L52-L85)
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Architecture Overview
Configuration flows from environment and JSON catalogs into runtime behavior through the FastAPI sidecar.

```mermaid
sequenceDiagram
participant Browser as "Browser UI"
participant SettingsJS as "settings.js"
participant ApiJS as "api.js"
participant FastAPI as "FastAPI main.py"
participant Keys as "openrouter_keys.py"
participant Catalog as "local_models_catalog.py"
participant Embed as "local_embedding_client.py"
Browser->>SettingsJS : User edits settings
SettingsJS->>ApiJS : Call settings endpoint
ApiJS->>FastAPI : HTTP request with Authorization
FastAPI->>Keys : Read/Write .env and openrouter_keys.json
FastAPI->>Catalog : Load/update Local_llm/models.json
FastAPI->>Embed : Load/update Local_llm/embedding_models.json
FastAPI-->>ApiJS : JSON response
ApiJS-->>SettingsJS : Update UI state
```

**Diagram sources**
- [pb_public/js/settings.js:205-275](file://pb_public/js/settings.js#L205-L275)
- [pb_public/js/api.js:382-499](file://pb_public/js/api.js#L382-L499)
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/src/openrouter_keys.py:62-115](file://FastAPI_services/src/openrouter_keys.py#L62-L115)
- [FastAPI_services/src/local_models_catalog.py:192-210](file://FastAPI_services/src/local_models_catalog.py#L192-L210)
- [FastAPI_services/src/local_embedding_client.py:95-147](file://FastAPI_services/src/local_embedding_client.py#L95-L147)

## Detailed Component Analysis

### Environment Variables and Secrets
- Startup loading: The service calls an env loader that reads `.env` from the app root. Missing files leave the process environment unchanged.
- Runtime variables used by the service include:
  - `OPENROUTER_API_KEY`: Active key written by the settings flow.
  - `OPENROUTER_MODEL`: Selected chat model id.
  - `OPENROUTER_EMBEDDING_MODEL`: Selected embedding model id.
  - `LOCAL_EMBEDDING_MODEL`: Optional override for the active local embedding model.
  - `POCKETBASE_URL`: Primary source for CORS origin derivation and PocketBase connection.
  - `CORS_ORIGINS`: Additional allowed origins beyond those derived from `POCKETBASE_URL`.
- Security enhancements:
  - API keys are never returned by list endpoints.
  - Keys are stored in a dedicated JSON file and synchronized into `.env` only for the active key.
  - Values written via settings are single-line and sanitized before being persisted.
  - CORS configuration eliminates wildcard origins and uses dynamic origin derivation for improved security.

Common environment variables and their roles:
- `OPENROUTER_API_KEY`: Secret used by the OpenRouter client.
- `OPENROUTER_MODEL`: Default chat model id if not set via settings.
- `OPENROUTER_EMBEDDING_MODEL`: Default embedding model id if not set via settings.
- `LOCAL_EMBEDDING_MODEL`: Optional override for local embeddings.
- `POCKETBASE_URL`: Primary origin used for CORS configuration and derived port matching.
- `CORS_ORIGINS`: Comma-separated list of additional allowed origins.

Enhanced CORS configuration system:
- Dynamic origin derivation: Allowed origins are automatically derived from `POCKETBASE_URL`, including both `127.0.0.1` and `localhost` variants.
- Port-specific matching: Uses regex patterns to match the exact port from `POCKETBASE_URL` rather than wildcards.
- Custom origins support: Additional origins can be specified via `CORS_ORIGINS` environment variable.
- Security improvement: Eliminates wildcard origins (`*`) and restricts access to specific, validated origins.

Validation and defaults:
- If `OPENROUTER_API_KEY` is missing when required, requests fail with a clear error.
- Model ids must contain a slash and no whitespace/newlines.
- Values written to `.env` are quoted and validated to be single-line strings.
- `POCKETBASE_URL` defaults to `http://127.0.0.1:8090` if not set.
- `CORS_ORIGINS` parsing handles empty values and duplicate origins gracefully.

Security considerations:
- Only the active key is written to `.env`; inactive keys remain only in the keys store.
- Key values are never exposed by public listing endpoints.
- Path traversal is prevented when resolving model and mmproj paths.
- CORS configuration uses explicit origin lists instead of wildcards for enhanced security.
- Origin validation prevents cross-site request forgery attacks.

**Section sources**
- [FastAPI_services/src/env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [FastAPI_services/main.py:119-184](file://FastAPI_services/main.py#L119-L184)
- [FastAPI_services/main.py:130-170](file://FastAPI_services/main.py#L130-L170)
- [FastAPI_services/main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [FastAPI_services/src/openrouter_keys.py:27-59](file://FastAPI_services/src/openrouter_keys.py#L27-L59)
- [FastAPI_services/src/openrouter_keys.py:62-115](file://FastAPI_services/src/openrouter_keys.py#L62-L115)
- [FastAPI_services/src/openrouter_keys.py:141-183](file://FastAPI_services/src/openrouter_keys.py#L141-L183)
- [FastAPI_services/src/openrouter_client.py:47-62](file://FastAPI_services/src/openrouter_client.py#L47-L62)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [start_pocketbase_app.sh:15-49](file://start_pocketbase_app.sh#L15-L49)

### Prompts Configuration
Prompts are loaded from `prompts.json` and used for:
- System prompt injected into every chat turn.
- Image OCR instructions appended when images are attached.

Structure:
- `chat_system_prompt`: Base assistant behavior.
- `image_ocr_prompt`: Rules for interpreting OCR text from images.

Validation and defaults:
- The file must be valid JSON and an object.
- If missing or malformed, requests return an internal server error.
- If a key is empty, fallbacks are used (for example, a generic helpful assistant message).

Usage:
- System prompt is passed into the chat session.
- OCR prompt is appended to user content when an image is present.

**Section sources**
- [FastAPI_services/prompts.json:1-6](file://FastAPI_services/prompts.json#L1-L6)
- [FastAPI_services/main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [FastAPI_services/main.py:1020-1037](file://FastAPI_services/main.py#L1020-L1037)

### Local GGUF Models
Local models are registered in `Local_llm/models.json`. Each entry includes:
- `id`: Unique identifier.
- `display_name`: Human-readable name shown in chat.
- `filename`: GGUF filename under `Local_llm/`.
- `enabled`: Whether the model appears in the chat picker.
- `mmproj_filename`: Optional projector GGUF for vision-capable models.

Behavior:
- Online models can be globally enabled or hidden.
- Only enabled local models appear in the chat picker.
- Vision capability is detected by checking whether the mmproj file exists.
- Filenames are sanitized and path-traversal protected.

Default catalog:
- If missing or corrupt, a default catalog with `online_enabled: true` and an empty local list is created.

Management endpoints:
- List current settings.
- Toggle online models.
- Add, rename, enable/disable, delete local models.
- Upload or remove mmproj projectors.

Security:
- Uploaded filenames are validated against a strict pattern.
- Resolved paths must remain under `Local_llm/`.
- Duplicate filenames and display names are rejected.

**Section sources**
- [Local_llm/models.json:1-27](file://Local_llm/models.json#L1-L27)
- [FastAPI_services/src/local_models_catalog.py:37-94](file://FastAPI_services/src/local_models_catalog.py#L37-L94)
- [FastAPI_services/src/local_models_catalog.py:110-148](file://FastAPI_services/src/local_models_catalog.py#L110-L148)
- [FastAPI_services/src/local_models_catalog.py:158-210](file://FastAPI_services/src/local_models_catalog.py#L158-L210)
- [FastAPI_services/src/local_models_catalog.py:212-389](file://FastAPI_services/src/local_models_catalog.py#L212-L389)
- [FastAPI_services/main.py:810-947](file://FastAPI_services/main.py#L810-L947)

### Embedding Providers
Embedding providers can be local or online:
- Local: Uses `Local_llm/embedding_models.json` and optionally downloads models on first use.
- Online: Uses OpenRouter's `/embeddings` endpoint with the configured embedding model id.

Embedding catalog structure:
- Array of objects with:
  - `id`: Hugging Face model id such as `intfloat/multilingual-e5-small`.
  - `label`: Display label.
  - `directory`: Directory under `Local_llm/` where the model is cached.
  - `enabled`: Whether the model is selectable.

Defaults:
- If the catalog is missing or invalid, default models are created.
- If no enabled model is found, the default multilingual E5 small is used.

Selection logic:
- `LOCAL_EMBEDDING_MODEL` can override the active local model.
- Otherwise, the first enabled model is chosen.
- For online mode, `OPENROUTER_EMBEDDING_MODEL` is used.

Validation:
- Model ids must contain a slash and no whitespace/newlines.
- Adding duplicates is rejected.
- Deleting removes the catalog entry and its cached directory when safe.

**Section sources**
- [Local_llm/embedding_models.json:1-15](file://Local_llm/embedding_models.json#L1-L15)
- [FastAPI_services/src/local_embedding_client.py:26-40](file://FastAPI_services/src/local_embedding_client.py#L26-L40)
- [FastAPI_services/src/local_embedding_client.py:52-85](file://FastAPI_services/src/local_embedding_client.py#L52-L85)
- [FastAPI_services/src/local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)
- [FastAPI_services/src/local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)
- [FastAPI_services/main.py:183-221](file://FastAPI_services/main.py#L183-L221)
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)

### Settings API Endpoints
Authenticated endpoints manage configuration dynamically:

OpenRouter keys:
- `GET /settings/openrouter`: Returns key id, name, and active flag.
- `POST /settings/openrouter`: Adds a named key and makes it active; writes to `.env`.
- `POST /settings/openrouter/{key_id}/active`: Toggles active flag.
- `DELETE /settings/openrouter/{key_id}`: Removes a key.

OpenRouter models:
- `GET /settings/openrouter/model`: Returns current chat and embedding model ids.
- `PUT /settings/openrouter/model`: Validates ids against OpenRouter and persists them to `.env`.

Local embedding models:
- `GET /settings/local-embedding`: Returns current model and catalog.
- `GET /settings/local-embedding/search?q=...`: Searches Hugging Face for sentence-transformer models.
- `POST /settings/local-embedding`: Adds a new local embedding model.
- `PATCH /settings/local-embedding`: Enables/disables a model.
- `DELETE /settings/local-embedding?model=...`: Deletes a model and its cache.

Local models:
- `GET /settings/models`: Returns online toggle and local model list.
- `PATCH /settings/models/online`: Enables/disables online models.
- `POST /settings/models/local`: Uploads a GGUF and registers it.
- `PATCH /settings/models/local/{model_id}`: Updates display name or enabled flag.
- `DELETE /settings/models/local/{model_id}`: Deletes a model and its GGUF.
- `POST /settings/models/local/{model_id}/mmproj`: Uploads a projector GGUF.
- `DELETE /settings/models/local/{model_id}/mmproj`: Removes projector reference.

Frontend integration:
- `pb_public/js/api.js` wraps these endpoints and attaches authentication headers.
- `pb_public/js/settings.js` renders forms, validates inputs, and reflects status messages.

**Section sources**
- [FastAPI_services/main.py:548-674](file://FastAPI_services/main.py#L548-L674)
- [FastAPI_services/main.py:677-780](file://FastAPI_services/main.py#L677-L780)
- [FastAPI_services/main.py:810-947](file://FastAPI_services/main.py#L810-L947)
- [pb_public/js/api.js:382-499](file://pb_public/js/api.js#L382-L499)
- [pb_public/js/settings.js:205-275](file://pb_public/js/settings.js#L205-L275)
- [pb_public/js/settings.js:403-585](file://pb_public/js/settings.js#L403-L585)
- [pb_public/js/settings.js:587-719](file://pb_public/js/settings.js#L587-L719)

### Configuration Validation, Defaults, and Security Summary
- Validation:
  - JSON catalogs are parsed defensively; corrupt data resets to defaults.
  - Model ids require a slash and no whitespace/newlines.
  - File uploads validate extensions and filenames.
  - Path resolution prevents traversal outside `Local_llm/`.
  - CORS origins are validated and deduplicated during configuration.
- Defaults:
  - `prompts.json` falls back to a generic system prompt if missing.
  - `models.json` defaults to online-enabled with an empty local list.
  - `embedding_models.json` defaults to two built-in models.
  - `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL`, and `LOCAL_EMBEDDING_MODEL` have sensible defaults.
  - `POCKETBASE_URL` defaults to `http://127.0.0.1:8090` for CORS configuration.
- Security:
  - API keys are never returned by list endpoints.
  - Only the active key is written to `.env`.
  - CORS configuration uses dynamic origin derivation from `POCKETBASE_URL` with explicit origin lists instead of wildcards.
  - All settings endpoints require authentication.
  - Enhanced CORS system eliminates wildcard origins and uses port-specific regex matching for improved security.

**Section sources**
- [FastAPI_services/main.py:107-116](file://FastAPI_services/main.py#L107-L116)
- [FastAPI_services/main.py:301-327](file://FastAPI_services/main.py#L301-L327)
- [FastAPI_services/src/local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)
- [FastAPI_services/src/local_embedding_client.py:52-85](file://FastAPI_services/src/local_embedding_client.py#L52-L85)
- [FastAPI_services/src/openrouter_keys.py:123-127](file://FastAPI_services/src/openrouter_keys.py#L123-L127)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Dependency Analysis
Configuration components depend on each other as follows:

```mermaid
graph LR
EnvLoad["env_load.py"] --> Main["main.py"]
Prompts["prompts.json"] --> Main
Keys["openrouter_keys.py"] --> Main
Catalog["local_models_catalog.py"] --> Main
Embed["local_embedding_client.py"] --> Main
OpenRouterClient["openrouter_client.py"] --> Main
ApiJs["api.js"] --> Main
SettingsJs["settings.js"] --> ApiJs
StartScript["start_pocketbase_app.sh"] --> EnvLoad
```

**Diagram sources**
- [FastAPI_services/src/env_load.py:1-20](file://FastAPI_services/src/env_load.py#L1-L20)
- [FastAPI_services/main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [pb_public/js/api.js:1-800](file://pb_public/js/api.js#L1-L800)
- [pb_public/js/settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [start_pocketbase_app.sh:17-28](file://start_pocketbase_app.sh#L17-L28)

**Section sources**
- [FastAPI_services/main.py:34-62](file://FastAPI_services/main.py#L34-L62)
- [FastAPI_services/src/openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [FastAPI_services/src/local_models_catalog.py:1-389](file://FastAPI_services/src/local_models_catalog.py#L1-L389)
- [FastAPI_services/src/local_embedding_client.py:1-215](file://FastAPI_services/src/local_embedding_client.py#L1-L215)
- [FastAPI_services/src/openrouter_client.py:1-282](file://FastAPI_services/src/openrouter_client.py#L1-L282)
- [pb_public/js/api.js:1-800](file://pb_public/js/api.js#L1-L800)
- [pb_public/js/settings.js:1-725](file://pb_public/js/settings.js#L1-L725)
- [start_pocketbase_app.sh:17-28](file://start_pocketbase_app.sh#L17-L28)

## Performance Considerations
- Prompt parsing occurs per request but is lightweight; keep prompts concise.
- Local embedding models are cached using an LRU cache to avoid repeated downloads and reloads.
- Online embeddings batch multiple texts per request to reduce round-trips.
- Avoid frequent toggling of online model visibility; changes persist to disk.
- Large GGUF uploads should be validated early to prevent unnecessary processing.
- CORS middleware initialization is optimized with pre-computed origin lists to minimize request overhead.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:

- Missing or invalid `.env`:
  - Ensure the service starts with a valid `.env` or allow defaults.
  - Check logs for warnings about missing files.

- OpenRouter key errors:
  - Activate a key in Settings; the active key is written to `.env`.
  - Validate that the key is a single line without newlines.
  - Confirm the selected model id exists on OpenRouter before saving.

- Local model not visible:
  - Ensure the model is enabled in Settings.
  - Verify the GGUF filename matches exactly and resides under `Local_llm/`.
  - Remove duplicate filenames or display names.

- Vision not working:
  - Attach an mmproj GGUF to the model.
  - Confirm the mmproj path resolves under `Local_llm/`.
  - Remove and re-upload if the file was moved.

- Embedding model errors:
  - Ensure the model id contains a slash and no whitespace.
  - Enable at least one local embedding model or configure `OPENROUTER_EMBEDDING_MODEL`.
  - Clear the model cache after deleting a model.

- CORS or connection failures:
  - Set `POCKETBASE_URL` correctly to enable automatic CORS origin derivation.
  - The system automatically adds both `127.0.0.1` and `localhost` variants of your `POCKETBASE_URL`.
  - Add explicit `CORS_ORIGINS` if serving from another host or port beyond the derived origins.
  - Verify the browser's AI service URL points to the running FastAPI sidecar.
  - Check that the port in `POCKETBASE_URL` matches the actual PocketBase port being used.
  - Note: Wildcard origins are no longer supported; all origins must be explicitly configured.

- Enhanced CORS configuration issues:
  - If CORS errors occur, verify `POCKETBASE_URL` is set correctly in your environment.
  - The system uses port-specific regex matching based on `POCKETBASE_URL` - ensure the port is correct.
  - For reverse proxy setups, add the proxy's origin to `CORS_ORIGINS` explicitly.
  - Check that origins don't have trailing slashes or protocol mismatches.

**Section sources**
- [FastAPI_services/main.py:119-184](file://FastAPI_services/main.py#L119-L184)
- [FastAPI_services/main.py:577-631](file://FastAPI_services/main.py#L577-L631)
- [FastAPI_services/src/local_models_catalog.py:110-148](file://FastAPI_services/src/local_models_catalog.py#L110-L148)
- [FastAPI_services/src/local_embedding_client.py:102-147](file://FastAPI_services/src/local_embedding_client.py#L102-L147)
- [FastAPI_services/src/openrouter_keys.py:141-183](file://FastAPI_services/src/openrouter_keys.py#L141-L183)
- [FastAPI_services/main.py:88-116](file://FastAPI_services/main.py#L88-L116)

## Conclusion
Configuration in DjamAI PocketBase App V1 is centralized around a small set of well-defined files and authenticated endpoints. Environment variables hold secrets and runtime overrides, while JSON catalogs define models and prompts. The enhanced CORS configuration system provides improved security through dynamic origin derivation from `POCKETBASE_URL` and elimination of wildcard origins. The settings API enforces validation, persistence, and security, ensuring that only authorized users can change behavior. Following the validation rules and troubleshooting steps above will help maintain a stable and secure configuration.

[No sources needed since this section summarizes without analyzing specific files]