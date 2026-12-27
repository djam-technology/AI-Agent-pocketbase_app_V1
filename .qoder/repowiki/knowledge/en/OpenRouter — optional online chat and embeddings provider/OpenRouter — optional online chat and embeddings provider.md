---
kind: external_dependency
name: OpenRouter — optional online chat and embeddings provider
slug: openrouter
category: external_dependency
category_hints:
    - vendor_identity
scope:
    - '**'
source_files:
    - FastAPI_services/src/openrouter_client.py
    - .env.example
---

### Role
- Optional online model provider for both chat completions and embeddings. It is not required: local GGUF chat and local Sentence-Transformers embeddings work without it.

### Integration shape
- API key and model ids come from `.env` (`OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_EMBEDDING_MODEL`); the key can also be entered in Settings, which writes it back into `.env`.
- Usage is labeled with `OPENROUTER_REFERER` and `OPENROUTER_TITLE` from `.env`.
- Chat model and embedding provider are independent: online chat can pair with local embeddings and vice versa.