(function () {
    "use strict";

    if (!App.requireAuth()) {
        return;
    }

    const userLabelEl = document.getElementById("user-label");
    const sessionListEl = document.getElementById("session-list");
    const layoutEl = document.querySelector(".layout");
    const sidebarCollapseBtn = document.getElementById("sidebar-collapse");
    const sidebarOpenBtn = document.getElementById("sidebar-open");
    const chatThreadEl = document.getElementById("chat-thread");
    const newChatForm = document.getElementById("new-chat-form");
    const newChatNameInput = document.getElementById("new-chat-name");
    const sendForm = document.getElementById("send-form");
    const messageInput = document.getElementById("message-input");
    const sendBtn = document.getElementById("send-btn");
    const logoutBtn = document.getElementById("logout-btn");
    const ragToggle = document.getElementById("rag-toggle");
    const ragCompany = document.getElementById("rag-company");
    const ragTopic = document.getElementById("rag-topic");
    const ragHint = document.getElementById("rag-hint");
    const modelSelect = document.getElementById("model-select");
    const modelHint = document.getElementById("model-hint");
    const visionHint = document.getElementById("vision-hint");
    const sourcesPanel = document.getElementById("sources-panel");
    const sourcesList = document.getElementById("sources-list");
    const imageInput = document.getElementById("image-input");
    const imagePreview = document.getElementById("image-preview");
    const attachLabel = document.getElementById("attach-label");
    const stopBtn = document.getElementById("stop-btn");

    const MODEL_STORAGE_KEY = "pb_app_selected_model";

    let sessions = []; // [{session_id, name, raw_name}]
    let currentSessionId = null;
    let currentSessionName = null; // raw name, or null if never named
    let knowledgeBases = []; // [{company, topic, ...}]
    let chatModels = []; // [{id, provider, label, vision}]
    let pendingImage = null;
    let activeAbort = null;

    userLabelEl.textContent = App.currentUserLabel();
    logoutBtn.addEventListener("click", App.logout);

    function setInputEnabled(enabled) {
        messageInput.disabled = !enabled;
        sendBtn.disabled = !enabled;
    }

    function renderEmptyThread() {
        chatThreadEl.innerHTML = '<div class="chat-empty-hint">No active chat -- start a New Chat in the sidebar.</div>';
        setInputEnabled(false);
        hideSources();
    }

    function hideSources() {
        sourcesPanel.classList.add("hidden");
        sourcesList.innerHTML = "";
    }

    function showSources(hits) {
        sourcesList.innerHTML = "";
        if (!hits || hits.length === 0) {
            sourcesList.innerHTML = '<div class="source-item">No matching chunks.</div>';
        } else {
            for (const hit of hits) {
                const item = document.createElement("div");
                item.className = "source-item";
                const meta = hit.metadata || {};
                const label = meta.source || meta.type || "chunk";
                item.innerHTML =
                    '<div class="source-meta">score ' +
                    Number(hit.score).toFixed(3) +
                    " · " +
                    label +
                    "</div>" +
                    '<div class="source-text"></div>';
                item.querySelector(".source-text").textContent = hit.text || "";
                sourcesList.appendChild(item);
            }
        }
        sourcesPanel.classList.remove("hidden");
    }

    function escapeHtml(text) {
        return String(text)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
    }

    function renderMarkdown(text) {
        const chunks = escapeHtml(text).split("```");
        let html = "";
        for (let i = 0; i < chunks.length; i += 1) {
            if (i % 2 === 1) {
                const nl = chunks[i].indexOf("\n");
                const body = nl === -1 ? chunks[i] : chunks[i].slice(nl + 1);
                html += "<pre><code>" + body + "</code></pre>";
            } else {
                html += chunks[i]
                    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
                    .replace(/`([^`]+)`/g, "<code>$1</code>")
                    .replace(/\n/g, "<br>");
            }
        }
        return html;
    }

    function replyTableRows(text) {
        const rows = [];
        const lines = String(text || "").split("\n");
        for (let i = 0; i < lines.length; i += 1) {
            const line = lines[i].trim();
            if (!line || line.indexOf("|") === -1 || /^[-|\s:]+$/.test(line)) {
                continue;
            }
            const cells = line.split("|").map(function (cell) {
                return cell.trim();
            }).filter(function (cell, index, all) {
                if (cell) {
                    return true;
                }
                return index !== 0 && index !== all.length - 1;
            });
            if (cells.length) {
                rows.push(cells);
            }
        }
        return rows;
    }

    function csvCell(value) {
        const text = String(value == null ? "" : value);
        if (/[",\n\r]/.test(text)) {
            return '"' + text.replace(/"/g, '""') + '"';
        }
        return text;
    }

    function downloadFile(filename, mime, content) {
        const blob = new Blob([content], { type: mime });
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = filename;
        link.click();
        URL.revokeObjectURL(link.href);
    }

    function exportReplyCsv(text) {
        const rows = replyTableRows(text);
        let csv;
        if (rows.length) {
            csv = rows.map(function (row) {
                return row.map(csvCell).join(",");
            }).join("\r\n");
        } else {
            csv = csvCell(text);
        }
        downloadFile("reply.csv", "text/csv;charset=utf-8", "\uFEFF" + csv);
    }

    function exportReplyWord(text) {
        const rows = replyTableRows(text);
        let body;
        if (rows.length) {
            body = "<table border=\"1\" cellspacing=\"0\" cellpadding=\"4\">" + rows.map(function (row) {
                return "<tr>" + row.map(function (cell) {
                    return "<td>" + String(cell)
                        .replace(/&/g, "&amp;")
                        .replace(/</g, "&lt;")
                        .replace(/>/g, "&gt;") + "</td>";
                }).join("") + "</tr>";
            }).join("") + "</table>";
        } else {
            body = "<p>" + String(text)
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/\n/g, "<br>") + "</p>";
        }
        const html = "<html><head><meta charset=\"utf-8\"></head><body>" + body + "</body></html>";
        downloadFile("reply.doc", "application/msword", html);
    }

    function appendMessage(role, text, imageUrl) {
        const bubble = document.createElement("div");
        bubble.className =
            "message " +
            (role === "user" ? "message-user" : role === "error" ? "message-error" : "message-assistant");
        if (imageUrl) {
            const img = document.createElement("img");
            img.className = "message-image";
            img.alt = "Attached";
            img.src = imageUrl;
            bubble.appendChild(img);
        }
        const body = document.createElement("div");
        body.className = "message-body";
        body.textContent = text;
        bubble.appendChild(body);
        if (role === "assistant") {
            const actions = document.createElement("div");
            actions.className = "message-actions";
            const copyBtn = document.createElement("button");
            copyBtn.type = "button";
            copyBtn.className = "btn";
            copyBtn.textContent = "Copy";
            copyBtn.addEventListener("click", function () {
                const value = body.dataset.raw || body.textContent || "";
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(value);
                }
            });
            const csvBtn = document.createElement("button");
            csvBtn.type = "button";
            csvBtn.className = "btn";
            csvBtn.textContent = "Export to Excel/CSV";
            csvBtn.addEventListener("click", function () {
                exportReplyCsv(body.dataset.raw || body.textContent || "");
            });
            const wordBtn = document.createElement("button");
            wordBtn.type = "button";
            wordBtn.className = "btn";
            wordBtn.textContent = "Export to Word";
            wordBtn.addEventListener("click", function () {
                exportReplyWord(body.dataset.raw || body.textContent || "");
            });
            actions.appendChild(copyBtn);
            actions.appendChild(csvBtn);
            actions.appendChild(wordBtn);
            bubble.appendChild(actions);
        }
        chatThreadEl.appendChild(bubble);
        chatThreadEl.scrollTop = chatThreadEl.scrollHeight;
        return bubble;
    }

    function setBubbleText(bubble, text, asMarkdown) {
        const body = bubble.querySelector(".message-body");
        if (!body) {
            return;
        }
        body.dataset.raw = text;
        if (asMarkdown) {
            body.classList.add("markdown");
            body.innerHTML = renderMarkdown(text);
        } else {
            body.classList.remove("markdown");
            body.textContent = text;
        }
    }

    function setRagHint(message, isError) {
        if (!message) {
            ragHint.classList.add("hidden");
            ragHint.textContent = "";
            return;
        }
        ragHint.textContent = message;
        ragHint.classList.remove("hidden");
        ragHint.classList.toggle("rag-hint-error", !!isError);
    }

    function setModelHint(message, isError) {
        if (!message) {
            modelHint.classList.add("hidden");
            modelHint.textContent = "";
            return;
        }
        modelHint.textContent = message;
        modelHint.classList.remove("hidden");
        modelHint.classList.toggle("rag-hint-error", !!isError);
    }

    function modelOptionValue(model) {
        return model.provider + ":" + model.id;
    }

    function parseSelectedModel() {
        const value = modelSelect.value || "";
        const sep = value.indexOf(":");
        if (sep < 0) {
            return { provider: "online", local_model_id: null };
        }
        const provider = value.slice(0, sep);
        const id = value.slice(sep + 1);
        const option = modelSelect.selectedOptions && modelSelect.selectedOptions[0];
        const vision = !!(option && option.dataset.vision === "1");
        if (provider === "local") {
            return { provider: "local", local_model_id: id, vision: vision };
        }
        return { provider: "online", local_model_id: null, vision: false };
    }

    function resizeComposer() {
        messageInput.style.height = "auto";
        const next = Math.min(Math.max(messageInput.scrollHeight, 60), 180);
        messageInput.style.height = next + "px";
    }

    function refreshVisionHint() {
        attachLabel.style.opacity = "1";
        if (!pendingImage) {
            visionHint.classList.add("hidden");
            visionHint.textContent = "";
            return;
        }
        visionHint.classList.remove("hidden");
        visionHint.classList.remove("rag-hint-error");
        visionHint.textContent = "Tesseract will read this image. The selected model answers from that text.";
    }

    function renderModelSelect() {
        const previous = localStorage.getItem(MODEL_STORAGE_KEY) || "";
        modelSelect.innerHTML = "";
        if (!chatModels.length) {
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "No models enabled — check Settings";
            modelSelect.appendChild(opt);
            setModelHint("Enable Online Models or a local GGUF in Settings.", true);
            return;
        }
        for (const model of chatModels) {
            const opt = document.createElement("option");
            opt.value = modelOptionValue(model);
            opt.textContent = model.label + (model.vision ? " (vision)" : "");
            opt.dataset.vision = model.vision ? "1" : "0";
            modelSelect.appendChild(opt);
        }
        const match = chatModels.find((m) => modelOptionValue(m) === previous);
        modelSelect.value = match ? previous : modelOptionValue(chatModels[0]);
        localStorage.setItem(MODEL_STORAGE_KEY, modelSelect.value);
        setModelHint("");
        refreshVisionHint();
    }

    async function loadChatModels() {
        try {
            const res = await App.listChatModels();
            chatModels = res.models || [];
            renderModelSelect();
        } catch (err) {
            chatModels = [];
            modelSelect.innerHTML = "";
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "Failed to load models";
            modelSelect.appendChild(opt);
            setModelHint("Could not load models: " + App.errorMessage(err), true);
        }
    }

    modelSelect.addEventListener("change", function () {
        if (modelSelect.value) {
            localStorage.setItem(MODEL_STORAGE_KEY, modelSelect.value);
        }
        refreshVisionHint();
    });

    const IMAGE_MAX_BYTES = 8 * 1024 * 1024;
    const IMAGE_TYPES = { "image/png": true, "image/jpeg": true, "image/webp": true };

    function clearPendingImage() {
        pendingImage = null;
        imageInput.value = "";
        imagePreview.innerHTML = "";
        imagePreview.classList.add("hidden");
        refreshVisionHint();
    }

    function showImagePreview(dataUrl) {
        pendingImage = dataUrl;
        imagePreview.innerHTML = "";
        const img = document.createElement("img");
        img.src = dataUrl;
        img.alt = "Attached image preview";
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn";
        remove.textContent = "Remove";
        remove.addEventListener("click", clearPendingImage);
        imagePreview.appendChild(img);
        imagePreview.appendChild(remove);
        imagePreview.classList.remove("hidden");
        refreshVisionHint();
    }

    function acceptImageFile(file) {
        if (!file) {
            return;
        }
        const type = (file.type || "").toLowerCase();
        const name = (file.name || "").toLowerCase();
        const allowedName = /\.(png|jpe?g|webp)$/.test(name);
        if (!IMAGE_TYPES[type] && !(type === "" && allowedName)) {
            imageInput.value = "";
            appendMessage("error", "Only PNG, JPG, JPEG, and WEBP images can be attached.");
            return;
        }
        if (file.size > IMAGE_MAX_BYTES) {
            imageInput.value = "";
            appendMessage("error", "That image is larger than 8 MB. Choose a smaller file.");
            return;
        }
        const reader = new FileReader();
        reader.onload = function () {
            showImagePreview(String(reader.result || ""));
        };
        reader.readAsDataURL(file);
    }

    imageInput.addEventListener("change", function () {
        const file = imageInput.files && imageInput.files[0];
        if (!file) {
            return;
        }
        acceptImageFile(file);
    });

    messageInput.addEventListener("paste", function (event) {
        const items = event.clipboardData && event.clipboardData.items;
        if (!items) {
            return;
        }
        for (let i = 0; i < items.length; i += 1) {
            const item = items[i];
            if (item.kind === "file" && item.type && item.type.indexOf("image/") === 0) {
                const file = item.getAsFile();
                if (file) {
                    event.preventDefault();
                    acceptImageFile(file);
                }
                return;
            }
        }
    });

    messageInput.addEventListener("input", resizeComposer);

    function uniqueCompanies() {
        const seen = new Set();
        const out = [];
        for (const kb of knowledgeBases) {
            if (!seen.has(kb.company)) {
                seen.add(kb.company);
                out.push(kb.company);
            }
        }
        return out;
    }

    function topicsForCompany(company) {
        return knowledgeBases
            .filter(function (kb) {
                return kb.company === company;
            })
            .map(function (kb) {
                return kb.topic;
            });
    }

    function fillSelect(selectEl, values, placeholder) {
        const previous = selectEl.value;
        selectEl.innerHTML = "";
        const empty = document.createElement("option");
        empty.value = "";
        empty.textContent = placeholder;
        selectEl.appendChild(empty);
        for (const value of values) {
            const opt = document.createElement("option");
            opt.value = value;
            opt.textContent = value;
            selectEl.appendChild(opt);
        }
        if (previous && values.indexOf(previous) !== -1) {
            selectEl.value = previous;
        }
    }

    function refreshTopicOptions() {
        const company = ragCompany.value;
        const topics = company ? topicsForCompany(company) : [];
        fillSelect(ragTopic, topics, "Topic");
        ragTopic.disabled = !ragToggle.checked || !company || topics.length === 0;
    }

    async function loadKnowledgeBasesForRag() {
        setRagHint("Loading knowledge bases...", false);
        try {
            knowledgeBases = await App.listKnowledgeBases();
        } catch (err) {
            knowledgeBases = [];
            setRagHint("Could not load KBs: " + App.errorMessage(err), true);
            ragCompany.disabled = true;
            ragTopic.disabled = true;
            return;
        }

        const companies = uniqueCompanies();
        fillSelect(ragCompany, companies, "Company");
        ragCompany.disabled = !ragToggle.checked || companies.length === 0;
        refreshTopicOptions();

        if (companies.length === 0) {
            setRagHint(
                "No knowledge bases for your company yet. Build one on the Knowledge page "
                    + "(both users need the same company in Settings).",
                true
            );
            return;
        }
        setRagHint("", false);
    }

    ragToggle.addEventListener("change", async function () {
        if (ragToggle.checked) {
            await loadKnowledgeBasesForRag();
        } else {
            ragCompany.disabled = true;
            ragTopic.disabled = true;
            setRagHint("", false);
        }
    });

    ragCompany.addEventListener("change", refreshTopicOptions);

    function closeSessionMenus() {
        sessionListEl.querySelectorAll(".session-menu").forEach(function (menu) {
            menu.remove();
        });
        sessionListEl.querySelectorAll(".menu-open").forEach(function (item) {
            item.classList.remove("menu-open");
        });
    }

    function renderSessionList() {
        sessionListEl.innerHTML = "";
        for (const session of sessions) {
            const item = document.createElement("div");
            item.className = "session-item" + (session.session_id === currentSessionId ? " active" : "");
            item.title = session.name;
            const name = document.createElement("span");
            name.className = "session-item-name";
            name.textContent = session.name;
            const more = document.createElement("button");
            more.type = "button";
            more.className = "session-more";
            more.textContent = "⋯";
            more.title = "Chat actions";
            more.setAttribute("aria-label", "Chat actions");
            more.addEventListener("click", function (event) {
                event.stopPropagation();
                const already = item.classList.contains("menu-open");
                closeSessionMenus();
                if (already) {
                    return;
                }
                item.classList.add("menu-open");
                const menu = document.createElement("div");
                menu.className = "session-menu";
                menu.appendChild(menuAction("Rename", function () {
                    renameChat(session);
                }));
                menu.appendChild(menuAction("Share", function () {
                    shareChat(session);
                }));
                menu.appendChild(menuAction("Delete", function () {
                    deleteChat(session);
                }, true));
                item.appendChild(menu);
            });
            item.addEventListener("click", function () {
                closeSessionMenus();
                selectSession(session);
            });
            item.appendChild(name);
            item.appendChild(more);
            sessionListEl.appendChild(item);
        }
    }

    function menuAction(label, onClick, danger) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        if (danger) {
            button.className = "danger";
        }
        button.addEventListener("click", function (event) {
            event.stopPropagation();
            closeSessionMenus();
            onClick();
        });
        return button;
    }

    document.addEventListener("click", closeSessionMenus);

    function setSidebarCollapsed(collapsed) {
        layoutEl.classList.toggle("sidebar-collapsed", collapsed);
        sidebarOpenBtn.classList.toggle("hidden", !collapsed);
        localStorage.setItem("pb_chat_sidebar_collapsed", collapsed ? "1" : "0");
    }

    sidebarCollapseBtn.addEventListener("click", function () {
        setSidebarCollapsed(true);
    });
    sidebarOpenBtn.addEventListener("click", function () {
        setSidebarCollapsed(false);
    });
    if (localStorage.getItem("pb_chat_sidebar_collapsed") === "1") {
        setSidebarCollapsed(true);
    }

    async function renameChat(session) {
        const next = window.prompt("Rename chat", session.name);
        if (next === null) {
            return;
        }
        const name = next.trim();
        if (!name) {
            return;
        }
        try {
            await App.renameSession(session.session_id, name);
            if (currentSessionId === session.session_id) {
                currentSessionName = name;
            }
            await refreshSessions(currentSessionId);
        } catch (err) {
            appendMessage("error", "Failed to rename chat: " + App.errorMessage(err));
        }
    }

    async function shareChat(session) {
        try {
            const history = await App.loadHistory(session.session_id);
            const text = history
                .map(function (entry) {
                    return (entry.role === "user" ? "You" : "Assistant") + ": " + entry.message;
                })
                .join("\n\n");
            const payload = session.name + "\n\n" + (text || "(empty chat)");
            if (navigator.share) {
                await navigator.share({ title: session.name, text: payload });
                return;
            }
            await navigator.clipboard.writeText(payload);
            appendMessage("assistant", "Chat copied. Paste it where you want to share it.");
        } catch (err) {
            if (err && err.name === "AbortError") {
                return;
            }
            appendMessage("error", "Failed to share chat: " + App.errorMessage(err));
        }
    }

    async function deleteChat(session) {
        const confirmed = window.confirm('Delete "' + session.name + '"? This cannot be undone.');
        if (!confirmed) {
            return;
        }
        try {
            await App.deleteSession(session.session_id);
            if (currentSessionId === session.session_id) {
                currentSessionId = null;
                currentSessionName = null;
                renderEmptyThread();
            }
            await refreshSessions();
        } catch (err) {
            appendMessage("error", "Failed to delete chat: " + App.errorMessage(err));
        }
    }

    async function refreshSessions(selectSessionId) {
        try {
            sessions = await App.listSessions();
        } catch (err) {
            appendMessage("error", "Failed to load sessions: " + App.errorMessage(err));
            return;
        }

        if (selectSessionId) {
            const match = sessions.find((s) => s.session_id === selectSessionId);
            if (match) {
                await selectSession(match, { skipRender: true });
            }
        } else if (!currentSessionId && sessions.length > 0) {
            await selectSession(sessions[0], { skipRender: true });
        }

        renderSessionList();
    }

    async function selectSession(session, opts) {
        currentSessionId = session.session_id;
        currentSessionName = session.raw_name;

        chatThreadEl.innerHTML = "";
        hideSources();
        setInputEnabled(true);

        try {
            const history = await App.loadHistory(currentSessionId);
            if (history.length === 0) {
                chatThreadEl.innerHTML = '<div class="chat-empty-hint">Say hello to start this chat.</div>';
            } else {
                for (const entry of history) {
                    const bubble = appendMessage(entry.role, entry.message);
                    if (entry.role === "assistant") {
                        setBubbleText(bubble, entry.message, true);
                    }
                }
            }
        } catch (err) {
            appendMessage("error", "Failed to load history: " + App.errorMessage(err));
        }

        if (!opts || !opts.skipRender) {
            renderSessionList();
        }
        messageInput.focus();
    }

    newChatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const name = newChatNameInput.value.trim() || null;
        newChatNameInput.value = "";

        const sessionId = App.newSessionId();
        currentSessionId = sessionId;
        currentSessionName = name;

        sessions = [{ session_id: sessionId, name: name || sessionId, raw_name: name }, ...sessions];
        renderSessionList();

        chatThreadEl.innerHTML = '<div class="chat-empty-hint">Say hello to start this chat.</div>';
        hideSources();
        setInputEnabled(true);
        messageInput.focus();
    });

    messageInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendForm.requestSubmit();
        }
    });

    async function dropLastTurn() {
        const rows = await App.listHistoryRecords(currentSessionId);
        const last = rows[rows.length - 1];
        const prev = rows[rows.length - 2];
        if (last && last.role === "assistant") {
            await App.deleteHistoryRecord(last.id);
        }
        if (prev && prev.role === "user") {
            await App.deleteHistoryRecord(prev.id);
        }
    }

    async function sendTurn(text, imageUrl) {
        if (!currentSessionId) {
            return;
        }
        const useRag = ragToggle.checked;
        const company = ragCompany.value.trim();
        const topic = ragTopic.value.trim();
        if (useRag && (!company || !topic)) {
            appendMessage("error", "RAG is on: select both Company and Topic in the sidebar.");
            return;
        }
        const selected = parseSelectedModel();
        if (!modelSelect.value) {
            appendMessage("error", "Select a language model in the sidebar (or enable one in Settings).");
            return;
        }

        if (useRag) {
            try {
                const retrieved = await App.retrieveContext(text || "image", {
                    company: company,
                    topic: topic,
                    top_k: 5,
                });
                showSources(retrieved.hits || []);
            } catch (err) {
                hideSources();
                appendMessage("error", "RAG retrieve failed: " + App.errorMessage(err));
                return;
            }
        } else {
            hideSources();
        }

        const hint = chatThreadEl.querySelector(".chat-empty-hint");
        if (hint) {
            hint.remove();
        }
        appendMessage("user", text || "[image]", imageUrl);
        const assistant = appendMessage("assistant", "");
        setInputEnabled(false);
        stopBtn.classList.remove("hidden");
        if (selected.provider === "local") {
            setBubbleText(assistant, "Loading local model (first request may take a while)...", false);
            setModelHint("Starting or switching local llama-server if needed...");
        }

        activeAbort = new AbortController();
        let stopped = false;
        stopBtn.onclick = function () {
            stopped = true;
            activeAbort.abort();
        };
        try {
            const reply = await App.streamMessage(currentSessionId, text, currentSessionName, {
                rag: useRag,
                company: company || null,
                topic: topic || null,
                rag_top_k: 5,
                provider: selected.provider,
                local_model_id: selected.local_model_id,
                imageDataUrl: imageUrl,
                signal: activeAbort.signal,
                onDelta: function (soFar) {
                    setBubbleText(assistant, soFar, false);
                },
            });
            setBubbleText(assistant, reply || "(empty reply)", true);
            const regen = document.createElement("button");
            regen.type = "button";
            regen.className = "btn";
            regen.textContent = "Regenerate";
            regen.addEventListener("click", async function () {
                regen.disabled = true;
                try {
                    await dropLastTurn();
                    assistant.remove();
                    const userBubbles = chatThreadEl.querySelectorAll(".message-user");
                    const lastUser = userBubbles[userBubbles.length - 1];
                    if (lastUser) {
                        lastUser.remove();
                    }
                    await sendTurn(text, imageUrl);
                } catch (err) {
                    appendMessage("error", "Regenerate failed: " + App.errorMessage(err));
                }
            });
            const actions = assistant.querySelector(".message-actions");
            if (actions) {
                actions.appendChild(regen);
            }
            setModelHint("");
            await refreshSessions(currentSessionId);
        } catch (err) {
            if (stopped || err.name === "AbortError") {
                const body = assistant.querySelector(".message-body");
                const partial = (body && body.dataset.raw) || "";
                setBubbleText(
                    assistant,
                    (partial ? partial + "\n\n" : "") + "[stopped]",
                    false
                );
            } else {
                const partial = err.partial || "";
                if (!partial) {
                    assistant.remove();
                } else {
                    setBubbleText(assistant, partial, true);
                }
                appendMessage("error", "Error: " + App.errorMessage(err));
            }
            setModelHint("");
        } finally {
            activeAbort = null;
            stopBtn.classList.add("hidden");
            setInputEnabled(true);
            messageInput.focus();
        }
    }

    sendForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!currentSessionId || activeAbort) {
            return;
        }
        const text = messageInput.value.trim();
        const imageUrl = pendingImage;
        if (!text && !imageUrl) {
            return;
        }
        messageInput.value = "";
        clearPendingImage();
        await sendTurn(text, imageUrl);
    });

    renderEmptyThread();
    loadChatModels();
    refreshSessions();
})();
