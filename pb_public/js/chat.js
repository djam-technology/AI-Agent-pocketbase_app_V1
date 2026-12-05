(function () {
    "use strict";

    if (!App.requireAuth()) {
        return;
    }

    const userLabelEl = document.getElementById("user-label");
    const sessionListEl = document.getElementById("session-list");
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
    const sourcesPanel = document.getElementById("sources-panel");
    const sourcesList = document.getElementById("sources-list");

    const MODEL_STORAGE_KEY = "pb_app_selected_model";

    let sessions = []; // [{session_id, name, raw_name}]
    let currentSessionId = null;
    let currentSessionName = null; // raw name, or null if never named
    let knowledgeBases = []; // [{company, topic, ...}]
    let chatModels = []; // [{id, provider, label}]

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

    function appendMessage(role, text) {
        const bubble = document.createElement("div");
        bubble.className =
            "message " +
            (role === "user" ? "message-user" : role === "error" ? "message-error" : "message-assistant");
        bubble.textContent = text;
        chatThreadEl.appendChild(bubble);
        chatThreadEl.scrollTop = chatThreadEl.scrollHeight;
        return bubble;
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
        if (provider === "local") {
            return { provider: "local", local_model_id: id };
        }
        return { provider: "online", local_model_id: null };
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
            opt.textContent = model.label;
            modelSelect.appendChild(opt);
        }
        const match = chatModels.find((m) => modelOptionValue(m) === previous);
        modelSelect.value = match ? previous : modelOptionValue(chatModels[0]);
        localStorage.setItem(MODEL_STORAGE_KEY, modelSelect.value);
        setModelHint("");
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
    });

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

    function renderSessionList() {
        sessionListEl.innerHTML = "";
        for (const session of sessions) {
            const item = document.createElement("div");
            item.className = "session-item" + (session.session_id === currentSessionId ? " active" : "");
            item.textContent = session.name;
            item.title = session.name;
            item.addEventListener("click", () => selectSession(session));
            sessionListEl.appendChild(item);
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
                    appendMessage(entry.role, entry.message);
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

    sendForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!currentSessionId) {
            return;
        }

        const text = messageInput.value.trim();
        if (!text) {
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

        messageInput.value = "";
        const hint = chatThreadEl.querySelector(".chat-empty-hint");
        if (hint) {
            hint.remove();
        }
        appendMessage("user", text);
        setInputEnabled(false);

        let loadingBubble = null;
        if (selected.provider === "local") {
            loadingBubble = appendMessage(
                "assistant",
                "Loading local model (first request may take a while)..."
            );
            setModelHint("Starting or switching local llama-server if needed...");
        }

        try {
            if (useRag) {
                const retrieved = await App.retrieveContext(text, {
                    company: company,
                    topic: topic,
                    top_k: 5,
                });
                showSources(retrieved.hits || []);
            } else {
                hideSources();
            }

            const reply = await App.sendMessage(currentSessionId, text, currentSessionName, {
                rag: useRag,
                company: company || null,
                topic: topic || null,
                rag_top_k: 5,
                provider: selected.provider,
                local_model_id: selected.local_model_id,
            });
            if (loadingBubble) {
                loadingBubble.remove();
            }
            appendMessage("assistant", reply);
            setModelHint("");
            await refreshSessions(currentSessionId);
        } catch (err) {
            if (loadingBubble) {
                loadingBubble.remove();
            }
            appendMessage("error", "Error: " + App.errorMessage(err));
            setModelHint("");
        } finally {
            setInputEnabled(true);
            messageInput.focus();
        }
    });

    renderEmptyThread();
    loadChatModels();
    refreshSessions();
})();
