window.SparkL = window.SparkL || {};

(function (S) {
  S.state = {
    admin: null,
    currentPage: "dashboard",
    selectedTraineeId: null,
    selectedTraineeTab: "overview",
    selectedBatchId: null,
    selectedModuleId: null,
    selectedTaskId: null,
    hasDemoData: false,
  };

  S.esc = function (val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  S.todayISO = function () {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  };

  S.toast = function (message, type = "info") {
    const box = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 4200);
  };

  S.api = async function (url, options = {}) {
    const opts = {
      credentials: "same-origin",
      ...options,
    };
    if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== "string") {
      opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
      opts.body = JSON.stringify(opts.body);
    }
    const resp = await fetch(url, opts);
    let data = {};
    const ctype = resp.headers.get("Content-Type") || "";
    if (ctype.includes("application/json")) {
      data = await resp.json();
    }
    if (resp.status === 401) {
      if (S.onUnauthorized) S.onUnauthorized();
      throw new Error(data.error || "Session expired. Please sign in again.");
    }
    if (!resp.ok) {
      throw new Error(data.error || `Request failed (${resp.status})`);
    }
    return data;
  };

  S.openModal = function (title, bodyHtml, onMount = null, wide = false) {
    const overlay = document.getElementById("modal-overlay");
    const dialog = document.getElementById("modal-dialog");
    document.getElementById("modal-title").textContent = title;
    const body = document.getElementById("modal-body");
    body.innerHTML = bodyHtml;
    dialog.classList.toggle("wide", Boolean(wide));
    overlay.classList.remove("hidden");
    if (typeof onMount === "function") {
      onMount(body);
    }
  };

  S.closeModal = function () {
    document.getElementById("modal-overlay").classList.add("hidden");
    document.getElementById("modal-body").innerHTML = "";
  };

  S.demoBadge = function (isDemo) {
    return Number(isDemo) === 1 ? '<span class="badge badge-demo">Demo Data</span>' : "";
  };

  S.statusBadge = function (status) {
    const s = String(status || "");
    const map = {
      Active: "badge-success",
      Present: "badge-success",
      Competent: "badge-success",
      Passed: "badge-success",
      Completed: "badge-info",
      Planned: "badge-info",
      Late: "badge-warning",
      "Half-day": "badge-warning",
      "Needs practice": "badge-warning",
      Excused: "badge-neutral",
      Inactive: "badge-neutral",
      Archived: "badge-neutral",
      "Not assessed": "badge-neutral",
      Withdrawn: "badge-danger",
      Absent: "badge-danger",
      "Reassessment required": "badge-danger",
      "Not Passed": "badge-danger",
      Petrol: "badge-warning",
      EV: "badge-teal",
      General: "badge-info",
    };
    const cls = map[s] || "badge-neutral";
    return `<span class="badge ${cls}">${S.esc(s)}</span>`;
  };

  S.renderLoading = function (label = "Loading records...") {
    return `<div class="card"><p style="color:var(--text-muted)">${S.esc(label)}</p></div>`;
  };

  S.renderCompetencyDonut = function (items) {
    const colors = {
      Competent: "#059669",
      "Needs practice": "#d97706",
      "Reassessment required": "#dc2626",
      "Not assessed": "#94a3b8",
    };
    const total = items.reduce((acc, x) => acc + (x.count || 0), 0);
    if (total === 0) {
      return '<p style="color:var(--text-muted);font-size:0.9rem;">No practical attempt records yet.</p>';
    }
    const r = 46;
    const c = 2 * Math.PI * r;
    let offset = 0;
    const segments = items
      .filter((i) => i.count > 0)
      .map((i) => {
        const frac = i.count / total;
        const dash = frac * c;
        const seg = `<circle cx="64" cy="64" r="${r}" fill="none" stroke="${colors[i.status] || "#64748b"}" stroke-width="18" stroke-dasharray="${dash} ${c - dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 64 64)"></circle>`;
        offset += dash;
        return seg;
      })
      .join("");

    const legend = items
      .map(
        (i) => `
        <div class="row-wrap" style="justify-content:space-between;font-size:0.86rem;">
          <span class="row-wrap" style="gap:7px;">
            <span style="width:10px;height:10px;border-radius:3px;background:${colors[i.status] || "#64748b"};display:inline-block;"></span>
            <span>${S.esc(i.status)}</span>
          </span>
          <strong>${i.count}</strong>
        </div>`
      )
      .join("");

    return `
      <div class="row-wrap" style="gap:24px;align-items:center;">
        <svg width="128" height="128" viewBox="0 0 128 128" aria-label="Competency distribution chart">
          <circle cx="64" cy="64" r="${r}" fill="none" stroke="#e2e8f0" stroke-width="18"></circle>
          ${segments}
          <text x="64" y="61" text-anchor="middle" font-size="18" font-weight="700" fill="#0f172a">${total}</text>
          <text x="64" y="77" text-anchor="middle" font-size="10" fill="#64748b">Attempts</text>
        </svg>
        <div class="stack-sm" style="flex:1;min-width:170px;">${legend}</div>
      </div>`;
  };

  S.initials = function (name) {
    const parts = String(name || "T").trim().split(/\s+/);
    return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || "T";
  };
})(window.SparkL);
