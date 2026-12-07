(function () {
    "use strict";

    if (!App.requireAuth()) {
        return;
    }

    const userLabelEl = document.getElementById("user-label");
    const statusEl = document.getElementById("settings-status");
    const deleteAllChatsBtn = document.getElementById("delete-all-chats");
    const profileStatusEl = document.getElementById("profile-status");
    const modelsStatusEl = document.getElementById("models-status");
    const localModelRowsEl = document.getElementById("local-model-rows");
    const onlineEnabledCheckbox = document.getElementById("online-models-enabled");
    const openRouterForm = document.getElementById("openrouter-key-form");
    const openRouterNameInput = document.getElementById("openrouter-key-name");
    const openRouterKeyInput = document.getElementById("openrouter-api-key");
    const openRouterList = document.getElementById("openrouter-key-list");
    const openRouterModelForm = document.getElementById("openrouter-model-form");
    const openRouterEmbeddingForm = document.getElementById("openrouter-embedding-form");
    const openRouterModelStatus = document.getElementById("openrouter-model-status");
    const openRouterEmbeddingStatus = document.getElementById("openrouter-embedding-status");
    const openRouterModelSave = document.getElementById("openrouter-model-save");
    const openRouterEmbeddingSave = document.getElementById("openrouter-embedding-save");
    const openRouterModelInput = document.getElementById("openrouter-model");
    const openRouterEmbeddingInput = document.getElementById("openrouter-embedding-model");
    const addLocalModelForm = document.getElementById("add-local-model-form");
    const localModelNameInput = document.getElementById("local-model-name");
    const localModelFileInput = document.getElementById("local-model-file");
    const addLocalModelBtn = document.getElementById("add-local-model-btn");
    const logoutBtn = document.getElementById("logout-btn");

    const profileForm = document.getElementById("profile-form");
    const fullnameInput = document.getElementById("profile-fullname");
    const emailInput = document.getElementById("profile-email");
    const companyInput = document.getElementById("profile-company");
    const roleInput = document.getElementById("profile-role");
    const phoneInput = document.getElementById("profile-phone");
    const oldPasswordInput = document.getElementById("profile-old-password");
    const passwordInput = document.getElementById("profile-password");
    const passwordConfirmInput = document.getElementById("profile-password-confirm");
    const profileSaveBtn = document.getElementById("profile-save-btn");
    const profileSaveStatus = document.getElementById("profile-save-status");
    const openRouterKeyStatus = document.getElementById("openrouter-key-status");
    const openRouterKeySave = document.getElementById("openrouter-key-save");
    const localModelStatus = document.getElementById("local-model-status");
    const localEmbeddingRows = document.getElementById("local-embedding-rows");
    const localEmbeddingSearchForm = document.getElementById("local-embedding-search-form");
    const localEmbeddingQuery = document.getElementById("local-embedding-query");
    const localEmbeddingResults = document.getElementById("local-embedding-results");
    const localEmbeddingStatus = document.getElementById("local-embedding-status");

    userLabelEl.textContent = App.currentUserLabel();
    logoutBtn.addEventListener("click", App.logout);

    function showStatus(el, message, isError) {
        el.innerHTML = "";
        if (!message) {
            return;
        }
        const banner = document.createElement("div");
        banner.className = isError ? "error-banner" : "info-banner";
        banner.textContent = message;
        el.appendChild(banner);
    }

    function clearStatus(el) {
        el.innerHTML = "";
    }

    function showInlineStatus(el, message, isError) {
        el.textContent = message || "";
        el.classList.toggle("is-ok", !!message && !isError);
        el.classList.toggle("is-error", !!message && !!isError);
    }

    function flashButton(button, doneLabel, idleLabel) {
        button.textContent = doneLabel;
        window.setTimeout(function () {
            if (button.textContent === doneLabel) {
                button.textContent = idleLabel;
            }
        }, 2000);
    }

    function fillProfileForm(user) {
        const data = App.normalizeUserRecord(user);
        if (!data) {
            return false;
        }
        fullnameInput.value = data.fullname;
        emailInput.value = data.email;
        companyInput.value = data.company;
        roleInput.value = data.role;
        phoneInput.value = data.phone;
        userLabelEl.textContent = data.fullname || data.email || App.currentUserLabel();
        return true;
    }

    async function loadProfile() {
        // 1) Instant fill from whatever the login session already cached.
        fillProfileForm(App.pb.authStore.record);

        // 2) Refresh from PocketBase (authRefresh) and fill again.
        try {
            const user = await App.getProfile();
            if (!fillProfileForm(user)) {
                showStatus(
                    profileStatusEl,
                    "Logged in, but no profile fields were returned. Check users API rules.",
                    true
                );
                return;
            }
            clearStatus(profileStatusEl);
        } catch (err) {
            if (!App.pb.authStore.record) {
                showStatus(profileStatusEl, "Failed to load profile: " + App.errorMessage(err), true);
            } else {
                // Cached fill already applied; warn that live refresh failed.
                showStatus(
                    profileStatusEl,
                    "Showing cached profile (refresh failed: " + App.errorMessage(err) + ").",
                    true
                );
            }
        }
    }

    profileForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        clearStatus(profileStatusEl);
        showInlineStatus(profileSaveStatus, "", false);

        const fullname = fullnameInput.value.trim();
        const email = emailInput.value.trim();
        const password = passwordInput.value;
        const passwordConfirm = passwordConfirmInput.value;
        const oldPassword = oldPasswordInput.value;

        if (!fullname || !email) {
            showInlineStatus(profileSaveStatus, "Full name and email are required.", true);
            return;
        }
        if (password || passwordConfirm || oldPassword) {
            if (!oldPassword) {
                showInlineStatus(profileSaveStatus, "Enter your current password to set a new one.", true);
                return;
            }
            if (!password || password !== passwordConfirm) {
                showInlineStatus(profileSaveStatus, "New password and confirmation must match.", true);
                return;
            }
        }

        const fields = {
            fullname: fullname,
            email: email,
            company: companyInput.value.trim(),
            role: roleInput.value.trim(),
            phone: phoneInput.value.trim(),
        };
        if (password) {
            fields.oldPassword = oldPassword;
            fields.password = password;
            fields.passwordConfirm = passwordConfirm;
        }

        profileSaveBtn.disabled = true;
        profileSaveBtn.textContent = "Saving...";
        try {
            await App.updateProfile(fields);
            oldPasswordInput.value = "";
            passwordInput.value = "";
            passwordConfirmInput.value = "";
            userLabelEl.textContent = App.currentUserLabel();
            flashButton(profileSaveBtn, "Saved", "Save profile");
            showInlineStatus(profileSaveStatus, "Profile saved.", false);
        } catch (err) {
            profileSaveBtn.textContent = "Save profile";
            showInlineStatus(profileSaveStatus, "Failed to save profile: " + App.errorMessage(err), true);
        } finally {
            profileSaveBtn.disabled = false;
        }
    });

    deleteAllChatsBtn.addEventListener("click", async function () {
        const confirmed = window.confirm(
            "Delete all of your chats? This cannot be undone."
        );
        if (!confirmed) {
            return;
        }
        deleteAllChatsBtn.disabled = true;
        try {
            const count = await App.deleteAllChats();
            showStatus(statusEl, "Deleted " + count + " message(s) from all chats.", false);
        } catch (err) {
            showStatus(statusEl, "Failed to delete chats: " + App.errorMessage(err), true);
        } finally {
            deleteAllChatsBtn.disabled = false;
        }
    });

    function renderOpenRouterKeys(keys) {
        openRouterList.innerHTML = "";
        if (!keys.length) {
            openRouterList.innerHTML = '<p style="color: var(--text-muted)">No OpenRouter keys yet.</p>';
            return;
        }
        for (const key of keys) {
            const row = document.createElement("div");
            row.className = "session-row";
            const info = document.createElement("div");
            info.className = "session-info";
            const name = document.createElement("div");
            name.className = "session-name";
            name.textContent = key.name + (key.active ? " (active)" : " (inactive)");
            info.appendChild(name);
            const actions = document.createElement("div");
            actions.className = "session-actions";
            const toggle = document.createElement("button");
            toggle.type = "button";
            toggle.className = "btn";
            toggle.textContent = key.active ? "Deactivate" : "Activate";
            toggle.addEventListener("click", async function () {
                try {
                    const data = await App.setOpenRouterKeyActive(key.id, !key.active);
                    renderOpenRouterKeys(data.keys || []);
                } catch (err) {
                    showStatus(modelsStatusEl, "Could not update the key: " + App.errorMessage(err), true);
                }
            });
            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "btn btn-danger";
            remove.textContent = "Delete";
            remove.addEventListener("click", async function () {
                if (!window.confirm('Delete the key "' + key.name + '"?')) {
                    return;
                }
                try {
                    const data = await App.deleteOpenRouterKey(key.id);
                    renderOpenRouterKeys(data.keys || []);
                } catch (err) {
                    showStatus(modelsStatusEl, "Could not delete the key: " + App.errorMessage(err), true);
                }
            });
            actions.appendChild(toggle);
            actions.appendChild(remove);
            row.appendChild(info);
            row.appendChild(actions);
            openRouterList.appendChild(row);
        }
    }

    async function refreshOpenRouterStatus() {
        try {
            const data = await App.listOpenRouterKeys();
            renderOpenRouterKeys(data.keys || []);
        } catch (err) {
            openRouterList.textContent = "Could not load keys: " + App.errorMessage(err);
        }
        try {
            const model = await App.getOpenRouterModel();
            if (model && model.model) {
                openRouterModelInput.value = model.model;
            }
            if (model && model.embedding_model) {
                openRouterEmbeddingInput.value = model.embedding_model;
            }
        } catch (err) {
            showStatus(modelsStatusEl, "Could not load the online model: " + App.errorMessage(err), true);
        }
    }

    function renderLocalEmbeddings(models) {
        localEmbeddingRows.innerHTML = "";
        if (!models.length) {
            localEmbeddingRows.innerHTML = '<p style="color: var(--text-muted)">No local embedding models yet.</p>';
            return;
        }
        for (const model of models) {
            const row = document.createElement("div");
            row.className = "session-row";
            const info = document.createElement("div");
            info.className = "session-info";
            const name = document.createElement("div");
            name.className = "session-name";
            name.textContent = model.label;
            const idEl = document.createElement("div");
            idEl.className = "session-id";
            idEl.textContent = model.id;
            info.appendChild(name);
            info.appendChild(idEl);
            const actions = document.createElement("div");
            actions.className = "session-actions";
            const enabledLabel = document.createElement("label");
            enabledLabel.className = "checkbox-row local-model-enabled";
            const enabledCb = document.createElement("input");
            enabledCb.type = "checkbox";
            enabledCb.checked = !!model.enabled;
            enabledLabel.appendChild(enabledCb);
            enabledLabel.appendChild(document.createTextNode(" Show"));
            enabledCb.addEventListener("change", async function () {
                enabledCb.disabled = true;
                try {
                    const data = await App.setLocalEmbeddingEnabled(model.id, enabledCb.checked);
                    renderLocalEmbeddings(data.models || []);
                    showInlineStatus(localEmbeddingStatus, model.label + (enabledCb.checked ? " is shown." : " is hidden."), false);
                } catch (err) {
                    enabledCb.checked = !enabledCb.checked;
                    showInlineStatus(localEmbeddingStatus, App.errorMessage(err), true);
                } finally {
                    enabledCb.disabled = false;
                }
            });
            const remove = document.createElement("button");
            remove.type = "button";
            remove.className = "btn btn-danger";
            remove.textContent = "Delete";
            remove.addEventListener("click", async function () {
                if (!window.confirm('Delete the embedding model "' + model.label + '" and its files?')) {
                    return;
                }
                try {
                    const data = await App.deleteLocalEmbeddingModel(model.id);
                    renderLocalEmbeddings(data.models || []);
                    showInlineStatus(localEmbeddingStatus, "Embedding model deleted.", false);
                } catch (err) {
                    showInlineStatus(localEmbeddingStatus, App.errorMessage(err), true);
                }
            });
            actions.appendChild(enabledLabel);
            actions.appendChild(remove);
            row.appendChild(info);
            row.appendChild(actions);
            localEmbeddingRows.appendChild(row);
        }
    }

    async function loadLocalEmbedding() {
        try {
            const data = await App.getLocalEmbeddingModel();
            renderLocalEmbeddings(data.models || []);
        } catch (err) {
            showInlineStatus(localEmbeddingStatus, "Could not load local embedding models: " + App.errorMessage(err), true);
        }
    }

    function renderEmbeddingSearch(results) {
        localEmbeddingResults.innerHTML = "";
        if (!results.length) {
            localEmbeddingResults.innerHTML = '<p style="color: var(--text-muted)">No matching models.</p>';
            return;
        }
        for (const result of results) {
            const row = document.createElement("div");
            row.className = "session-row";
            const info = document.createElement("div");
            info.className = "session-info";
            const name = document.createElement("div");
            name.className = "session-name";
            name.textContent = result.id;
            info.appendChild(name);
            const add = document.createElement("button");
            add.type = "button";
            add.className = "btn btn-primary";
            add.textContent = "Add model";
            add.addEventListener("click", async function () {
                add.disabled = true;
                try {
                    const data = await App.addLocalEmbeddingModel(result.id);
                    renderLocalEmbeddings(data.models || []);
                    showInlineStatus(localEmbeddingStatus, "Added " + result.id + ". It downloads on first use.", false);
                } catch (err) {
                    showInlineStatus(localEmbeddingStatus, App.errorMessage(err), true);
                    add.disabled = false;
                }
            });
            row.appendChild(info);
            row.appendChild(add);
            localEmbeddingResults.appendChild(row);
        }
    }

    localEmbeddingSearchForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const query = localEmbeddingQuery.value.trim();
        showInlineStatus(localEmbeddingStatus, "", false);
        if (query.length < 2) {
            showInlineStatus(localEmbeddingStatus, "Type at least 2 characters to search.", true);
            return;
        }
        try {
            const data = await App.searchLocalEmbeddingModels(query);
            renderEmbeddingSearch(data.results || []);
        } catch (err) {
            showInlineStatus(localEmbeddingStatus, App.errorMessage(err), true);
        }
    });

    async function loadModelsSettings() {
        clearStatus(modelsStatusEl);
        refreshOpenRouterStatus();
        try {
            const data = await App.getSettingsModels();
            onlineEnabledCheckbox.checked = !!(data.online && data.online.enabled);
            renderLocalModels(data.local_models || []);
        } catch (err) {
            showStatus(modelsStatusEl, "Failed to load models: " + App.errorMessage(err), true);
            localModelRowsEl.innerHTML = "";
        }
    }

    function renderLocalModels(models) {
        localModelRowsEl.innerHTML = "";
        if (!models.length) {
            localModelRowsEl.innerHTML =
                '<p style="color: var(--text-muted)">No local models yet. Upload a .gguf below.</p>';
            return;
        }

        for (const model of models) {
            localModelRowsEl.appendChild(buildLocalModelRow(model));
        }
    }

    function buildLocalModelRow(model) {
        const row = document.createElement("div");
        row.className = "session-row local-model-row";

        const info = document.createElement("div");
        info.className = "session-info";

        const nameInput = document.createElement("input");
        nameInput.className = "text-input local-model-name-input";
        nameInput.type = "text";
        nameInput.value = model.display_name;
        nameInput.setAttribute("aria-label", "Display name");

        const fileEl = document.createElement("div");
        fileEl.className = "session-id";
        const projector = model.mmproj_filename
            ? "Vision configured: " + model.mmproj_filename
            : "Vision: not configured";
        fileEl.textContent = model.filename + " · " + projector;

        info.appendChild(nameInput);
        info.appendChild(fileEl);

        const actions = document.createElement("div");
        actions.className = "session-actions";

        const enabledLabel = document.createElement("label");
        enabledLabel.className = "checkbox-row local-model-enabled";
        const enabledCb = document.createElement("input");
        enabledCb.type = "checkbox";
        enabledCb.checked = !!model.enabled;
        enabledLabel.appendChild(enabledCb);
        enabledLabel.appendChild(document.createTextNode(" Show in chat"));
        enabledCb.addEventListener("change", async function () {
            clearStatus(modelsStatusEl);
            enabledCb.disabled = true;
            try {
                await App.updateLocalModel(model.id, { enabled: enabledCb.checked });
                showStatus(
                    modelsStatusEl,
                    enabledCb.checked
                        ? model.display_name + " is shown in chat."
                        : model.display_name + " is hidden from chat.",
                    false
                );
            } catch (err) {
                showStatus(modelsStatusEl, "Update failed: " + App.errorMessage(err), true);
                enabledCb.checked = !enabledCb.checked;
            } finally {
                enabledCb.disabled = false;
            }
        });
        nameInput.addEventListener("blur", async function () {
            const next = nameInput.value.trim();
            if (!next || next === model.display_name) {
                nameInput.value = model.display_name;
                return;
            }
            try {
                await App.updateLocalModel(model.id, { display_name: next });
                showStatus(modelsStatusEl, "Renamed to " + next + ".", false);
                await loadModelsSettings();
            } catch (err) {
                showStatus(modelsStatusEl, "Rename failed: " + App.errorMessage(err), true);
                nameInput.value = model.display_name;
            }
        });

        const deleteBtn = document.createElement("button");
        deleteBtn.className = "btn btn-danger";
        deleteBtn.type = "button";
        deleteBtn.textContent = "Delete";
        deleteBtn.addEventListener("click", async function () {
            const confirmed = window.confirm(
                'Delete local model "' + model.display_name + '" and its GGUF file?'
            );
            if (!confirmed) {
                return;
            }
            clearStatus(modelsStatusEl);
            deleteBtn.disabled = true;
            try {
                await App.deleteLocalModel(model.id);
                showStatus(modelsStatusEl, "Local model deleted.", false);
                await loadModelsSettings();
            } catch (err) {
                showStatus(modelsStatusEl, "Delete failed: " + App.errorMessage(err), true);
                deleteBtn.disabled = false;
            }
        });

        const mmprojInput = document.createElement("input");
        mmprojInput.type = "file";
        mmprojInput.accept = ".gguf";
        mmprojInput.hidden = true;
        const mmprojBtn = document.createElement("button");
        mmprojBtn.className = "btn";
        mmprojBtn.type = "button";
        mmprojBtn.textContent = model.mmproj_filename ? "Replace mmproj" : "Add mmproj";
        mmprojBtn.addEventListener("click", function () {
            mmprojInput.click();
        });
        mmprojInput.addEventListener("change", async function () {
            const file = mmprojInput.files && mmprojInput.files[0];
            mmprojInput.value = "";
            if (!file) {
                return;
            }
            clearStatus(modelsStatusEl);
            mmprojBtn.disabled = true;
            try {
                await App.uploadMmproj(model.id, file);
                showStatus(modelsStatusEl, "Vision projector saved for " + model.display_name + ".", false);
                await loadModelsSettings();
            } catch (err) {
                showStatus(modelsStatusEl, "mmproj upload failed: " + App.errorMessage(err), true);
                mmprojBtn.disabled = false;
            }
        });

        actions.appendChild(enabledLabel);

        if (model.mmproj_filename) {
            const removeMmprojBtn = document.createElement("button");
            removeMmprojBtn.className = "btn";
            removeMmprojBtn.type = "button";
            removeMmprojBtn.textContent = "Remove mmproj";
            removeMmprojBtn.addEventListener("click", async function () {
                const confirmed = window.confirm(
                    "Remove the vision projector from \"" + model.display_name + "\"? " +
                    "The SmolVLM copy in Local_llm/SmolVLMs is kept."
                );
                if (!confirmed) {
                    return;
                }
                clearStatus(modelsStatusEl);
                removeMmprojBtn.disabled = true;
                try {
                    await App.clearMmproj(model.id);
                    showStatus(modelsStatusEl, "Vision projector removed from " + model.display_name + ".", false);
                    await loadModelsSettings();
                } catch (err) {
                    showStatus(modelsStatusEl, "Could not remove mmproj: " + App.errorMessage(err), true);
                    removeMmprojBtn.disabled = false;
                }
            });
            actions.appendChild(removeMmprojBtn);
        }

        actions.appendChild(mmprojBtn);
        actions.appendChild(mmprojInput);
        actions.appendChild(deleteBtn);

        row.appendChild(info);
        row.appendChild(actions);
        return row;
    }

    openRouterForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const key = openRouterKeyInput.value.trim();
        const name = openRouterNameInput.value.trim() || "OpenRouter";
        showInlineStatus(openRouterKeyStatus, "", false);
        if (!key) {
            showInlineStatus(openRouterKeyStatus, "Enter an OpenRouter API key.", true);
            return;
        }
        openRouterKeySave.disabled = true;
        openRouterKeySave.textContent = "Adding...";
        try {
            const data = await App.addOpenRouterKey(name, key);
            openRouterKeyInput.value = "";
            openRouterNameInput.value = "OpenRouter";
            flashButton(openRouterKeySave, "Added", "Add key");
            showInlineStatus(openRouterKeyStatus, "Key added.", false);
            renderOpenRouterKeys(data.keys || []);
        } catch (err) {
            openRouterKeySave.textContent = "Add key";
            showInlineStatus(openRouterKeyStatus, "Could not save the key: " + App.errorMessage(err), true);
        } finally {
            openRouterKeySave.disabled = false;
        }
    });

    openRouterModelForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const model = openRouterModelInput.value.trim();
        showInlineStatus(openRouterModelStatus, "", false);
        if (!model) {
            showInlineStatus(openRouterModelStatus, "Enter an OpenRouter chat model id.", true);
            return;
        }
        openRouterModelSave.disabled = true;
        openRouterModelSave.textContent = "Saving...";
        try {
            const saved = await App.saveOpenRouterModel(model);
            openRouterModelInput.value = saved.model || model;
            openRouterModelSave.textContent = "Saved";
            showInlineStatus(openRouterModelStatus, "Saved as OPENROUTER_MODEL.", false);
        } catch (err) {
            openRouterModelSave.textContent = "Save chat model";
            showInlineStatus(openRouterModelStatus, App.errorMessage(err), true);
        } finally {
            openRouterModelSave.disabled = false;
            window.setTimeout(function () {
                if (openRouterModelSave.textContent === "Saved") {
                    openRouterModelSave.textContent = "Save chat model";
                }
            }, 2000);
        }
    });

    openRouterEmbeddingForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const embeddingModel = openRouterEmbeddingInput.value.trim();
        showInlineStatus(openRouterEmbeddingStatus, "", false);
        if (!embeddingModel) {
            showInlineStatus(openRouterEmbeddingStatus, "Enter an OpenRouter embedding model id.", true);
            return;
        }
        openRouterEmbeddingSave.disabled = true;
        openRouterEmbeddingSave.textContent = "Saving...";
        try {
            const saved = await App.saveOpenRouterEmbeddingModel(embeddingModel);
            openRouterEmbeddingInput.value = saved.embedding_model || embeddingModel;
            openRouterEmbeddingSave.textContent = "Saved";
            showInlineStatus(openRouterEmbeddingStatus, "Saved as OPENROUTER_EMBEDDING_MODEL.", false);
        } catch (err) {
            openRouterEmbeddingSave.textContent = "Save embedding model";
            showInlineStatus(openRouterEmbeddingStatus, App.errorMessage(err), true);
        } finally {
            openRouterEmbeddingSave.disabled = false;
            window.setTimeout(function () {
                if (openRouterEmbeddingSave.textContent === "Saved") {
                    openRouterEmbeddingSave.textContent = "Save embedding model";
                }
            }, 2000);
        }
    });

    onlineEnabledCheckbox.addEventListener("change", async function () {
        clearStatus(modelsStatusEl);
        onlineEnabledCheckbox.disabled = true;
        try {
            await App.setOnlineModelsEnabled(onlineEnabledCheckbox.checked);
            showStatus(
                modelsStatusEl,
                onlineEnabledCheckbox.checked
                    ? "Online Models enabled in chat."
                    : "Online Models hidden from chat.",
                false
            );
        } catch (err) {
            showStatus(modelsStatusEl, "Failed to update Online Models: " + App.errorMessage(err), true);
            await loadModelsSettings();
        } finally {
            onlineEnabledCheckbox.disabled = false;
        }
    });

    addLocalModelForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        showInlineStatus(localModelStatus, "", false);

        const name = localModelNameInput.value.trim();
        const file = localModelFileInput.files && localModelFileInput.files[0];
        if (!name || !file) {
            showInlineStatus(localModelStatus, "Display name and .gguf file are required.", true);
            return;
        }
        if (!/\.gguf$/i.test(file.name)) {
            showInlineStatus(localModelStatus, "Please upload a .gguf file.", true);
            return;
        }

        addLocalModelBtn.disabled = true;
        addLocalModelBtn.textContent = "Uploading...";
        try {
            await App.addLocalModel(name, file);
            localModelNameInput.value = "";
            localModelFileInput.value = "";
            flashButton(addLocalModelBtn, "Added", "Add local model");
            showInlineStatus(localModelStatus, 'Added "' + name + '".', false);
            await loadModelsSettings();
        } catch (err) {
            addLocalModelBtn.textContent = "Add local model";
            showInlineStatus(localModelStatus, "Upload failed: " + App.errorMessage(err), true);
        } finally {
            addLocalModelBtn.disabled = false;
        }
    });

    loadProfile();
    loadLocalEmbedding();
    loadModelsSettings();
})();
