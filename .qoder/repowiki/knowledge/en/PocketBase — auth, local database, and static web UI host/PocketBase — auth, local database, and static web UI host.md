---
kind: external_dependency
name: PocketBase — auth, local database, and static web UI host
slug: pocketbase
category: external_dependency
category_hints:
    - framework_behavior
scope:
    - '**'
source_files:
    - PocketBase/pocketbase_0.39.8_linux_amd64/pocketbase
    - pb_hooks/no-cache.pb.js
    - start_pocketbase_app.sh
---

### Role
- Single-binary backend providing authentication (users collection), the local SQLite database (`pb_data/`), and hosting of the static web UI from `pb_public/`. The launcher starts it with `--publicDir`, `--hooksDir`, and `--http=HOST:PORT`.
- Collections `users`, `chathistory`, `documents`, `embeddings` back the app; company/topic scoping is enforced through PocketBase API rules rather than application code.

### Durable integration behavior
- PocketBase serves static files with only `Last-Modified` and no `Cache-Control`, so browsers may heuristically cache an old frontend. When two sibling apps share the same loopback address, a cached page can submit credentials to the wrong app's database and surface a role/login error. The project mitigates this with `pb_hooks/no-cache.pb.js`, which sets `Cache-Control: no-store` on everything except `/api/` and `/_/`.
- The FastAPI sidecar derives its allowed CORS origins from `POCKETBASE_URL` (plus loopback aliases on the same port), so changing the PocketBase host/port in `.env` is the single source of truth for cross-service CORS.
- Running multiple local projects side by side is done by giving each its own loopback IP and/or ports in `.env`; different IPs are separate browser origins, isolating logins and caches.