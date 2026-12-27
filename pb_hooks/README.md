# PocketBase JS hooks directory

Loaded by PocketBase through `--hooksDir` (see `../start_pocketbase_app.sh`).

## Hooks

- `no-cache.pb.js` — sets `Cache-Control: no-store` on the static web app
  responses (everything except `/api/` and `/_/`). PocketBase serves static
  files with only `Last-Modified` and no `Cache-Control`, so browsers can keep
  executing an old cached frontend when the app behind an origin changes; this
  hook forces revalidation. API and Admin responses are untouched.

Chat goes through the FastAPI sidecar in `../FastAPI_services/`; the previous
`chat.pb.js` OpenRouter hook was removed.

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [Extend with JavaScript](https://pocketbase.io/docs/js-overview/) — hooks / custom routes
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds
