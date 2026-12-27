---
kind: external_dependency
name: llama.cpp / llama-server — local GGUF inference server
slug: llama-cpp
category: external_dependency
category_hints:
    - framework_behavior
    - client_constraint
scope:
    - '**'
source_files:
    - Local_llm/llama.cpp/build/bin/llama-server
    - Local_llm/models.json
    - .env.example
---

### Role
- Local chat inference server started on demand when a local GGUF model is selected; the model catalog lives in `Local_llm/models.json` and GGUF weights in `Local_llm/`.

### Durable integration behavior
- The FastAPI `LlamaServerManager` launches `llama-server` and prepends `Local_llm/llama.cpp/build/bin` to `LD_LIBRARY_PATH`, so the app resolves its shared libraries from the project tree.
- Portability caveat: the prebuilt ELF binaries carry a baked-in `RUNPATH` pointing at an absolute build path. After moving the project (e.g. between filesystems), that path breaks and direct CLI invocation fails with missing-library errors; the fix is to rewrite the `RUNPATH` to `$ORIGIN` (e.g. with `patchelf`) or rebuild with `-DCMAKE_BUILD_RPATH='$ORIGIN'`. The app itself keeps working because the manager injects the correct `LD_LIBRARY_PATH`.