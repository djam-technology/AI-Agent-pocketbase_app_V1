# Vector Store System

<cite>
**Referenced Files in This Document**
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [rag.py](file://FastAPI_services/src/rag.py)
- [local_embedding_client.py](file://FastAPI_services/src/local_embedding_client.py)
- [pocketbase_client.py](file://FastAPI_services/src/pocketbase_client.py)
- [main.py](file://FastAPI_services/main.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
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
This document explains the VectorStore system that powers knowledge-base ingestion and retrieval. It covers:
- The document processing pipeline: text extraction, chunking algorithms, and embedding generation workflows
- OCR integration for images using Tesseract
- Supported file formats (PDF, DOCX, TXT, JSON, XLSX, XLS)
- Metadata handling and scoping by company/topic/user for multi-tenant isolation
- Vector storage schema, indexing strategies, and similarity search optimization
- Examples of document ingestion, batch processing, and knowledge base maintenance operations

The system uses PocketBase as a persistence backend and supports both local and online embedding providers.

## Project Structure
The vector store functionality is implemented across several modules:
- `VectorStore` handles document loading, chunking, embedding, and storage orchestration
- `RAG` provides cosine-similarity retrieval over stored embeddings
- `PocketBaseClient` manages all database interactions including documents and embeddings
- `LocalEmbeddingClient` provides local sentence-transformer based embeddings
- FastAPI endpoints in `main.py` expose the build, retrieve, and chat APIs

```mermaid
graph TB
subgraph "FastAPI Service"
API["HTTP Endpoints"]
VS["VectorStore"]
RAG["RAG Retriever"]
PBC["PocketBaseClient"]
LEC["LocalEmbeddingClient"]
end
subgraph "External Services"
PB["PocketBase Database"]
EMB["Embedding Provider<br/>Local or Online"]
OCR["Tesseract OCR"]
end
API --> VS
API --> RAG
VS --> PBC
VS --> LEC
RAG --> PBC
RAG --> LEC
PBC --> PB
LEC --> EMB
VS --> OCR
```

**Diagram sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

**Section sources**
- [main.py:1-1284](file://FastAPI_services/main.py#L1-L1284)
- [vector_store.py:1-552](file://FastAPI_services/src/vector_store.py#L1-L552)

## Core Components

### VectorStore Class
The `VectorStore` class is the central component for knowledge-base ingestion. It orchestrates the entire document processing pipeline from file loading to embedding storage.

Key responsibilities:
- Document loading from multiple file formats
- Text extraction with OCR fallback for PDFs and images
- Token-based chunking using tiktoken
- Batch embedding generation
- Storage management in PocketBase

### RAG Retriever
The `RAG` class handles similarity search over stored embeddings. It implements cosine similarity calculation and provides context retrieval for chat applications.

### PocketBaseClient
The persistence layer that handles all database operations including user authentication, document management, and embedding storage/retrieval.

### LocalEmbeddingClient
Provides local embedding generation using sentence-transformers with model caching and catalog management.

**Section sources**
- [vector_store.py:125-552](file://FastAPI_services/src/vector_store.py#L125-L552)
- [rag.py:35-230](file://FastAPI_services/src/rag.py#L35-L230)
- [pocketbase_client.py:43-800](file://FastAPI_services/src/pocketbase_client.py#L43-L800)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

## Architecture Overview

The system follows a modular architecture with clear separation of concerns:

```mermaid
sequenceDiagram
participant Client as "Client Application"
participant API as "FastAPI Endpoints"
participant VS as "VectorStore"
participant PBC as "PocketBaseClient"
participant LEC as "LocalEmbeddingClient"
participant PB as "PocketBase DB"
Client->>API : POST /build (file, company, topic)
API->>VS : build_and_store()
VS->>VS : load_documents()
VS->>VS : chunk_text()
VS->>LEC : embed_chunks()
LEC-->>VS : embeddings
VS->>PBC : create_document()
PBC->>PB : INSERT documents
VS->>PBC : save_embeddings()
PBC->>PB : INSERT embeddings
VS->>PBC : mark_document_processed()
PBC->>PB : UPDATE documents
VS-->>API : summary
API-->>Client : response
```

**Diagram sources**
- [main.py:1198-1284](file://FastAPI_services/main.py#L1198-L1284)
- [vector_store.py:435-552](file://FastAPI_services/src/vector_store.py#L435-L552)
- [pocketbase_client.py:453-552](file://FastAPI_services/src/pocketbase_client.py#L453-L552)

## Detailed Component Analysis

### Document Processing Pipeline

The document processing pipeline consists of several stages:

#### 1. File Loading and Format Detection
The system automatically detects file types and routes them to appropriate extractors:

```mermaid
flowchart TD
Start([File Input]) --> Detect["Detect File Type"]
Detect --> |PDF| PDFExtract["PDF Extraction"]
Detect --> |DOCX| DOCXExtract["DOCX Extraction"]
Detect --> |TXT| TXTExtract["TXT Extraction"]
Detect --> |JSON| JSONExtract["JSON Extraction"]
Detect --> |XLSX| XLSXExtract["XLSX Extraction"]
Detect --> |Image| OCRExtract["OCR Extraction"]
PDFExtract --> ExtractText["Extract Text"]
DOCXExtract --> ExtractText
TXTExtract --> ExtractText
JSONExtract --> ExtractText
XLSXExtract --> ExtractText
OCRExtract --> ExtractText
ExtractText --> Validate["Validate Content"]
Validate --> |Valid| Output["Document Object"]
Validate --> |Invalid| Skip["Skip File"]
```

**Diagram sources**
- [vector_store.py:176-316](file://FastAPI_services/src/vector_store.py#L176-L316)

#### 2. Text Extraction Methods
- **PDF**: Uses PyMuPDF first, falls back to pypdf if unavailable
- **DOCX**: Extracts paragraphs and tables separately
- **Images**: Applies OCR with Tesseract for PNG, JPG, WEBP, TIFF formats
- **TXT**: Direct text reading with UTF-8 encoding
- **JSON**: Serializes JSON data to string format
- **XLSX/XLS**: Converts spreadsheet rows to pipe-separated text

#### 3. OCR Processing Pipeline
The OCR functionality includes image preprocessing and text organization:

```mermaid
flowchart TD
ImageInput([Image Bytes]) --> Load["Load Image"]
Load --> Preprocess["Preprocess Image<br/>Grayscale + Resize + Contrast"]
Preprocess --> OCR["Tesseract OCR"]
OCR --> Filter["Filter Low Confidence Words"]
Filter --> Group["Group into Lines"]
Group --> Sort["Sort by Position"]
Sort --> Clean["Clean Repeated Lines"]
Clean --> Output([Organized Text])
```

**Diagram sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)

#### 4. Chunking Algorithm
The system uses token-based chunking with configurable overlap:

```mermaid
flowchart TD
Doc([Document Text]) --> Tokenize["Tokenize with tiktoken"]
Tokenize --> Window["Sliding Window<br/>Size: chunk_size"]
Window --> Overlap["Overlap: chunk_overlap"]
Overlap --> Chunks["Generate Chunks"]
Chunks --> Metadata["Attach Metadata"]
Metadata --> Output([Chunk List])
```

**Diagram sources**
- [vector_store.py:377-400](file://FastAPI_services/src/vector_store.py#L377-L400)

### Embedding Generation Workflow

The embedding process supports both local and online providers:

```mermaid
sequenceDiagram
participant VS as "VectorStore"
participant LEC as "LocalEmbeddingClient"
participant ORC as "OpenRouterClient"
participant PB as "PocketBaseClient"
VS->>LEC : embed(texts)
alt Local Provider
LEC->>LEC : Load cached model
LEC->>LEC : Generate embeddings
LEC-->>VS : vectors
else Online Provider
LEC->>ORC : embed(texts)
ORC-->>LEC : vectors
LEC-->>VS : vectors
end
VS->>PB : save_embeddings(rows)
PB->>PB : Store with metadata
```

**Diagram sources**
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [local_embedding_client.py:180-215](file://FastAPI_services/src/local_embedding_client.py#L180-L215)

### Vector Storage Schema

The system stores data in two main collections:

#### Documents Collection
- `user`: Owner user ID
- `company`: Company/tenant identifier
- `topic`: Topic/subgroup identifier  
- `description`: Optional description
- `title`: Human-friendly title
- `file_path`: Optional path to uploaded file
- `processed`: Boolean flag indicating completion

#### Embeddings Collection  
- `document`: Reference to parent document
- `user`: Owner user ID
- `company`: Company/tenant identifier
- `topic`: Topic/subgroup identifier
- `chunk_index`: Sequential index within document
- `text`: Chunk content (stored as `chunk_text`)
- `embedding`: Vector array
- `metadata`: Rich metadata including source info and embedding provider details

**Section sources**
- [pocketbase_client.py:453-552](file://FastAPI_services/src/pocketbase_client.py#L453-L552)
- [pocketbase_client.py:595-635](file://FastAPI_services/src/pocketbase_client.py#L595-L635)

### Similarity Search Optimization

The retrieval system implements efficient similarity search:

```mermaid
flowchart TD
Query([Search Query]) --> Embed["Embed Query"]
Embed --> Load["Load Candidate Chunks<br/>Filtered by company/topic/user"]
Load --> Calculate["Calculate Cosine Similarity"]
Calculate --> Rank["Rank Results"]
Rank --> TopK["Return Top K Hits"]
TopK --> Context["Build Context String"]
```

**Diagram sources**
- [rag.py:139-190](file://FastAPI_services/src/rag.py#L139-L190)

Key optimization strategies:
- **Pre-filtering**: Reduces candidate set by company/topic/user scope
- **Batch processing**: Processes chunks in configurable batch sizes
- **Model caching**: Caches embedding models locally
- **Cosine similarity**: Efficient vector comparison using numpy

### Multi-Tenant Scoping Mechanism

The system implements robust multi-tenant isolation through company/topic/user scoping:

```mermaid
classDiagram
class ScopeFilter {
+user_id : str
+company : str
+topic : str
+build_filter() str
}
class VectorStore {
+build_and_store(user_id, company, topic)
+load_documents(folder_path)
}
class RAG {
+search(query, top_k)
+load_embeddings(company, topic, user_id)
}
class PocketBaseClient {
+_build_scope_filter()
+save_embeddings(rows)
+load_embeddings(company, topic, user_id)
}
VectorStore --> PocketBaseClient : "uses"
RAG --> PocketBaseClient : "uses"
PocketBaseClient --> ScopeFilter : "implements"
```

**Diagram sources**
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)

The scoping mechanism ensures:
- **Data isolation**: Each tenant's data is separated by company/topic/user
- **Access control**: API endpoints validate company ownership
- **Query filtering**: All database queries include appropriate filters
- **Metadata tagging**: Every embedding row includes scoping metadata

**Section sources**
- [rag.py:71-115](file://FastAPI_services/src/rag.py#L71-L115)
- [pocketbase_client.py:779-800](file://FastAPI_services/src/pocketbase_client.py#L779-L800)

## Dependency Analysis

The system has well-defined dependencies between components:

```mermaid
graph TB
subgraph "API Layer"
Main["main.py"]
end
subgraph "Business Logic"
VS["vector_store.py"]
RAG["rag.py"]
end
subgraph "Infrastructure"
PBC["pocketbase_client.py"]
LEC["local_embedding_client.py"]
EXC["exceptions.py"]
end
subgraph "External Dependencies"
PB["PocketBase"]
TESS["Tesseract OCR"]
ST["Sentence Transformers"]
TK["tiktoken"]
end
Main --> VS
Main --> RAG
VS --> PBC
VS --> LEC
RAG --> PBC
RAG --> LEC
VS --> EXC
RAG --> EXC
PBC --> EXC
LEC --> ST
VS --> TK
VS --> TESS
PBC --> PB
```

**Diagram sources**
- [main.py:34-60](file://FastAPI_services/main.py#L34-L60)
- [vector_store.py:20-31](file://FastAPI_services/src/vector_store.py#L20-L31)
- [rag.py:15-27](file://FastAPI_services/src/rag.py#L15-L27)

### Key Dependencies:
- **tiktoken**: Used for token-based text chunking
- **pytesseract**: OCR engine for image text extraction
- **sentence-transformers**: Local embedding model support
- **pocketbase**: Database client for persistence
- **numpy**: Vector operations for similarity calculations

**Section sources**
- [vector_store.py:20-31](file://FastAPI_services/src/vector_store.py#L20-L31)
- [rag.py:15-27](file://FastAPI_services/src/rag.py#L15-L27)
- [local_embedding_client.py:1-15](file://FastAPI_services/src/local_embedding_client.py#L1-L15)

## Performance Considerations

### Optimization Strategies

1. **Batch Processing**: Embeddings are generated in configurable batches to optimize API calls and memory usage
2. **Model Caching**: Local embedding models are cached using LRU cache to avoid repeated downloads
3. **Lazy Loading**: RAG retriever loads embeddings on-demand rather than at initialization
4. **Efficient Chunking**: Token-based chunking with overlap preserves context while minimizing redundancy
5. **Pre-filtering**: Database queries are pre-filtered by scope to reduce data transfer

### Memory Management
- Large files are processed incrementally
- Embedding vectors are stored efficiently in the database
- Temporary files are cleaned up after processing

### Scalability Considerations
- The system can handle large document collections through pagination
- Multi-threading could be added for parallel processing
- Database indexes should be created on frequently queried fields

## Troubleshooting Guide

### Common Issues and Solutions

#### OCR Problems
- **Tesseract not installed**: Install tesseract-ocr, tesseract-ocr-eng, and tesseract-ocr-fra packages
- **Poor OCR quality**: Ensure images are high resolution and properly contrasted
- **Language issues**: Configure appropriate language packs for multilingual documents

#### Embedding Failures
- **Model download errors**: Check network connectivity and Hugging Face access
- **Memory issues**: Reduce batch size or use smaller embedding models
- **Provider configuration**: Verify API keys and model availability

#### Database Connection Issues
- **Authentication errors**: Ensure PocketBase credentials are correct
- **Permission issues**: Check collection API rules and user permissions
- **Schema mismatches**: Verify database schema matches expected structure

### Error Handling
The system implements comprehensive error handling with specific exception types:
- `VectorStoreError`: For document processing failures
- `RAGError`: For retrieval operation failures  
- `PocketBaseClientError`: For database operation failures
- `AuthenticationError`: For authentication-related issues

**Section sources**
- [exceptions.py:9-35](file://FastAPI_services/src/exceptions.py#L9-L35)
- [vector_store.py:70-76](file://FastAPI_services/src/vector_store.py#L70-L76)

## Conclusion

The VectorStore system provides a comprehensive solution for knowledge-base management with robust document processing, flexible embedding options, and secure multi-tenant isolation. The modular architecture allows for easy extension and maintenance while providing reliable performance for production deployments.

Key strengths include:
- Comprehensive file format support with OCR capabilities
- Flexible embedding provider selection (local/online)
- Robust multi-tenant scoping and access control
- Efficient similarity search with cosine similarity
- Comprehensive error handling and logging

The system is well-suited for enterprise applications requiring secure, scalable knowledge-base functionality with strong isolation guarantees between tenants.