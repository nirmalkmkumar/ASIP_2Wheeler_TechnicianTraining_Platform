(function (S) {
  const PAGE_META = {
    dashboard: ["Dashboard", "Live workshop training metrics and alerts"],
    trainees: ["Trainees", "Registration, profiles, and 4-pillar individual progress"],
    batches: ["Batches", "Cohort capacity, trainers, attendance, and progress"],
    trainers: ["Trainers", "Instructor profiles and supervised workshop records"],
    attendance: ["Attendance", "Daily batch attendance register, hours, and audit trail"],
    modules: ["Learning Modules", "Proposed 60-hour curriculum, lessons, and knowledge quizzes"],
    tasks: ["Practical Tasks", "Workshop task library and practice attempt history"],
    assessments: ["Assessments", "Competency-based checklists, safety rules, and trainer feedback"],
    gallery: ["Evidence Gallery", "Persistent workshop photos linked to trainees and tasks"],
    reports: ["Reports", "Downloadable PDF & CSV training and competency reports"],
    settings: ["Settings", "Security, demonstration data management, and safety principles"],
  };

  S.setDemoPill = function (active) {
    const pill = document.getElementById("demo-mode-pill");
    if (pill) pill.classList.toggle("hidden", !active);
    S.state.hasDemoData = Boolean(active);
  };

  function closeSidebarMobile() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  }

  function openSidebarMobile() {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebar-backdrop").classList.remove("hidden");
  }

  S.renderCurrentPage = async function () {
    const page = S.state.currentPage || "dashboard";
    const meta = PAGE_META[page] || PAGE_META.dashboard;
    document.getElementById("page-title").textContent = meta[0];
    document.getElementById("page-subtitle").textContent = meta[1];

    document.querySelectorAll("#nav-list .nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === page);
    });

    const root = document.getElementById("main-content");
    const renderer = S.pages[page];
    if (!renderer) {
      root.innerHTML = `<div class="alert alert-danger">Page not implemented: ${S.esc(page)}</div>`;
      return;
    }
    try {
      await renderer(root);
    } catch (err) {
      root.innerHTML = `<div class="alert alert-danger"><strong>Unable to load ${S.esc(meta[0])}:</strong> ${S.esc(err.message)}</div>`;
    }
  };

  S.navigate = function (page) {
    if (!PAGE_META[page]) page = "dashboard";
    if (S.state.currentPage !== page) {
      if (page !== "trainees") S.state.selectedTraineeId = null;
      if (page !== "batches") S.state.selectedBatchId = null;
    }
    S.state.currentPage = page;
    window.location.hash = page;
    closeSidebarMobile();
    S.renderCurrentPage();
  };

  function showLoginView() {
    S.state.admin = null;
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("login-view").classList.remove("hidden");
    document.getElementById("main-content").innerHTML = "";
  }

  function showAppShell(admin) {
    S.state.admin = admin;
    document.getElementById("login-view").classList.add("hidden");
    document.getElementById("app-shell").classList.remove("hidden");
    document.getElementById("admin-name-label").textContent = admin.full_name || "Administrator";
    document.getElementById("admin-email-label").textContent = admin.email || "";
    document.getElementById("admin-avatar").textContent = S.initials(admin.full_name || "A");

    const hashPage = (window.location.hash || "").replace("#", "").trim();
    S.state.currentPage = PAGE_META[hashPage] ? hashPage : "dashboard";
    S.renderCurrentPage();
  }

  S.onUnauthorized = showLoginView;

  async function init() {
    // Modal listeners
    document.getElementById("modal-close").addEventListener("click", S.closeModal);
    document.getElementById("modal-overlay").addEventListener("click", (e) => {
      if (e.target.id === "modal-overlay") S.closeModal();
    });

    // Mobile drawer listeners
    document.getElementById("mobile-menu-btn").addEventListener("click", openSidebarMobile);
    document.getElementById("sidebar-close").addEventListener("click", closeSidebarMobile);
    document.getElementById("sidebar-backdrop").addEventListener("click", closeSidebarMobile);

    // Nav items
    document.querySelectorAll("#nav-list .nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.dataset.page === "trainees") S.state.selectedTraineeId = null;
        if (btn.dataset.page === "batches") S.state.selectedBatchId = null;
        S.navigate(btn.dataset.page);
      });
    });

    // Refresh
    document.getElementById("quick-refresh-btn").addEventListener("click", () => S.renderCurrentPage());

    // Hash change support
    window.addEventListener("hashchange", () => {
      if (!S.state.admin) return;
      const hashPage = (window.location.hash || "").replace("#", "").trim();
      if (PAGE_META[hashPage] && hashPage !== S.state.currentPage) {
        S.state.currentPage = hashPage;
        S.renderCurrentPage();
      }
    });

    // Login form
    document.getElementById("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("login-error");
      errEl.classList.add("hidden");
      const btn = document.getElementById("login-submit");
      btn.disabled = true;
      btn.textContent = "Signing in...";
      try {
        const email = document.getElementById("login-email").value.trim();
        const password = document.getElementById("login-password").value;
        const res = await S.api("/api/auth/login", {
          method: "POST",
          body: { email, password },
        });
        document.getElementById("login-password").value = "";
        showAppShell(res.admin);
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      } finally {
        btn.disabled = false;
        btn.textContent = "Sign In to SparkL";
      }
    });

    // Logout
    document.getElementById("logout-btn").addEventListener("click", async () => {
      try {
        await S.api("/api/auth/logout", { method: "POST" });
      } catch (_) {}
      showLoginView();
      S.toast("Signed out securely.", "info");
    });

    // Check existing session
    try {
      const me = await S.api("/api/auth/me");
      if (me.authenticated && me.admin) {
        showAppShell(me.admin);
      } else {
        showLoginView();
      }
    } catch (_) {
      showLoginView();
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})(window.SparkL);
