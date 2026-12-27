---
kind: frontend_style
name: Plain CSS Design Tokens & Dark-Theme Chat UI in pb_public
category: frontend_style
scope:
    - '**'
source_files:
    - pb_public/css/style.css
    - pb_public/index.html
    - pb_public/chat.html
    - pb_public/knowledge.html
    - pb_public/settings.html
    - pb_public/app-config.js
    - pb_public/js/api.js
    - pb_public/js/chat.js
    - pb_public/js/knowledge.js
    - pb_public/js/login.js
    - pb_public/js/settings.js
---

## What system/approach is used

The frontend is a **vanilla HTML + plain CSS + vanilla JavaScript** application served statically by PocketBase from `pb_public/`. There is no component framework, CSS-in-JS, SCSS/Sass pipeline, Tailwind, or design-token build step. Styling lives entirely in a single stylesheet `pb_public/css/style.css` (1002 lines) and is linked directly from each `.html` page via `<link rel="stylesheet" href="css/style.css" />`.

A small set of CSS custom properties declared at the top of `style.css` act as the project's **design tokens** — colors, spacing radius, and font stack — giving the dark theme a single source of truth.

## Key files and packages

- `pb_public/css/style.css` — the only stylesheet; contains all tokens, base resets, component classes, and responsive rules.
- `pb_public/index.html`, `chat.html`, `knowledge.html`, `settings.html` — static pages that import `css/style.css` and load their per-page JS under `pb_public/js/`.
- `pb_public/vendor/pocketbase.umd.js` — vendored PocketBase client SDK (no npm/yarn; bundled manually).
- `pb_public/app-config.js` — runtime configuration consumed by the JS modules.
- `pb_public/js/api.js`, `js/chat.js`, `js/knowledge.js`, `js/login.js`, `js/settings.js` — unminified vanilla JS that drives the UI and calls the FastAPI/PocketBase backends.

No `package.json`, `tailwind.config.*`, `postcss.config.*`, or `*.scss` files exist anywhere in the repository.

## Architecture and conventions

### Design tokens (`:root`)
The stylesheet opens with a `:root` block defining the full token palette:
- Backgrounds: `--bg` (#202123), `--bg-alt` (#171717), `--bg-elevated` (#2a2b32), `--bg-hover` (#343541)
- Borders: `--border` (#3e3f4b)
- Text: `--text` (#ececf1), `--text-muted` (#9a9ba1)
- Semantic colors: `--accent` (#10a37f), `--accent-hover`, `--danger`, `--danger-hover`, `--warning`, `--warning-hover`
- Spacing/shapes: `--radius` (8px)

All components reference these variables rather than hard-coded hex values, so the entire app follows one dark color scheme.

### Base reset and typography
- `box-sizing: border-box` applied globally.
- `html, body` sets background/text colors and a system-font stack (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`).
- Global defaults for `button`, `input`, `textarea` inherit font family and set `font-size: 14px`.

### Component class naming
Classes follow a flat BEM-ish convention using kebab-case utility/component names without a prefixing namespace:
- Buttons: `.btn`, `.btn-primary`, `.btn-danger`, `.btn-warning`, `.btn-block`, plus a shared `.hidden { display: none !important; }` utility.
- Forms: `.form-group`, `.text-input`, `.error-banner`, `.info-banner`.
- Auth shell: `.auth-page`, `.auth-card`, `.auth-toggle`.
- App layout: `.layout`, `.sidebar`, `.main`, `.sidebar-collapsed`, `.sidebar-open`, `.sidebar-nav`, `.session-list`, `.session-item`, `.session-menu`.
- Chat: `.chat-thread`, `.message`, `.message-user`, `.message-assistant`, `.message-error`, `.chat-input-bar`, `.composer-shell`, `.composer-row`, `.composer-actions`, `.composer-input`, `.attach-btn`, `.image-preview`, `.message-body`, `.message-actions`, `.message-image`.
- Settings: `.settings-content`, `.settings-page-head`, `.settings-section`, `.settings-card`, `.settings-grid`, `.settings-inline-form`, `.settings-stack-form`, `.settings-save-status`.
- RAG/Knowledge base: `.rag-controls`, `.sources-panel`, `.source-item`, `.kb-form`, `.kb-result`, `.kb-details`, `.kb-doc-row`, `.models-section`, `.local-model-name-input`, `.local-model-enabled`.

### Layout strategy
- The main app uses a flexbox two-pane layout: fixed-width `.sidebar` (280px, `flex: 0 0 280px`) alongside a flexible `.main` column.
- Collapsing the sidebar toggles the `.sidebar-collapsed` class on `.layout`, which hides `.sidebar` and shows the `.sidebar-open` toggle button.
- The chat composer uses a CSS grid row (`grid-template-columns: 44px minmax(0, 1fr) auto`) to align the attach button, textarea, and action buttons.
- Settings use a 2-column grid (`.settings-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }`).

### Responsive breakpoints
Two `@media (max-width: ...)` blocks handle mobile:
- `@media (max-width: 800px)` — stacks `.layout` vertically, makes `.sidebar` full-width with a bottom border, widens messages to `max-width: 92%`, and collapses the composer grid to two columns.
- `@media (max-width: 720px)` — reduces settings padding and switches `.settings-grid` to a single column.

There are no media queries for larger screens; the layout is desktop-first with progressive collapse.

### Markdown/code rendering in messages
`.message-body.markdown` overrides `white-space: normal` and styles `<p>` margins. Code blocks get a dark background (`#111`) with rounded corners and horizontal scroll; inline code uses a monospace stack (`ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`).

### Vendor assets
Third-party libraries are vendored directly into `pb_public/vendor/` (e.g., `pocketbase.umd.js`) rather than installed via a package manager. No bundler or asset pipeline is configured.

## Conventions and constraints

Observed conventions (descriptive):
- All visual styling is centralized in `pb_public/css/style.css`; no other CSS files are referenced by the HTML pages.
- Colors, borders, and radii are expressed through CSS custom properties in `:root`, not inline or duplicated literals.
- Utility classes like `.hidden` are defined once and reused across pages.
- Pages declare `<meta name="viewport" content="width=device-width, initial-scale=1.0" />` for mobile responsiveness.
- Per-page behavior is isolated into separate JS files under `pb_public/js/`, each loaded after `app-config.js` and the PocketBase vendor script.
- Stylesheets and scripts include cache-busting query strings (e.g., `js/api.js?v=8`, `js/login.js?v=3`).

Enforced or documented rules:
- No build toolchain is present: there is no `package.json`, `tailwind.config.*`, `postcss.config.*`, `webpack.config.*`, `vite.config.*`, or `*.scss` file in the repository, so styles must be written as plain CSS and cannot rely on preprocessing or a component library.
- The only stylesheet path expected by the pages is `css/style.css` relative to the `pb_public` root; adding new styles should extend this file rather than introducing additional stylesheets.
- The responsive strategy is strictly mobile-collapse: layouts are designed for desktop first and degrade via the two `@media (max-width: 800px)` / `@media (max-width: 720px)` blocks — no upward-only breakpoints are defined.