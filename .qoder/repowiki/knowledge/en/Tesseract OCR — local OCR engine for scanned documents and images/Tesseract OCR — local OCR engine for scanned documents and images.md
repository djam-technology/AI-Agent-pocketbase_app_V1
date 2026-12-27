---
kind: external_dependency
name: Tesseract OCR — local OCR engine for scanned documents and images
slug: tesseract-ocr
category: external_dependency
category_hints:
    - vendor_identity
scope:
    - '**'
source_files:
    - FastAPI_services/requirements.txt
---

### Role
- Local OCR engine (English + French, `eng+fra`) that reads scanned PDFs, knowledge-base images, and images attached in chat before the text model answers. A PDF that already has a text layer does not use it.

### Integration shape
- Installed as a separate system program; the Python side uses the `pytesseract` wrapper listed in `requirements.txt`.
- The attached image itself is not stored; the extracted OCR text is saved alongside the user message and passed to the model. If no readable text is found, the request stops with an error.