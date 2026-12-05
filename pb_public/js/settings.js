(function () {
    "use strict";

    if (!App.requireAuth()) {
        return;
    }

    const userLabelEl = document.getElementById("user-label");
    const statusEl = document.getElementById("settings-status");
    const profileStatusEl = document.getElementById("profile-status");
    const modelsStatusEl = document.getElementById("models-status");
    const rowsEl = document.getElementById("session-rows");
    const localModelRowsEl = document.getElementById("local-model-rows");
    const onlineEnabledCheckbox = document.getElementById("online-models-enabled");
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

        const fullname = fullnameInput.value.trim();
        const email = emailInput.value.trim();
        const password = passwordInput.value;
        const passwordConfirm = passwordConfirmInput.value;
        const oldPassword = oldPasswordInput.value;

        if (!fullname || !email) {
            showStatus(profileStatusEl, "Full name and email are required.", true);
            return;
        }
        if (password || passwordConfirm || oldPassword) {
            if (!oldPassword) {
                showStatus(profileStatusEl, "Enter your current password to set a new one.", true);
                return;
            }
            if (!password || password !== passwordConfirm) {
                showStatus(profileStatusEl, "New password and confirmation must match.", true);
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
        try {
            await App.updateProfile(fields);
            oldPasswordInput.value = "";
            passwordInput.value = "";
            passwordConfirmInput.value = "";
            userLabelEl.textContent = App.currentUserLabel();
            showStatus(profileStatusEl, "Profile saved.", false);
        } catch (err) {
            showStatus(profileStatusEl, "Failed to save profile: " + App.errorMessage(err), true);
        } finally {
            profileSaveBtn.disabled = false;
        }
    });

    async function refresh() {
        clearStatus(statusEl);
        rowsEl.innerHTML = "";

        let sessions;
        try {
            sessions = await App.listSessions();
        } catch (err) {
            showStatus(statusEl, "Failed to load sessions: " + App.errorMessage(err), true);
            return;
        }

        if (sessions.length === 0) {
            rowsEl.innerHTML = '<p style="color: var(--text-muted)">No chat sessions yet.</p>';
            return;
        }

        for (const session of sessions) {
            rowsEl.appendChild(buildSessionRow(session));
        }
    }

    function buildSessionRow(session) {
        const row = document.createElement("div");
        row.className = "session-row";

        const info = document.createElement("div");
        info.className = "session-info";
        const nameEl = document.createElement("div");
        nameEl.className = "session-name";
        nameEl.textContent = session.name;
        const idEl = document.createElement("div");
        idEl.className = "session-id";
        idEl.textContent = session.session_id;
        info.appendChild(nameEl);
        info.appendChild(idEl);

        const actions = document.createElement("div");
        actions.className = "session-actions";

        const clearBtn = document.createElement("button");
        clearBtn.className = "btn btn-warning";
        clearBtn.textContent = "Clear History";
        clearBtn.addEventListener("click", () => onClearHistory(session));

        const deleteBtn = document.createElement("button");
        deleteBtn.className = "btn btn-danger";
        deleteBtn.textContent = "Delete Chat";
        deleteBtn.addEventListener("click", () => onDeleteSession(session));

        actions.appendChild(clearBtn);
        actions.appendChild(deleteBtn);

        row.appendChild(info);
        row.appendChild(actions);
        return row;
    }

    async function onClearHistory(session) {
        const confirmed = window.confirm(
            'Clear all messages in "' + session.name + '"? The session stays in your list, but its history is gone.'
        );
        if (!confirmed) {
            return;
        }

        try {
            await App.clearHistory(session.session_id);
            showStatus(statusEl, 'History cleared for "' + session.name + '".', false);
            await refresh();
        } catch (err) {
            showStatus(statusEl, "Failed to clear history: " + App.errorMessage(err), true);
        }
    }

    async function onDeleteSession(session) {
        const confirmed = window.confirm(
            'Delete the chat "' + session.name + '" entirely? This cannot be undone.'
        );
        if (!confirmed) {
            return;
        }

        try {
            await App.deleteSession(session.session_id);
            showStatus(statusEl, 'Chat "' + session.name + '" deleted.', false);
            await refresh();
        } catch (err) {
            showStatus(statusEl, "Failed to delete chat: " + App.errorMessage(err), true);
        }
    }

    async function loadModelsSettings() {
        clearStatus(modelsStatusEl);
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
        fileEl.textContent = model.filename;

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

        const saveBtn = document.createElement("button");
        saveBtn.className = "btn btn-primary";
        saveBtn.type = "button";
        saveBtn.textContent = "Save";
        saveBtn.addEventListener("click", async function () {
            clearStatus(modelsStatusEl);
            saveBtn.disabled = true;
            try {
                await App.updateLocalModel(model.id, {
                    display_name: nameInput.value.trim(),
                    enabled: enabledCb.checked,
                });
                showStatus(modelsStatusEl, "Local model updated.", false);
                await loadModelsSettings();
            } catch (err) {
                showStatus(modelsStatusEl, "Update failed: " + App.errorMessage(err), true);
            } finally {
                saveBtn.disabled = false;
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

        actions.appendChild(enabledLabel);
        actions.appendChild(saveBtn);
        actions.appendChild(deleteBtn);

        row.appendChild(info);
        row.appendChild(actions);
        return row;
    }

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
        clearStatus(modelsStatusEl);

        const name = localModelNameInput.value.trim();
        const file = localModelFileInput.files && localModelFileInput.files[0];
        if (!name || !file) {
            showStatus(modelsStatusEl, "Display name and .gguf file are required.", true);
            return;
        }
        if (!/\.gguf$/i.test(file.name)) {
            showStatus(modelsStatusEl, "Please upload a .gguf file.", true);
            return;
        }

        addLocalModelBtn.disabled = true;
        addLocalModelBtn.textContent = "Uploading...";
        try {
            await App.addLocalModel(name, file);
            localModelNameInput.value = "";
            localModelFileInput.value = "";
            showStatus(modelsStatusEl, 'Added local model "' + name + '".', false);
            await loadModelsSettings();
        } catch (err) {
            showStatus(modelsStatusEl, "Upload failed: " + App.errorMessage(err), true);
        } finally {
            addLocalModelBtn.disabled = false;
            addLocalModelBtn.textContent = "Add local model";
        }
    });

    loadProfile();
    loadModelsSettings();
    refresh();
})();
