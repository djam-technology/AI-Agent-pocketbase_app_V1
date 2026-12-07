const AUTH_KEY = "pocketbase_auth";
const pbOrigin = window.location.origin;

const loginView = document.getElementById("login-view");
const appView = document.getElementById("app-view");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const sessionsEl = document.getElementById("sessions");
const messagesEl = document.getElementById("messages");
const composer = document.getElementById("composer");
const inputEl = document.getElementById("input");
const chatError = document.getElementById("chat-error");
const modelEl = document.getElementById("model");
const ragEl = document.getElementById("rag");
const topicEl = document.getElementById("topic");
const imageEl = document.getElementById("image");
const previewEl = document.getElementById("preview");
const visionFlag = document.getElementById("vision-flag");
const mmprojEl = document.getElementById("mmproj");

let apiBase = "http://127.0.0.1:8001";
let auth = loadAuth();
let sessionId = "";
let sessionName = "";
let pendingImage = null;
let models = [];
let topics = [];

function loadAuth() {
  try {
    return JSON.parse(localStorage.getItem(AUTH_KEY) || "null");
  } catch (_err) {
    return null;
  }
}

function saveAuth(next) {
  auth = next;
  if (next) {
    localStorage.setItem(AUTH_KEY, JSON.stringify(next));
  } else {
    localStorage.removeItem(AUTH_KEY);
  }
}

function showError(el, message) {
  el.textContent = message || "";
  el.classList.toggle("hidden", !message);
}

async function pb(path, options) {
  const headers = Object.assign({}, (options && options.headers) || {});
  if (auth && auth.token) {
    headers.Authorization = auth.token;
  }
  const res = await fetch(pbOrigin + path, Object.assign({}, options, { headers }));
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const message = (data && data.message) || "PocketBase error " + res.status;
    throw new Error(message);
  }
  return data;
}

function filter(expr) {
  return encodeURIComponent(expr);
}

async function boot() {
  try {
    const cfg = await fetch("config.json", { cache: "no-store" }).then((r) => r.json());
    if (cfg && cfg.server) {
      apiBase = String(cfg.server).replace(/\/$/, "");
    }
  } catch (_err) {
    apiBase = "http://127.0.0.1:8001";
  }
  if (!auth || !auth.token) {
    showLogin();
    return;
  }
  showApp();
}

function showLogin() {
  loginView.classList.remove("hidden");
  appView.classList.add("hidden");
}

function showApp() {
  loginView.classList.add("hidden");
  appView.classList.remove("hidden");
  refreshAll();
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showError(loginError, "");
  try {
    const data = await pb("/api/collections/users/auth-with-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        identity: document.getElementById("email").value.trim(),
        password: document.getElementById("password").value,
      }),
    });
    saveAuth({ token: data.token, record: data.record });
    showApp();
  } catch (err) {
    showError(loginError, err.message);
  }
});

document.getElementById("logout").addEventListener("click", () => {
  saveAuth(null);
  showLogin();
});

document.getElementById("new-chat").addEventListener("click", () => {
  sessionId = "session_" + crypto.randomUUID();
  sessionName = "New chat";
  messagesEl.innerHTML = "";
  renderSessions();
});

async function refreshAll() {
  await Promise.all([loadModels(), loadTopics(), loadSessions()]);
  if (!sessionId) {
    document.getElementById("new-chat").click();
  }
}

async function loadModels() {
  const res = await fetch(apiBase + "/v1/models", {
    headers: { Authorization: "Bearer " + auth.token },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error((data && data.detail) || "Could not load models");
  }
  models = data.data || [];
  modelEl.innerHTML = "";
  for (const model of models) {
    const option = document.createElement("option");
    option.value = model.owned_by + ":" + model.id;
    option.textContent = model.name + (model.vision ? " (vision)" : "");
    option.dataset.vision = model.vision ? "1" : "0";
    modelEl.appendChild(option);
  }
  updateVisionFlag();
}

function selectedModel() {
  const value = modelEl.value || "online:online";
  const sep = value.indexOf(":");
  return {
    provider: value.slice(0, sep),
    local_model_id: value.slice(sep + 1),
    vision: modelEl.selectedOptions[0] && modelEl.selectedOptions[0].dataset.vision === "1",
  };
}

function updateVisionFlag() {
  const model = selectedModel();
  visionFlag.classList.toggle("hidden", !model.vision);
}

modelEl.addEventListener("change", updateVisionFlag);

async function loadTopics() {
  const company = auth.record && auth.record.company;
  topicEl.innerHTML = "";
  if (!company) {
    return;
  }
  const data = await pb(
    "/api/collections/documents/records?perPage=200&filter=" +
      filter('company = "' + company.split('"').join('\\"') + '"')
  );
  const seen = new Set();
  topics = [];
  for (const row of data.items || []) {
    if (row.topic && !seen.has(row.topic)) {
      seen.add(row.topic);
      topics.push(row.topic);
    }
  }
  for (const topic of topics) {
    const option = document.createElement("option");
    option.value = topic;
    option.textContent = topic;
    topicEl.appendChild(option);
  }
}

ragEl.addEventListener("change", () => {
  topicEl.disabled = !ragEl.checked || topics.length === 0;
});

async function loadSessions() {
  const uid = auth.record.id;
  const data = await pb(
    "/api/collections/chathistory/records?perPage=500&sort=-created&filter=" +
      filter('user = "' + uid + '"')
  );
  const seen = new Set();
  sessionsEl.innerHTML = "";
  for (const row of data.items || []) {
    if (seen.has(row.session_id)) {
      continue;
    }
    seen.add(row.session_id);
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = row.session_name || row.session_id;
    button.dataset.id = row.session_id;
    button.dataset.name = row.session_name || "";
    if (row.session_id === sessionId) {
      button.classList.add("active");
    }
    button.addEventListener("click", () => openSession(row.session_id, button.dataset.name));
    li.appendChild(button);
    sessionsEl.appendChild(li);
  }
}

function renderSessions() {
  loadSessions().catch((err) => showError(chatError, err.message));
}

async function openSession(id, name) {
  sessionId = id;
  sessionName = name || id;
  const uid = auth.record.id;
  const data = await pb(
    "/api/collections/chathistory/records?perPage=500&sort=created&filter=" +
      filter('user = "' + uid + '" && session_id = "' + id + '" && role != "system"')
  );
  messagesEl.innerHTML = "";
  for (const row of data.items || []) {
    appendBubble(row.role, row.message);
  }
  renderSessions();
}

function appendBubble(role, text) {
  const div = document.createElement("div");
  div.className = "bubble " + (role === "user" ? "user" : "assistant");
  div.textContent = text;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

imageEl.addEventListener("change", () => {
  const file = imageEl.files && imageEl.files[0];
  pendingImage = null;
  previewEl.innerHTML = "";
  previewEl.classList.add("hidden");
  if (!file) {
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    pendingImage = String(reader.result || "");
    const img = document.createElement("img");
    img.src = pendingImage;
    img.alt = "Attached";
    previewEl.appendChild(img);
    previewEl.classList.remove("hidden");
  };
  reader.readAsDataURL(file);
});

mmprojEl.addEventListener("change", async () => {
  const file = mmprojEl.files && mmprojEl.files[0];
  const model = selectedModel();
  if (!file || model.provider !== "local") {
    showError(chatError, "Select a local model before uploading an mmproj file.");
    mmprojEl.value = "";
    return;
  }
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(apiBase + "/settings/models/local/" + model.local_model_id + "/mmproj", {
    method: "POST",
    headers: { Authorization: "Bearer " + auth.token },
    body,
  });
  const data = await res.json().catch(() => ({}));
  mmprojEl.value = "";
  if (!res.ok) {
    showError(chatError, (data && data.detail) || "mmproj upload failed");
    return;
  }
  showError(chatError, "");
  await loadModels();
});

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  showError(chatError, "");
  const text = inputEl.value.trim();
  if (!text && !pendingImage) {
    return;
  }
  const model = selectedModel();
  if (pendingImage && !model.vision) {
    showError(chatError, "This model has no mmproj file, so it cannot read images.");
    return;
  }
  if (!sessionName || sessionName === "New chat") {
    sessionName = (text || "Image").slice(0, 48);
  }
  const content = [];
  if (text) {
    content.push({ type: "text", text });
  }
  if (pendingImage) {
    content.push({ type: "image_url", image_url: { url: pendingImage } });
  }
  appendBubble("user", text || "[image]");
  const assistant = appendBubble("assistant", "");
  inputEl.value = "";
  const imageBackup = pendingImage;
  pendingImage = null;
  imageEl.value = "";
  previewEl.innerHTML = "";
  previewEl.classList.add("hidden");

  const company = (auth.record && auth.record.company) || "";
  const payload = {
    messages: [{ role: "user", content: content.length === 1 && content[0].type === "text" ? text : content }],
    stream: true,
    session_id: sessionId,
    session_name: sessionName,
    provider: model.provider,
    rag: ragEl.checked,
    company: company,
    topic: topicEl.value,
    rag_top_k: 5,
  };
  if (model.provider === "local") {
    payload.local_model_id = model.local_model_id;
  }

  try {
    const res = await fetch(apiBase + "/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + auth.token,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail || "Chat failed");
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let full = "";
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) {
        break;
      }
      buffer += decoder.decode(chunk.value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        const line = block.split("\n").find((item) => item.startsWith("data:"));
        if (!line) {
          continue;
        }
        const raw = line.slice(5).trim();
        if (raw === "[DONE]") {
          continue;
        }
        const parsed = JSON.parse(raw);
        if (parsed.error) {
          throw new Error(parsed.error.message || "Stream error");
        }
        const delta = parsed.choices && parsed.choices[0] && parsed.choices[0].delta && parsed.choices[0].delta.content;
        if (delta) {
          full += delta;
          assistant.textContent = full;
          messagesEl.scrollTop = messagesEl.scrollHeight;
        }
      }
    }
    renderSessions();
  } catch (err) {
    pendingImage = imageBackup;
    showError(chatError, err.message);
    if (!assistant.textContent) {
      assistant.remove();
    }
  }
});

boot().catch((err) => showError(loginError, err.message));
