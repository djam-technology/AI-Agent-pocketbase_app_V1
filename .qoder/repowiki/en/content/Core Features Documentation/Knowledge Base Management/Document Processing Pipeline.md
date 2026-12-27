# Document Processing Pipeline

<cite>
**Referenced Files in This Document**
- [vector_store.py](file://FastAPI_services/src/vector_store.py)
- [exceptions.py](file://FastAPI_services/src/exceptions.py)
- [main.py](file://FastAPI_services/main.py)
- [README.md](file://README.md)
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
This document explains the document processing pipeline used to build a knowledge base for retrieval-augmented generation. The pipeline extracts text from multiple file formats, standardizes the output, splits content into overlapping chunks, embeds those chunks, and persists them with metadata. It supports PDF (with PyMuPDF and pypdf fallback), DOCX (paragraphs and tables), TXT, JSON, XLSX, XLS, and image OCR using Tesseract. Scanned PDFs are automatically processed through OCR when no text layer is present.

The implementation lives in the FastAPI service under `FastAPI_services/src/vector_store.py`. The public API that triggers ingestion is exposed by `FastAPI_services/main.py`, while shared error types are defined in `FastAPI_services/src/exceptions.py`.

## Project Structure
The relevant parts of the project structure for this pipeline are:

```mermaid
graph TB
A["FastAPI main<br/>FastAPI_services/main.py"] --> B["VectorStore class<br/>FastAPI_services/src/vector_store.py"]
B --> C["PocketBase client<br/>src/pocketbase_client.py"]
B --> D["Embedding client<br/>src/local_embedding_client.py"]
B --> E["Custom exceptions<br/>src/exceptions.py"]
B --> F["Tesseract OCR via pytesseract<br/>system tesseract-ocr"]
B --> G["PDF readers<br/>PyMuPDF / pypdf"]
B --> H["Document readers<br/>python-docx / openpyxl / xlrd"]
```

**Diagram sources**
- [main.py:60-60](file://FastAPI_services/main.py#L60-L60)
- [vector_store.py:125-171](file://FastAPI_services/src/vector_store.py#L125-L171)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [exceptions.py:29-30](file://FastAPI_services/src/exceptions.py#L29-L30)

**Section sources**
- [README.md:137-146](file://README.md#L137-L146)
- [vector_store.py:1-33](file://FastAPI_services/src/vector_store.py#L1-L33)

## Core Components
The core component is the `VectorStore` class. It provides:

- Format detection and extraction through `_extract_file`.
- PDF handling with two backends: `_extract_pdf_pymupdf` and `_extract_pdf_pypdf`.
- Image OCR through `ocr_image_bytes` and `_ocr_image_file`.
- Text chunking with token-based overlap via `chunk_text`.
- Batch embedding via `embed_chunks`.
- End-to-end ingestion through `build_and_store`.

Key data structures:

- `Document`: `{"page_content": str, "metadata": dict}`
- `Chunk`: `{"text": str, "metadata": dict}`
- `EmbeddedChunk`: `{"text": str, "embedding": list[float], "metadata": dict}`

Supported formats and their standardized outputs:

| Format | Extraction method | Standardized result | Metadata fields |
|---|---|---|---|
| PDF | `_extract_pdf` → `_extract_pdf_pymupdf` or `_extract_pdf_pypdf` | One `Document` per page | `source`, `page`, `type` (`pdf` or `pdf_ocr`) |
| DOCX | `_extract_file` | Paragraph block plus one `Document` per table | `source`, `type` (`docx_paragraphs` or `docx_table`), `table_index` |
| TXT | `_extract_file` | Single `Document` | `source`, `type` (`txt`) |
| JSON | `_extract_file` | Single `Document` containing serialized JSON | `source`, `type` (`json`) |
| XLSX | `_extract_file` | One `Document` per sheet | `source`, `sheet`, `type` (`xlsx`) |
| XLS | `_extract_file` | One `Document` per sheet | `source`, `sheet_index`, `type` (`xls`) |
| PNG/JPG/JPEG/WEBP/TIF/TIFF | `_extract_file` → `_ocr_image_file` | Single `Document` if OCR returns text | `source`, `type` (`image_ocr`) |

**Section sources**
- [vector_store.py:120-122](file://FastAPI_services/src/vector_store.py#L120-L122)
- [vector_store.py:176-197](file://FastAPI_services/src/vector_store.py#L176-L197)
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)

## Architecture Overview
The ingestion flow starts at the FastAPI endpoint, calls `VectorStore.build_and_store`, which selects files, extracts pages, chunks them, embeds them in batches, stores embeddings in PocketBase, and marks the document as processed.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "FastAPI main"
participant VS as "VectorStore"
participant PB as "PocketBaseClient"
participant EC as "EmbeddingClient"
Client->>API : POST /build
API->>VS : build_and_store(source_path, user_id, company, topic, ...)
VS->>VS : resolve source_path to file_paths
loop For each file
VS->>VS : _extract_file(file_path)
alt PDF
VS->>VS : _extract_pdf -> pymupdf or pypdf
opt Scanned page
VS->>VS : _ocr_pixmap -> ocr_image_bytes
end
else DOCX
VS->>VS : paragraphs + tables
else Image
VS->>VS : _ocr_image_file -> ocr_image_bytes
else TXT/JSON/XLSX/XLS
VS->>VS : format-specific reader
end
VS->>VS : chunk_text(page)
VS->>EC : embed_chunks(batches)
EC-->>VS : vectors
VS->>PB : create_document(...)
VS->>PB : save_embeddings(rows)
VS->>PB : mark_document_processed(document_id)
end
VS-->>API : summary
API-->>Client : {documents, chunks, files, ...}
```

**Diagram sources**
- [main.py:60-60](file://FastAPI_services/main.py#L60-L60)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)

## Detailed Component Analysis

### Format Detection and Dispatch: `_extract_file`
`_extract_file` inspects the lowercase filename extension and routes to the appropriate extractor. It wraps all parsing logic in a try/except that raises `VectorStoreError` on failure so callers can decide whether to skip or fail.

Behavior highlights:

- PDFs call `_extract_pdf`, which tries PyMuPDF first and falls back to pypdf.
- DOCX reads paragraphs and each table; tables become separate documents with `table_index`.
- Images call `_ocr_image_file`, which delegates to `ocr_image_bytes`.
- TXT reads UTF-8 with `errors="ignore"` and only emits a document if non-empty.
- JSON serializes the parsed object with `ensure_ascii=False`.
- XLSX uses `openpyxl` in read-only mode with `data_only=True`; each sheet becomes a document.
- XLS uses `xlrd`; each sheet becomes a document.

```mermaid
flowchart TD
Start(["_extract_file(file_path)"]) --> Ext["Read filename and lower()"]
Ext --> CheckPDF{"Ends with .pdf?"}
CheckPDF --> |Yes| PDF["_extract_pdf()"]
CheckPDF --> |No| CheckDOCX{"Ends with .docx?"}
CheckDOCX --> |Yes| DOCX["Read paragraphs and tables"]
CheckDOCX --> |No| CheckIMG{"Image extension?"}
CheckIMG --> |Yes| IMG["_ocr_image_file()"]
CheckIMG --> |No| CheckTXT{"Ends with .txt?"}
CheckTXT --> |Yes| TXT["Read UTF-8 text"]
CheckTXT --> |No| CheckJSON{"Ends with .json?"}
CheckJSON --> |Yes| JSON["Parse and serialize JSON"]
CheckJSON --> |No| CheckXLSX{"Ends with .xlsx?"}
CheckXLSX --> |Yes| XLSX["Iterate sheets with openpyxl"]
CheckXLSX --> |No| CheckXLS{"Ends with .xls?"}
CheckXLS --> |Yes| XLS["Iterate sheets with xlrd"]
CheckXLS --> |No| Skip["No supported format"]
PDF --> Docs["Append Document(s)"]
DOCX --> Docs
IMG --> Docs
TXT --> Docs
JSON --> Docs
XLSX --> Docs
XLS --> Docs
Docs --> Return(["Return list[Document]"])
Skip --> Return
```

**Diagram sources**
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)

**Section sources**
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)

### PDF Handling: `_extract_pdf`, `_extract_pdf_pymupdf`, `_extract_pdf_pypdf`
PDF extraction follows a clear priority:

1. `_extract_pdf` attempts `_extract_pdf_pymupdf`.
2. If PyMuPDF is unavailable or returns no pages, it falls back to `_extract_pdf_pypdf`.
3. PyMuPDF reads text per page. If a page has no text, it renders the page at approximately 200 DPI and runs OCR through `_ocr_pixmap`, marking the page type as `pdf_ocr`.
4. pypdf simply extracts text per page and records `type` as `pdf`.

```mermaid
flowchart TD
Entry(["_extract_pdf(file_path, filename)"]) --> TryPyMuPDF["_extract_pdf_pymupdf()"]
TryPyMuPDF --> HasPages{"Any pages returned?"}
HasPages --> |Yes| ReturnPyMuPDF["Return pages"]
HasPages --> |No| TryPyPDF["_extract_pdf_pypdf()"]
TryPyPDF --> ReturnPyPDF2["Return pages"]
ReturnPyMuPDF --> Exit(["Exit"])
ReturnPyPDF2 --> Exit
```

**Diagram sources**
- [vector_store.py:318-323](file://FastAPI_services/src/vector_store.py#L318-L323)
- [vector_store.py:325-345](file://FastAPI_services/src/vector_store.py#L325-L345)
- [vector_store.py:358-372](file://FastAPI_services/src/vector_store.py#L358-L372)

**Section sources**
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)

### OCR Integration: `ocr_image_bytes`, `_ocr_pixmap`, `_ocr_image_file`
OCR is implemented in `ocr_image_bytes`. It:

- Opens the image bytes with Pillow.
- Converts to grayscale.
- Scales small images up to a short side of 1000 pixels.
- Applies autocontrast and slight contrast enhancement.
- Calls Tesseract with language `eng+fra`.
- Filters low-confidence tokens below a threshold.
- Groups words into lines based on vertical proximity and sorts left-to-right within each line.
- Removes duplicate adjacent lines and collapses repeated halves of a line.

For PDFs, `_ocr_pixmap` renders a page to PNG and passes it to `ocr_image_bytes`. For images, `_ocr_image_file` reads the file and delegates to `ocr_image_bytes`.

```mermaid
flowchart TD
Start(["ocr_image_bytes(image_bytes)"]) --> Open["Open image with Pillow"]
Open --> Prepare["Grayscale, scale, contrast"]
Prepare --> Tesseract["pytesseract.image_to_data(lang='eng+fra')"]
Tesseract --> Tokens["Collect tokens with confidence >= 35"]
Tokens --> Group["Group by top coordinate into lines"]
Group --> Sort["Sort each line by left coordinate"]
Sort --> Clean["Collapse repeated halves and duplicate lines"]
Clean --> Result(["Return joined text or empty string"])
```

**Diagram sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:347-356](file://FastAPI_services/src/vector_store.py#L347-L356)

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:347-356](file://FastAPI_services/src/vector_store.py#L347-L356)

### Standardized Document Structure
Every extracted unit is normalized to a `Document` dictionary:

- `page_content`: The extracted text.
- `metadata`: Includes `source`, and format-specific keys such as `page`, `type`, `table_index`, `sheet`, or `sheet_index`.

Examples of metadata values:

- PDF page: `{"source": "report.pdf", "page": 3, "type": "pdf"}`
- Scanned PDF page: `{"source": "scan.pdf", "page": 1, "type": "pdf_ocr"}`
- DOCX paragraph block: `{"source": "memo.docx", "type": "docx_paragraphs"}`
- DOCX table: `{"source": "memo.docx", "table_index": 0, "type": "docx_table"}`
- Image OCR: `{"source": "invoice.png", "type": "image_ocr"}`
- XLSX sheet: `{"source": "data.xlsx", "sheet": "Sheet1", "type": "xlsx"}`
- XLS sheet: `{"source": "old.xls", "sheet_index": 0, "type": "xls"}`

**Section sources**
- [vector_store.py:120-122](file://FastAPI_services/src/vector_store.py#L120-L122)
- [vector_store.py:209-237](file://FastAPI_services/src/vector_store.py#L209-L237)
- [vector_store.py:239-247](file://FastAPI_services/src/vector_store.py#L239-L247)
- [vector_store.py:249-265](file://FastAPI_services/src/vector_store.py#L249-L265)
- [vector_store.py:267-312](file://FastAPI_services/src/vector_store.py#L267-L312)
- [vector_store.py:325-345](file://FastAPI_services/src/vector_store.py#L325-L345)
- [vector_store.py:358-372](file://FastAPI_services/src/vector_store.py#L358-L372)

### Chunking and Embedding
After extraction, each `Document` is split into overlapping chunks:

- `chunk_text` encodes the text with `tiktoken`, then slides a window of `chunk_size` tokens with step `chunk_size - chunk_overlap`.
- Each chunk keeps a copy of the original `metadata`.
- `embed_chunks` processes chunks in batches of `batch_size`, calling the embedding client and attaching the resulting vector to each chunk.

```mermaid
flowchart TD
Doc(["Document"]) --> Encode["Encode text with tiktoken"]
Encode --> Window["Slide window of chunk_size tokens"]
Window --> Step{"Advance by chunk_size - overlap"}
Step --> |More tokens| Window
Step --> |Done| Chunks["List of Chunk objects"]
Chunks --> Batch["Split into batch_size groups"]
Batch --> Embed["Call embedding_client.embed(texts)"]
Embed --> Attach["Attach embedding to each chunk"]
Attach --> Embedded["List of EmbeddedChunk"]
```

**Diagram sources**
- [vector_store.py:377-400](file://FastAPI_services/src/vector_store.py#L377-L400)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)

**Section sources**
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)

### Batch Processing Workflow: `build_and_store`
`build_and_store` orchestrates ingestion for a single file or a folder:

- Resolves `source_path` to a list of files.
- Extracts pages for each file.
- Skips files with no extractable text and logs reasons.
- Chunks every page.
- Embeds chunks in batches.
- Creates a `documents` record in PocketBase.
- Saves embedding rows tagged with `document`, `user`, `company`, `topic`, `chunk_index`, `text`, `embedding`, and enriched `metadata`.
- Marks the document as processed.
- Returns a summary including totals and per-file details.

```mermaid
flowchart TD
Start(["build_and_store(source_path, user_id, company, topic, ...)"]) --> Resolve["Resolve to file_paths"]
Resolve --> Loop{"For each file"}
Loop --> Extract["_extract_file(file_path)"]
Extract --> Valid{"Extracted pages?"}
Valid --> |No| Skip["Add to skipped list"]
Valid --> |Yes| Chunk["chunk_text(page) for each page"]
Chunk --> Embed["embed_chunks(all_chunks)"]
Embed --> Persist["create_document + save_embeddings + mark_document_processed"]
Persist --> Summary["Update summary counts"]
Summary --> Next{"More files?"}
Next --> |Yes| Loop
Next --> |No| Done{"Any documents embedded?"}
Done --> |No| Raise["Raise VectorStoreError with skipped detail"]
Done --> |Yes| Return(["Return summary"])
```

**Diagram sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

**Section sources**
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)

### Error Handling Strategy
Errors are raised as `VectorStoreError` for ingestion failures. Examples include:

- Invalid or unreadable images.
- Missing Tesseract installation or OCR errors.
- Unsupported or corrupt files during extraction.
- Embedding failures.
- No supported files found or no chunks embedded.

At the folder level, `load_documents` catches exceptions per file and logs warnings, allowing one bad file not to abort the entire folder load. At the orchestration level, `build_and_store` collects skipped reasons and raises a final error if nothing was embedded.

**Section sources**
- [vector_store.py:176-197](file://FastAPI_services/src/vector_store.py#L176-L197)
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)
- [vector_store.py:402-430](file://FastAPI_services/src/vector_store.py#L402-L430)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [exceptions.py:29-30](file://FastAPI_services/src/exceptions.py#L29-L30)

## Dependency Analysis
The pipeline depends on several libraries and services:

- `pymupdf` for primary PDF reading and page rendering.
- `pypdf` as a fallback PDF reader.
- `python-docx` for DOCX paragraphs and tables.
- `openpyxl` for XLSX sheets.
- `xlrd` for legacy XLS sheets.
- `pytesseract` and system `tesseract-ocr` for OCR.
- `tiktoken` for token-based chunking.
- `PocketBaseClient` for persistence.
- `EmbeddingClient` for vector creation.

```mermaid
graph LR
VS["VectorStore"] --> PM["PyMuPDF"]
VS --> PP["pypdf"]
VS --> DOCX["python-docx"]
VS --> OPX["openpyxl"]
VS --> XL["xlrd"]
VS --> PT["pytesseract"]
VS --> TT["tiktoken"]
VS --> PB["PocketBaseClient"]
VS --> EC["EmbeddingClient"]
PT --> TO["System tesseract-ocr"]
```

**Diagram sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)

**Section sources**
- [vector_store.py:199-316](file://FastAPI_services/src/vector_store.py#L199-L316)
- [vector_store.py:318-372](file://FastAPI_services/src/vector_store.py#L318-L372)
- [vector_store.py:377-430](file://FastAPI_services/src/vector_store.py#L377-L430)

## Performance Considerations
- Prefer PyMuPDF for PDFs because it can render pages for OCR when needed.
- Use read-only modes for spreadsheets to reduce memory overhead.
- Keep `batch_size` tuned to embedding provider limits and network latency.
- Avoid rebuilding knowledge bases without removing existing chunks to prevent duplicate embeddings.
- Small images are scaled up before OCR to improve recognition quality.
- Low-confidence OCR tokens are filtered to reduce noise.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:

- **Tesseract not installed**: Install `tesseract-ocr`, English and French language packs, and ensure the binary is discoverable. The code raises a specific error message guiding installation.
- **Scanned PDF returns no text**: Ensure Tesseract is installed and the PDF contains images rather than a text layer. The pipeline will attempt OCR and mark the page as `pdf_ocr`.
- **Image OCR fails**: Verify the image is readable, not too blurry, and contains printed text. Handwriting may be rejected or incomplete.
- **Empty extraction results**: Some files may have no extractable text. `build_and_store` reports skipped reasons and raises an error if nothing was embedded.
- **Duplicate embeddings**: Do not rebuild without clearing existing chunks for the same document/topic/company/user combination.
- **PocketBase permissions**: Ensure the `documents` Update rule allows marking documents as processed. Also verify `embeddings` List rules match company scoping.

**Section sources**
- [vector_store.py:36-118](file://FastAPI_services/src/vector_store.py#L36-L118)
- [vector_store.py:435-551](file://FastAPI_services/src/vector_store.py#L435-L551)
- [README.md:217-240](file://README.md#L217-L240)
- [README.md:369-410](file://README.md#L369-L410)

## Conclusion
The document processing pipeline provides robust, multi-format extraction with standardized output, reliable OCR integration, and safe batch ingestion. It gracefully handles missing dependencies, scanned content, and partial failures while preserving rich metadata for retrieval. With proper configuration of Tesseract, embedding providers, and PocketBase rules, it delivers a dependable foundation for RAG-powered applications.

[No sources needed since this section summarizes without analyzing specific files]