# Teaching copy of the Jupyter notebook `src/` package.

## PocketBase resources

- [PocketBase homepage](https://pocketbase.io/) — overview and download links for your OS
- [Official documentation](https://pocketbase.io/docs/) — install, collections, API rules, auth
- [How to use PocketBase](https://pocketbase.io/docs/how-to-use/) — tutorial-style intro
- [GitHub Releases](https://github.com/pocketbase/pocketbase/releases) — all platform builds

This package was copied from `jupyterNB_pocketbase/src/` so the
PocketBase webapp + FastAPI build can evolve independently of the
notebook demo. The two trees are **not** kept in sync automatically.

Notebook-only modules (`notebook_ui.py`, `pocketbase_server.py`) were
intentionally omitted.

Webapp-specific additions (e.g. `PocketBaseClient.authenticate_with_token`)
live only here.
