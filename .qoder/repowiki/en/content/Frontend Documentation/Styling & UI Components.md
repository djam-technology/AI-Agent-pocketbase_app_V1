# Styling & UI Components

<cite>
**Referenced Files in This Document**
- [style.css](file://pb_public/css/style.css)
- [index.html](file://pb_public/index.html)
- [chat.html](file://pb_public/chat.html)
- [knowledge.html](file://pb_public/knowledge.html)
- [settings.html](file://pb_public/settings.html)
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
10. [Appendices](#appendices)

## Introduction
This document explains the styling and UI component system used by the DjamAI PocketBase App V1. It focuses on the single stylesheet that powers all pages: pb_public/css/style.css. The goal is to provide a clear, accessible guide for developers and designers covering:
- Design system organization (tokens, primitives, components)
- Component styling patterns (buttons, forms, cards, navigation)
- Responsive breakpoints and layout behavior
- Theme customization via CSS variables
- Visual design principles (color scheme, typography hierarchy, spacing)
- Reusable UI components and their usage across pages
- Accessibility considerations and cross-browser compatibility
- Performance optimization for CSS delivery and maintainability guidelines

The application consists of four main HTML pages (login, chat, knowledge, settings) that share one CSS file. The CSS uses modern features such as CSS custom properties, flexbox, grid, and media queries to deliver a consistent dark-themed interface optimized for productivity and readability.

## Project Structure
The UI is organized around a shared layout with a sidebar and main content area. Pages reuse common classes for buttons, forms, cards, and navigation. The stylesheet defines a cohesive set of tokens and utility-like classes that compose into larger components.

```mermaid
graph TB
subgraph "Pages"
Login["index.html"]
Chat["chat.html"]
Knowledge["knowledge.html"]
Settings["settings.html"]
end
subgraph "Shared Stylesheet"
CSS["css/style.css"]
end
Login --> CSS
Chat --> CSS
Knowledge --> CSS
Settings --> CSS
```

**Diagram sources**
- [index.html:1-77](file://pb_public/index.html#L1-L77)
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [knowledge.html:1-122](file://pb_public/knowledge.html#L1-L122)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)

**Section sources**
- [index.html:1-77](file://pb_public/index.html#L1-L77)
- [chat.html:1-100](file://pb_public/chat.html#L1-L100)
- [knowledge.html:1-122](file://pb_public/knowledge.html#L1-L122)
- [settings.html:1-200](file://pb_public/settings.html#L1-L200)
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)

## Core Components
The stylesheet provides a small set of foundational primitives and composable components:
- Design tokens: color palette, border radius, text colors, accent and semantic colors defined as CSS variables at :root.
- Global resets and base styles: box-sizing, body background/text, font stack, link styles, form element defaults.
- Buttons: .btn with variants (.btn-primary, .btn-danger, .btn-warning), hover/disabled states, and block modifier.
- Forms: .form-group, labels, .text-input, focus states, error/info banners.
- Auth page: centered card layout for login/signup.
- App shell: .layout with .sidebar and .main; collapsible sidebar behavior; session list and menus.
- Chat UI: thread container, message bubbles, composer bar, attach button, image preview, markdown rendering helpers.
- Settings/Knowledge UI: sectioned content, cards, grids, inline forms, lists, toggles, status messages, RAG controls, sources panel.
- Responsive rules: mobile-first adjustments for layout, sidebar, chat, and settings.

These components are reused across pages to ensure consistency and reduce duplication.

**Section sources**
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)

## Architecture Overview
The CSS architecture follows a layered approach:
- Tokens layer: CSS variables define the theme (colors, radii).
- Base layer: global element styles and resets.
- Component layer: reusable classes for buttons, forms, cards, navigation, chat elements, and settings sections.
- Layout layer: app shell and responsive behaviors.
- Utility layer: minimal utilities like .hidden.

```mermaid
graph TB
Tokens["Design Tokens (:root)"]
Base["Base Styles (html, body, a, inputs)"]
Components["Components (.btn, .form-group, .auth-card, .session-item, .message, .settings-card)"]
Layout["Layout (.layout, .sidebar, .main)"]
Utilities["Utilities (.hidden)"]
Tokens --> Base
Base --> Components
Components --> Layout
Utilities --> Components
```

**Diagram sources**
- [style.css:1-1002](file://pb_public/css/style.css#L1-L1002)

## Detailed Component Analysis

### Design System Organization
- Color scheme: Dark theme with elevated surfaces and borders. Accent color for primary actions and links. Semantic colors for danger and warning states.
- Typography: System font stack for performance and native feel. Consistent sizes for headings, labels, and body text. Muted text color for secondary information.
- Spacing: Consistent padding/margins using rem/px values aligned to an 8px rhythm. Gaps between related items use flex/grid gap.
- Radius: Single token --radius applied to most rounded elements for visual consistency.

```mermaid
flowchart TD
Start(["Define Tokens"]) --> Colors["Set Color Palette"]
Colors --> Radii["Set Border Radius"]
Radii --> Typography["Set Font Stack and Sizes"]
Typography --> Spacing["Apply Spacing Scale"]
Spacing --> End(["Use Across Components"])
```

**Diagram sources**
- [style.css:1-16](file://pb_public/css/style.css#L1-L16)
- [style.css:22-28](file://pb_public/css/style.css#L22-L28)

**Section sources**
- [style.css:1-16](file://pb_public/css/style.css#L1-L16)
- [style.css:22-28](file://pb_public/css/style.css#L22-L28)

### Buttons
- Base .btn: neutral surface, border, hover state, disabled opacity.
- Variants:
  - .btn-primary: accent background and white text.
  - .btn-danger: red background and white text.
  - .btn-warning: amber background with dark text for contrast.
- Modifier: .btn-block for full-width buttons.

Usage examples appear throughout pages:
- Login and signup submit buttons use .btn.btn-primary.btn-block.
- Sidebar “New chat” uses .btn.btn-primary.
- Composer actions include .btn.btn-warning and .btn.btn-primary.

```mermaid
classDiagram
class Button {
+base ".btn"
+variants ".btn-primary, .btn-danger, .btn-warning"
+modifier ".btn-block"
}
```

**Diagram sources**
- [style.css:48-99](file://pb_public/css/style.css#L48-L99)
- [index.html:18-28](file://pb_public/index.html#L18-L28)
- [chat.html:20-23](file://pb_public/chat.html#L20-L23)
- [chat.html:84-87](file://pb_public/chat.html#L84-L87)

**Section sources**
- [style.css:48-99](file://pb_public/css/style.css#L48-L99)
- [index.html:18-28](file://pb_public/index.html#L18-L28)
- [chat.html:20-23](file://pb_public/chat.html#L20-L23)
- [chat.html:84-87](file://pb_public/chat.html#L84-L87)

### Form Elements
- .form-group: vertical stack with label and input, consistent gap and margin.
- Labels: smaller size and muted color for hierarchy.
- .text-input: padded input with border, background, focus ring using accent color.
- Banners: .error-banner and .info-banner for feedback states.

Used extensively in login/signup, settings profile, and knowledge build forms.

```mermaid
classDiagram
class FormGroup {
+".form-group"
+"label"
+".text-input"
}
class Feedback {
+".error-banner"
+".info-banner"
}
FormGroup --> Feedback : "used together"
```

**Diagram sources**
- [style.css:101-145](file://pb_public/css/style.css#L101-L145)
- [index.html:18-28](file://pb_public/index.html#L18-L28)
- [settings.html:35-84](file://pb_public/settings.html#L35-L84)
- [knowledge.html:57-109](file://pb_public/knowledge.html#L57-L109)

**Section sources**
- [style.css:101-145](file://pb_public/css/style.css#L101-L145)
- [index.html:18-28](file://pb_public/index.html#L18-L28)
- [settings.html:35-84](file://pb_public/settings.html#L35-L84)
- [knowledge.html:57-109](file://pb_public/knowledge.html#L57-L109)

### Authentication Page
- Centered layout with .auth-page and .auth-card.
- Headings and subtitle establish hierarchy.
- Toggle link switches between login and signup views.

```mermaid
sequenceDiagram
participant User as "User"
participant Page as "index.html"
participant CSS as "style.css"
User->>Page : Open login page
Page->>CSS : Apply .auth-page/.auth-card styles
CSS-->>Page : Centered card, typography, spacing
User->>Page : Click "Create one"
Page->>Page : Toggle #signup-view visibility
Page->>CSS : Apply same card styles
```

**Diagram sources**
- [index.html:10-69](file://pb_public/index.html#L10-L69)
- [style.css:147-181](file://pb_public/css/style.css#L147-L181)

**Section sources**
- [index.html:10-69](file://pb_public/index.html#L10-L69)
- [style.css:147-181](file://pb_public/css/style.css#L147-L181)

### App Shell and Navigation
- .layout: flex container for sidebar and main.
- .sidebar: fixed width, scrollable, contains user info, new chat form, session list, model/RAG controls, and nav links.
- Collapsible behavior: .layout.sidebar-collapsed hides sidebar and shows .sidebar-open toggle.
- .sidebar-nav: vertical list of links/buttons with hover and active states.

```mermaid
classDiagram
class Layout {
+".layout"
+".sidebar"
+".main"
}
class Sidebar {
+".sidebar-user"
+".new-chat-form"
+".session-list"
+".model-controls"
+".rag-controls"
+".sidebar-nav"
}
Layout --> Sidebar : "contains"
```

**Diagram sources**
- [style.css:183-275](file://pb_public/css/style.css#L183-L275)
- [chat.html:10-56](file://pb_public/chat.html#L10-L56)
- [knowledge.html:10-23](file://pb_public/knowledge.html#L10-L23)
- [settings.html:10-23](file://pb_public/settings.html#L10-L23)

**Section sources**
- [style.css:183-275](file://pb_public/css/style.css#L183-L275)
- [chat.html:10-56](file://pb_public/chat.html#L10-L56)
- [knowledge.html:10-23](file://pb_public/knowledge.html#L10-L23)
- [settings.html:10-23](file://pb_public/settings.html#L10-L23)

### Session List and Menus
- .session-item: row with name and overflow handling, hover and active states.
- .session-more: trigger for contextual menu.
- .session-menu: absolutely positioned dropdown with shadow and grouped actions.

```mermaid
flowchart TD
Hover["Hover or click 'more'"] --> ShowMenu["Show .session-menu"]
ShowMenu --> Action{"Select action"}
Action --> |Rename| Rename["Open rename flow"]
Action --> |Delete| Delete["Confirm delete"]
Action --> |Close| HideMenu["Hide menu"]
```

**Diagram sources**
- [style.css:287-372](file://pb_public/css/style.css#L287-L372)

**Section sources**
- [style.css:287-372](file://pb_public/css/style.css#L287-L372)

### Chat Interface
- .chat-thread: scrollable message list with spacing.
- .message variants: user (accent bubble), assistant (elevated bubble), error (danger-tinted).
- .chat-input-bar and .composer-shell: bottom composer with grid layout for attach button, textarea, and actions.
- .attach-btn and .image-preview: file attachment affordance and thumbnail preview.
- Markdown helpers: .message-body.markdown styles paragraphs, code blocks, and preformatted text.

```mermaid
sequenceDiagram
participant User as "User"
participant Composer as ".composer-shell"
participant Thread as ".chat-thread"
User->>Composer : Type message / paste image
Composer->>Thread : Append .message-user
Thread-->>User : Scroll to latest
User->>Composer : Attach image
Composer->>Composer : Update .image-preview
User->>Composer : Send
Composer->>Thread : Append .message-assistant
```

**Diagram sources**
- [style.css:383-559](file://pb_public/css/style.css#L383-L559)
- [chat.html:65-90](file://pb_public/chat.html#L65-L90)

**Section sources**
- [style.css:383-559](file://pb_public/css/style.css#L383-L559)
- [chat.html:65-90](file://pb_public/chat.html#L65-L90)

### Settings and Knowledge Sections
- .settings-content: scrollable content area with max-width for readability.
- .settings-section and .settings-card: grouped content with headers and subsections.
- Grid and inline forms: .settings-grid and .settings-inline-form for responsive layouts.
- Lists and rows: .session-row, .local-model-row, .kb-doc-row for structured data display.
- Status messaging: .settings-save-status with success/error states.
- RAG controls and sources: .model-controls, .rag-controls, .sources-panel, .source-item.

```mermaid
classDiagram
class SettingsContent {
+".settings-content"
+".settings-section"
+".settings-card"
+".settings-grid"
+".settings-inline-form"
+".settings-save-status"
}
class KnowledgeUI {
+".kb-browse-row"
+".kb-details"
+".kb-doc-row"
+".kb-result"
}
SettingsContent --> KnowledgeUI : "shared patterns"
```

**Diagram sources**
- [style.css:592-745](file://pb_public/css/style.css#L592-L745)
- [style.css:747-978](file://pb_public/css/style.css#L747-L978)
- [settings.html:26-190](file://pb_public/settings.html#L26-L190)
- [knowledge.html:26-112](file://pb_public/knowledge.html#L26-L112)

**Section sources**
- [style.css:592-745](file://pb_public/css/style.css#L592-L745)
- [style.css:747-978](file://pb_public/css/style.css#L747-L978)
- [settings.html:26-190](file://pb_public/settings.html#L26-L190)
- [knowledge.html:26-112](file://pb_public/knowledge.html#L26-L112)

### Responsive Breakpoints
- Mobile breakpoint at 800px:
  - .layout stacks vertically.
  - .sidebar becomes full-width with bottom border.
  - .chat-thread min-height increases.
  - .message max-width expands.
  - .composer-row adjusts columns and wraps actions.
- Smaller breakpoint at 720px:
  - .settings-content reduces padding.
  - .settings-grid collapses to single column.

```mermaid
flowchart TD
Viewport["@media (max-width: 800px)"] --> StackLayout[".layout -> column"]
StackLayout --> FullWidthSidebar[".sidebar -> full width"]
StackLayout --> AdjustChat[".chat-thread min-height"]
StackLayout --> AdjustMessage[".message max-width"]
StackLayout --> AdjustComposer[".composer-row grid"]
Viewport2["@media (max-width: 720px)"] --> ReducePadding[".settings-content padding"]
Viewport2 --> OneColGrid[".settings-grid -> 1fr"]
```

**Diagram sources**
- [style.css:561-590](file://pb_public/css/style.css#L561-L590)
- [style.css:737-745](file://pb_public/css/style.css#L737-L745)

**Section sources**
- [style.css:561-590](file://pb_public/css/style.css#L561-L590)
- [style.css:737-745](file://pb_public/css/style.css#L737-L745)

### Theme Customization
- All colors and radius are defined as CSS variables in :root.
- To customize the theme, override these variables in a separate stylesheet or inline style block after loading style.css.
- Example customization points:
  - --bg, --bg-alt, --bg-elevated, --bg-hover for surfaces.
  - --border for outlines and dividers.
  - --text and --text-muted for typography contrast.
  - --accent and --accent-hover for primary actions and links.
  - --danger, --warning and their hover variants for semantic states.
  - --radius for consistent corner rounding.

[No sources needed since this section provides general guidance]

### Accessibility Considerations
- Focus states: .text-input:focus uses accent border to indicate focus.
- Disabled states: .btn:disabled and select.text-input:disabled reduce opacity and change cursor.
- ARIA attributes: aria-label used on icon-only buttons (e.g., sidebar toggle/open).
- Keyboard support: Native buttons and inputs inherit keyboard behavior; ensure logical tab order in markup.
- Contrast: Text colors and backgrounds chosen for sufficient contrast in dark theme.

**Section sources**
- [style.css:123-125](file://pb_public/css/style.css#L123-L125)
- [style.css:62-65](file://pb_public/css/style.css#L62-L65)
- [style.css:898-901](file://pb_public/css/style.css#L898-L901)
- [chat.html:17-17](file://pb_public/chat.html#L17-L17)
- [chat.html:59-59](file://pb_public/chat.html#L59-L59)

### Cross-Browser Compatibility
- Uses standard CSS features widely supported in modern browsers:
  - CSS custom properties, flexbox, grid, media queries.
  - appearance:none for select with custom arrow drawn via gradients.
- Avoids vendor prefixes; relies on modern browser baselines.
- System font stack ensures native rendering across platforms.

**Section sources**
- [style.css:22-28](file://pb_public/css/style.css#L22-L28)
- [style.css:888-901](file://pb_public/css/style.css#L888-L901)

## Dependency Analysis
The CSS is self-contained and does not import external stylesheets. Each HTML page includes a single <link rel="stylesheet"> to css/style.css. Some pages append a version query string for cache busting.

```mermaid
graph LR
IndexHTML["index.html"] --> StyleCSS["css/style.css"]
ChatHTML["chat.html"] --> StyleCSS
KnowledgeHTML["knowledge.html"] --> StyleCSS
SettingsHTML["settings.html"] --> StyleCSS
```

**Diagram sources**
- [index.html:7-7](file://pb_public/index.html#L7-L7)
- [chat.html:7-7](file://pb_public/chat.html#L7-L7)
- [knowledge.html:7-7](file://pb_public/knowledge.html#L7-L7)
- [settings.html:7-7](file://pb_public/settings.html#L7-L7)

**Section sources**
- [index.html:7-7](file://pb_public/index.html#L7-L7)
- [chat.html:7-7](file://pb_public/chat.html#L7-L7)
- [knowledge.html:7-7](file://pb_public/knowledge.html#L7-L7)
- [settings.html:7-7](file://pb_public/settings.html#L7-L7)

## Performance Considerations
- Single stylesheet: Reduces HTTP requests and simplifies caching.
- Cache busting: Version query strings (?v=...) used on some pages to force refresh when CSS changes.
- Minimal dependencies: No external CSS frameworks or fonts loaded.
- Efficient selectors: Class-based selectors and simple descendant selectors minimize specificity conflicts.
- Media queries: Only two breakpoints used to keep CSS lean.

Recommendations:
- Keep CSS minified in production builds if possible.
- Use HTTP caching headers for static assets.
- Consider splitting large stylesheets only if necessary; current size is manageable.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Sidebar not collapsing: Ensure .layout has the class sidebar-collapsed and that the toggle button updates it via JavaScript.
- Composer layout misaligned on mobile: Verify media query at 800px applies and that .composer-row grid-template-columns adjust correctly.
- Select arrow missing: Confirm appearance:none and background-image gradient rules are present for select.text-input.
- Focus ring not visible: Check that .text-input:focus sets border-color to var(--accent).
- Menu positioning off-screen: Ensure parent containers do not clip overflow and z-index stacking is correct.

**Section sources**
- [style.css:236-243](file://pb_public/css/style.css#L236-L243)
- [style.css:561-590](file://pb_public/css/style.css#L561-L590)
- [style.css:888-901](file://pb_public/css/style.css#L888-L901)
- [style.css:123-125](file://pb_public/css/style.css#L123-L125)
- [style.css:331-344](file://pb_public/css/style.css#L331-L344)

## Conclusion
The DjamAI PocketBase App V1 employs a clean, token-driven CSS architecture that delivers a consistent dark-themed UI across login, chat, knowledge, and settings pages. By leveraging CSS variables, modular component classes, and targeted media queries, the system remains maintainable, accessible, and performant. Teams can easily customize themes by overriding root variables and extend components by following established naming and composition patterns.

## Appendices

### Quick Reference: Key Classes
- Buttons: .btn, .btn-primary, .btn-danger, .btn-warning, .btn-block
- Forms: .form-group, .text-input, .error-banner, .info-banner
- Auth: .auth-page, .auth-card
- Layout: .layout, .sidebar, .main, .sidebar-nav
- Sessions: .session-list, .session-item, .session-menu
- Chat: .chat-thread, .message, .message-user, .message-assistant, .message-error, .chat-input-bar, .composer-shell, .composer-row, .attach-btn, .image-preview
- Settings/Knowledge: .settings-content, .settings-section, .settings-card, .settings-grid, .settings-inline-form, .settings-save-status, .model-controls, .rag-controls, .sources-panel, .source-item, .kb-browse-row, .kb-details, .kb-doc-row, .kb-result

[No sources needed since this section summarizes without analyzing specific files]