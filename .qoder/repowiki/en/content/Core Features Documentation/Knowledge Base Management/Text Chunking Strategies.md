# Text Chunking Strategies

<cite>
**Referenced Files in This Document**
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [main.py](file://FastAPI_services/main.py)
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
10. [Appendices](#appendices)

## Introduction
This document explains the text chunking implementation used by VectorStore for Retrieval-Augmented Generation (RAG). It focuses on token-based chunking with tiktoken, configurable chunk_size and chunk_overlap parameters, and the step calculation logic that produces overlapping windows. It also documents how metadata is preserved across chunks, performance considerations for different chunk sizes, memory usage patterns, and practical guidance for selecting appropriate configurations based on use cases.

## Project Structure
The text chunking pipeline lives in the FastAPI service under src/vector_store.py. The VectorStore class orchestrates document loading, token-based chunking, embedding creation, and persistence to PocketBase. The RAG retriever in src/rag.py consumes the stored embeddings for similarity search. Local or online embedding clients are provided via src/local_embedding_client.py and OpenRouter integration. The FastAPI app wires these components together in main.py.

```mermaid
graph TB
subgraph "Ingestion"
VS["VectorStore<br/>chunk_text(), embed_chunks()"]
PB["PocketBaseClient<br/>documents + embeddings"]
EC["EmbeddingClient<br/>Local or Online"]
end
subgraph "Retrieval"
RAG["RAG<br/>search(), retrieve_context()"]
end
subgraph "App"
API["FastAPI main.py<br/>/build, /retrieve, /chat"]
end
API --> VS
VS --> EC
VS --> PB
RAG --> PB
API --> RAG
```

**Diagram sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

**Section sources**
- [vector_store.py:1-171](file://FastAPI_services/src/vector_store.py#L1-L171)
- [rag.py:1-69](file://FastAPI_services/src/rag.py#L1-L69)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

## Core Components
- VectorStore: Implements document ingestion, token-based chunking, batched embedding, and storage.
- EmbeddingClient: Provides embed(texts) for vector creation; supports local sentence-transformers and online providers.
- RAG: Loads stored embeddings from PocketBase, computes cosine similarity, and returns top-k hits or a concatenated context string.
- FastAPI endpoints: Expose build, retrieve, and chat routes that orchestrate ingestion and retrieval.

Key responsibilities relevant to chunking:
- Tokenization and chunking: tiktoken encoding with configurable chunk_size and chunk_overlap.
- Metadata preservation: Each chunk carries a copy of the original document metadata.
- Batched embedding: Chunks are embedded in batches to control memory and throughput.

**Section sources**
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)
- [local_embedding_client.py:18-24](file://FastAPI_services/src/local_embedding_client.py#L18-L24)
- [rag.py:35-69](file://FastAPI_services/src/rag.py#L35-L69)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

## Architecture Overview
The ingestion flow converts source files into standardized documents, splits them into overlapping token-based chunks, embeds each chunk, and stores results in PocketBase. Retrieval loads candidate chunks, embeds the query using the same model/provider recorded in chunk metadata, ranks by cosine similarity, and returns top-k results.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "FastAPI /build"
participant VS as "VectorStore"
participant EC as "EmbeddingClient"
participant PB as "PocketBaseClient"
participant RAG as "RAG"
Client->>API : POST /build (file, company, topic, provider, model)
API->>VS : new VectorStore(pb, embedding_client, ...)
API->>VS : build_and_store(source_path, user_id, company, topic, ...)
VS->>VS : load_documents() -> extract_file()
VS->>VS : chunk_text(page) per page
VS->>EC : embed_chunks(chunks)
EC-->>VS : vectors
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
API-->>Client : summary {documents, chunks, files}
Client->>API : POST /retrieve (query, company, topic, top_k)
API->>RAG : new RAG(pb, factory, company, topic, auto_load=True)
RAG->>PB : load_embeddings(company, topic, user_id)
RAG->>EC : embed([query])
RAG-->>API : top_k hits (score, text, metadata)
API-->>Client : RetrieveResponse(context, hits)
```

**Diagram sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

## Detailed Component Analysis

### Token-Based Chunking Algorithm
The chunking algorithm uses tiktoken to tokenize text and then creates overlapping windows of tokens. Key elements:
- Encoding selection: A tiktoken encoding name is configured at initialization (default cl100k_base).
- Tokenization: The full text is encoded into tokens.
- Step size: The sliding window advances by max(1, chunk_size - chunk_overlap), ensuring overlap between adjacent chunks.
- Window bounds: For each start index, the end index is min(start + chunk_size, len(tokens)).
- Decoding: Each token slice is decoded back to text and paired with a copy of the document metadata.

```mermaid
flowchart TD
Start(["Start chunk_text(doc)"]) --> GetText["Extract page_content and metadata"]
GetText --> InitEnc["Get tiktoken encoding by name"]
InitEnc --> Encode["Encode text to tokens"]
Encode --> InitVars["start = 0<br/>step = max(1, chunk_size - chunk_overlap)"]
InitVars --> Loop{"start < len(tokens)?"}
Loop --> |No| ReturnChunks["Return list of chunks"]
Loop --> |Yes| ComputeEnd["end = min(start + chunk_size, len(tokens))"]
ComputeEnd --> Decode["Decode tokens[start:end] to text"]
Decode --> AppendChunk["Append {text, metadata.copy()}"]
AppendChunk --> Advance["start += step"]
Advance --> Loop
```

**Diagram sources**
- [vector_store.py:377-400](file://FastAPI_services/src/vector_store.py#L377-L400)

**Section sources**
- [vector_store.py:128-171](file://FastAPI_services/src/vector_store.py#L128-L171)
- [vector_store.py:377-400](file://FastAPI_services/src/vector_store.py#L377-L400)

### Overlapping Window Strategy
The overlap strategy ensures continuity across chunks:
- chunk_size defines the maximum number of tokens per chunk.
- chunk_overlap defines how many tokens are shared between adjacent chunks.
- step = max(1, chunk_size - chunk_overlap) controls the stride.
- The loop continues until all tokens are covered, producing overlapping slices.

Practical implications:
- Larger overlap improves recall around boundaries but increases total chunks and storage.
- Smaller overlap reduces redundancy but may split semantic units.

**Section sources**
- [vector_store.py:392-400](file://FastAPI_services/src/vector_store.py#L392-L400)

### Metadata Preservation Across Chunks
Each chunk retains a copy of the original document’s metadata dictionary. During storage, additional fields are merged into metadata:
- embedding_provider and embedding_model are added to each row’s metadata when saving embeddings.

This enables:
- Provenance tracking (source file, type, page/sheet/table indices).
- Consistent retrieval-time validation that all chunks share the same embedding configuration.

**Section sources**
- [vector_store.py:386-399](file://FastAPI_services/src/vector_store.py#L386-L399)
- [vector_store.py:522-538](file://FastAPI_services/src/vector_store.py#L522-L538)
- [rag.py:168-176](file://FastAPI_services/src/rag.py#L168-L176)

### Embedding Batching and Storage
After chunking, chunks are embedded in batches and persisted:
- embed_chunks processes chunks in batches sized by batch_size.
- build_and_store creates a documents record, saves embeddings rows tagged with document/user/company/topic, and marks the document processed.

```mermaid
sequenceDiagram
participant VS as "VectorStore"
participant EC as "EmbeddingClient"
participant PB as "PocketBaseClient"
VS->>VS : embed_chunks(chunks)
loop for i in range(0, len(chunks), batch_size)
VS->>EC : embed(batch_texts)
EC-->>VS : batch_vectors
VS->>VS : zip(batch, vectors) -> EmbeddedChunk
end
VS->>PB : create_document(user_id, company, topic, title, file_path?)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
```

**Diagram sources**
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

**Section sources**
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)

### Retrieval Integration
RAG loads embeddings filtered by company/topic/user, validates that all chunks share the same embedding provider/model, embeds the query using the matching client, and ranks by cosine similarity.

```mermaid
sequenceDiagram
participant API as "FastAPI /retrieve"
participant RAG as "RAG"
participant PB as "PocketBaseClient"
participant EC as "EmbeddingClient"
API->>RAG : new RAG(pb, factory, company, topic, auto_load=True)
RAG->>PB : load_embeddings(company, topic, user_id)
RAG->>RAG : validate single embedding config
RAG->>EC : embed([query])
RAG-->>API : top_k hits (score, text, metadata)
```

**Diagram sources**
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)

**Section sources**
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)
- [main.py:1156-1195](file://FastAPI_services/main.py#L1156-L1195)

## Dependency Analysis
- VectorStore depends on:
  - tiktoken for tokenization.
  - EmbeddingClient protocol for embedding generation.
  - PocketBaseClient for persistence.
- RAG depends on:
  - PocketBaseClient for loading embeddings.
  - EmbeddingClientFactory to instantiate the correct embedding client based on stored metadata.
- FastAPI main.py wires everything together and enforces consistency of embedding models within a knowledge base.

```mermaid
graph LR
VS["VectorStore"] --> TK["tiktoken"]
VS --> EC["EmbeddingClient"]
VS --> PB["PocketBaseClient"]
RAG["RAG"] --> PB
RAG --> EC
API["FastAPI main.py"] --> VS
API --> RAG
```

**Diagram sources**
- [vector_store.py:18-30](file://FastAPI_services/src/vector_store.py#L18-L30)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [rag.py:15-25](file://FastAPI_services/src/rag.py#L15-L25)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

**Section sources**
- [vector_store.py:18-30](file://FastAPI_services/src/vector_store.py#L18-L30)
- [rag.py:15-25](file://FastAPI_services/src/rag.py#L15-L25)
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)

## Performance Considerations
- Chunk size impact:
  - Larger chunk_size reduces the number of chunks and embedding calls but increases per-chunk memory and latency.
  - Smaller chunk_size increases granularity and can improve retrieval precision but multiplies the number of chunks and storage.
- Overlap impact:
  - Higher chunk_overlap improves boundary recall but increases total chunks and storage proportionally.
  - Lower chunk_overlap reduces redundancy but risks splitting semantic units.
- Batch size:
  - Larger batch_size reduces API overhead and improves throughput but increases peak memory usage during embedding.
- Memory usage patterns:
  - Token arrays and decoded strings scale with document length and chunk count.
  - Embeddings dominate memory footprint; batching helps manage this.
- Optimal parameter tuning guidelines:
  - Short, structured documents (e.g., FAQs): moderate chunk_size (e.g., 500–1000 tokens) with moderate overlap (e.g., 100–200 tokens).
  - Long narrative documents (e.g., manuals): larger chunk_size (e.g., 1000–2000 tokens) with higher overlap (e.g., 200–400 tokens) to preserve context.
  - Tabular or code-heavy content: smaller chunk_size to keep rows/blocks intact; consider lower overlap to avoid duplication.
- Throughput vs. quality trade-offs:
  - Increase chunk_size and batch_size for faster ingestion if resources allow.
  - Increase overlap and reduce chunk_size for better retrieval quality at the cost of more chunks.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- No embeddings visible for a company/topic:
  - Ensure PocketBase API rules allow listing/viewing embeddings for the authenticated user and company scope.
- Mixed embedding models in one knowledge base:
  - Retrieval requires all chunks to share the same embedding provider/model. Rebuild the knowledge base with a single model.
- OCR failures for images/PDFs:
  - Install Tesseract and language packs; ensure images have readable text.
- Invalid source path or unreadable files:
  - Verify file paths and formats; unsupported or empty files are skipped with warnings.

**Section sources**
- [rag.py:155-176](file://FastAPI_services/src/rag.py#L155-L176)
- [vector_store.py:36-107](file://FastAPI_services/src/vector_store.py#L36-L107)
- [vector_store.py:469-501](file://FastAPI_services/src/vector_store.py#L469-L501)

## Conclusion
The VectorStore implements robust, token-based chunking using tiktoken with configurable chunk_size and chunk_overlap. The overlapping window strategy preserves context across boundaries, while metadata propagation ensures provenance and consistent retrieval-time validation. By tuning chunk_size, overlap, and batch_size according to document types and resource constraints, you can balance ingestion speed, memory usage, and retrieval quality effectively.

## Appendices

### Practical Examples and Visualization

- Example: Creating chunks from a sample document
  - Use VectorStore.chunk_text with a document dict containing page_content and metadata.
  - The method will produce a list of chunks where each chunk has text and a copy of metadata.
  - Refer to the implementation path for exact behavior.

- Visualizing overlap effects
  - With chunk_size=1000 and chunk_overlap=200, step=800. Adjacent chunks share 200 tokens.
  - Increasing overlap to 400 yields step=600, increasing total chunks and storage.

- Guidelines for selecting configurations
  - High-context narratives: larger chunk_size and higher overlap.
  - Structured data: smaller chunk_size and lower overlap.
  - Resource-constrained environments: reduce batch_size and chunk_size to limit memory.

[No sources needed since this section provides conceptual examples and guidance]