(function () {
    "use strict";

    if (!App.requireAuth()) {
        return;
    }

    const userLabelEl = document.getElementById("user-label");
    const logoutBtn = document.getElementById("logout-btn");
    const form = document.getElementById("kb-form");
    const fileInput = document.getElementById("kb-file");
    const companyInput = document.getElementById("kb-company");
    const topicInput = document.getElementById("kb-topic");
    const descriptionInput = document.getElementById("kb-description");
    const uploadCheckbox = document.getElementById("kb-upload-file");
    const embeddingProviderInput = document.getElementById("kb-embedding-provider");
    const localEmbeddingGroup = document.getElementById("kb-local-embedding-model-group");
    const localEmbeddingModelInput = document.getElementById("kb-local-embedding-model");
    const buildBtn = document.getElementById("kb-build-btn");
    const statusEl = document.getElementById("kb-status");
    const resultEl = document.getElementById("kb-result");

    const browseStatusEl = document.getElementById("browse-status");
    const kbSelect = document.getElementById("kb-select");
    const kbRefreshBtn = document.getElementById("kb-refresh-btn");
    const kbDetails = document.getElementById("kb-details");
    const kbDetailsSummary = document.getElementById("kb-details-summary");
    const kbDetailsDocs = document.getElementById("kb-details-docs");

    let knowledgeBases = [];

    userLabelEl.textContent = App.currentUserLabel();
    logoutBtn.addEventListener("click", App.logout);

    async function prefillCompanyFromUser() {
        // Prefer the login session, then a live profile refresh.
        const cached = App.normalizeUserRecord(App.pb.authStore.record);
        if (cached && cached.company) {
            companyInput.value = cached.company;
        }
        try {
            const user = App.normalizeUserRecord(await App.getProfile());
            if (user && user.company) {
                companyInput.value = user.company;
            }
        } catch (_err) {
            // Keep whatever we already filled from the auth store.
        }
    }

    function setStatus(el, message, isError) {
        if (!message) {
            el.classList.add("hidden");
            el.textContent = "";
            return;
        }
        el.textContent = message;
        el.classList.remove("hidden", "error-banner", "info-banner");
        el.classList.add(isError ? "error-banner" : "info-banner");
    }

    function updateEmbeddingOptions() {
        const useLocal = embeddingProviderInput.value === "local";
        localEmbeddingGroup.classList.toggle("hidden", !useLocal);
        localEmbeddingModelInput.disabled = !useLocal;
    }

    function kbOptionValue(company, topic) {
        return company + "||" + topic;
    }

    function parseKbOptionValue(value) {
        const parts = value.split("||");
        return { company: parts[0] || "", topic: parts.slice(1).join("||") };
    }

    async function refreshKnowledgeList(preferValue) {
        setStatus(browseStatusEl, "Loading knowledge bases...", false);
        kbDetails.classList.add("hidden");
        try {
            knowledgeBases = await App.listKnowledgeBases();
        } catch (err) {
            knowledgeBases = [];
            setStatus(browseStatusEl, "Failed to load: " + App.errorMessage(err), true);
            kbSelect.innerHTML = '<option value="">Select a knowledge base...</option>';
            return;
        }

        const previous = preferValue || kbSelect.value;
        kbSelect.innerHTML = '<option value="">Select a knowledge base...</option>';
        for (const kb of knowledgeBases) {
            const opt = document.createElement("option");
            opt.value = kbOptionValue(kb.company, kb.topic);
            opt.textContent =
                kb.company +
                " / " +
                kb.topic +
                " (" +
                kb.document_count +
                " doc" +
                (kb.document_count === 1 ? "" : "s") +
                ")";
            kbSelect.appendChild(opt);
        }

        if (knowledgeBases.length === 0) {
            setStatus(
                browseStatusEl,
                "No knowledge bases for your company yet. Build one below "
                    + "(company must match your profile), or check that both users "
                    + "have the same company string in Settings.",
                false
            );
            return;
        }

        setStatus(browseStatusEl, "", false);
        if (previous && Array.from(kbSelect.options).some(function (o) { return o.value === previous; })) {
            kbSelect.value = previous;
            await showSelectedDetails();
        }
    }

    async function showSelectedDetails() {
        const value = kbSelect.value;
        if (!value) {
            kbDetails.classList.add("hidden");
            return;
        }

        const parsed = parseKbOptionValue(value);
        setStatus(browseStatusEl, "Loading details...", false);
        try {
            const details = await App.getKnowledgeBaseDetails(parsed.company, parsed.topic);
            kbDetailsSummary.innerHTML =
                "<strong>" +
                details.company +
                " / " +
                details.topic +
                "</strong><br>" +
                details.document_count +
                " document(s), " +
                details.processed_count +
                " processed, " +
                details.chunk_count +
                " embedding chunk(s)";

            if (details.document_count > 0 && details.chunk_count === 0) {
                setStatus(
                    browseStatusEl,
                    "Documents are visible but 0 embedding chunks are. "
                        + "Update the embeddings collection List/View rule to: "
                        + '@request.auth.id != "" && company = @request.auth.company',
                    true
                );
            } else {
                setStatus(browseStatusEl, "", false);
            }
            kbDetailsDocs.innerHTML = "";
            if (details.documents.length === 0) {
                kbDetailsDocs.innerHTML = '<p class="kb-empty">No documents in this knowledge base.</p>';
            } else {
                for (const doc of details.documents) {
                    const row = document.createElement("div");
                    row.className = "kb-doc-row";

                    const info = document.createElement("div");
                    info.className = "kb-doc-info";

                    const titleEl = document.createElement("div");
                    titleEl.className = "kb-doc-title";
                    titleEl.textContent = doc.title;
                    info.appendChild(titleEl);

                    if (doc.description) {
                        const descEl = document.createElement("div");
                        descEl.className = "kb-doc-description";
                        descEl.textContent = doc.description;
                        info.appendChild(descEl);
                    }

                    const metaEl = document.createElement("div");
                    metaEl.className = "kb-doc-meta";
                    metaEl.textContent =
                        (doc.processed ? "processed" : "not processed") +
                        (doc.created ? " · " + doc.created : "") +
                        " · id " +
                        doc.id;
                    info.appendChild(metaEl);

                    const actions = document.createElement("div");
                    actions.className = "kb-doc-actions";
                    const deleteBtn = document.createElement("button");
                    deleteBtn.type = "button";
                    deleteBtn.className = "btn btn-danger";
                    deleteBtn.textContent = "Delete";
                    deleteBtn.addEventListener("click", function () {
                        onDeleteDocument(doc, parsed);
                    });
                    actions.appendChild(deleteBtn);

                    row.appendChild(info);
                    row.appendChild(actions);
                    kbDetailsDocs.appendChild(row);
                }
            }
            kbDetails.classList.remove("hidden");
            setStatus(browseStatusEl, "", false);
        } catch (err) {
            kbDetails.classList.add("hidden");
            setStatus(browseStatusEl, "Failed to load details: " + App.errorMessage(err), true);
        }
    }

    async function onDeleteDocument(doc, kb) {
        const confirmed = window.confirm(
            'Delete document "' +
                doc.title +
                '" and all of its embedding chunks? This cannot be undone.'
        );
        if (!confirmed) {
            return;
        }

        setStatus(browseStatusEl, "Deleting...", false);
        try {
            const result = await App.deleteDocument(doc.id);
            setStatus(
                browseStatusEl,
                'Deleted "' +
                    doc.title +
                    '" (' +
                    result.deleted_chunks +
                    " chunk(s) removed).",
                false
            );
            await refreshKnowledgeList(kbOptionValue(kb.company, kb.topic));
        } catch (err) {
            setStatus(browseStatusEl, "Failed to delete: " + App.errorMessage(err), true);
        }
    }

    kbSelect.addEventListener("change", showSelectedDetails);
    embeddingProviderInput.addEventListener("change", updateEmbeddingOptions);
    kbRefreshBtn.addEventListener("click", function () {
        refreshKnowledgeList(kbSelect.value);
    });

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const file = fileInput.files && fileInput.files[0];
        const company = companyInput.value.trim();
        const topic = topicInput.value.trim();
        if (!file || !company || !topic) {
            setStatus(statusEl, "File, company, and topic are required.", true);
            return;
        }

        const formData = new FormData();
        formData.append("file", file);
        formData.append("company", company);
        formData.append("topic", topic);
        formData.append("embedding_provider", embeddingProviderInput.value);
        if (embeddingProviderInput.value === "local") {
            formData.append("embedding_model", localEmbeddingModelInput.value);
        }
        if (descriptionInput.value.trim()) {
            formData.append("description", descriptionInput.value.trim());
        }
        formData.append("upload_file", uploadCheckbox.checked ? "true" : "false");

        buildBtn.disabled = true;
        resultEl.classList.add("hidden");
        setStatus(statusEl, "Building embeddings... this may take a moment.", false);

        try {
            const summary = await App.buildKnowledgeBase(formData);
            if (!summary.documents || !summary.chunks) {
                throw new Error(
                    "Nothing was embedded. The file has no extractable text."
                );
            }
            setStatus(
                statusEl,
                "Done. Ingested " +
                    summary.documents +
                    " document(s) into " +
                    summary.chunks +
                    " chunk(s) using " +
                    summary.embedding_provider +
                    " embeddings (" +
                    summary.embedding_model +
                    ").",
                false
            );
            resultEl.textContent = JSON.stringify(summary, null, 2);
            resultEl.classList.remove("hidden");
            await refreshKnowledgeList(kbOptionValue(company, topic));
        } catch (err) {
            setStatus(statusEl, "Failed: " + App.errorMessage(err), true);
        } finally {
            buildBtn.disabled = false;
        }
    });

    prefillCompanyFromUser();
    refreshKnowledgeList();
    async function loadDefaultLocalEmbedding() {
        try {
            const data = await App.getLocalEmbeddingModel();
            const models = (data.models || []).filter(function (model) {
                return model.enabled;
            });
            localEmbeddingModelInput.innerHTML = "";
            for (const model of models) {
                const option = document.createElement("option");
                option.value = model.id;
                option.textContent = model.label;
                localEmbeddingModelInput.appendChild(option);
            }
            if (data.model) {
                localEmbeddingModelInput.value = data.model;
            }
        } catch (_err) {
            // Keep the options already in the page.
        }
    }

    updateEmbeddingOptions();
    loadDefaultLocalEmbedding();
})();
