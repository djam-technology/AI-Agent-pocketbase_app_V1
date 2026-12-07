"""Knowledge-base ingestion (document loading, chunking, embedding, storage).

``VectorStore`` is the ingestion half of this project's RAG support, adapted
to the project's dependency-injected architecture:

- It receives an embedding client (local or OpenRouter) and a
  :class:`~src.pocketbase_client.PocketBaseClient` (for persistence) via the
  constructor -- the same pattern used by :class:`~src.chat_session.ChatSession`.
- Embeddings are stored in PocketBase (the ``embeddings`` collection), tagged
  with ``company``/``topic``/``user`` so multiple, separately-filterable
  knowledge bases can share one database. This replaces the reference
  implementation's local-JSON vector store.

Document loading and token-based chunking (via ``tiktoken``) preserve the
behavior of the reference implementation.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Optional

import tiktoken

from .exceptions import VectorStoreError
from .local_embedding_client import EmbeddingClient
from .pocketbase_client import PocketBaseClient

logger = logging.getLogger(__name__)

OCR_LANG = "eng+fra"


def ocr_image_bytes(image_bytes: bytes) -> str:
    """Read text from PNG, JPG, WEBP, or TIFF bytes with the installed Tesseract.

    Words are grouped into lines so tables keep their reading order. The same
    function is used for knowledge-base images and chat attachments.
    """
    import io

    import pytesseract
    from PIL import Image, ImageEnhance, ImageOps

    try:
        image = Image.open(io.BytesIO(image_bytes))
        image.load()
    except Exception as exc:
        raise VectorStoreError(f"The image could not be read: {exc}") from exc

    prepared = image.convert("L")
    short_side = min(prepared.size)
    if 0 < short_side < 1000:
        scale = 1000 / short_side
        prepared = prepared.resize(
            (max(1, int(prepared.width * scale)), max(1, int(prepared.height * scale))),
            Image.Resampling.LANCZOS,
        )
    prepared = ImageOps.autocontrast(prepared)
    prepared = ImageEnhance.Contrast(prepared).enhance(1.15)

    try:
        data = pytesseract.image_to_data(
            prepared,
            lang=OCR_LANG,
            output_type=pytesseract.Output.DICT,
        )
    except pytesseract.TesseractNotFoundError as exc:
        raise VectorStoreError(
            "Tesseract OCR is not installed. "
            "Install tesseract-ocr, tesseract-ocr-eng, and tesseract-ocr-fra."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise VectorStoreError(f"Tesseract could not read the image: {exc}") from exc

    words: list[tuple[int, int, str]] = []
    count = len(data.get("text") or [])
    for index in range(count):
        token = str(data["text"][index] or "").strip()
        if not token:
            continue
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = -1
        if confidence < 35:
            continue
        words.append((int(data["top"][index]), int(data["left"][index]), token))
    if not words:
        return ""
    words.sort()
    lines: list[list[tuple[int, str]]] = []
    for top, left, token in words:
        if not lines or abs(top - lines[-1][0][0]) > 12:
            lines.append([(top, token, left)])
        else:
            lines[-1].append((top, token, left))
    rendered: list[str] = []
    for line in lines:
        line.sort(key=lambda item: item[2])
        text = _collapse_repeated_line(" ".join(item[1] for item in line))
        if rendered and rendered[-1] == text:
            continue
        rendered.append(text)
    return "\n".join(rendered).strip()


def _collapse_repeated_line(line: str) -> str:
    """Drop a second copy when one OCR line is the same text twice side by side."""
    parts = line.split()
    if len(parts) < 4 or len(parts) % 2:
        return line
    half = len(parts) // 2
    if parts[:half] == parts[half:]:
        return " ".join(parts[:half])
    return line

Document = dict[str, Any]  # {"page_content": str, "metadata": {...}}
Chunk = dict[str, Any]  # {"text": str, "metadata": {...}}
EmbeddedChunk = dict[str, Any]  # {"text": str, "embedding": [...], "metadata": {...}}


class VectorStore:
    """Load documents, chunk + embed them, and store the result in PocketBase."""

    def __init__(
        self,
        pocketbase_client: PocketBaseClient,
        embedding_client: EmbeddingClient,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        batch_size: int = 16,
        encoding_name: str = "cl100k_base",
        embedding_provider: Optional[str] = None,
        embedding_model: Optional[str] = None,
    ) -> None:
        """Initialize the ingestion pipeline.

        Args:
            pocketbase_client: Persistence backend (documents + embeddings).
            embedding_client: Provides ``embed(texts)`` for vector creation.
            chunk_size: Maximum number of tokens per chunk.
            chunk_overlap: Number of tokens shared between adjacent chunks.
            batch_size: How many chunks to embed per API request.
            encoding_name: tiktoken encoding used for token-based splitting.
            embedding_provider: Provider label persisted in chunk metadata.
                Defaults to the client's ``embedding_provider`` attribute or
                ``"online"`` for backward compatibility.
            embedding_model: Model identifier persisted in chunk metadata.
                Defaults to the client's ``embedding_model`` attribute.
        """
        self.pb = pocketbase_client
        self.llm = embedding_client
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.batch_size = batch_size
        self._encoding_name = encoding_name
        self.embedding_provider = embedding_provider or getattr(
            embedding_client, "embedding_provider", "online"
        )
        self.embedding_model = embedding_model or getattr(
            embedding_client, "embedding_model", "openai/text-embedding-3-small"
        )
        logger.info(
            "VectorStore initialized (chunk_size=%d, overlap=%d, batch_size=%d)",
            chunk_size,
            chunk_overlap,
            batch_size,
        )

    # ------------------------------------------------------------------
    # Document loading
    # ------------------------------------------------------------------
    def load_documents(self, folder_path: str) -> list[Document]:
        """Load every supported file in a folder into standardized documents.

        Supported formats: PDF, DOCX (paragraphs + tables), TXT, JSON, XLSX,
        XLS. Each returned item is ``{"page_content": str, "metadata": {...}}``.

        Args:
            folder_path: Path to a folder of source files.

        Returns:
            A list of document dicts (one or more per file).
        """
        docs: list[Document] = []
        for filename in sorted(os.listdir(folder_path)):
            file_path = os.path.join(folder_path, filename)
            if not os.path.isfile(file_path):
                continue
            try:
                docs.extend(self._extract_file(file_path))
            except Exception as exc:  # noqa: BLE001 - skip one bad file in a folder
                logger.warning("Error loading %s: %s", filename, exc)
        return docs

    def _extract_file(self, file_path: str) -> list[Document]:
        """Extract standardized documents from a single file by extension."""
        filename = os.path.basename(file_path)
        lower = filename.lower()
        docs: list[Document] = []

        try:
            if lower.endswith(".pdf"):
                docs.extend(self._extract_pdf(file_path, filename))

            elif lower.endswith(".docx"):
                from docx import Document as DocxDocument

                doc = DocxDocument(file_path)
                paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
                if paragraphs:
                    docs.append(
                        {
                            "page_content": "\n".join(paragraphs),
                            "metadata": {"source": filename, "type": "docx_paragraphs"},
                        }
                    )
                for t_idx, table in enumerate(doc.tables):
                    rows = []
                    for row in table.rows:
                        cells = [cell.text.strip() if cell.text else "" for cell in row.cells]
                        rows.append(" | ".join(cells))
                    table_text = "\n".join(rows).strip()
                    if table_text:
                        docs.append(
                            {
                                "page_content": table_text,
                                "metadata": {
                                    "source": filename,
                                    "table_index": t_idx,
                                    "type": "docx_table",
                                },
                            }
                        )

            elif lower.endswith((".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")):
                text = self._ocr_image_file(file_path)
                if text.strip():
                    docs.append(
                        {
                            "page_content": text,
                            "metadata": {"source": filename, "type": "image_ocr"},
                        }
                    )

            elif lower.endswith(".txt"):
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()
                if text.strip():
                    docs.append(
                        {"page_content": text, "metadata": {"source": filename, "type": "txt"}}
                    )

            elif lower.endswith(".json"):
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                docs.append(
                    {
                        "page_content": json.dumps(data, ensure_ascii=False),
                        "metadata": {"source": filename, "type": "json"},
                    }
                )

            elif lower.endswith(".xlsx"):
                from openpyxl import load_workbook

                wb = load_workbook(file_path, read_only=True, data_only=True)
                for sheet in wb.worksheets:
                    rows_text = []
                    for row in sheet.iter_rows(values_only=True):
                        row_vals = [str(c) for c in row if c]
                        if row_vals:
                            rows_text.append(" | ".join(row_vals))
                    sheet_text = "\n".join(rows_text).strip()
                    if sheet_text:
                        docs.append(
                            {
                                "page_content": sheet_text,
                                "metadata": {
                                    "source": filename,
                                    "sheet": sheet.title,
                                    "type": "xlsx",
                                },
                            }
                        )

            elif lower.endswith(".xls"):
                import xlrd

                book = xlrd.open_workbook(file_path)
                for si in range(book.nsheets):
                    sheet = book.sheet_by_index(si)
                    rows_text = []
                    for ri in range(sheet.nrows):
                        row_vals = [str(c) for c in sheet.row_values(ri) if c]
                        if row_vals:
                            rows_text.append(" | ".join(row_vals))
                    text = "\n".join(rows_text).strip()
                    if text:
                        docs.append(
                            {
                                "page_content": text,
                                "metadata": {
                                    "source": filename,
                                    "sheet_index": si,
                                    "type": "xls",
                                },
                            }
                        )
        except Exception as exc:  # noqa: BLE001 - caller decides whether to skip or fail
            raise VectorStoreError(f"Could not read {filename}: {exc}") from exc

        return docs

    def _extract_pdf(self, file_path: str, filename: str) -> list[Document]:
        """Read PDF text with PyMuPDF, then pypdf if that library is unavailable."""
        pages = self._extract_pdf_pymupdf(file_path, filename)
        if pages:
            return pages
        return self._extract_pdf_pypdf(file_path, filename)

    def _extract_pdf_pymupdf(self, file_path: str, filename: str) -> list[Document]:
        try:
            import pymupdf
        except ImportError:
            return []
        docs: list[Document] = []
        with pymupdf.open(file_path) as document:
            for index, page in enumerate(document):
                text = page.get_text("text") or ""
                kind = "pdf"
                if not text.strip():
                    text = self._ocr_pixmap(page)
                    kind = "pdf_ocr"
                if text.strip():
                    docs.append(
                        {
                            "page_content": text,
                            "metadata": {"source": filename, "page": index + 1, "type": kind},
                        }
                    )
        return docs

    def _ocr_pixmap(self, page: Any) -> str:
        """OCR one PDF page rendered at about 200 DPI."""
        import pymupdf

        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False)
        return ocr_image_bytes(pixmap.tobytes("png"))

    def _ocr_image_file(self, file_path: str) -> str:
        with open(file_path, "rb") as image_file:
            return ocr_image_bytes(image_file.read())

    def _extract_pdf_pypdf(self, file_path: str, filename: str) -> list[Document]:
        from pypdf import PdfReader

        docs: list[Document] = []
        reader = PdfReader(file_path)
        for index, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                docs.append(
                    {
                        "page_content": text,
                        "metadata": {"source": filename, "page": index + 1, "type": "pdf"},
                    }
                )
        return docs

    # ------------------------------------------------------------------
    # Chunking + embedding
    # ------------------------------------------------------------------
    def chunk_text(self, doc: Document) -> list[Chunk]:
        """Split a document into overlapping, token-based chunks.

        Args:
            doc: A ``{"page_content": ..., "metadata": {...}}`` document.

        Returns:
            A list of ``{"text": ..., "metadata": {...}}`` chunks.
        """
        text = str(doc["page_content"])
        metadata = doc.get("metadata", {})

        enc = tiktoken.get_encoding(self._encoding_name)
        tokens = enc.encode(text)

        chunks: list[Chunk] = []
        start = 0
        step = max(1, self.chunk_size - self.chunk_overlap)
        while start < len(tokens):
            end = min(start + self.chunk_size, len(tokens))
            chunk = enc.decode(tokens[start:end])
            chunks.append({"text": chunk, "metadata": metadata.copy()})
            start += step
        return chunks

    def embed_chunks(self, chunks: list[Chunk]) -> list[EmbeddedChunk]:
        """Create embeddings for chunks in batches.

        Args:
            chunks: Chunks to embed.

        Returns:
            The chunks augmented with an ``embedding`` key.

        Raises:
            VectorStoreError: If the embedding call fails.
        """
        embedded: list[EmbeddedChunk] = []
        try:
            for i in range(0, len(chunks), self.batch_size):
                batch = chunks[i : i + self.batch_size]
                texts = [c["text"] for c in batch]
                vectors = self.llm.embed(texts)
                for chunk, vector in zip(batch, vectors):
                    embedded.append(
                        {
                            "text": chunk["text"],
                            "embedding": vector,
                            "metadata": chunk["metadata"],
                        }
                    )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Failed to embed chunks: {exc}") from exc
        return embedded

    # ------------------------------------------------------------------
    # Orchestration
    # ------------------------------------------------------------------
    def build_and_store(
        self,
        source_path: str,
        *,
        user_id: str,
        company: str,
        topic: str,
        description: Optional[str] = None,
        upload_files: bool = False,
    ) -> dict[str, Any]:
        """Ingest a file or folder into PocketBase as documents + embeddings.

        For every source file: create a ``documents`` record (optionally
        uploading the file itself), chunk and embed its contents, store the
        chunks in the ``embeddings`` collection tagged with
        ``document``/``user``/``company``/``topic``, then mark the document
        ``processed``.

        Args:
            source_path: A single file or a folder of files.
            user_id: Owner of the created documents/embeddings.
            company: Company/tenant tag applied to every row.
            topic: Topic tag applied to every row.
            description: Optional description stored on each ``documents`` row.
            upload_files: If True, upload each source file into its
                ``documents`` record's ``file`` field.

        Returns:
            A summary dict containing document/chunk totals, file details, and
            the embedding provider/model used to create the vectors.

        Raises:
            VectorStoreError: If the source path is invalid or ingestion fails.
        """
        if os.path.isfile(source_path):
            file_paths = [source_path]
        elif os.path.isdir(source_path):
            file_paths = [
                os.path.join(source_path, name)
                for name in sorted(os.listdir(source_path))
                if os.path.isfile(os.path.join(source_path, name))
            ]
        else:
            raise VectorStoreError(f"Source path does not exist: {source_path}")

        summary: dict[str, Any] = {
            "documents": 0,
            "chunks": 0,
            "files": [],
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
        }

        skipped: list[str] = []
        for file_path in file_paths:
            filename = os.path.basename(file_path)
            try:
                pages = self._extract_file(file_path)
            except VectorStoreError as exc:
                skipped.append(str(exc))
                continue
            if not pages:
                skipped.append(
                    f"{filename} has no extractable text. "
                    "A scanned PDF needs a text layer before it can be embedded."
                )
                continue

            all_chunks: list[Chunk] = []
            for page in pages:
                all_chunks.extend(self.chunk_text(page))

            embedded = self.embed_chunks(all_chunks)
            if not embedded:
                logger.info("Skipping %s (no chunks were embedded)", filename)
                continue

            doc_row = self.pb.create_document(
                user_id,
                company=company,
                topic=topic,
                description=description,
                title=filename,
                file_path=file_path if upload_files else None,
            )
            document_id = doc_row.get("id")

            rows = [
                {
                    "document": document_id,
                    "user": user_id,
                    "company": company,
                    "topic": topic,
                    "chunk_index": index,
                    "text": item["text"],
                    "embedding": item["embedding"],
                    "metadata": {
                        **item["metadata"],
                        "embedding_provider": self.embedding_provider,
                        "embedding_model": self.embedding_model,
                    },
                }
                for index, item in enumerate(embedded)
            ]
            self.pb.save_embeddings(rows)
            self.pb.mark_document_processed(document_id)

            summary["documents"] += 1
            summary["chunks"] += len(rows)
            summary["files"].append({"file": filename, "document_id": document_id, "chunks": len(rows)})
            logger.info("Ingested %s -> %d chunk(s)", filename, len(rows))

        if summary["documents"] == 0:
            detail = " ".join(skipped) or "No supported files were found."
            raise VectorStoreError(f"Nothing was embedded. {detail}")

        return summary
