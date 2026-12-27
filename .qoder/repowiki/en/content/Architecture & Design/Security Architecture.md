# Security Architecture

<cite>
**Referenced Files in This Document**
- [main.py](file://FastAPI_services/main.py)
- [deps.py](file://FastAPI_services/deps.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [openrouter_keys.py](file://FastAPI_services/src/openrouter_keys.py)
- [api.js](file://pb_public/js/api.js)
- [login.js](file://pb_public/js/login.js)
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

## Introduction
This document describes the security architecture for a PocketBase-backed AI application with a FastAPI sidecar. It focuses on:
- JWT-based authentication integrated with PocketBase
- Token validation and user context extraction
- Session management and company-scoped authorization
- Secure storage and rotation of OpenRouter API keys
- CORS configuration, input validation, and error handling that avoids information leakage
- Defense-in-depth across browser, FastAPI, PocketBase, and external LLM providers

## Project Structure
The system consists of:
- A browser UI served by PocketBase
- A FastAPI sidecar that authenticates requests using PocketBase JWTs and performs chat, retrieval, and knowledge-base operations
- PocketBase as the identity and persistence layer
- OpenRouter as an external LLM provider

```mermaid
graph TB
Browser["Browser UI<br/>PocketBase JS SDK"] --> PB["PocketBase<br/>Auth + Collections"]
Browser --> FastAPI["FastAPI Sidecar<br/>/v1/* and /settings/*"]
FastAPI --> PB
FastAPI --> OpenRouter["OpenRouter API<br/>Chat + Embeddings"]
```

**Diagram sources**
- [api.js:10-131](file://pb_public/js/api.js#L10-L131)
- [main.py:81-116](file://FastAPI_services/main.py#L81-L116)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)

**Section sources**
- [api.js:1-131](file://pb_public/js/api.js#L1-L131)
- [main.py:1-116](file://FastAPI_services/main.py#L1-L116)

## Core Components
- Authentication dependency: extracts and validates the PocketBase JWT from the Authorization header and returns a typed AuthContext containing the authenticated user record and id.
- PocketBase client: authenticates via token refresh, manages sessions, documents, and embeddings, and enforces scoping filters by user, company, and topic.
- OpenRouter client: sends chat and embedding requests with Bearer tokens derived from environment variables; never exposes secrets to callers.
- OpenRouter key manager: persists named keys, rotates the active key into .env, and exposes only metadata through public endpoints.
- CORS middleware: restricts allowed origins to the configured PocketBase origin and its localhost variants.
- Browser helpers: attach the PocketBase JWT to every AI service call and enforce login state before calling protected routes.

**Section sources**
- [deps.py:15-61](file://FastAPI_services/deps.py#L15-L61)
- [pocketbase_client.py:43-137](file://FastAPI_services/src/pocketbase_client.py#L43-L137)
- [openrouter_client.py:47-109](file://FastAPI_services/src/openrouter_client.py#L47-L109)
- [openrouter_keys.py:118-183](file://FastAPI_services/src/openrouter_keys.py#L118-L183)
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)

## Architecture Overview
The security boundary is enforced at multiple layers:
- Browser: requires valid PocketBase session before calling AI endpoints; attaches Bearer token.
- FastAPI: validates Authorization header, calls PocketBase to refresh and validate the token, builds AuthContext, and applies company access checks.
- PocketBase: owns user records, collections, and rules; stores documents and embeddings scoped by company and topic.
- OpenRouter: receives only short-lived Bearer tokens from the server; no secrets are exposed to clients.

```mermaid
sequenceDiagram
participant Client as "Browser"
participant PB as "PocketBase"
participant API as "FastAPI"
participant OR as "OpenRouter"
Client->>PB : Login (email/password)
PB-->>Client : JWT + user record
Client->>API : POST /chat with Authorization : Bearer <JWT>
API->>API : Extract bearer token
API->>PB : auth_refresh(token)
PB-->>API : Validated user record
API->>API : Validate company access
API->>OR : Chat request with OPENROUTER_API_KEY
OR-->>API : Assistant text or stream deltas
API-->>Client : Reply or SSE stream
```

**Diagram sources**
- [login.js:27-49](file://pb_public/js/login.js#L27-L49)
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)
- [openrouter_client.py:125-172](file://FastAPI_services/src/openrouter_client.py#L125-L172)

## Detailed Component Analysis

### JWT-Based Authentication Flow
- The browser logs in via PocketBase, stores the JWT in the auth store, and includes it as a Bearer token on all AI service requests.
- FastAPI’s dependency extracts the Authorization header, validates the format, and calls PocketBase to refresh and validate the token.
- On success, the dependency constructs an AuthContext with pb client, user_id, and user dict.
- If the token is missing, malformed, or invalid, FastAPI returns 401 Unauthorized without leaking internal details.

```mermaid
flowchart TD
Start(["Request received"]) --> CheckHeader["Extract Authorization header"]
CheckHeader --> ValidFormat{"Bearer token present?"}
ValidFormat --> |No| Return401["Return 401 Unauthorized"]
ValidFormat --> |Yes| RefreshToken["Call PocketBase auth_refresh(token)"]
RefreshToken --> TokenValid{"Token valid?"}
TokenValid --> |No| Return401
TokenValid --> |Yes| BuildContext["Build AuthContext(pb, user_id, user)"]
BuildContext --> Proceed["Proceed to route handler"]
```

**Diagram sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

**Section sources**
- [api.js:94-131](file://pb_public/js/api.js#L94-L131)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [pocketbase_client.py:97-137](file://FastAPI_services/src/pocketbase_client.py#L97-L137)

### Company-Based Access Control
- Each user has a company field in their profile.
- Before accessing knowledge bases or RAG data, the FastAPI layer compares the requested company with the authenticated user’s company.
- If they do not match, or if the user has no company set, the request is rejected with a clear but non-leaking error.
- PocketBase queries use scope filters combining user, company, and topic to ensure data isolation at the database level.

```mermaid
flowchart TD
Enter(["Route handler"]) --> GetUserCompany["Get user.company from AuthContext"]
GetUserCompany --> HasCompany{"User has company?"}
HasCompany --> |No| RejectMissing["Reject: update profile first"]
HasCompany --> |Yes| Compare["Compare requested company == user.company"]
Compare --> Match{"Match?"}
Match --> |No| RejectForbidden["Reject: 403 Forbidden"]
Match --> |Yes| ScopeQuery["Apply company/topic/user filters"]
ScopeQuery --> Continue["Continue processing"]
```

**Diagram sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)

**Section sources**
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [pocketbase_client.py:553-590](file://FastAPI_services/src/pocketbase_client.py#L553-L590)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)

### Secure Storage and Management of OpenRouter API Keys
- Named keys are stored in a JSON file under the project root. Only id, name, and active flag are exposed via public endpoints.
- When a key is added or activated, the active key is written into the .env file as OPENROUTER_API_KEY and also injected into the process environment.
- The OpenRouter client reads the key from the environment and sets the Authorization header; it never echoes secrets back to clients.
- Key rotation is supported by adding new keys, setting one active, and deleting old ones. The active key is synchronized into .env at app startup and on changes.

```mermaid
classDiagram
class OpenRouterKeys {
+sync_active_key_to_env()
+public_keys() list
+add_key(name, api_key) list
+set_active(key_id, active) list
+delete_key(key_id) list
}
class EnvFile {
+OPENROUTER_API_KEY
}
class OpenRouterClient {
+generate(messages)
+stream_deltas(messages)
+embed(texts)
}
OpenRouterKeys --> EnvFile : "writes active key"
OpenRouterClient --> EnvFile : "reads OPENROUTER_API_KEY"
```

**Diagram sources**
- [openrouter_keys.py:118-183](file://FastAPI_services/src/openrouter_keys.py#L118-L183)
- [openrouter_client.py:47-109](file://FastAPI_services/src/openrouter_client.py#L47-L109)

**Section sources**
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)
- [openrouter_client.py:47-109](file://FastAPI_services/src/openrouter_client.py#L47-L109)
- [main.py:173-195](file://FastAPI_services/main.py#L173-L195)

### CORS Configuration Strategy
- Allowed origins are derived from POCKETBASE_URL and include common localhost variants.
- Additional origins can be supplied via CORS_ORIGINS.
- allow_origin_regex restricts traffic to the same port as the configured PocketBase URL, preventing wildcard exposure.
- Credentials are allowed so the browser can send cookies when needed, but the AI service itself relies on Bearer tokens.

```mermaid
flowchart TD
Config["Read POCKETBASE_URL and CORS_ORIGINS"] --> BuildList["Build allow_origins list"]
BuildList --> Regex["Set allow_origin_regex to exact host:port"]
Regex --> AddMiddleware["Add CORSMiddleware with credentials and headers"]
```

**Diagram sources**
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

**Section sources**
- [main.py:88-116](file://FastAPI_services/main.py#L88-L116)

### Input Validation Patterns
- Pydantic models define strict schemas for requests such as chat, retrieve, completion, and settings updates.
- Numeric fields like rag_top_k and top_k are constrained with ge/le bounds.
- Provider selection is restricted to literal values "online" or "local".
- Image content must be data URLs starting with data:image/; otherwise, a 400 error is returned.
- Model identifiers are validated to contain a slash and no whitespace or newline characters.

```mermaid
flowchart TD
Request["Incoming request body"] --> ParseModel["Parse with Pydantic model"]
ParseModel --> ValidateFields{"All fields valid?"}
ValidateFields --> |No| BadRequest["Return 400 Bad Request"]
ValidateFields --> |Yes| BusinessRules["Apply business rules<br/>e.g., provider, model ids"]
BusinessRules --> Proceed["Proceed to handler logic"]
```

**Diagram sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:473-502](file://FastAPI_services/main.py#L473-L502)
- [main.py:577-588](file://FastAPI_services/main.py#L577-L588)

**Section sources**
- [main.py:358-471](file://FastAPI_services/main.py#L358-L471)
- [main.py:473-502](file://FastAPI_services/main.py#L473-L502)
- [main.py:577-588](file://FastAPI_services/main.py#L577-L588)

### Error Handling Approaches That Prevent Information Leakage
- Missing or malformed Authorization headers return 401 with generic messages.
- Invalid tokens result in 401 without exposing internal stack traces.
- External service failures (OpenRouter, Hugging Face) are wrapped in HTTP exceptions with safe detail strings.
- Errors from PocketBase are normalized and logged internally while returning concise messages to clients.
- The browser helper surfaces only user-facing error messages extracted from response payloads.

```mermaid
flowchart TD
TryOperation["Try operation"] --> Success{"Success?"}
Success --> |Yes| ReturnOK["Return OK payload"]
Success --> |No| CatchError["Catch exception"]
CatchError --> LogInternal["Log detailed error internally"]
LogInternal --> MapToHTTP["Map to HTTPException with safe detail"]
MapToHTTP --> ReturnError["Return error to client"]
```

**Diagram sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [openrouter_client.py:245-281](file://FastAPI_services/src/openrouter_client.py#L245-L281)
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [openrouter_client.py:245-281](file://FastAPI_services/src/openrouter_client.py#L245-L281)
- [api.js:73-84](file://pb_public/js/api.js#L73-L84)

### Session Management
- Sessions are identified by UUIDs generated in the browser and passed to the AI service.
- Chat history is persisted per user and session in PocketBase, filtered by user and session id.
- The browser maintains the session id locally and uses it to load and append messages.
- Clearing or deleting a session removes associated history rows.

```mermaid
sequenceDiagram
participant Browser as "Browser"
participant API as "FastAPI"
participant PB as "PocketBase"
Browser->>API : POST /chat with session_id
API->>PB : Save message(user_id, session_id, role, message)
PB-->>API : Created record
API-->>Browser : Reply or stream delta
Browser->>PB : Load history(user_id, session_id)
PB-->>Browser : Messages in chronological order
```

**Diagram sources**
- [api.js:215-242](file://pb_public/js/api.js#L215-L242)
- [api.js:259-361](file://pb_public/js/api.js#L259-L361)
- [pocketbase_client.py:236-287](file://FastAPI_services/src/pocketbase_client.py#L236-L287)
- [pocketbase_client.py:289-327](file://FastAPI_services/src/pocketbase_client.py#L289-L327)

**Section sources**
- [api.js:215-361](file://pb_public/js/api.js#L215-L361)
- [pocketbase_client.py:236-327](file://FastAPI_services/src/pocketbase_client.py#L236-L327)

### Static Asset Caching Policy
- A PocketBase hook disables caching for static assets to prevent stale UI execution after deployments.
- API and internal paths are excluded from this rule.

**Section sources**
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Dependency Analysis
- FastAPI depends on deps.get_auth_context to authenticate each protected route.
- get_auth_context depends on PocketBaseClient.authenticate_with_token to validate the JWT and obtain the user record.
- Route handlers depend on Pydantic models for input validation and on _require_company_access for tenant isolation.
- OpenRouterClient depends on environment variables for API keys and model configuration.
- openrouter_keys writes to .env and synchronizes the active key at startup and on changes.

```mermaid
graph TB
Main["FastAPI main.py"] --> Deps["deps.py"]
Deps --> PBC["src/pocketbase_client.py"]
Main --> ORC["src/openrouter_client.py"]
Main --> ORK["src/openrouter_keys.py"]
Main --> Models["Pydantic request/response models"]
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)

**Section sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [deps.py:1-61](file://FastAPI_services/deps.py#L1-L61)
- [openrouter_client.py:1-109](file://FastAPI_services/src/openrouter_client.py#L1-L109)
- [openrouter_keys.py:1-183](file://FastAPI_services/src/openrouter_keys.py#L1-L183)

## Performance Considerations
- Streaming responses reduce perceived latency for long LLM outputs.
- Embedding requests batch multiple texts to minimize round-trips.
- PocketBase queries filter by user, company, and topic to keep candidate sets small.
- CORS and token validation occur early to fail fast on unauthorized requests.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- 401 Unauthorized: Ensure the browser has a valid PocketBase session and that the Authorization header contains a Bearer token.
- 403 Forbidden: Verify the user’s company matches the requested company. Update the profile if missing.
- 400 Bad Request: Check required fields, provider values, model identifiers, and image URL formats.
- 502 Bad Gateway: External services (OpenRouter, Hugging Face) may be unreachable or rejecting requests due to missing or invalid keys.
- Stale UI: Confirm the PocketBase hook is active to disable caching for static assets.

**Section sources**
- [deps.py:24-61](file://FastAPI_services/deps.py#L24-L61)
- [main.py:329-352](file://FastAPI_services/main.py#L329-L352)
- [main.py:473-502](file://FastAPI_services/main.py#L473-L502)
- [main.py:577-588](file://FastAPI_services/main.py#L577-L588)
- [openrouter_client.py:143-172](file://FastAPI_services/src/openrouter_client.py#L143-L172)
- [no-cache.pb.js:1-15](file://pb_hooks/no-cache.pb.js#L1-L15)

## Conclusion
The application employs defense-in-depth:
- Strong authentication via PocketBase JWTs validated on every AI service call
- Strict authorization enforcing company-scoped access at both application and database layers
- Secure secret management with isolated key storage and environment synchronization
- Tight CORS controls and robust input validation
- Careful error handling that prevents sensitive information leakage

These measures collectively protect user identities, tenant boundaries, and external integrations while maintaining a clear and maintainable architecture.