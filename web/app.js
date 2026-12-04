(() => {
  "use strict";

  const state = {
    simulate: false,
    scenario: "memory_bound",
    activeTab: "home",
    snapshot: null,
    analysis: null,
    pulse: null,
    care: null,
    insights: null,
    recovery: null,
    actions: [],
    policy: null,
    passport: null,
    passportRedact: true,
    report: null,
    lab: null,
    pendingAction: null,
    lastFocusedEl: null,
    charts: {},
  };

  const els = {
    offlineBanner: document.getElementById("offline-banner"),
    retryHealthBtn: document.getElementById("retry-health-btn"),
    pulseHeaderPill: document.getElementById("pulse-header-pill"),
    modeBadge: document.getElementById("mode-badge"),
    themeToggle: document.getElementById("theme-toggle"),
    scenarioBar: document.getElementById("scenario-bar"),
    globalAlert: document.getElementById("global-alert"),
    tabBtns: Array.from(document.querySelectorAll(".tab-btn")),
    panels: {
      home: document.getElementById("panel-home"),
      pulse: document.getElementById("panel-pulse"),
      care: document.getElementById("panel-care"),
      insights: document.getElementById("panel-insights"),
      apps: document.getElementById("panel-apps"),
      history: document.getElementById("panel-history"),
      settings: document.getElementById("panel-settings"),
    },
    homeHealthHeadline: document.getElementById("home-health-headline"),
    homeHealthSummary: document.getElementById("home-health-summary"),
    homeHealthScoreRing: document.getElementById("home-health-score-ring"),
    homeHealthScore: document.getElementById("home-health-score"),
    homeHealthScoreStatus: document.getElementById("home-health-score-status"),
    homeHealthScoreDescription: document.getElementById("home-health-score-description"),
    lastScanLine: document.getElementById("last-scan-line"),
    scanBtn: document.getElementById("scan-btn"),
    scanProgressWrap: document.getElementById("scan-progress-wrap"),
    scanProgressBar: document.getElementById("scan-progressbar"),
    scanProgressFill: document.getElementById("scan-progress-fill"),
    scanProgressLabel: document.getElementById("scan-progress-label"),
    homePulseAlertCard: document.getElementById("home-pulse-alert-card"),
    homeAlertHeadline: document.getElementById("home-alert-headline"),
    homeAlertMessage: document.getElementById("home-alert-message"),
    homeAlertApps: document.getElementById("home-alert-apps"),
    homeReviewNowBtn: document.getElementById("home-review-now-btn"),
    homeSnoozeBtn: document.getElementById("home-snooze-btn"),
    homeQWellTitle: document.getElementById("home-q-well-title"),
    homeQWellBody: document.getElementById("home-q-well-body"),
    homeQSlowTitle: document.getElementById("home-q-slow-title"),
    homeQSlowBody: document.getElementById("home-q-slow-body"),
    homeQWhatTitle: document.getElementById("home-q-what-title"),
    homeQWhatBody: document.getElementById("home-q-what-body"),
    homeQDoTitle: document.getElementById("home-q-do-title"),
    homeQDoBody: document.getElementById("home-q-do-body"),
    homeQSafeTitle: document.getElementById("home-q-safe-title"),
    homeQSafeBody: document.getElementById("home-q-safe-body"),
    homeQVerifyTitle: document.getElementById("home-q-verify-title"),
    homeQVerifyBody: document.getElementById("home-q-verify-body"),
    homeVerifyBtn: document.getElementById("home-verify-btn"),

    pulseStateBadge: document.getElementById("pulse-state-badge"),
    pulsePauseBtn: document.getElementById("pulse-pause-btn"),
    pulseWidgetToggleBtn: document.getElementById("pulse-widget-toggle-btn"),
    pulseStatusDot: document.getElementById("pulse-status-dot"),
    pulseStatusHeadline: document.getElementById("pulse-status-headline"),
    pulseStatusSummary: document.getElementById("pulse-status-summary"),
    pulseAlertBanner: document.getElementById("pulse-alert-banner"),
    pulseAlertHeadline: document.getElementById("pulse-alert-headline"),
    pulseAlertMessage: document.getElementById("pulse-alert-message"),
    pulseAlertWhy: document.getElementById("pulse-alert-why"),
    pulseAlertStep: document.getElementById("pulse-alert-step"),
    pulseAlertApps: document.getElementById("pulse-alert-apps"),
    pulseSnoozeNote: document.getElementById("pulse-snooze-note"),
    pulseReviewNowBtn: document.getElementById("pulse-review-now-btn"),
    pulseLaterBtn: document.getElementById("pulse-later-btn"),
    pulseDismissBtn: document.getElementById("pulse-dismiss-btn"),
    pulsePredictiveCard: document.getElementById("pulse-predictive-card"),
    pulsePredHeadline: document.getElementById("pulse-pred-headline"),
    pulsePredMsg: document.getElementById("pulse-pred-msg"),
    pulsePredWhy: document.getElementById("pulse-pred-why"),
    pulsePredNext: document.getElementById("pulse-pred-next"),
    pulseCompanionList: document.getElementById("pulse-companion-list"),

    careProtectionBadge: document.getElementById("care-protection-badge"),
    careCheckBtn: document.getElementById("care-check-btn"),
    careOverviewHeadline: document.getElementById("care-overview-headline"),
    careOverviewSummary: document.getElementById("care-overview-summary"),
    careVerificationBanner: document.getElementById("care-verification-banner"),
    careAutoStatusHeadline: document.getElementById("care-auto-status-headline"),
    careAutoStatusDesc: document.getElementById("care-auto-status-desc"),
    careAllClear: document.getElementById("care-all-clear"),
    careAllClearTitle: document.getElementById("care-all-clear-title"),
    careAllClearMsg: document.getElementById("care-all-clear-msg"),
    careSuggestionsList: document.getElementById("care-suggestions-list"),
    careAppsList: document.getElementById("care-apps-list"),
    careChangesList: document.getElementById("care-changes-list"),
    healStateBadge: document.getElementById("heal-state-badge"),
    healRunBtn: document.getElementById("heal-run-btn"),
    polEnabled: document.getElementById("pol-enabled"),
    polRollback: document.getElementById("pol-rollback"),
    polSuspend: document.getElementById("pol-suspend"),
    polPrio: document.getElementById("pol-prio"),
    careSafetyPromises: document.getElementById("care-safety-promises"),
    healRunResult: document.getElementById("heal-run-result"),

    insightsSimpleHeadline: document.getElementById("insights-simple-headline"),
    insightsSimpleSummary: document.getElementById("insights-simple-summary"),
    usualLearningBadge: document.getElementById("usual-learning-badge"),
    insightsRefreshBtn: document.getElementById("insights-refresh-btn"),
    usualStateTitle: document.getElementById("usual-state-title"),
    usualStateDesc: document.getElementById("usual-state-desc"),
    usualComparisonList: document.getElementById("usual-comparison-list"),
    insightsItemsList: document.getElementById("insights-items-list"),
    insightsSourceTag: document.getElementById("insights-source-tag"),
    insightsChartEmpty: document.getElementById("insights-chart-empty"),
    insightsChartWrap: document.getElementById("insights-chart-wrap"),

    appsRefreshBtn: document.getElementById("apps-refresh-btn"),
    appsEmpty: document.getElementById("apps-empty"),
    appsContent: document.getElementById("apps-content"),
    appsGroupedList: document.getElementById("apps-grouped-list"),
    appsStartupList: document.getElementById("apps-startup-list"),

    historySummaryLine: document.getElementById("history-summary-line"),
    verifyBtn: document.getElementById("verify-btn"),
    passportExportJson: document.getElementById("passport-export-json"),
    passportExportHtml: document.getElementById("passport-export-html"),
    historyVerifyCard: document.getElementById("history-verify-card"),
    historyVerifyHeadline: document.getElementById("history-verify-headline"),
    historyVerifySummary: document.getElementById("history-verify-summary"),
    repRegressionBox: document.getElementById("rep-regression-box"),
    repRegressionText: document.getElementById("rep-regression-text"),
    repRollbackBtn: document.getElementById("rep-rollback-btn"),
    historyVerifyTech: document.getElementById("history-verify-tech"),
    historyRecoveriesList: document.getElementById("history-recoveries-list"),
    historyActionsList: document.getElementById("history-actions-list"),

    setWidgetVisible: document.getElementById("set-widget-visible"),
    passportRedactChk: document.getElementById("passport-redact-chk"),
    contextModeSelect: document.getElementById("context-mode-select"),
    settingsClearSkipsBtn: document.getElementById("settings-clear-skips-btn"),
    labPresetSelect: document.getElementById("lab-preset-select"),
    labStartBtn: document.getElementById("lab-start-btn"),
    labStopBtn: document.getElementById("lab-stop-btn"),
    labStatusText: document.getElementById("lab-status-text"),

    modal: document.getElementById("confirm-modal"),
    modalTitle: document.getElementById("modal-title"),
    modalWhatHappens: document.getElementById("modal-what-happens"),
    modalWhy: document.getElementById("modal-why"),
    modalInterruptionList: document.getElementById("modal-interruption-list"),
    modalReversibleText: document.getElementById("modal-reversible-text"),
    modalCancelBtn: document.getElementById("modal-cancel-btn"),
    modalApplyBtn: document.getElementById("modal-apply-btn"),

    appDetailsModal: document.getElementById("app-details-modal"),
    appDetailsTitle: document.getElementById("app-details-title"),
    appDetailsSubtitle: document.getElementById("app-details-subtitle"),
    appDetailsRows: document.getElementById("app-details-rows"),
    appDetailsCloseBtn: document.getElementById("app-details-close-btn"),

    toast: document.getElementById("toast"),
  };

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function themeTokens() {
    const s = getComputedStyle(document.documentElement);
    return {
      ok: s.getPropertyValue("--tone-ok").trim() || "#2E5E43",
      warn: s.getPropertyValue("--tone-warn").trim() || "#8A5311",
      danger: s.getPropertyValue("--tone-danger").trim() || "#943229",
      clay: s.getPropertyValue("--color-accent-clay").trim() || "#B8A387",
      textMuted: s.getPropertyValue("--text-secondary").trim() || "#7A7267",
      grid: s.getPropertyValue("--color-border").trim() || "#DFD6C7",
    };
  }

  function fmtTime(ts) {
    if (!ts) return "—";
    try {
      return new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch (_e) {
      return String(ts);
    }
  }

  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => els.toast.classList.add("hidden"), 3600);
  }

  function showAlert(msg) {
    if (!msg) {
      els.globalAlert.classList.add("hidden");
      els.globalAlert.textContent = "";
      return;
    }
    els.globalAlert.textContent = msg;
    els.globalAlert.classList.remove("hidden");
  }

  function destroyChart(id) {
    if (state.charts[id]) {
      state.charts[id].destroy();
      delete state.charts[id];
    }
  }

  function applyTheme(theme) {
    const root = document.documentElement;
    if (theme === "dark") root.setAttribute("data-theme", "dark");
    else if (theme === "light") root.setAttribute("data-theme", "light");
    else root.removeAttribute("data-theme");
    const label = theme === "dark" ? "Dark" : theme === "light" ? "Light" : "Auto";
    els.themeToggle.textContent = `Theme: ${label}`;
  }

  function initTheme() {
    const saved = localStorage.getItem("revive_theme") || "light";
    applyTheme(saved);
    els.themeToggle.addEventListener("click", () => {
      const cur = localStorage.getItem("revive_theme") || "light";
      const next = cur === "light" ? "dark" : cur === "dark" ? "auto" : "light";
      localStorage.setItem("revive_theme", next);
      applyTheme(next);
      if (state.activeTab === "insights" && state.insights) renderInsights();
    });
  }

  async function apiFetch(path, options = {}) {
    try {
      const resp = await fetch(path, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options,
      });
      els.offlineBanner.classList.add("hidden");
      if (!resp.ok) {
        let detail = `Request failed (${resp.status})`;
        try {
          const body = await resp.json();
          if (body && typeof body.detail === "string") detail = body.detail;
        } catch (_e) {
          /* ignore */
        }
        const err = new Error(detail);
        err.status = resp.status;
        throw err;
      }
      return await resp.json();
    } catch (err) {
      if (err instanceof TypeError) {
        els.offlineBanner.classList.remove("hidden");
        const netErr = new Error("Revive background service could not be reached.");
        netErr.network = true;
        throw netErr;
      }
      throw err;
    }
  }

  function switchTab(name, focusTab = false) {
    if (!els.panels[name]) return;
    state.activeTab = name;
    els.tabBtns.forEach((btn) => {
      const active = btn.dataset.tab === name;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.tabIndex = active ? 0 : -1;
      if (active && focusTab) btn.focus();
    });
    Object.entries(els.panels).forEach(([key, panel]) => {
      if (panel) panel.classList.toggle("hidden", key !== name);
    });
    if (name === "pulse") refreshPulse();
    if (name === "care") refreshCare();
    if (name === "insights") refreshInsights();
    if (name === "apps") refreshCare();
    if (name === "history") refreshHistory();
  }

  function initTabs() {
    els.tabBtns.forEach((btn, idx) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
      btn.addEventListener("keydown", (ev) => {
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          switchTab(els.tabBtns[(idx + 1) % els.tabBtns.length].dataset.tab, true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          switchTab(els.tabBtns[(idx - 1 + els.tabBtns.length) % els.tabBtns.length].dataset.tab, true);
        }
      });
    });
    document.querySelectorAll(".nav-jump").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.jump));
    });
  }

  // --- Render Home (Answers 6 plain-language questions) ---
  function renderHome() {
    const p = state.pulse;
    const snap = state.snapshot;
    const an = state.analysis;
    const care = state.care;

    if (snap) {
      els.lastScanLine.textContent = `Last checkup: ${fmtTime(snap.ts)}${state.simulate ? " (practice mode)" : ""}`;
    } else {
      els.lastScanLine.textContent = "Last checkup: Waiting for first checkup";
    }

    if (p) {
      els.homeHealthHeadline.textContent = p.headline;
      els.homeHealthSummary.textContent = p.summary;
      els.homeQWellTitle.textContent = p.learning_label;
      els.homeQWellBody.textContent = p.summary;

      const al = p.active_alert;
      if (al && !al.dismissed) {
        els.homePulseAlertCard.classList.remove("hidden");
        els.homeAlertHeadline.textContent = al.headline;
        els.homeAlertMessage.textContent = al.snoozed ? `${al.message} (Reminder paused — issue not marked resolved.)` : al.message;
        els.homeAlertApps.textContent = al.contributing_apps && al.contributing_apps.length
          ? `Apps using resources: ${al.contributing_apps.join(", ")}`
          : al.recommended_step;
      } else {
        els.homePulseAlertCard.classList.add("hidden");
      }
    }

    // Display the score already calculated by the existing analyzer.
    if (an && snap && Number.isFinite(Number(an.score))) {
      const score = Math.max(0, Math.min(100, Math.round(Number(an.score))));
      const healthy = an.bottleneck === "healthy";

      els.homeHealthScore.textContent = String(score);
      els.homeHealthScoreRing.style.setProperty("--score-angle", `${score * 3.6}deg`);
      els.homeHealthScoreRing.setAttribute("aria-valuenow", String(score));
      els.homeHealthScoreRing.classList.toggle("is-healthy", healthy);
      els.homeHealthScoreRing.classList.toggle("is-attention", !healthy);

      els.homeHealthScoreStatus.textContent = healthy ? "Healthy" : "Needs attention";
      els.homeHealthScoreDescription.textContent = healthy
        ? "Your current system load looks steady."
        : (an.explanation.title || "Your computer is under extra load.");
    } else {
      els.homeHealthScore.textContent = "?";
      els.homeHealthScoreRing.style.setProperty("--score-angle", "0deg");
      els.homeHealthScoreRing.setAttribute("aria-valuenow", "0");
      els.homeHealthScoreRing.classList.remove("is-healthy", "is-attention");
      els.homeHealthScoreStatus.textContent = "Awaiting checkup";
      els.homeHealthScoreDescription.textContent =
        "Run your first checkup to see how your computer is doing.";
    }

    if (an && snap) {
      if (an.bottleneck === "healthy") {
        els.homeQSlowTitle.textContent = "Nothing is slowing your PC down right now";
        els.homeQSlowBody.textContent = "Memory, processor activity, and startup apps look steady.";
      } else {
        els.homeQSlowTitle.textContent = "Yes — your computer is under extra load";
        els.homeQSlowBody.textContent = an.explanation.title || "Background apps are putting extra pressure on your system.";
      }
      els.homeQWhatTitle.textContent = an.explanation.concept || "Current picture";
      els.homeQWhatBody.textContent = an.explanation.analogy || an.explanation.text;
    } else {
      els.homeQSlowTitle.textContent = "Click Check my PC now to inspect";
      els.homeQWhatTitle.textContent = p ? p.learning_label : "Learning your computer";
    }

    if (care && care.suggestions && care.suggestions.length) {
      els.homeQDoTitle.textContent = `Review ${care.suggestions.length} suggested fix(es) in PC Care`;
      els.homeQDoBody.textContent = `Suggested first step: ${care.suggestions[0].app_name} — ${care.suggestions[0].recommended_fix}`;
    } else {
      els.homeQDoTitle.textContent = "No fixes needed right now";
      els.homeQDoBody.textContent = "Revive will let you know calmly if background apps start competing for memory or processor time.";
    }

    if (state.report) {
      if (state.report.outcome === "Improved") {
        els.homeQVerifyTitle.textContent = "Your computer improved after the fix";
        els.homeQVerifyBody.textContent = "Available memory increased or background demand dropped cleanly.";
      } else if (state.report.outcome === "Worsened") {
        els.homeQVerifyTitle.textContent = "No improvement — restore recommended";
        els.homeQVerifyBody.textContent = "Open Recovery History or PC Care to restore your earlier settings cleanly.";
      } else {
        els.homeQVerifyTitle.textContent = "No clear change detected yet";
        els.homeQVerifyBody.textContent = "The system remained within ordinary background variation.";
      }
    }
  }

  // --- Render Smart Pulse ---
  function renderPulse() {
    const p = state.pulse;
    if (!p) return;

    const pillCls = p.status_tone === "danger" ? "badge-warn" : p.status_tone === "warn" ? "badge-warn" : p.status_tone === "ok" ? "badge-live" : "badge-neutral";
    els.pulseHeaderPill.className = `badge ${pillCls}`;
    els.pulseHeaderPill.textContent = `Smart Pulse: ${p.learning_label}`;

    els.pulseStateBadge.className = `badge ${pillCls}`;
    els.pulseStateBadge.textContent = p.paused ? "Paused" : p.learning_label;
    els.pulseStatusDot.className = `pulse-dot ${p.status_tone || ""}`;
    els.pulseStatusHeadline.textContent = p.headline;
    els.pulseStatusSummary.textContent = p.summary;

    els.pulsePauseBtn.textContent = p.paused ? "Resume Monitoring" : "Pause Monitoring";
    els.pulseWidgetToggleBtn.textContent = p.widget_visible ? "Hide Floating Widget" : "Show Floating Widget";
    els.setWidgetVisible.checked = Boolean(p.widget_visible);

    const al = p.active_alert;
    if (al && !al.dismissed) {
      els.pulseAlertBanner.classList.remove("hidden");
      els.pulseAlertHeadline.textContent = al.headline;
      els.pulseAlertMessage.textContent = al.message;
      els.pulseAlertWhy.textContent = al.why_it_matters;
      els.pulseAlertStep.textContent = al.recommended_step;
      els.pulseAlertApps.textContent = al.contributing_apps && al.contributing_apps.length
        ? `Apps involved: ${al.contributing_apps.join(", ")}`
        : "";
      if (al.snoozed) {
        els.pulseSnoozeNote.textContent = "Reminder paused for now. The underlying issue has not been marked resolved.";
        els.pulseSnoozeNote.classList.remove("hidden");
      } else {
        els.pulseSnoozeNote.classList.add("hidden");
      }
    } else {
      els.pulseAlertBanner.classList.add("hidden");
    }

    if (p.predictive_warning) {
      els.pulsePredictiveCard.classList.remove("hidden");
      els.pulsePredHeadline.textContent = p.predictive_warning;
      els.pulsePredMsg.textContent = p.predictive_uncertain ? "Early trend looks uncertain, so Revive will keep watching quietly." : "Observed across recent 5-second background checks.";
      els.pulsePredWhy.textContent = p.predictive_why || "Available memory has been decreasing across recent observations.";
      els.pulsePredNext.textContent = p.predictive_next_step || "Review applications using the most memory.";
    } else {
      els.pulsePredictiveCard.classList.add("hidden");
    }

    els.pulseCompanionList.innerHTML = "";
    const rows = [
      `Windows System Tray: ${p.tray_active ? "Connected and active in taskbar area" : "Runs alongside python run.py on Windows"}`,
      `Floating Desktop Widget: ${p.widget_visible ? "Visible on desktop" : "Hidden (re-show anytime from Tray or Settings)"}`,
      `Background Check Interval: Fixed 5 seconds`,
      `Monitoring State: ${p.paused ? "Paused by user" : "Watching quietly"}`,
    ];
    rows.forEach((txt) => {
      const li = document.createElement("li");
      li.textContent = txt;
      els.pulseCompanionList.appendChild(li);
    });
  }

  // --- Render PC Care (5 ordered sections) & Applications ---
  function renderCareAndApps() {
    const care = state.care;
    if (!care) return;

    // 1. PC Overview
    const ac = care.automatic_care;
    els.careProtectionBadge.className = `badge ${care.tone === "ok" ? "badge-live" : "badge-warn"}`;
    els.careProtectionBadge.textContent = ac.enabled ? "Protection + Automatic Care ON" : "Protection enabled";
    els.careOverviewHeadline.textContent = care.headline;
    els.careOverviewSummary.textContent = care.summary;
    els.careVerificationBanner.textContent = care.verification_status || "";
    els.careAutoStatusHeadline.textContent = ac.status_headline;
    els.careAutoStatusDesc.textContent = ac.status_description;

    // 2. Suggested Fixes
    els.careSuggestionsList.innerHTML = "";
    if (!care.suggestions.length) {
      els.careAllClear.classList.remove("hidden");
      els.careAllClearTitle.textContent = care.all_clear_title;
      els.careAllClearMsg.textContent = care.all_clear_message;
    } else {
      els.careAllClear.classList.add("hidden");
      care.suggestions.forEach((sug) => {
        const card = document.createElement("div");
        card.className = "cause-item";

        const body = document.createElement("div");
        const title = document.createElement("h4");
        title.textContent = sug.title;

        const noticed = document.createElement("p");
        noticed.innerHTML = `<strong>What we noticed:</strong> `;
        noticed.appendChild(document.createTextNode(sug.what_we_noticed));

        const recP = document.createElement("p");
        recP.innerHTML = `<strong>Recommended fix:</strong> `;
        recP.appendChild(document.createTextNode(sug.recommended_fix));

        const whyP = document.createElement("p");
        whyP.innerHTML = `<strong>Why this may help:</strong> `;
        whyP.appendChild(document.createTextNode(sug.why_this_may_help));

        const beforeP = document.createElement("p");
        beforeP.className = "muted small-meta";
        beforeP.innerHTML = `<strong>Before you continue:</strong> `;
        beforeP.appendChild(document.createTextNode(sug.before_you_continue));

        body.append(title, noticed, recP, whyP, beforeP);

        const actions = document.createElement("div");
        actions.className = "report-btn-group";
        const reviewBtn = document.createElement("button");
        reviewBtn.type = "button";
        reviewBtn.className = "btn btn-primary btn-sm";
        reviewBtn.textContent = "Review Fix";
        reviewBtn.addEventListener("click", () => openSuggestionReviewModal(sug, reviewBtn));

        const skipBtn = document.createElement("button");
        skipBtn.type = "button";
        skipBtn.className = "btn btn-secondary btn-sm";
        skipBtn.textContent = "Skip";
        skipBtn.addEventListener("click", () => skipSuggestion(sug, skipBtn));

        actions.append(reviewBtn, skipBtn);
        card.append(body, actions);
        els.careSuggestionsList.appendChild(card);
      });
    }

    // 3. Running Apps summary in PC Care + Full Applications screen
    const renderAppCards = (container, limit) => {
      container.innerHTML = "";
      const list = limit ? care.apps.slice(0, limit) : care.apps;
      if (!list.length) {
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = "Click Check for Fixes above to see which apps are using resources.";
        container.appendChild(p);
        return;
      }
      list.forEach((grp) => {
        const card = document.createElement("div");
        card.className = "cause-item";
        const left = document.createElement("div");
        const titleRow = document.createElement("div");
        titleRow.className = "cause-title-row";
        const nameEl = document.createElement("strong");
        nameEl.textContent = grp.display_name;
        const badge = document.createElement("span");
        badge.className = `tag ${grp.protected ? "tag-estimated" : "tag-measured"}`;
        badge.textContent = grp.protected ? "Protected" : "Can be reviewed";
        titleRow.append(nameEl, badge);

        const memP = document.createElement("p");
        memP.className = "muted";
        memP.textContent = `Memory used: ${grp.combined_memory_label} • Processor activity: ${grp.cpu_activity}`;

        const noteP = document.createElement("p");
        noteP.className = "muted small-meta";
        noteP.textContent = grp.grouping_note;

        left.append(titleRow, memP, noteP);

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = "View Details";
        btn.addEventListener("click", () => openAppDetailsModal(grp, btn));

        card.append(left, btn);
        container.appendChild(card);
      });
    };

    renderAppCards(els.careAppsList, 6);

    if (care.apps.length || state.snapshot) {
      els.appsEmpty.classList.add("hidden");
      els.appsContent.classList.remove("hidden");
      renderAppCards(els.appsGroupedList, 0);

      els.appsStartupList.innerHTML = "";
      if (!care.startup_apps.length) {
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = "No startup apps found in your latest check.";
        els.appsStartupList.appendChild(p);
      } else {
        care.startup_apps.forEach((st) => {
          const row = document.createElement("div");
          row.className = "cause-item";
          const left = document.createElement("div");
          const strong = document.createElement("strong");
          strong.textContent = st.name;
          const meta = document.createElement("p");
          meta.className = "muted small-meta";
          meta.textContent = st.protected
            ? "Essential Windows startup item — protected."
            : `Starts automatically when signing into Windows (${st.source}).`;
          left.append(strong, meta);

          if (st.protected) {
            const b = document.createElement("span");
            b.className = "tag tag-estimated";
            b.textContent = "Protected";
            row.append(left, b);
          } else {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn btn-secondary btn-sm";
            btn.textContent = "Stop Startup Launch";
            btn.addEventListener("click", () =>
              openDirectReviewModal("disable_startup", st.id, st.name, `${st.name} will be removed from automatic Windows startup.`, "Helps sign-in feel lighter without removing the app.", ["The app will not auto-open next time you start Windows."], "Revive can turn startup back on anytime.", true, btn)
            );
            row.append(left, btn);
          }
          els.appsStartupList.appendChild(row);
        });
      }
    } else {
      els.appsEmpty.classList.remove("hidden");
      els.appsContent.classList.add("hidden");
    }

    // 4. Changes Made (live-verified state before offering restoration)
    els.careChangesList.innerHTML = "";
    if (!care.changes_made.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No changes have been made by Revive yet.";
      els.careChangesList.appendChild(p);
    } else {
      care.changes_made.forEach((ch) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        const info = document.createElement("div");
        const titleRow = document.createElement("div");
        titleRow.className = "cause-title-row";
        const strong = document.createElement("strong");
        strong.textContent = ch.title;
        const stBadge = document.createElement("span");
        stBadge.className = `tag ${ch.status === "applied" ? "tag-measured" : "badge-neutral"}`;
        stBadge.textContent = ch.status_label;
        titleRow.append(strong, stBadge);

        const desc = document.createElement("p");
        desc.className = "muted";
        desc.textContent = ch.description;

        const meta = document.createElement("small");
        meta.className = "muted";
        meta.textContent = `${ch.source_label} · ${fmtTime(ch.ts)}${ch.restore_unavailable_reason && !ch.can_restore ? " · " + ch.restore_unavailable_reason : ""}`;

        info.append(titleRow, desc, meta);
        row.appendChild(info);

        if (ch.can_restore && ch.restore_label) {
          const rBtn = document.createElement("button");
          rBtn.type = "button";
          rBtn.className = "btn btn-secondary btn-sm";
          rBtn.textContent = ch.restore_label;
          rBtn.addEventListener("click", () => handleUndo(ch.id, rBtn));
          row.appendChild(rBtn);
        }
        els.careChangesList.appendChild(row);
      });
    }

    // 5. Safety & Settings (Automatic Care)
    els.polEnabled.checked = Boolean(ac.enabled);
    els.polRollback.checked = Boolean(ac.auto_restore_on_regression);
    els.polSuspend.checked = Boolean(ac.allow_pause_inactive);
    els.polPrio.checked = Boolean(ac.allow_lower_priority);
    els.healStateBadge.className = `badge ${ac.enabled ? "badge-live" : "badge-neutral"}`;
    els.healStateBadge.textContent = ac.enabled ? "Automatic Care — ON" : "Automatic Care — OFF";

    els.careSafetyPromises.innerHTML = "";
    ac.safety_promises.forEach((txt) => {
      const li = document.createElement("li");
      li.textContent = txt;
      els.careSafetyPromises.appendChild(li);
    });
  }

  // --- Render Performance Insights + Usual Performance ---
  function renderInsights() {
    const ins = state.insights;
    if (!ins) return;
    els.insightsSimpleHeadline.textContent = ins.headline;
    els.insightsSimpleSummary.textContent = ins.summary;
    const badgeCls = ins.learning_state === "unusual" ? "badge-warn" : ins.learning_state === "healthy" ? "badge-live" : "badge-neutral";
    els.usualLearningBadge.className = `badge ${badgeCls}`;
    els.usualLearningBadge.textContent = ins.learning_label;
    els.usualStateTitle.textContent = ins.learning_label;
    els.usualStateDesc.textContent = ins.learning_description;
    els.insightsSourceTag.textContent = ins.simulated ? "practice 5-second history" : "live 5-second history";

    els.usualComparisonList.innerHTML = "";
    ins.usual_comparison.forEach((c) => {
      const row = document.createElement("div");
      row.className = "undo-item";
      const s = document.createElement("strong");
      s.textContent = c.area;
      const v = document.createElement("span");
      v.className = "muted";
      v.textContent = c.summary;
      row.append(s, v);
      els.usualComparisonList.appendChild(row);
    });

    els.insightsItemsList.innerHTML = "";
    ins.insights.forEach((item) => {
      const card = document.createElement("div");
      card.className = "cause-item";
      const left = document.createElement("div");
      const h4 = document.createElement("strong");
      h4.textContent = item.title;
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = item.summary;
      const basis = document.createElement("small");
      basis.className = "muted";
      basis.textContent = item.evidence_basis;
      left.append(h4, p, basis);
      card.appendChild(left);
      els.insightsItemsList.appendChild(card);
    });

    const labels = ins.trend_labels || [];
    if (labels.length < 2) {
      els.insightsChartEmpty.classList.remove("hidden");
      els.insightsChartWrap.classList.add("hidden");
      return;
    }
    els.insightsChartEmpty.classList.add("hidden");
    els.insightsChartWrap.classList.remove("hidden");

    const canvas = document.getElementById("chart-usual-trends");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-usual-trends");
    const tk = themeTokens();
    state.charts["chart-usual-trends"] = new window.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels,
        datasets: [
          { label: "Memory Demand", data: ins.memory_series, borderColor: tk.ok, backgroundColor: tk.ok, tension: 0.25, pointRadius: 2 },
          { label: "Processor Activity", data: ins.processor_series, borderColor: tk.warn, backgroundColor: tk.warn, tension: 0.25, pointRadius: 2 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 280 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted, maxRotation: 0, autoSkip: true }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  // --- Render Recovery History ---
  function renderHistory() {
    const rec = state.recovery;
    const pp = state.passport;
    const rep = state.report;
    const redact = Boolean(state.passportRedact);
    els.passportRedactChk.checked = redact;
    els.passportExportJson.href = `/passport/export?format=json&redact=${redact}`;
    els.passportExportHtml.href = `/passport/export?format=html&redact=${redact}`;

    if (rep) {
      els.historyVerifyCard.classList.remove("hidden");
      if (rep.outcome === "Improved") {
        els.historyVerifyHeadline.textContent = "Your computer improved after the recent fix";
        els.historyVerifySummary.textContent = rep.deltas.avail_mb > 0
          ? "Your computer has more available memory and less background strain."
          : "Background activity decreased cleanly.";
      } else if (rep.outcome === "Worsened") {
        els.historyVerifyHeadline.textContent = "We noticed slower performance after the change";
        els.historyVerifySummary.textContent = "You can restore your previous setting safely using the button below.";
      } else if (rep.outcome === "Unchanged") {
        els.historyVerifyHeadline.textContent = "We did not detect a clear improvement";
        els.historyVerifySummary.textContent = "Measurements stayed within normal background variation.";
      } else {
        els.historyVerifyHeadline.textContent = "The result could not be verified clearly";
        els.historyVerifySummary.textContent = "Try checking again after giving applications a moment to settle.";
      }
      els.repRegressionBox.classList.toggle("hidden", !(rep.regressed || rep.rollback_recommended));
      els.historyVerifyTech.textContent = `Internal measurements: before score ${rep.before.score}, after score ${rep.after.score}, memory change ${rep.deltas.avail_mb >= 0 ? "+" : ""}${rep.deltas.avail_mb} MB.`;
    } else {
      els.historyVerifyCard.classList.add("hidden");
    }

    els.historyRecoveriesList.innerHTML = "";
    const recs = (rec && rec.history) || [];
    if (!recs.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No recovery verifications recorded yet.";
      els.historyRecoveriesList.appendChild(p);
    } else {
      recs.forEach((h) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        const left = document.createElement("div");
        const title = document.createElement("strong");
        title.textContent = `${h.recommendation_presented || "Fix review"} — ${h.verification_outcome}`;
        const sub = document.createElement("p");
        sub.className = "muted small-meta";
        sub.textContent = `${fmtTime(h.ts)} · Trigger: ${h.incident_detected}`;
        left.append(title, sub);
        row.appendChild(left);
        els.historyRecoveriesList.appendChild(row);
      });
    }

    els.historyActionsList.innerHTML = "";
    const careChanges = (state.care && state.care.changes_made) || [];
    const fallbackActs = (pp && pp.actions) || [];
    if (!careChanges.length && !fallbackActs.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No action history recorded yet.";
      els.historyActionsList.appendChild(p);
    } else if (careChanges.length) {
      careChanges.forEach((c) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        const span = document.createElement("span");
        span.textContent = `${c.title} — ${c.status_label} (${c.description})`;
        row.appendChild(span);
        els.historyActionsList.appendChild(row);
      });
    }
  }

  // --- Modals ---
  function closeConfirmModal() {
    els.modal.classList.add("hidden");
    state.pendingAction = null;
    if (state.lastFocusedEl && typeof state.lastFocusedEl.focus === "function") state.lastFocusedEl.focus();
  }

  function openSuggestionReviewModal(sug, triggerEl) {
    openDirectReviewModal(
      sug.action_type,
      sug.target,
      sug.app_name,
      sug.what_will_happen,
      sug.why_this_may_help,
      sug.interruption_items,
      sug.reversibility_note,
      false,
      triggerEl
    );
  }

  function openDirectReviewModal(type, target, appName, whatHappens, whyText, interruptions, revText, fetchPreviewFirst, triggerEl) {
    state.lastFocusedEl = triggerEl;
    state.pendingAction = { type, target, appName };
    const isClose = type === "close_application";
    els.modalTitle.textContent = isClose ? `Close ${appName}` : "Review before applying";
    els.modalWhatHappens.textContent = whatHappens;
    els.modalWhy.textContent = whyText;
    els.modalInterruptionList.innerHTML = "";
    (interruptions || ["Minor background interruption while the change applies."]).forEach((txt) => {
      const li = document.createElement("li");
      li.textContent = txt;
      els.modalInterruptionList.appendChild(li);
    });
    els.modalReversibleText.textContent = revText;
    els.modalApplyBtn.textContent = isClose ? "Close Application" : "Confirm and Apply";
    els.modalApplyBtn.className = `btn ${isClose ? "btn-danger-outline" : "btn-primary"}`;
    els.modalApplyBtn.disabled = false;
    els.modal.classList.remove("hidden");
    els.modalCancelBtn.focus();

    if (fetchPreviewFirst) {
      els.modalApplyBtn.disabled = true;
      apiFetch("/actions/preview", { method: "POST", body: JSON.stringify({ type, target }) })
        .then((prev) => {
          if (prev.summary) els.modalWhatHappens.textContent = prev.summary;
          if (!prev.reversible) {
            els.modalReversibleText.textContent = "No — closing an application cannot be undone. Please save any open work first.";
          }
          els.modalApplyBtn.disabled = !prev.can_apply;
        })
        .catch((err) => {
          els.modalWhatHappens.textContent = err.message;
          els.modalApplyBtn.disabled = true;
        });
    }
  }

  function openAppDetailsModal(grp, triggerEl) {
    state.lastFocusedEl = triggerEl;
    els.appDetailsTitle.textContent = grp.display_name;
    els.appDetailsSubtitle.textContent = `${grp.grouping_note} Combined memory: ${grp.combined_memory_label}.`;
    els.appDetailsRows.innerHTML = "";

    grp.processes.forEach((proc) => {
      const row = document.createElement("div");
      row.className = "cause-item";
      const left = document.createElement("div");
      const st = document.createElement("strong");
      st.textContent = proc.name;
      const p = document.createElement("p");
      p.className = "muted small-meta";
      p.textContent = `Memory: ${proc.memory_label} • Processor activity: ${proc.cpu_activity} — ${proc.notes}`;
      left.append(st, p);
      row.appendChild(left);

      if (proc.protected) {
        const badge = document.createElement("span");
        badge.className = "tag tag-estimated";
        badge.textContent = "Protected";
        row.appendChild(badge);
      } else {
        const btns = document.createElement("div");
        btns.className = "report-btn-group";
        if (proc.can_pause) {
          const pBtn = document.createElement("button");
          pBtn.type = "button";
          pBtn.className = "btn btn-secondary btn-sm";
          pBtn.textContent = "Pause Inactive";
          pBtn.addEventListener("click", () => {
            els.appDetailsModal.classList.add("hidden");
            openDirectReviewModal("suspend", String(proc.pid), proc.name, `${proc.name}'s inactive background process will pause temporarily.`, "May reduce background activity cleanly.", ["Downloads or media playback in this background process may pause."], "Revive can resume the app anytime if it stays open.", true, pBtn);
          });
          btns.appendChild(pBtn);
        } else {
          const lBtn = document.createElement("button");
          lBtn.type = "button";
          lBtn.className = "btn btn-secondary btn-sm";
          lBtn.textContent = "Give Other Apps Attention";
          lBtn.addEventListener("click", () => {
            els.appDetailsModal.classList.add("hidden");
            openDirectReviewModal("lower_priority", String(proc.pid), proc.name, `${proc.name} will run with lower background priority.`, "Lets active windows respond smoothly.", ["Tasks inside this app may finish slightly slower."], "Revive can restore normal priority anytime.", true, lBtn);
          });
          btns.appendChild(lBtn);
        }

        const cBtn = document.createElement("button");
        cBtn.type = "button";
        cBtn.className = "btn btn-danger-outline btn-sm";
        cBtn.textContent = "Close Application";
        cBtn.addEventListener("click", () => {
          els.appDetailsModal.classList.add("hidden");
          openDirectReviewModal("close_application", String(proc.pid), proc.name, `Revive will ask ${proc.name}'s window to close normally so you can save your work.`, "Frees all memory used by that application once closed.", ["Save your work first — unsaved documents could prompt to save or be lost if discarded."], "No — closing an application cannot be undone.", true, cBtn);
        });
        btns.appendChild(cBtn);
        row.appendChild(btns);
      }
      els.appDetailsRows.appendChild(row);
    });

    els.appDetailsModal.classList.remove("hidden");
    els.appDetailsCloseBtn.focus();
  }

  async function confirmApply() {
    if (!state.pendingAction) return;
    const { type, target } = state.pendingAction;
    els.modalApplyBtn.disabled = true;
    els.modalCancelBtn.disabled = true;
    try {
      const rec = await apiFetch("/actions/apply", {
        method: "POST",
        body: JSON.stringify({ type, target }),
      });
      closeConfirmModal();
      showToast(rec.message);
      if (rec.status === "applied" && type !== "close_application") {
        showToast("Checking whether the change helped...");
        try {
          const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
          state.report = await apiFetch(`/verify${q}`, { method: "POST" });
        } catch (_e) {
          /* ignore */
        }
      }
      await refreshAll();
    } catch (err) {
      showAlert(err.message);
      closeConfirmModal();
    } finally {
      els.modalCancelBtn.disabled = false;
    }
  }

  async function skipSuggestion(sug, btn) {
    if (btn) btn.disabled = true;
    try {
      await apiFetch("/care/skip", {
        method: "POST",
        body: JSON.stringify({ action_type: sug.action_type, target: sug.target }),
      });
      showToast(`Skipped ${sug.app_name} for now.`);
      await refreshCare();
      renderHome();
    } catch (err) {
      showAlert(err.message);
    }
  }

  async function handleUndo(actionId, btn) {
    if (btn) btn.disabled = true;
    try {
      const rec = await apiFetch(`/actions/undo/${encodeURIComponent(actionId)}`, { method: "POST" });
      showToast(rec.message);
      await refreshAll();
    } catch (err) {
      showAlert(err.message);
      if (btn) btn.disabled = false;
    }
  }

  // --- API Refreshers ---
  async function checkHealth() {
    try {
      const h = await apiFetch("/health");
      state.simulate = Boolean(h.simulate);
      els.modeBadge.className = `badge ${state.simulate ? "badge-sim" : "badge-live"}`;
      els.modeBadge.textContent = state.simulate ? "Practice mode" : `Live (${h.os})`;
      els.scenarioBar.classList.toggle("hidden", !state.simulate);
      showAlert("");
    } catch (_err) {
      els.modeBadge.className = "badge badge-neutral";
      els.modeBadge.textContent = "Offline";
    }
  }

  async function refreshPulse() {
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      state.pulse = await apiFetch(`/pulse/status${q}`);
      renderPulse();
      renderHome();
    } catch (_e) {
      /* soft */
    }
  }

  async function refreshCare() {
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      state.care = await apiFetch(`/care${q}`);
      renderCareAndApps();
      renderHome();
    } catch (_e) {
      /* soft */
    }
  }

  async function refreshInsights() {
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      state.insights = await apiFetch(`/insights/simple${q}`);
      renderInsights();
    } catch (_e) {
      /* soft */
    }
  }

  async function refreshHistory() {
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      const [rec, pp] = await Promise.all([
        apiFetch(`/recovery${q}`),
        apiFetch(`/passport?redact=${state.passportRedact}`),
      ]);
      state.recovery = rec;
      state.passport = pp;
      renderHistory();
    } catch (_e) {
      /* soft */
    }
  }

  async function refreshAll() {
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      const [snap, an] = await Promise.all([
        apiFetch(`/snapshot${q}`).catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch(`/analysis${q}`).catch((e) => (e.status === 409 ? null : Promise.reject(e))),
      ]);
      state.snapshot = snap;
      state.analysis = an;
      await Promise.all([refreshPulse(), refreshCare(), refreshInsights(), refreshHistory()]);
    } catch (err) {
      if (!err.network) showAlert(err.message);
    }
  }

  async function runScan(targetTabAfter) {
    showAlert("");
    els.scanBtn.disabled = true;
    els.careCheckBtn.disabled = true;
    els.scanProgressWrap.classList.remove("hidden");
    els.scanProgressFill.style.width = "15%";
    els.scanProgressBar.setAttribute("aria-valuenow", "15");
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "?duration=4";
      await apiFetch(`/scan${q}`, { method: "POST" });
      els.scanProgressFill.style.width = "100%";
      els.scanProgressBar.setAttribute("aria-valuenow", "100");
      await refreshAll();
      showToast("Checkup complete.");
      if (targetTabAfter) switchTab(targetTabAfter);
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.scanBtn.disabled = false;
      els.careCheckBtn.disabled = false;
      setTimeout(() => els.scanProgressWrap.classList.add("hidden"), 300);
    }
  }

  async function saveAutomaticCare() {
    try {
      const pol = await apiFetch("/heal/policy", {
        method: "POST",
        body: JSON.stringify({
          enabled: els.polEnabled.checked,
          auto_rollback_on_regression: els.polRollback.checked,
          allow_suspend_idle: els.polSuspend.checked,
          allow_lower_priority: els.polPrio.checked,
          cooldown_minutes: 15,
          ram_trigger_pct: 88.0,
          cpu_trigger_pct: 85.0,
        }),
      });
      state.policy = pol;
      await refreshCare();
      showToast(pol.enabled ? "Automatic Care turned ON." : "Automatic Care turned OFF.");
    } catch (err) {
      showAlert(err.message);
    }
  }

  async function runVerifyNow() {
    els.verifyBtn.disabled = true;
    els.homeVerifyBtn.disabled = true;
    try {
      const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      state.report = await apiFetch(`/verify${q}`, { method: "POST" });
      await refreshAll();
      switchTab("history");
      showToast("Checked whether the computer improved.");
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.verifyBtn.disabled = false;
      els.homeVerifyBtn.disabled = false;
    }
  }

  async function snoozePulse() {
    try {
      await apiFetch("/pulse/snooze", { method: "POST", body: JSON.stringify({ minutes: 30 }) });
      await refreshPulse();
      showToast("Reminder paused — Revive kept the underlying condition open.");
    } catch (err) {
      showAlert(err.message);
    }
  }

  async function init() {
    initTheme();
    initTabs();

    els.scanBtn.addEventListener("click", () => runScan());
    els.careCheckBtn.addEventListener("click", () => runScan("care"));
    els.appsRefreshBtn.addEventListener("click", () => runScan("apps"));
    els.insightsRefreshBtn.addEventListener("click", refreshInsights);
    els.verifyBtn.addEventListener("click", runVerifyNow);
    els.homeVerifyBtn.addEventListener("click", runVerifyNow);
    els.retryHealthBtn.addEventListener("click", checkHealth);

    els.homeReviewNowBtn.addEventListener("click", () => switchTab("care"));
    els.pulseReviewNowBtn.addEventListener("click", () => switchTab("care"));
    els.homeSnoozeBtn.addEventListener("click", snoozePulse);
    els.pulseLaterBtn.addEventListener("click", snoozePulse);
    els.pulseDismissBtn.addEventListener("click", async () => {
      await apiFetch("/pulse/dismiss", { method: "POST" });
      await refreshPulse();
    });

    els.pulsePauseBtn.addEventListener("click", async () => {
      const nextPaused = !(state.pulse && state.pulse.paused);
      await apiFetch("/pulse/monitoring", { method: "POST", body: JSON.stringify({ paused: nextPaused }) });
      await refreshPulse();
      showToast(nextPaused ? "Smart Pulse monitoring paused." : "Smart Pulse monitoring resumed.");
    });

    const toggleWidget = async (vis) => {
      await apiFetch("/pulse/widget", { method: "POST", body: JSON.stringify({ visible: vis }) });
      await refreshPulse();
    };
    els.pulseWidgetToggleBtn.addEventListener("click", () => toggleWidget(!(state.pulse && state.pulse.widget_visible)));
    els.setWidgetVisible.addEventListener("change", () => toggleWidget(els.setWidgetVisible.checked));

    [els.polEnabled, els.polRollback, els.polSuspend, els.polPrio].forEach((el) =>
      el.addEventListener("change", saveAutomaticCare)
    );

    els.healRunBtn.addEventListener("click", async () => {
      els.healRunBtn.disabled = true;
      try {
        const q = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
        const res = await apiFetch(`/heal/run${q}`, { method: "POST" });
        els.healRunResult.classList.remove("hidden");
        const parts = [];
        if (res.executed.length) parts.push(`Applied ${res.executed.length} change(s).`);
        if (res.skipped.length) parts.push(res.skipped.join(" "));
        els.healRunResult.textContent = parts.join(" ") || "No automatic changes needed.";
        await refreshAll();
      } catch (err) {
        showAlert(err.message);
      } finally {
        els.healRunBtn.disabled = false;
      }
    });

    els.repRollbackBtn.addEventListener("click", async () => {
      try {
        await apiFetch("/verify/rollback", { method: "POST" });
        await refreshAll();
        showToast("Previous settings restored.");
      } catch (err) {
        showAlert(err.message);
      }
    });

    els.passportRedactChk.addEventListener("change", () => {
      state.passportRedact = els.passportRedactChk.checked;
      renderHistory();
    });

    els.contextModeSelect.addEventListener("change", async () => {
      await apiFetch("/context/mode", { method: "POST", body: JSON.stringify({ mode: els.contextModeSelect.value }) });
      await refreshCare();
      showToast("Updated current situation preference.");
    });

    els.settingsClearSkipsBtn.addEventListener("click", async () => {
      await apiFetch("/care/reset-skips", { method: "POST" });
      await refreshCare();
      showToast("Reset skipped fixes.");
    });

    els.labStartBtn.addEventListener("click", async () => {
      els.labStartBtn.disabled = true;
      els.labStopBtn.disabled = false;
      try {
        const exp = await apiFetch("/lab/start", {
          method: "POST",
          body: JSON.stringify({ preset: els.labPresetSelect.value, duration_s: 45 }),
        });
        els.labStatusText.textContent = exp.message;
        await refreshAll();
      } catch (err) {
        showAlert(err.message);
        els.labStartBtn.disabled = false;
      }
    });

    els.labStopBtn.addEventListener("click", async () => {
      els.labStopBtn.disabled = true;
      els.labStartBtn.disabled = false;
      const exp = await apiFetch("/lab/stop", { method: "POST" });
      els.labStatusText.textContent = exp ? exp.message : "Practice test stopped.";
      await refreshAll();
    });

    els.modalCancelBtn.addEventListener("click", closeConfirmModal);
    els.modalApplyBtn.addEventListener("click", confirmApply);
    els.modal.addEventListener("click", (ev) => {
      if (ev.target === els.modal) closeConfirmModal();
    });
    els.appDetailsCloseBtn.addEventListener("click", () => els.appDetailsModal.classList.add("hidden"));

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        if (!els.modal.classList.contains("hidden")) closeConfirmModal();
        if (!els.appDetailsModal.classList.contains("hidden")) els.appDetailsModal.classList.add("hidden");
      }
      if (state.simulate && ev.shiftKey && (ev.key === "S" || ev.key === "s")) {
        const tag = (document.activeElement && document.activeElement.tagName) || "";
        if (tag !== "INPUT" && tag !== "SELECT") els.scenarioBar.classList.toggle("hidden");
      }
    });

    document.querySelectorAll(".scenario-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.scenario = btn.dataset.scenario;
        document.querySelectorAll(".scenario-btn").forEach((b) => b.classList.toggle("active", b === btn));
        runScan();
      });
    });

    await checkHealth();
    await refreshAll();

    // Respect tray / notification deep link e.g. /?view=care or /?view=pulse
    const viewParam = new URLSearchParams(window.location.search).get("view");
    if (viewParam && els.panels[viewParam]) switchTab(viewParam);

    // Poll Smart Pulse status smoothly every 5s matching backend sampler
    setInterval(refreshPulse, 5000);
  }

  init();
})();
