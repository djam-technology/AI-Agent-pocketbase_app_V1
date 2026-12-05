# PocketBase JS hooks directory.

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [How to use PocketBase](https://pocketbase.io/docs/how-to-use/) — tutorial-style intro
- [Extend with JavaScript](https://pocketbase.io/docs/js-overview/) — hooks / custom routes
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds

The previous `chat.pb.js` OpenRouter hook was removed: chat now goes through
the FastAPI sidecar in `../FastAPI_services/`. The JS-only backup that still
uses a hook lives in `../../pocketbase_app_JS_Only/`.

This folder is kept so `--hooksDir` continues to point at a valid path.
