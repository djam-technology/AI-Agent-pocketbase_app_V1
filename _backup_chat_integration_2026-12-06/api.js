// Shared PocketBase SDK wrapper + helpers used by login.js/chat.js/settings.js/knowledge.js.
// Loaded (as a plain script, not a module) after vendor/pocketbase.umd.js, so
// the global `PocketBase` constructor from that file is already available.
//
// Auth + chathistory CRUD still go straight to PocketBase.
// Chat / RAG retrieve / KB build go to the FastAPI sidecar (see FastAPI_services/).
(function () {
    "use strict";

    const pb = new PocketBase(window.location.origin);
    const AI_SERVICE_URL =
        window.AI_SERVICE_URL || "http://127.0.0.1:8001";

    function requireAuth() {
        if (!pb.authStore.isValid) {
            window.location.href = "index.html";
            return false;
        }
        return true;
    }

    function redirectIfLoggedIn(target) {
        if (pb.authStore.isValid) {
            window.location.href = target;
        }
    }

    function currentUserId() {
        return pb.authStore.record ? pb.authStore.record.id : null;
    }

    function currentUserLabel() {
        const record = pb.authStore.record;
        if (!record) {
            return "";
        }
        return record.fullname || record.email || record.id;
    }

    function logout() {
        pb.authStore.clear();
        window.location.href = "index.html";
    }

    function showBanner(el, message) {
        if (!el) {
            return;
        }
        el.textContent = message;
        el.classList.remove("hidden");
    }

    function hideBanner(el) {
        if (!el) {
            return;
        }
        el.classList.add("hidden");
        el.textContent = "";
    }

    function errorMessage(err) {
        if (err && err.response && err.response.message) {
            return err.response.message;
        }
        if (err && err.detail) {
            return typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
        }
        if (err && err.message) {
            return err.message;
        }
        return String(err);
    }

    function newSessionId() {
        const uuid =
            window.crypto && window.crypto.randomUUID
                ? window.crypto.randomUUID()
                : Date.now() + "-" + Math.random().toString(16).slice(2);
        return "session_" + uuid;
    }

    function authHeaders(extra) {
        const headers = Object.assign({}, extra || {});
        const token = pb.authStore.token;
        if (token) {
            headers.Authorization = "Bearer " + token;
        }
        return headers;
    }

    async function aiFetch(path, options) {
        const opts = options || {};
        const headers = authHeaders(opts.headers);
        const res = await fetch(AI_SERVICE_URL + path, {
            method: opts.method || "GET",
            headers: headers,
            body: opts.body,
        });
        let data = null;
        const text = await res.text();
        if (text) {
            try {
                data = JSON.parse(text);
            } catch (_err) {
                data = { detail: text };
            }
        }
        if (!res.ok) {
            const err = new Error(
                (data && (data.detail || data.message)) ||
                    "AI service error " + res.status
            );
            err.status = res.status;
            err.detail = data && data.detail;
            err.response = data;
            throw err;
        }
        return data;
    }

    // ------------------------------------------------------------------
    // chathistory helpers (mirror PocketBaseClient.list_sessions /
    // load_chat_history / clear_history / delete_session)
    // ------------------------------------------------------------------
    async function listSessions() {
        const uid = currentUserId();
        const rows = await pb.collection("chathistory").getFullList({
            filter: pb.filter("user = {:uid}", { uid: uid }),
            sort: "-created",
        });

        const seen = new Set();
        const sessions = [];
        for (const row of rows) {
            if (!seen.has(row.session_id)) {
                seen.add(row.session_id);
                sessions.push({
                    session_id: row.session_id,
                    name: row.session_name || row.session_id,
                    raw_name: row.session_name || null,
                });
            }
        }
        return sessions;
    }

    async function loadHistory(sessionId) {
        const uid = currentUserId();
        const rows = await pb.collection("chathistory").getFullList({
            filter: pb.filter("user = {:uid} && session_id = {:sid} && role != 'system'", {
                uid: uid,
                sid: sessionId,
            }),
            sort: "created",
        });
        return rows.map((row) => ({ role: row.role, message: row.message }));
    }

    async function clearHistory(sessionId) {
        const uid = currentUserId();
        const rows = await pb.collection("chathistory").getFullList({
            filter: pb.filter("user = {:uid} && session_id = {:sid}", {
                uid: uid,
                sid: sessionId,
            }),
        });
        for (const row of rows) {
            await pb.collection("chathistory").delete(row.id);
        }
    }

    // Functionally identical to clearHistory in this schema -- kept as a
    // separate name to mirror PocketBaseClient.delete_session's intent.
    async function deleteSession(sessionId) {
        return clearHistory(sessionId);
    }

    // Chat / RAG / KB build -- FastAPI sidecar (requires Authorization).
    async function sendMessage(sessionId, message, sessionName, options) {
        const opts = options || {};
        const body = {
            session_id: sessionId,
            message: message,
            rag: !!opts.rag,
            rag_top_k: opts.rag_top_k || 5,
            provider: opts.provider === "local" ? "local" : "online",
        };
        if (sessionName) {
            body.session_name = sessionName;
        }
        if (opts.company) {
            body.company = opts.company;
        }
        if (opts.topic) {
            body.topic = opts.topic;
        }
        if (body.provider === "local" && opts.local_model_id) {
            body.local_model_id = opts.local_model_id;
        }
        const res = await aiFetch("/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        return res.reply;
    }

    async function listChatModels() {
        return aiFetch("/models", { method: "GET" });
    }

    async function getSettingsModels() {
        return aiFetch("/settings/models", { method: "GET" });
    }

    async function setOnlineModelsEnabled(enabled) {
        return aiFetch("/settings/models/online", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ enabled: !!enabled }),
        });
    }

    async function addLocalModel(displayName, file) {
        const form = new FormData();
        form.append("display_name", displayName);
        form.append("file", file);
        return aiFetch("/settings/models/local", {
            method: "POST",
            body: form,
        });
    }

    async function updateLocalModel(modelId, fields) {
        const payload = {};
        if (fields.display_name !== undefined) {
            payload.display_name = fields.display_name;
        }
        if (fields.enabled !== undefined) {
            payload.enabled = !!fields.enabled;
        }
        return aiFetch("/settings/models/local/" + encodeURIComponent(modelId), {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
    }

    async function deleteLocalModel(modelId) {
        return aiFetch("/settings/models/local/" + encodeURIComponent(modelId), {
            method: "DELETE",
        });
    }

    async function retrieveContext(query, options) {
        const opts = options || {};
        const body = {
            query: query,
            top_k: opts.top_k || 5,
        };
        if (opts.company) {
            body.company = opts.company;
        }
        if (opts.topic) {
            body.topic = opts.topic;
        }
        return aiFetch("/retrieve", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
    }

    async function buildKnowledgeBase(formData) {
        return aiFetch("/build", {
            method: "POST",
            body: formData,
        });
    }

    // ------------------------------------------------------------------
    // Knowledge bases (documents + embeddings, scoped by company)
    // Users in the same company share that company's knowledge bases.
    // ------------------------------------------------------------------
    function _kbKey(company, topic) {
        return company + "\0" + topic;
    }

    function currentUserCompany() {
        const cached = normalizeUserRecord(pb.authStore.record);
        return cached && cached.company ? cached.company.trim() : "";
    }

    async function resolveUserCompany() {
        let company = currentUserCompany();
        if (company) {
            return company;
        }
        try {
            const profile = normalizeUserRecord(await getProfile());
            company = profile && profile.company ? profile.company.trim() : "";
        } catch (_err) {
            company = "";
        }
        return company;
    }

    async function listKnowledgeBases() {
        const company = await resolveUserCompany();
        if (!company) {
            return [];
        }

        const docs = await pb.collection("documents").getFullList({
            filter: pb.filter("company = {:company}", { company: company }),
            sort: "-created",
        });

        const map = new Map();
        for (const doc of docs) {
            const docCompany = (doc.company || "").trim();
            const topic = (doc.topic || "").trim();
            if (!docCompany || !topic) {
                continue;
            }
            const key = _kbKey(docCompany, topic);
            if (!map.has(key)) {
                map.set(key, {
                    company: docCompany,
                    topic: topic,
                    documents: [],
                    document_count: 0,
                    processed_count: 0,
                });
            }
            const entry = map.get(key);
            entry.documents.push({
                id: doc.id,
                title: doc.title || "(untitled)",
                description: doc.description || "",
                processed: !!doc.processed,
                created: doc.created,
                file: doc.file || null,
                owner_user: doc.user || null,
            });
            entry.document_count += 1;
            if (doc.processed) {
                entry.processed_count += 1;
            }
        }

        return Array.from(map.values()).sort(function (a, b) {
            if (a.company !== b.company) {
                return a.company.localeCompare(b.company);
            }
            return a.topic.localeCompare(b.topic);
        });
    }

    async function getKnowledgeBaseDetails(company, topic) {
        const userCompany = await resolveUserCompany();
        if (!userCompany) {
            throw new Error("Your profile has no company set. Update it in Settings.");
        }
        if ((company || "").trim() !== userCompany) {
            throw new Error("You can only view knowledge bases for your own company.");
        }

        const docs = await pb.collection("documents").getFullList({
            filter: pb.filter("company = {:company} && topic = {:topic}", {
                company: company,
                topic: topic,
            }),
            sort: "-created",
        });

        let chunkCount = 0;
        try {
            const embPage = await pb.collection("embeddings").getList(1, 1, {
                filter: pb.filter("company = {:company} && topic = {:topic}", {
                    company: company,
                    topic: topic,
                }),
            });
            chunkCount = embPage.totalItems || 0;
        } catch (_err) {
            chunkCount = 0;
        }

        return {
            company: company,
            topic: topic,
            document_count: docs.length,
            processed_count: docs.filter(function (d) {
                return d.processed;
            }).length,
            chunk_count: chunkCount,
            documents: docs.map(function (doc) {
                return {
                    id: doc.id,
                    title: doc.title || "(untitled)",
                    description: doc.description || "",
                    processed: !!doc.processed,
                    created: doc.created,
                    file: doc.file || null,
                    owner_user: doc.user || null,
                };
            }),
        };
    }

    async function deleteDocument(documentId) {
        const uid = currentUserId();
        const userCompany = await resolveUserCompany();
        if (!documentId) {
            throw new Error("documentId is required.");
        }
        if (!userCompany) {
            throw new Error("Your profile has no company set.");
        }

        const doc = await pb.collection("documents").getOne(documentId);
        if ((doc.company || "").trim() !== userCompany) {
            throw new Error("You can only delete documents that belong to your company.");
        }

        // An unprocessed document has no complete embedding set. Delete it
        // directly so a missing/hidden embeddings list cannot block cleanup.
        const chunks = doc.processed
            ? await pb.collection("embeddings").getFullList({
                  filter: pb.filter("document = {:doc}", { doc: documentId }),
              })
            : [];
        for (const chunk of chunks) {
            await pb.collection("embeddings").delete(chunk.id);
        }

        try {
            await pb.collection("documents").delete(documentId);
        } catch (err) {
            if (err && err.status === 404) {
                throw new Error(
                    "PocketBase rejected the delete. Set the documents collection Delete API rule to " +
                        '`@request.auth.id != "" && company = @request.auth.company`.'
                );
            }
            throw err;
        }
        return { deleted_chunks: chunks.length, deleted_by: uid };
    }

    async function getProfile() {
        const uid = currentUserId();
        if (!uid) {
            throw new Error("Not logged in.");
        }

        // authRefresh is the most reliable way for a user to read their own
        // record (works even when users View/List rules are locked down).
        try {
            const authData = await pb.collection("users").authRefresh();
            const record = authData && (authData.record || authData.model);
            if (record) {
                return record;
            }
        } catch (_err) {
            // fall through
        }

        try {
            return await pb.collection("users").getOne(uid);
        } catch (_err) {
            if (pb.authStore.record) {
                return pb.authStore.record;
            }
            throw _err;
        }
    }

    function normalizeUserRecord(user) {
        if (!user) {
            return null;
        }
        // Ensure we always work with a plain object (SDK versions differ).
        const plain =
            typeof user === "object"
                ? Object.assign({}, user)
                : null;
        if (!plain) {
            return null;
        }
        return {
            id: plain.id || "",
            fullname: plain.fullname || "",
            email: plain.email || "",
            company: plain.company || "",
            role: plain.role || "",
            phone:
                plain.phone === null || plain.phone === undefined
                    ? ""
                    : String(plain.phone),
        };
    }

    async function updateProfile(fields) {
        const uid = currentUserId();
        if (!uid) {
            throw new Error("Not logged in.");
        }
        const payload = {};
        if (fields.fullname !== undefined) {
            payload.fullname = fields.fullname;
        }
        if (fields.company !== undefined) {
            payload.company = fields.company;
        }
        if (fields.role !== undefined) {
            payload.role = fields.role;
        }
        if (fields.phone !== undefined) {
            payload.phone = fields.phone === "" || fields.phone === null ? null : fields.phone;
        }
        if (fields.email !== undefined && fields.email !== "") {
            payload.email = fields.email;
        }
        if (fields.password) {
            payload.oldPassword = fields.oldPassword || "";
            payload.password = fields.password;
            payload.passwordConfirm = fields.passwordConfirm || fields.password;
        }

        const updated = await pb.collection("users").update(uid, payload);
        // Keep the auth store's cached record in sync for the sidebar label.
        if (pb.authStore.record) {
            pb.authStore.save(pb.authStore.token, updated);
        }
        return updated;
    }

    window.App = {
        pb: pb,
        AI_SERVICE_URL: AI_SERVICE_URL,
        requireAuth: requireAuth,
        redirectIfLoggedIn: redirectIfLoggedIn,
        currentUserId: currentUserId,
        currentUserLabel: currentUserLabel,
        logout: logout,
        showBanner: showBanner,
        hideBanner: hideBanner,
        errorMessage: errorMessage,
        newSessionId: newSessionId,
        listSessions: listSessions,
        loadHistory: loadHistory,
        clearHistory: clearHistory,
        deleteSession: deleteSession,
        sendMessage: sendMessage,
        listChatModels: listChatModels,
        getSettingsModels: getSettingsModels,
        setOnlineModelsEnabled: setOnlineModelsEnabled,
        addLocalModel: addLocalModel,
        updateLocalModel: updateLocalModel,
        deleteLocalModel: deleteLocalModel,
        retrieveContext: retrieveContext,
        buildKnowledgeBase: buildKnowledgeBase,
        listKnowledgeBases: listKnowledgeBases,
        getKnowledgeBaseDetails: getKnowledgeBaseDetails,
        deleteDocument: deleteDocument,
        getProfile: getProfile,
        normalizeUserRecord: normalizeUserRecord,
        updateProfile: updateProfile,
    };
})();
