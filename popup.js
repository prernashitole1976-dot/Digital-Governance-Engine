/**
 * popup.js — Digital Governance Engine Chrome Extension
 * =======================================================
 * Manifest V3 popup script.
 * Uses chrome.storage.local to persist the JWT token safely.
 * NEVER hardcodes API keys or secrets.
 */

// ── CONFIG ────────────────────────────────────────────────────────────────────
// Change this to your deployed backend URL
const BASE_URL = "http://localhost:8000";

// ── STATE ─────────────────────────────────────────────────────────────────────
let state = {
  token: null,
  user: null,
  resources: [],
  recentRequests: [],
  view: "login",       // "login" | "dashboard" | "request"
  loading: false,
  msg: null,           // { type: "success"|"error", text: "" }
};

// ── API HELPERS ───────────────────────────────────────────────────────────────
async function apiCall(method, path, body = null, token = null) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const opts = { method, headers };
  if (body) opts.body = JSON.stringify(body);

  const res = await fetch(`${BASE_URL}${path}`, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Request failed");
  return data;
}

const api = {
  get:  (p, t)    => apiCall("GET",  p, null, t),
  post: (p, b, t) => apiCall("POST", p, b,    t),
};

// ── STORAGE HELPERS ───────────────────────────────────────────────────────────
function saveToken(token) {
  chrome.storage.local.set({ dge_token: token });
}
function clearToken() {
  chrome.storage.local.remove("dge_token");
}
function loadToken(cb) {
  chrome.storage.local.get("dge_token", data => cb(data.dge_token || null));
}

// ── RENDER HELPERS ────────────────────────────────────────────────────────────
function el(tag, className, html, attrs = {}) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (html)      e.innerHTML = html;
  Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
  return e;
}

function fmtNum(n) { return Number(n).toFixed(2); }

function badgeHtml(status) {
  const map = {
    approved: "badge-approved",
    rejected: "badge-rejected",
    pending:  "badge-pending",
    overridden: "badge-pending",
  };
  return `<span class="badge ${map[status] || "badge-pending"}">${status}</span>`;
}

// ── RENDER: LOGIN ─────────────────────────────────────────────────────────────
function renderLogin() {
  const root = document.getElementById("root");
  root.innerHTML = "";

  root.appendChild(el("div", "header", `
    <div class="logo"><span class="logo-icon">⚖</span> Governance Engine</div>
    <span class="user-badge">Extension v1.0</span>
  `));

  const section = el("div", "section");

  if (state.msg) {
    section.appendChild(el("div", `alert alert-${state.msg.type}`, state.msg.text));
  }

  const usernameField = el("div", "field", `<label>USERNAME</label>`);
  const usernameInput = el("input", "", "", { type: "text", placeholder: "your_username", id: "ext-username" });
  usernameField.appendChild(usernameInput);

  const passField = el("div", "field", `<label>PASSWORD</label>`);
  const passInput = el("input", "", "", { type: "password", placeholder: "••••••", id: "ext-password" });
  passField.appendChild(passInput);

  const loginBtn = el("button", "btn btn-primary", state.loading ? "<span class='spinner'></span> Signing in..." : "Sign In →");
  loginBtn.disabled = state.loading;
  loginBtn.addEventListener("click", handleLogin);

  section.appendChild(usernameField);
  section.appendChild(passField);
  section.appendChild(loginBtn);

  root.appendChild(section);

  const footer = el("div", "section");
  footer.innerHTML = `<div class="empty">Don't have an account? <span class="link" id="open-web">Open web app</span></div>`;
  footer.querySelector("#open-web").addEventListener("click", () => {
    chrome.tabs.create({ url: "http://localhost:3000" });   // Or your frontend URL
  });
  root.appendChild(footer);
}

// ── RENDER: DASHBOARD ─────────────────────────────────────────────────────────
function renderDashboard() {
  const root = document.getElementById("root");
  root.innerHTML = "";
  const u = state.user;

  // Header
  root.appendChild(el("div", "header", `
    <div class="logo"><span class="logo-icon">⚖</span> Governance Engine</div>
    <span class="user-badge">${u.role.replace("_", " ")}</span>
  `));

  // User section
  const userSec = el("div", "section");
  userSec.innerHTML = `
    <div class="section-title">Your Profile</div>
    ${u.is_flagged ? '<div class="flagged-warn">⚠ Account flagged for review</div>' : ""}
    <div style="font-size:14px; font-weight:600; margin-bottom:4px;">${u.username}</div>
    <div class="role-tag">${u.email}</div>
    <div style="margin-top:12px; margin-bottom:6px;">
      <div style="font-size:10px; color:var(--muted); margin-bottom:6px;">REPUTATION SCORE</div>
      <div class="rep-row">
        <div class="rep-bar-wrap">
          <div class="rep-bar-fill" style="width:${u.reputation_score * 100}%"></div>
        </div>
        <div class="rep-label">${(u.reputation_score * 100).toFixed(0)}%</div>
      </div>
    </div>
  `;
  root.appendChild(userSec);

  // Stats
  const statsSec = el("div", "section");
  const approved = state.recentRequests.filter(r => r.status === "approved").length;
  const rejected = state.recentRequests.filter(r => r.status === "rejected").length;
  statsSec.innerHTML = `
    <div class="section-title">Your Stats</div>
    <div class="stats-grid">
      <div class="stat-box">
        <div class="stat-value">${state.recentRequests.length}</div>
        <div class="stat-label">Total Requests</div>
      </div>
      <div class="stat-box">
        <div class="stat-value" style="color:var(--accent)">${approved}</div>
        <div class="stat-label">Approved</div>
      </div>
      <div class="stat-box">
        <div class="stat-value" style="color:var(--warn)">${rejected}</div>
        <div class="stat-label">Rejected</div>
      </div>
      <div class="stat-box">
        <div class="stat-value" style="color:var(--accent2)">${state.resources.length}</div>
        <div class="stat-label">Resources</div>
      </div>
    </div>
  `;
  root.appendChild(statsSec);

  // Recent requests
  const reqSec = el("div", "section");
  reqSec.innerHTML = `<div class="section-title">Recent Requests</div>`;

  if (state.recentRequests.length === 0) {
    reqSec.appendChild(el("div", "empty", "No requests yet."));
  } else {
    const last5 = state.recentRequests.slice(0, 5);
    last5.forEach(r => {
      const item = el("div", "req-item", `
        <div>
          <div class="req-name">Resource #${r.resource_id}</div>
          <div class="req-amount">${fmtNum(r.requested_amount)} → ${fmtNum(r.allocated_amount)}</div>
        </div>
        ${badgeHtml(r.status)}
      `);
      reqSec.appendChild(item);
    });
  }
  root.appendChild(reqSec);

  // Action buttons
  const actions = el("div", "section");

  const requestBtn = el("button", "btn btn-primary", "⊕ New Resource Request");
  requestBtn.addEventListener("click", () => {
    state.view = "request";
    state.msg  = null;
    render();
  });

  const refreshBtn = el("button", "btn btn-secondary", "↻ Refresh");
  refreshBtn.addEventListener("click", loadDashboardData);

  const logoutBtn = el("button", "btn btn-secondary", "Sign Out");
  logoutBtn.style.marginTop = "6px";
  logoutBtn.addEventListener("click", handleLogout);

  actions.appendChild(requestBtn);
  actions.appendChild(refreshBtn);
  actions.appendChild(logoutBtn);
  root.appendChild(actions);
}

// ── RENDER: REQUEST FORM ──────────────────────────────────────────────────────
function renderRequest() {
  const root = document.getElementById("root");
  root.innerHTML = "";

  root.appendChild(el("div", "header", `
    <div class="logo"><span class="logo-icon">⚖</span> Request Resource</div>
    <span class="user-badge" id="back-btn" style="cursor:pointer">← Back</span>
  `));

  // Back navigation
  root.querySelector("#back-btn").addEventListener("click", () => {
    state.view = "dashboard";
    state.msg  = null;
    render();
  });

  const section = el("div", "section");
  section.innerHTML = `<div class="section-title">New Allocation Request</div>`;

  if (state.msg) {
    section.appendChild(el("div", `alert alert-${state.msg.type}`, state.msg.text));
  }

  // Resource selector
  const resField = el("div", "field", `<label>RESOURCE</label>`);
  const resSelect = document.createElement("select");
  resSelect.id = "ext-resource";
  const defaultOpt = document.createElement("option");
  defaultOpt.value = "";
  defaultOpt.textContent = "Select a resource...";
  resSelect.appendChild(defaultOpt);

  state.resources.forEach(r => {
    const opt = document.createElement("option");
    opt.value = r.id;
    const avail = (r.total_capacity - r.used_capacity).toFixed(1);
    opt.textContent = `${r.name} (avail: ${avail})`;
    resSelect.appendChild(opt);
  });
  resField.appendChild(resSelect);

  // Amount input
  const amtField = el("div", "field", `<label>AMOUNT</label>`);
  const amtInput = el("input", "", "", { type: "number", min: "0", step: "0.1", placeholder: "e.g. 10", id: "ext-amount" });
  amtField.appendChild(amtInput);

  const infoBox = el("div", "", `
    <div style="background:rgba(0,212,160,.05); border:1px solid rgba(0,212,160,.15); border-radius:6px; padding:8px 10px; font-size:11px; color:var(--muted); margin-bottom:10px;">
      ⚖ Evaluated by Fairness Engine — considers your role, reputation, past usage and demand.
    </div>
  `);

  const submitBtn = el("button", "btn btn-primary", state.loading ? "<span class='spinner'></span> Processing..." : "Submit Request →");
  submitBtn.disabled = state.loading;
  submitBtn.addEventListener("click", handleSubmitRequest);

  section.appendChild(resField);
  section.appendChild(amtField);
  section.appendChild(infoBox);
  section.appendChild(submitBtn);
  root.appendChild(section);
}

// ── MASTER RENDER ─────────────────────────────────────────────────────────────
function render() {
  if      (state.view === "login")     renderLogin();
  else if (state.view === "dashboard") renderDashboard();
  else if (state.view === "request")   renderRequest();
}

// ── EVENT HANDLERS ────────────────────────────────────────────────────────────
async function handleLogin() {
  const username = document.getElementById("ext-username")?.value?.trim();
  const password = document.getElementById("ext-password")?.value;

  if (!username || !password) {
    state.msg = { type: "error", text: "Please fill in all fields." };
    return render();
  }

  state.loading = true;
  state.msg = null;
  render();

  try {
    const data = await api.post("/api/auth/login", { username, password });
    state.token = data.access_token;
    saveToken(data.access_token);

    // Load user profile
    state.user = await api.get("/api/users/me", state.token);
    await loadDashboardData();

    state.view    = "dashboard";
    state.loading = false;
    render();
  } catch (e) {
    state.loading = false;
    state.msg     = { type: "error", text: e.message };
    render();
  }
}

async function loadDashboardData() {
  if (!state.token) return;
  try {
    const [requests, resources] = await Promise.all([
      api.get("/api/users/me/requests", state.token),
      api.get("/api/resources", state.token),
    ]);
    state.recentRequests = requests;
    state.resources      = resources;
    render();
  } catch (e) {
    console.error("Failed to load dashboard data:", e);
  }
}

async function handleSubmitRequest() {
  const resourceId = document.getElementById("ext-resource")?.value;
  const amount     = document.getElementById("ext-amount")?.value;

  if (!resourceId || !amount) {
    state.msg = { type: "error", text: "Select a resource and enter an amount." };
    return render();
  }

  state.loading = true;
  state.msg     = null;
  render();

  try {
    const res = await api.post(
      "/api/requests",
      { resource_id: parseInt(resourceId), requested_amount: parseFloat(amount) },
      state.token
    );

    if (res.status === "approved") {
      state.msg = { type: "success", text: `✅ Approved! ${fmtNum(res.allocated_amount)} units allocated. Fairness: ${(res.fairness_score * 100).toFixed(1)}%` };
    } else {
      state.msg = { type: "error", text: `❌ ${res.rejection_reason || "Request rejected."}` };
    }

    // Reload stats
    await loadDashboardData();
    state.view    = "request";  // stay on request page to show result
    state.loading = false;
    render();
  } catch (e) {
    state.loading = false;
    state.msg     = { type: "error", text: e.message };
    render();
  }
}

function handleLogout() {
  clearToken();
  state = {
    token: null, user: null, resources: [], recentRequests: [],
    view: "login", loading: false, msg: null,
  };
  render();
}

// ── INIT ──────────────────────────────────────────────────────────────────────
async function init() {
  loadToken(async token => {
    if (!token) {
      state.view = "login";
      return render();
    }

    state.token   = token;
    state.loading = true;
    render();

    try {
      state.user = await api.get("/api/users/me", token);
      await loadDashboardData();
      state.view    = "dashboard";
      state.loading = false;
      render();
    } catch {
      // Token expired or invalid
      clearToken();
      state.token   = null;
      state.view    = "login";
      state.loading = false;
      render();
    }
  });
}

document.addEventListener("DOMContentLoaded", init);
