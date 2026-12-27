# RAG Engine Architecture

<cite>
**Referenced Files in This Document**
- [rag.py](file://FastAPI_services/src/rag.py)
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [openrouter_client.py](file://FastAPI_services/src/openrouter_client.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [chat_session.py](file://FastAPI_services/src/chat_session.py)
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
This document explains the Retrieval-Augmented Generation (RAG) engine used to ground chat responses with relevant knowledge base context. It covers:
- Vector similarity search using cosine similarity calculations
- Embedding client factory pattern for switching between local and online embedding providers
- Context retrieval mechanisms and how they integrate with VectorStore and PocketBase
- Top-k parameter tuning, score thresholding, and metadata filtering capabilities
- Query processing, context injection into prompts, and performance optimization strategies for large knowledge bases

The system is designed so that ingestion (VectorStore) writes embeddings to PocketBase, while retrieval (RAG) loads candidate chunks, embeds the query, ranks by cosine similarity, and returns a context string consumed by ChatSession to enhance answers.

## Project Structure
At a high level, the RAG pipeline spans three main modules:
- Ingestion: VectorStore reads documents, chunks them, creates embeddings, and stores them in PocketBase
- Retrieval: RAG loads candidate chunks from PocketBase, embeds the query, computes cosine similarity, and returns top-k hits or a concatenated context string
- Orchestration: ChatSession injects retrieved context into the system prompt for each turn and calls the LLM client to generate grounded replies

```mermaid
graph TB
subgraph "Ingestion"
VS["VectorStore<br/>load_documents()<br/>chunk_text()<br/>embed_chunks()<br/>build_and_store()"]
PB["PocketBaseClient<br/>create_document()<br/>save_embeddings()<br/>mark_document_processed()"]
end
subgraph "Retrieval"
RAG["RAG<br/>load_embeddings()<br/>search()<br/>retrieve_context()"]
ECL["EmbeddingClientFactory / Providers<br/>LocalEmbeddingClient<br/>OpenRouterClient.embed()"]
end
subgraph "Orchestration"
CS["ChatSession<br/>chat()<br/>_build_system_content()"]
LLM["LLM Client<br/>generate(messages)"]
end
VS --> PB
RAG --> PB
RAG --> ECL
CS --> RAG
CS --> LLM
```

[No sources needed since this diagram shows conceptual workflow, not actual code structure]

## Core Components
- RAG: Cosine-similarity retriever over PocketBase-stored embeddings; supports lazy loading, provider/model consistency checks, and top-k ranking.
- VectorStore: Ingestion pipeline that extracts text from multiple formats, token-based chunking, batched embedding creation, and persistence to PocketBase.
- Embedding clients: A common interface implemented by LocalEmbeddingClient (sentence-transformers) and OpenRouterClient (online embeddings).
- PocketBaseClient: Persistence layer for documents and embeddings, including scoped filters for company/topic/user.
- ChatSession: Conversation orchestrator that retrieves context per turn and injects it into the system message before calling the LLM.

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)
- [pocketbase_client.py:43-913](file://FastAPI_services/src/pocketbase_client.py#L43-L913)
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)

## Architecture Overview
The RAG engine integrates ingestion and retrieval through PocketBase as the storage backend. VectorStore writes embeddings tagged with company/topic/user scopes. RAG loads those embeddings, embeds the user query using the same provider/model recorded in metadata, computes cosine similarity, and returns ranked results. ChatSession uses RAG to retrieve context and inject it into the system prompt for each turn.

```mermaid
sequenceDiagram
participant User as "User"
participant CS as "ChatSession"
participant RAG as "RAG"
participant PB as "PocketBaseClient"
participant EC as "EmbeddingClient(Online/Local)"
participant LLM as "LLM Client"
User->>CS : "user_input"
CS->>PB : "save_message(user)"
CS->>RAG : "retrieve_context(user_input, k=rag_top_k)"
RAG->>PB : "load_embeddings(company, topic, user_id)"
PB-->>RAG : "chunks[{text, embedding, metadata}]"
RAG->>EC : "embed([query])"
EC-->>RAG : "query_vector"
RAG->>RAG : "cosine_similarity(query_vector, chunk.embedding)"
RAG-->>CS : "context_string(top_k)"
CS->>CS : "_build_system_content(context)"
CS->>LLM : "generate(system+history+user)"
LLM-->>CS : "assistant_reply"
CS->>PB : "save_message(assistant)"
CS-->>User : "assistant_reply"
```

**Diagram sources**
- [chat_session.py:131-175](file://FastAPI_services/src/chat_session.py#L131-L175)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

## Detailed Component Analysis

### RAG Retriever
Responsibilities:
- Load candidate chunks from PocketBase with optional scoping by company/topic/user
- Ensure all chunks share a single embedding provider/model configuration
- Embed the query using the matching provider/model
- Compute cosine similarity and return top-k hits or a concatenated context string

Key behaviors:
- Lazy loading: If no chunks are in memory, load_embeddings() is called automatically during search()
- Provider/model consistency: The retriever inspects chunk metadata to determine the correct embedding provider/model and raises an error if mixed models are detected
- Cosine similarity: Implemented with NumPy dot product divided by vector norms; zero vectors yield 0.0 similarity
- Top-k selection: Results are sorted by descending score and truncated to top_k

```mermaid
flowchart TD
Start(["search(query, top_k)"]) --> CheckChunks{"Chunks loaded?"}
CheckChunks --> |No| Load["load_embeddings()"]
CheckChunks --> |Yes| ValidateConfig["Validate single embedding config"]
Load --> ValidateConfig
ValidateConfig --> GetClient["_get_embedding_client(provider, model)"]
GetClient --> EmbedQuery["client.embed([query])"]
EmbedQuery --> ScoreLoop["For each chunk:<br/>score = cosine_similarity(query_vec, chunk.embedding)"]
ScoreLoop --> Sort["Sort by score desc"]
Sort --> ReturnTopK["Return top_k hits"]
ReturnTopK --> End(["Exit"])
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:122-137](file://FastAPI_services/src/rag.py#L122-L137)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

**Section sources**
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)

### Vector Similarity Search Algorithm
The algorithm computes cosine similarity between the query vector and each stored chunk vector:
- Convert inputs to NumPy arrays
- Compute denominator as the product of vector norms
- Handle zero-norm vectors by returning 0.0
- Return normalized dot product as similarity in [-1, 1]

Complexity:
- Time complexity per query: O(N * D), where N is number of candidate chunks and D is embedding dimensionality
- Space complexity: O(N * D) for storing candidate embeddings in memory

Optimization opportunities:
- Pre-filter candidates by company/topic/user to reduce N
- Batch embedding requests to minimize network round-trips
- Cache frequently accessed chunks or precompute normalized vectors

**Section sources**
- [rag.py:122-137](file://FastAPI_services/src/rag.py#L122-L137)
- [rag.py:184-190](file://FastAPI_services/src/rag.py#L184-L190)

### Embedding Client Factory Pattern
The RAG engine supports switching between local and online embedding providers via a factory function:
- EmbeddingClientFactory type: Callable[[str, Optional[str]], EmbeddingClient]
- _embedding_config(metadata): Extracts provider and model from chunk metadata
- _get_embedding_client(provider, model): Chooses the appropriate client based on provider/model and available dependencies

Providers:
- Online: OpenRouterClient implements embed(texts) using OpenRouter’s embeddings endpoint
- Local: LocalEmbeddingClient wraps sentence-transformers models with caching and catalog management

```mermaid
classDiagram
class EmbeddingClient {
+string embedding_model
+embed(texts : list[str]) list[list[float]]
}
class OpenRouterClient {
+string embedding_model
+embed(texts : list[str]) list[list[float]]
}
class LocalEmbeddingClient {
+string embedding_provider
+string embedding_model
+embed(texts : list[str]) list[list[float]]
}
class RAG {
-list chunks
+load_embeddings(company, topic, user_id) int
+search(query, top_k) list[Hit]
+retrieve_context(query, k) str
-_embedding_config(metadata) tuple
-_get_embedding_client(provider, model) EmbeddingClient
}
RAG --> EmbeddingClient : "uses"
OpenRouterClient ..|> EmbeddingClient : "implements"
LocalEmbeddingClient ..|> EmbeddingClient : "implements"
```

**Diagram sources**
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)
- [openrouter_client.py:65-109](file://FastAPI_services/src/openrouter_client.py#L65-L109)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [rag.py:32-33](file://FastAPI_services/src/rag.py#L32-L33)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)

**Section sources**
- [rag.py:32-33](file://FastAPI_services/src/rag.py#L32-L33)
- [rag.py:192-213](file://FastAPI_services/src/rag.py#L192-L213)
- [local_embedding_client.py:18-215](file://FastAPI_services/src/local_embedding_client.py#L18-L215)
- [openrouter_client.py:65-282](file://FastAPI_services/src/openrouter_client.py#L65-L282)

### Context Retrieval Mechanisms and Prompt Injection
ChatSession integrates RAG by retrieving context for each user input and injecting it into the system message:
- begin_turn(): Persists user message and builds payload with system content
- _build_system_content(): Calls rag.retrieve_context(user_input, k=rag_top_k) and appends the context to the system prompt
- chat(): Orchestrates saving messages, building payloads, generating replies, and persisting assistant output

Context injection format:
- Base system prompt followed by instructions to answer only from provided context
- Knowledge base context block delimited by markers
- Ensures conversation memory remains intact while grounding current turn

```mermaid
sequenceDiagram
participant CS as "ChatSession"
participant RAG as "RAG"
participant LLM as "LLM Client"
CS->>CS : "begin_turn(user_input)"
CS->>RAG : "retrieve_context(user_input, k=rag_top_k)"
RAG-->>CS : "context_string"
CS->>CS : "_build_system_content(context)"
CS->>LLM : "generate(payload)"
LLM-->>CS : "assistant_reply"
CS->>CS : "finish_turn(answer)"
```

**Diagram sources**
- [chat_session.py:177-197](file://FastAPI_services/src/chat_session.py#L177-L197)
- [chat_session.py:217-251](file://FastAPI_services/src/chat_session.py#L217-L251)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

**Section sources**
- [chat_session.py:44-293](file://FastAPI_services/src/chat_session.py#L44-L293)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)

### VectorStore Integration and Knowledge Base Queries
VectorStore handles ingestion and persistence:
- load_documents(): Reads files from a folder and standardizes content
- chunk_text(): Token-based splitting with overlap using tiktoken
- embed_chunks(): Batches embedding creation via the injected EmbeddingClient
- build_and_store(): Orchestrates extraction, chunking, embedding, and persistence to PocketBase with scope tags

Integration points:
- PocketBaseClient.save_embeddings(): Writes rows to the embeddings collection
- PocketBaseClient.load_embeddings(): Returns candidate chunks filtered by company/topic/user for RAG

```mermaid
flowchart TD
Start(["build_and_store(source_path, user_id, company, topic)"]) --> ResolvePaths["Resolve file paths"]
ResolvePaths --> Extract["Extract pages per file"]
Extract --> Chunk["chunk_text(page)"]
Chunk --> Embed["embed_chunks(chunks)"]
Embed --> CreateDoc["pb.create_document(...)"]
CreateDoc --> SaveRows["pb.save_embeddings(rows)"]
SaveRows --> MarkProcessed["pb.mark_document_processed(document_id)"]
MarkProcessed --> Summary["Return summary"]
```

**Diagram sources**
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [pocketbase_client.py:595-690](file://FastAPI_services/src/pocketbase_client.py#L595-L690)

**Section sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [pocketbase_client.py:595-690](file://FastAPI_services/src/pocketbase_client.py#L595-L690)

### Top-k Parameter Tuning
- RAG.search(query, top_k): Controls how many highest-scoring chunks are returned
- RAG.retrieve_context(query, k): Concatenates top-k texts into a single context string
- ChatSession.rag_top_k: Configurable per session to tune context size vs. latency

Guidelines:
- Smaller k reduces prompt size and latency but may miss relevant details
- Larger k increases coverage but can exceed token limits and slow generation

**Section sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [rag.py:215-230](file://FastAPI_services/src/rag.py#L215-L230)
- [chat_session.py:47-75](file://FastAPI_services/src/chat_session.py#L47-L75)

### Score Thresholding
Current implementation does not apply a minimum similarity threshold; it returns top-k regardless of absolute scores. To add thresholding:
- Filter scored results by a configurable min_score after sorting
- Expose a parameter in RAG.search() or retrieve_context() to control cutoff
- Consider dynamic thresholds based on query length or embedding model characteristics

Note: Any future thresholding should be added carefully to avoid empty contexts when no matches meet the threshold.

[No sources needed since this section provides general guidance]

### Metadata Filtering Capabilities
Scoping and filtering are supported at the data access layer:
- PocketBaseClient._build_scope_filter(): Builds AND-combined filters for user/company/topic
- PocketBaseClient.load_embeddings(): Accepts company/topic/user_id to pre-filter candidate chunks
- RAG.load_embeddings(): Passes scoping parameters to PocketBaseClient

This ensures RAG operates on a smaller candidate set, improving performance and correctness.

**Section sources**
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)

### Examples of Query Processing and Context Injection
- Query processing flow:
  - ChatSession.begin_turn() persists user message and prepares payload
  - RAG.retrieve_context() loads embeddings, embeds query, computes similarities, and returns concatenated top-k texts
  - ChatSession._build_system_content() injects context into the system prompt
- Context injection:
  - System prompt includes explicit instructions to answer only from provided context
  - Context is delimited to help the model focus on relevant passages

[No sources needed since this section summarizes without analyzing specific files]

## Dependency Analysis
High-level dependency relationships:
- RAG depends on PocketBaseClient for data access and on EmbeddingClient implementations for query embedding
- VectorStore depends on PocketBaseClient for persistence and on EmbeddingClient for vector creation
- ChatSession depends on RAG (optional) and any LLM client implementing generate(messages)

```mermaid
graph LR
VS["VectorStore"] --> PB["PocketBaseClient"]
RAG["RAG"] --> PB
RAG --> ORC["OpenRouterClient"]
RAG --> LOC["LocalEmbeddingClient"]
CS["ChatSession"] --> RAG
CS --> LLM["LLM Client"]
```

**Diagram sources**
- [vector_store.py:125-172](file://FastAPI_services/src/vector_store.py#L125-L172)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [chat_session.py:44-75](file://FastAPI_services/src/chat_session.py#L44-L75)

**Section sources**
- [vector_store.py:125-172](file://FastAPI_services/src/vector_store.py#L125-L172)
- [rag.py:35-70](file://FastAPI_services/src/rag.py#L35-L70)
- [chat_session.py:44-75](file://FastAPI_services/src/chat_session.py#L44-L75)

## Performance Considerations
- Candidate pre-filtering: Always pass company/topic/user_id to load_embeddings() to minimize N
- Batch embedding: Use batch_size in VectorStore.embed_chunks() to reduce API calls
- Model consistency: Avoid mixing embedding models within a knowledge base to prevent re-embedding overhead
- Top-k tuning: Balance context richness against prompt size and latency
- Caching: LocalEmbeddingClient caches models; consider caching frequent queries or normalized vectors
- Memory footprint: Large knowledge bases may require streaming or paginated loading strategies beyond current in-memory approach

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No embeddings visible for scope:
  - Verify PocketBase API rules allow listing embeddings for the authenticated user and company/topic
  - Confirm load_embeddings() receives correct company/topic/user_id
- Mixed embedding models detected:
  - Rebuild the knowledge base using a single embedding provider/model
  - Inspect chunk metadata to identify mismatched embedding_provider/embedding_model values
- Empty context returned:
  - Increase top_k or adjust query phrasing
  - Ensure documents were processed and embeddings saved successfully
- Embedding failures:
  - For online embeddings, verify OpenRouter API key and endpoint availability
  - For local embeddings, ensure sentence-transformers is installed and model directory exists

**Section sources**
- [rag.py:155-166](file://FastAPI_services/src/rag.py#L155-L166)
- [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176)
- [pocketbase_client.py:637-690](file://FastAPI_services/src/pocketbase_client.py#L637-L690)
- [openrouter_client.py:223-282](file://FastAPI_services/src/openrouter_client.py#L223-L282)
- [local_embedding_client.py:154-177](file://FastAPI_services/src/local_embedding_client.py#L154-L177)

## Conclusion
The RAG engine cleanly separates ingestion and retrieval concerns. VectorStore populates PocketBase with scoped embeddings, while RAG performs efficient cosine similarity search and returns context strings. ChatSession injects this context into prompts to ground responses. By leveraging metadata filtering, consistent embedding models, and tunable top-k parameters, the system scales effectively for large knowledge bases while maintaining clear separation of responsibilities across components.

## Appendices
- Key interfaces and methods:
  - RAG.search(), RAG.retrieve_context(), RAG.cosine_similarity()
  - VectorStore.chunk_text(), VectorStore.embed_chunks(), VectorStore.build_and_store()
  - PocketBaseClient.load_embeddings(), PocketBaseClient.save_embeddings()
  - OpenRouterClient.embed(), LocalEmbeddingClient.embed()
  - ChatSession.chat(), ChatSession._build_system_content()

[No sources needed since this section summarizes without analyzing specific files]