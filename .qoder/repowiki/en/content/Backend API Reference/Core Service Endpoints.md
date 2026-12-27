# Core Service Endpoints

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [local_models_catalog.py](file://FastAPI_services/src/local_models_catalog.py)
- [models.json](file://Local_llm/models.json)
- [embedding_models.json](file://Local_llm/embedding_models.json)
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
This document provides comprehensive API documentation for the core service endpoints used by the AI sidecar FastAPI application:
- `/health` for liveness and readiness checks
- `/v1/models` for OpenAI-compatible model catalog listing
- `/models` for internal model catalog listing

It explains authentication, response schemas, parameter validation, error handling, monitoring integration patterns, client usage guidance, and operational best practices for discovery, load balancing, and health monitoring.

## Project Structure
The relevant implementation is centered in the FastAPI application entry point and supporting dependency and catalog modules:
- `FastAPI_services/main.py` defines routes, request/response models, and business logic
- `FastAPI_services/deps.py` implements PocketBase JWT-based authentication
- `FastAPI_services/src/local_models_catalog.py` manages local GGUF model metadata and visibility
- `Local_llm/models.json` stores online toggle and local model entries
- `Local_llm/embedding_models.json` stores available local embedding models

```mermaid
graph TB
Client["Client"] --> Gateway["Reverse Proxy / Load Balancer"]
Gateway --> FastAPI["FastAPI App<br/>/health<br/>/v1/models<br/>/models"]
FastAPI --> Catalog["Local Models Catalog<br/>models.json"]
FastAPI --> Auth["PocketBase Auth<br/>JWT Validation"]
FastAPI --> LlamaRuntime["Llama Runtime"]
FastAPI --> Embedding["Embedding Clients"]
```

**Diagram sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)

**Section sources**
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [deps.py:15-60](file://FastAPI_services/deps.py#L15-L60)
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)

## Core Components
- Health endpoint: returns a minimal JSON object indicating service liveness.
- OpenAI-compatible models endpoint: returns a list shaped like OpenAI’s `/v1/models`.
- Internal models endpoint: returns an internal schema with provider, label, and vision flags.
- Authentication: all protected endpoints require a PocketBase JWT via the `Authorization: Bearer <token>` header.
- Model catalog source: both endpoints read from the same catalog; differences are purely in response shape.

Key responsibilities:
- Route handlers define request validation and response serialization.
- Dependency injection validates tokens against PocketBase.
- Catalog module filters enabled models and computes vision capability based on mmproj presence.

**Section sources**
- [main.py:512-545](file://FastAPI_services/main.py#L512-L545)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

## Architecture Overview
The endpoints follow a simple request lifecycle:
1. The client sends a request to the FastAPI app behind a reverse proxy or load balancer.
2. For `/v1/models` and `/models`, the auth dependency validates the PocketBase JWT.
3. The handler reads the model catalog and formats the response according to the endpoint contract.
4. Errors are raised as HTTP exceptions with appropriate status codes.

```mermaid
sequenceDiagram
participant C as "Client"
participant LB as "Load Balancer"
participant F as "FastAPI App"
participant A as "Auth Dependency"
participant P as "PocketBase"
participant M as "Models Catalog"
C->>LB : GET /v1/models (Bearer token)
LB->>F : Forward request
F->>A : get_auth_context()
A->>P : authenticate_with_token(token)
P-->>A : user record
A-->>F : AuthContext
F->>M : list_chat_models()
M-->>F : filtered model items
F-->>C : OpenAI-shaped JSON
```

**Diagram sources**
- [main.py:517-536](file://FastAPI_services/main.py#L517-L536)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

## Detailed Component Analysis

### Health Endpoint
- Method and path: `GET /health`
- Purpose: Liveness probe for orchestrators and load balancers.
- Authentication: Not required.
- Response format:
  - Success: `{"ok": true}`
- Error handling: No explicit errors; if the process is alive, it responds.

Operational notes:
- Use this endpoint for Kubernetes liveness probes and basic uptime checks.
- For readiness, consider adding dependency checks (e.g., catalog file readability, environment variables).

**Section sources**
- [main.py:512-514](file://FastAPI_services/main.py#L512-L514)

### OpenAI-Compatible Models Endpoint
- Method and path: `GET /v1/models`
- Authentication: Required (`Authorization: Bearer <pocketbase_token>`).
- Purpose: Provide an OpenAI-compatible model list for clients that expect OpenAI shapes.
- Request parameters: None.
- Response schema:
  - Top-level fields:
    - `object`: string, always `"list"`
    - `data`: array of model objects
      - Each item includes:
        - `id`: string
        - `object`: string, always `"model"`
        - `owned_by`: string, either `"online"` or `"local"`
        - `name`: string, human-readable label
        - `vision`: boolean, true when an mmproj projector file exists for the local model
- Data source: Reads enabled models from the local catalog. Online models appear only when enabled. Vision is computed per local model.

Use cases:
- Compatible with OpenAI SDKs and UIs expecting OpenAI model listing.
- Useful for generic chat frontends that assume OpenAI naming conventions.

Validation and errors:
- Missing or invalid bearer token results in `401 Unauthorized`.
- If the catalog cannot be loaded, an internal server error may occur.

```mermaid
flowchart TD
Start(["GET /v1/models"]) --> Auth["Validate Authorization header"]
Auth --> |Valid| ReadCatalog["Read enabled models"]
Auth --> |Invalid| Err401["Return 401 Unauthorized"]
ReadCatalog --> BuildOpenAI["Build OpenAI-shaped data array"]
BuildOpenAI --> ReturnList["Return { object: 'list', data: [...] }"]
Err401 --> End(["Done"])
ReturnList --> End
```

**Diagram sources**
- [main.py:517-536](file://FastAPI_services/main.py#L517-L536)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

**Section sources**
- [main.py:517-536](file://FastAPI_services/main.py#L517-L536)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

### Internal Models Endpoint
- Method and path: `GET /models`
- Authentication: Required (`Authorization: Bearer <pocketbase_token>`).
- Purpose: Provide an internal model list optimized for the application’s own UI and services.
- Request parameters: None.
- Response schema:
  - `models`: array of objects with:
    - `id`: string
    - `provider`: `"online"` or `"local"`
    - `label`: string
    - `vision`: boolean
- Data source: Same catalog as `/v1/models`; differs only in response shape.

Use cases:
- Preferred by the webapp and internal integrations.
- Easier to extend with additional fields without breaking external compatibility.

Validation and errors:
- Missing or invalid bearer token results in `401 Unauthorized`.

```mermaid
flowchart TD
Start(["GET /models"]) --> Auth["Validate Authorization header"]
Auth --> |Valid| ReadCatalog["Read enabled models"]
Auth --> |Invalid| Err401["Return 401 Unauthorized"]
ReadCatalog --> BuildInternal["Build internal models array"]
BuildInternal --> ReturnInternal["Return { models: [...] }"]
Err401 --> End(["Done"])
ReturnInternal --> End
```

**Diagram sources**
- [main.py:539-545](file://FastAPI_services/main.py#L539-L545)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

**Section sources**
- [main.py:539-545](file://FastAPI_services/main.py#L539-L545)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)

### Authentication Requirements
- All protected endpoints require a valid PocketBase JWT.
- Header format: `Authorization: Bearer <pocketbase_token>`
- On missing or malformed header, the dependency raises `401 Unauthorized`.
- On invalid token, PocketBase authentication failure is surfaced as `401 Unauthorized`.

Implementation highlights:
- Token extraction validates scheme and presence.
- PocketBase client authenticates the token and returns user context.
- User id must be present; otherwise, `401 Unauthorized`.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)

### Parameter Validation and Error Handling
- Both `/v1/models` and `/models` accept no query parameters.
- Authentication is mandatory; missing or invalid tokens return `401`.
- Catalog loading errors can surface as `500 Internal Server Error`.
- The application uses FastAPI’s `HTTPException` for consistent error responses.

Error mapping examples:
- Missing `Authorization` header → `401`
- Invalid bearer token → `401`
- Catalog I/O or parse issues → `500`

**Section sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)

### Rate Limiting Considerations
- No built-in rate limiting is implemented in these endpoints.
- Recommended approaches:
  - Enforce rate limits at the reverse proxy or ingress layer (for example, Nginx, Traefik, or cloud load balancer policies).
  - Use application-level middleware if fine-grained control is needed.
  - Monitor request rates and adjust thresholds based on observed traffic.

[No sources needed since this section provides general guidance]

### Monitoring Integration Patterns
- Liveness:
  - Probe `/health` periodically.
  - Treat non-2xx responses as unhealthy.
- Readiness:
  - Extend `/health` to include dependency checks such as catalog file availability and environment configuration.
- Metrics:
  - Expose metrics endpoint at the gateway or application level.
  - Track latency, error rates, and upstream failures.
- Logging:
  - Ensure structured logs include request IDs and endpoint paths.
  - Log authentication failures and catalog errors.

[No sources needed since this section provides general guidance]

### Client Implementation Examples
- OpenAI-compatible clients:
  - Call `GET /v1/models` with `Authorization: Bearer <token>`.
  - Parse `data[].id` for model selection.
- Internal clients:
  - Call `GET /models` with `Authorization: Bearer <token>`.
  - Use `models[].id` and `models[].provider` for routing decisions.
- Example flow:
  - Fetch model list once at startup and cache briefly.
  - Retry with exponential backoff on transient errors.
  - Respect `vision` flag to enable image-aware prompts for supported local models.

[No sources needed since this section provides general guidance]

### Service Discovery, Load Balancing, and Health Monitoring Best Practices
- Service discovery:
  - Register the FastAPI service with your service registry.
  - Use stable hostnames and ports; avoid direct IP exposure.
- Load balancing:
  - Place a reverse proxy in front of multiple replicas.
  - Enable sticky sessions only if stateful behavior is required; prefer stateless design.
- Health monitoring:
  - Use `/health` for liveness.
  - Add readiness checks for dependencies (catalog, environment, external APIs).
  - Alert on sustained 5xx errors and high latency.

[No sources needed since this section provides general guidance]

## Dependency Analysis
The endpoints depend on:
- Authentication dependency for JWT validation
- Local models catalog for model metadata
- Environment configuration for runtime settings

```mermaid
graph LR
V1["GET /v1/models"] --> AuthD["get_auth_context"]
V1 --> Cat["list_chat_models"]
M["GET /models"] --> AuthD
M --> Cat
AuthD --> PB["PocketBase Client"]
Cat --> JSON["models.json"]
```

**Diagram sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

**Section sources**
- [main.py:517-545](file://FastAPI_services/main.py#L517-L545)
- [deps.py:39-60](file://FastAPI_services/deps.py#L39-L60)
- [local_models_catalog.py:158-189](file://FastAPI_services/src/local_models_catalog.py#L158-L189)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

## Performance Considerations
- Keep model list responses small and cached where possible.
- Avoid heavy operations in `/health`; keep it lightweight.
- Offload rate limiting and TLS termination to the gateway.
- Monitor catalog I/O performance and ensure atomic writes to prevent partial reads.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 401 Unauthorized:
  - Verify `Authorization: Bearer <token>` is present and valid.
  - Confirm PocketBase URL and token expiry.
- 500 Internal Server Error:
  - Check catalog file integrity and permissions.
  - Validate environment variables and file paths.
- Unexpected empty model lists:
  - Ensure online models are enabled and local models are marked enabled.
  - Confirm mmproj files exist for vision-enabled models.

Diagnostic steps:
- Inspect logs for authentication and catalog errors.
- Validate `.env` and `models.json` contents.
- Test endpoints directly with curl or Postman using a valid token.

**Section sources**
- [deps.py:24-60](file://FastAPI_services/deps.py#L24-L60)
- [local_models_catalog.py:47-94](file://FastAPI_services/src/local_models_catalog.py#L47-L94)
- [models.json:1-27](file://Local_llm/models.json#L1-L27)

## Conclusion
The core service exposes a minimal health check and two model catalog endpoints tailored for different consumers:
- `/health` for liveness
- `/v1/models` for OpenAI-compatible clients
- `/models` for internal use

Authentication is enforced via PocketBase JWTs. Responses are derived from a local catalog that supports online toggles and local GGUF models with optional vision capabilities. Operational reliability improves with proper rate limiting at the gateway, robust health checks, and clear monitoring and logging strategies.