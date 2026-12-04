(() => {
  "use strict";

  const SUGGESTED_QUESTIONS = [
    "Why is my laptop slow?",
    "Which process consumes the most RAM?",
    "What is consuming my CPU?",
    "Has my computer become slower?",
    "What should I check first?",
    "Explain my last incident",
    "Is my computer healthy?",
    "What is paging?",
    "Explain my Digital Twin",
    "How can I reduce startup impact?",
    "What does P95 mean?",
  ];

  const state = {
    simulate: false,
    scenario: "memory_bound",
    activeTab: "scan",
    snapshot: null,
    analysis: null,
    diagnosis: null,
    advisor: null,
    context: null,
    twin: null,
    incidents: [],
    predict: null,
    detective: null,
    selectedIncidentId: null,
    fleet: null,
    selectedFleetId: null,
    learning: null,
    learningLevel: "beginner",
    insights: null,
    actions: [],
    policy: null,
    report: null,
    passport: null,
    passportRedact: true,
    lab: null,
    labHistory: [],
    pendingAction: null,
    whatifSelected: new Set(),
    lastFocusedEl: null,
    charts: {},
  };

  const els = {
    offlineBanner: document.getElementById("offline-banner"),
    retryHealthBtn: document.getElementById("retry-health-btn"),
    statusPill: document.getElementById("status-pill"),
    contextPill: document.getElementById("context-pill"),
    modeBadge: document.getElementById("mode-badge"),
    themeToggle: document.getElementById("theme-toggle"),
    scenarioBar: document.getElementById("scenario-bar"),
    globalAlert: document.getElementById("global-alert"),
    tabBtns: Array.from(document.querySelectorAll(".tab-btn")),
    panels: {
      scan: document.getElementById("panel-scan"),
      twin: document.getElementById("panel-twin"),
      predict: document.getElementById("panel-predict"),
      fleet: document.getElementById("panel-fleet"),
      rca: document.getElementById("panel-rca"),
      detective: document.getElementById("panel-detective"),
      insights: document.getElementById("panel-insights"),
      assistant: document.getElementById("panel-assistant"),
      advisor: document.getElementById("panel-advisor"),
      fix: document.getElementById("panel-fix"),
      report: document.getElementById("panel-report"),
      lab: document.getElementById("panel-lab"),
      learning: document.getElementById("panel-learning"),
      passport: document.getElementById("panel-passport"),
    },
    scanBtn: document.getElementById("scan-btn"),
    lastScanLine: document.getElementById("last-scan-line"),
    scanProgressWrap: document.getElementById("scan-progress-wrap"),
    scanProgressBar: document.getElementById("scan-progressbar"),
    scanProgressFill: document.getElementById("scan-progress-fill"),
    scanProgressLabel: document.getElementById("scan-progress-label"),
    scanEmpty: document.getElementById("scan-empty"),
    scanResults: document.getElementById("scan-results"),
    gaugeArc: document.getElementById("gauge-arc"),
    scoreValue: document.getElementById("score-value"),
    bottleneckBadge: document.getElementById("bottleneck-badge"),
    systemMetaLine: document.getElementById("system-meta-line"),
    explainConcept: document.getElementById("explain-concept"),
    explainTitle: document.getElementById("explain-title"),
    explainText: document.getElementById("explain-text"),
    explainAnalogy: document.getElementById("explain-analogy"),
    learnToggle: document.getElementById("learn-toggle"),
    learnBody: document.getElementById("learn-body"),
    explainLesson: document.getElementById("explain-lesson"),
    overviewKpis: document.getElementById("overview-kpis"),
    overviewHighlights: document.getElementById("overview-highlights"),
    pagefileAdvice: document.getElementById("pagefile-advice"),
    subscoresGrid: document.getElementById("subscores-grid"),
    twinStatusLine: document.getElementById("twin-status-line"),
    twinCalibBadge: document.getElementById("twin-calib-badge"),
    twinIntervalSelect: document.getElementById("twin-interval-select"),
    twinSampleBtn: document.getElementById("twin-sample-btn"),
    twinKpis: document.getElementById("twin-kpis"),
    twinSourceTag: document.getElementById("twin-source-tag"),
    twinChartEmpty: document.getElementById("twin-chart-empty"),
    twinChartWrap: document.getElementById("twin-chart-wrap"),
    twinDriftGrid: document.getElementById("twin-drift-grid"),
    twinIncidentsList: document.getElementById("twin-incidents-list"),
    predictSubtitle: document.getElementById("predict-subtitle"),
    predictSufficiencyBadge: document.getElementById("predict-sufficiency-badge"),
    predictConfidenceBadge: document.getElementById("predict-confidence-badge"),
    predictRefreshBtn: document.getElementById("predict-refresh-btn"),
    predictWarningBanner: document.getElementById("predict-warning-banner"),
    predictMethodology: document.getElementById("predict-methodology"),
    predictEmpty: document.getElementById("predict-empty"),
    predictContent: document.getElementById("predict-content"),
    predictSourceTag: document.getElementById("predict-source-tag"),
    predictCardsGrid: document.getElementById("predict-cards-grid"),
    fleetDisclaimer: document.getElementById("fleet-disclaimer"),
    fleetRefreshBtn: document.getElementById("fleet-refresh-btn"),
    fleetKpis: document.getElementById("fleet-kpis"),
    fleetFilterBottleneck: document.getElementById("fleet-filter-bottleneck"),
    fleetFilterStatus: document.getElementById("fleet-filter-status"),
    fleetSortSelect: document.getElementById("fleet-sort-select"),
    fleetAlertsList: document.getElementById("fleet-alerts-list"),
    fleetTbody: document.getElementById("fleet-tbody"),
    fleetDetailTitle: document.getElementById("fleet-detail-title"),
    fleetDetailKpis: document.getElementById("fleet-detail-kpis"),
    fleetDetailNote: document.getElementById("fleet-detail-note"),
    rcaEmpty: document.getElementById("rca-empty"),
    rcaContent: document.getElementById("rca-content"),
    rcaSummary: document.getElementById("rca-summary"),
    rcaIncomplete: document.getElementById("rca-incomplete"),
    rcaGroups: document.getElementById("rca-groups"),
    rcaEdgeFilter: document.getElementById("rca-edge-filter"),
    rcaEdgesList: document.getElementById("rca-edges-list"),
    detectiveSummary: document.getElementById("detective-summary"),
    detectiveRefreshBtn: document.getElementById("detective-refresh-btn"),
    detectiveEmpty: document.getElementById("detective-empty"),
    detectiveEmptyText: document.getElementById("detective-empty-text"),
    detectiveContent: document.getElementById("detective-content"),
    detectiveList: document.getElementById("detective-list"),
    detectiveSevBadge: document.getElementById("detective-sev-badge"),
    detectiveMissingBanner: document.getElementById("detective-missing-banner"),
    detectiveBdaKpis: document.getElementById("detective-bda-kpis"),
    detectiveDisclaimer: document.getElementById("detective-disclaimer"),
    detectiveTimeline: document.getElementById("detective-timeline"),
    insightsEmpty: document.getElementById("insights-empty"),
    insightsContent: document.getElementById("insights-content"),
    insightsHeadline: document.getElementById("insights-headline"),
    insightsQualityBadge: document.getElementById("insights-quality-badge"),
    insightsConfBadge: document.getElementById("insights-conf-badge"),
    insightsRulesList: document.getElementById("insights-rules-list"),
    insightsBucketsGrid: document.getElementById("insights-buckets-grid"),
    insightsAltList: document.getElementById("insights-alt-list"),
    insightsChangeList: document.getElementById("insights-change-list"),
    insightsRelatedIncidents: document.getElementById("insights-related-incidents"),
    insightsRecReasoning: document.getElementById("insights-rec-reasoning"),
    assistantPromptsBar: document.getElementById("assistant-prompts-bar"),
    assistantFeed: document.getElementById("assistant-feed"),
    assistantForm: document.getElementById("assistant-form"),
    assistantInput: document.getElementById("assistant-input"),
    assistantSendBtn: document.getElementById("assistant-send-btn"),
    advisorEmpty: document.getElementById("advisor-empty"),
    advisorContent: document.getElementById("advisor-content"),
    advisorHeadline: document.getElementById("advisor-headline"),
    contextModeSelect: document.getElementById("context-mode-select"),
    contextSignals: document.getElementById("context-signals"),
    advisorHealthyBanner: document.getElementById("advisor-healthy-banner"),
    whatifBox: document.getElementById("whatif-box"),
    whatifResultLine: document.getElementById("whatif-result-line"),
    whatifPresetIdle: document.getElementById("whatif-preset-idle"),
    whatifPresetStartup: document.getElementById("whatif-preset-startup"),
    whatifClearBtn: document.getElementById("whatif-clear-btn"),
    whatifRunBtn: document.getElementById("whatif-run-btn"),
    whatifMetricsRow: document.getElementById("whatif-metrics-row"),
    whatifAssumptions: document.getElementById("whatif-assumptions"),
    causesList: document.getElementById("causes-list"),
    healStateBadge: document.getElementById("heal-state-badge"),
    healRunBtn: document.getElementById("heal-run-btn"),
    polEnabled: document.getElementById("pol-enabled"),
    polRollback: document.getElementById("pol-rollback"),
    polSuspend: document.getElementById("pol-suspend"),
    polPrio: document.getElementById("pol-prio"),
    healLimitsLine: document.getElementById("heal-limits-line"),
    healRunResult: document.getElementById("heal-run-result"),
    fixEmpty: document.getElementById("fix-empty"),
    fixContent: document.getElementById("fix-content"),
    fixManualList: document.getElementById("fix-manual-list"),
    undoList: document.getElementById("undo-list"),
    procTbody: document.getElementById("proc-tbody"),
    verifyBtn: document.getElementById("verify-btn"),
    copySummaryBtn: document.getElementById("copy-summary-btn"),
    printReportBtn: document.getElementById("print-report-btn"),
    reportEmpty: document.getElementById("report-empty"),
    reportContent: document.getElementById("report-content"),
    repBeforeScore: document.getElementById("rep-before-score"),
    repAfterScore: document.getElementById("rep-after-score"),
    repDeltaBadge: document.getElementById("rep-delta-badge"),
    repOutcomeBadge: document.getElementById("rep-outcome-badge"),
    repBottleneckShift: document.getElementById("rep-bottleneck-shift"),
    repRegressionBox: document.getElementById("rep-regression-box"),
    repRegressionText: document.getElementById("rep-regression-text"),
    repRollbackBtn: document.getElementById("rep-rollback-btn"),
    tagPaging: document.getElementById("tag-paging"),
    repTagsList: document.getElementById("rep-tags-list"),
    repActionsList: document.getElementById("rep-actions-list"),
    passportSummary: document.getElementById("passport-summary"),
    passportRedactChk: document.getElementById("passport-redact-chk"),
    passportRefreshBtn: document.getElementById("passport-refresh-btn"),
    passportExportJson: document.getElementById("passport-export-json"),
    passportExportHtml: document.getElementById("passport-export-html"),
    passportKpis: document.getElementById("passport-kpis"),
    passportHostTag: document.getElementById("passport-host-tag"),
    passportChartEmpty: document.getElementById("passport-chart-empty"),
    passportChartWrap: document.getElementById("passport-chart-wrap"),
    passportVerifsList: document.getElementById("passport-verifs-list"),
    passportDiagsList: document.getElementById("passport-diags-list"),
    passportActionsList: document.getElementById("passport-actions-list"),
    labModeBadge: document.getElementById("lab-mode-badge"),
    labPresetSelect: document.getElementById("lab-preset-select"),
    labDurationInput: document.getElementById("lab-duration-input"),
    labStartBtn: document.getElementById("lab-start-btn"),
    labStopBtn: document.getElementById("lab-stop-btn"),
    labStatusText: document.getElementById("lab-status-text"),
    labMetricsGrid: document.getElementById("lab-metrics-grid"),
    labChartTag: document.getElementById("lab-chart-tag"),
    labChartEmpty: document.getElementById("lab-chart-empty"),
    labChartWrap: document.getElementById("lab-chart-wrap"),
    labHistoryList: document.getElementById("lab-history-list"),
    learnLevelBeginner: document.getElementById("learn-level-beginner"),
    learnLevelTechnical: document.getElementById("learn-level-technical"),
    learningSearchInput: document.getElementById("learning-search-input"),
    learningCatSelect: document.getElementById("learning-cat-select"),
    learningTopicsGrid: document.getElementById("learning-topics-grid"),
    modal: document.getElementById("confirm-modal"),
    modalPreviewText: document.getElementById("modal-preview-text"),
    modalRiskMeta: document.getElementById("modal-risk-meta"),
    modalCancelBtn: document.getElementById("modal-cancel-btn"),
    modalApplyBtn: document.getElementById("modal-apply-btn"),
    toast: document.getElementById("toast"),
  };

  const CIRCUMFERENCE = 2 * Math.PI * 64;

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function themeTokens() {
    const styles = getComputedStyle(document.documentElement);
    return {
      ok: styles.getPropertyValue("--tone-ok").trim() || "#2E5E43",
      warn: styles.getPropertyValue("--tone-warn").trim() || "#8A5311",
      danger: styles.getPropertyValue("--tone-danger").trim() || "#943229",
      clay: styles.getPropertyValue("--color-accent-clay").trim() || "#B8A387",
      primary: styles.getPropertyValue("--text-primary").trim() || "#26221E",
      mutedBar: styles.getPropertyValue("--muted-bar").trim() || "#A69D91",
      textMuted: styles.getPropertyValue("--text-secondary").trim() || "#7A7267",
      grid: styles.getPropertyValue("--color-border").trim() || "#DFD6C7",
    };
  }

  function fmtTime(ts) {
    if (!ts) return "—";
    try {
      return new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    } catch (_e) {
      return String(ts);
    }
  }

  function makeKpiItem(label, value) {
    const div = document.createElement("div");
    div.className = "kpi-item";
    const spanL = document.createElement("span");
    spanL.className = "kpi-label";
    spanL.textContent = label;
    const spanV = document.createElement("span");
    spanV.className = "kpi-val";
    spanV.textContent = String(value);
    div.append(spanL, spanV);
    return div;
  }

  function destroyChart(id) {
    if (state.charts[id]) {
      state.charts[id].destroy();
      delete state.charts[id];
    }
  }

  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => els.toast.classList.add("hidden"), 3500);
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

  function redrawActiveCharts() {
    if (state.activeTab === "twin" && state.twin) renderTwinChart(state.twin);
    if (state.activeTab === "predict" && state.predict) renderPredictChart(state.predict);
    if (state.activeTab === "fleet" && state.fleet) renderFleetCharts();
    if (state.activeTab === "detective" && state.detective) renderDetectiveChart();
    if (state.activeTab === "report" && state.report) renderCharts(state.report);
    if (state.activeTab === "passport" && state.passport) renderPassportChart(state.passport);
    if (state.activeTab === "lab" && state.lab) renderLabChart(state.lab);
  }

  function applyTheme(theme) {
    const root = document.documentElement;
    if (theme === "dark") {
      root.setAttribute("data-theme", "dark");
    } else if (theme === "light") {
      root.setAttribute("data-theme", "light");
    } else {
      root.removeAttribute("data-theme");
    }
    const label = theme === "dark" ? "Dark" : theme === "light" ? "Light" : "Auto";
    els.themeToggle.textContent = `Theme: ${label}`;
  }

  function initTheme() {
    const saved = localStorage.getItem("revive_theme") || "light";
    applyTheme(saved);
    els.themeToggle.addEventListener("click", () => {
      const current = localStorage.getItem("revive_theme") || "light";
      const next = current === "light" ? "dark" : current === "dark" ? "auto" : "light";
      localStorage.setItem("revive_theme", next);
      applyTheme(next);
      redrawActiveCharts();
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
        const netErr = new Error("Cannot reach Revive server at 127.0.0.1.");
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
      if (active) {
        btn.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", inline: "nearest", block: "nearest" });
        if (focusTab) btn.focus();
      }
    });
    Object.entries(els.panels).forEach(([key, panel]) => {
      panel.classList.toggle("hidden", key !== name);
    });
    if (name === "twin") refreshTwinAndContext();
    if (name === "predict") refreshPredict();
    if (name === "fleet") refreshFleet();
    if (name === "detective") refreshDetective();
    if (name === "insights") refreshInsights();
    if (name === "report" && state.report) renderCharts(state.report);
    if (name === "passport") refreshPassport();
    if (name === "lab") refreshLabStatus();
    if (name === "learning") refreshLearning();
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
        } else if (ev.key === "Home") {
          ev.preventDefault();
          switchTab(els.tabBtns[0].dataset.tab, true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          switchTab(els.tabBtns[els.tabBtns.length - 1].dataset.tab, true);
        }
      });
    });
    document.querySelectorAll(".nav-jump").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.jump));
    });
  }

  function animateValue(el, start, end, durationMs = 240) {
    if (prefersReducedMotion() || durationMs <= 0) {
      el.textContent = String(end);
      return;
    }
    const t0 = performance.now();
    function frame(now) {
      const p = Math.min(1, (now - t0) / durationMs);
      el.textContent = String(Math.round(start + (end - start) * p));
      if (p < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function renderGauge(score, bottleneck) {
    const clamped = Math.max(0, Math.min(100, score));
    els.gaugeArc.style.strokeDashoffset = String(CIRCUMFERENCE * (1 - clamped / 100));
    let color = "var(--tone-ok)";
    let badgeClass = "verdict-label ok";
    if (clamped < 50) {
      color = "var(--tone-danger)";
      badgeClass = "verdict-label danger";
    } else if (clamped < 80) {
      color = "var(--tone-warn)";
      badgeClass = "verdict-label warn";
    }
    els.gaugeArc.style.stroke = color;
    els.bottleneckBadge.className = badgeClass;
    els.bottleneckBadge.textContent = bottleneck;
    const prev = parseInt(els.scoreValue.textContent || "0", 10) || 0;
    animateValue(els.scoreValue, prev, clamped, 260);
  }

  function renderScanView() {
    const snap = state.snapshot;
    const an = state.analysis;
    if (!snap || !an) {
      els.scanEmpty.classList.remove("hidden");
      els.scanResults.classList.add("hidden");
      els.lastScanLine.textContent = "Last scan: Not yet recorded";
      return;
    }
    els.scanEmpty.classList.add("hidden");
    els.scanResults.classList.remove("hidden");
    els.lastScanLine.textContent = `Last scan: ${fmtTime(snap.ts)} (${state.simulate ? "simulated snapshot" : "live measurement"})`;

    renderGauge(an.score, an.bottleneck);
    const pagingRate = snap.swap.sin_per_s + snap.swap.sout_per_s;
    const pagingLabel = snap.paging_source === "unavailable" ? "Unavailable" : `${pagingRate.toFixed(1)}/s`;
    const diskLabel = snap.disk_read_mb_s !== null && snap.disk_read_mb_s !== undefined
      ? `${((snap.disk_read_mb_s || 0) + (snap.disk_write_mb_s || 0)).toFixed(1)} MB/s`
      : "Unavailable";
    els.systemMetaLine.textContent = `RAM ${snap.ram.used_pct}% (${snap.ram.avail_mb} MB free / ${snap.ram.total_mb} MB) • CPU ${snap.cpu.avg_pct}% • Startup ${snap.startup.length}`;

    els.overviewKpis.innerHTML = "";
    els.overviewKpis.append(
      makeKpiItem("Health Status", an.score >= 80 ? "Healthy" : an.score >= 50 ? "Degraded" : "Strained"),
      makeKpiItem("CPU Load", `${snap.cpu.avg_pct.toFixed(1)}% (${snap.cpu.cores} cores)`),
      makeKpiItem("RAM Used", `${snap.ram.used_pct.toFixed(1)}%`),
      makeKpiItem("Paging Rate", pagingLabel),
      makeKpiItem("Disk Throughput", diskLabel),
      makeKpiItem("Startup Entries", `${snap.startup.length} total`)
    );

    els.explainConcept.textContent = an.explanation.concept;
    els.explainTitle.textContent = an.explanation.title;
    els.explainText.textContent = an.explanation.text;
    els.explainAnalogy.textContent = an.explanation.analogy;
    els.explainLesson.textContent = an.explanation.lesson;
    els.pagefileAdvice.classList.toggle("hidden", an.bottleneck !== "memory-bound");

    const specs = [
      { label: "Memory Pressure", lost: an.subscores.memory, max: 35 },
      { label: "Paging & Swap", lost: an.subscores.paging, max: 25 },
      { label: "CPU Contention", lost: an.subscores.cpu, max: 20 },
      { label: "Startup Load", lost: an.subscores.startup, max: 20 },
    ];
    els.subscoresGrid.innerHTML = "";
    specs.forEach((s) => {
      const pct = Math.min(100, Math.round((s.lost / s.max) * 100));
      const tone = pct >= 70 ? "danger" : pct >= 35 ? "warn" : "";
      const row = document.createElement("div");
      row.className = "subscore-row";
      row.innerHTML = `
        <div class="subscore-top">
          <span>${s.label}</span>
          <span>-${s.lost} / ${s.max} pts</span>
        </div>
        <div class="bar-track"><div class="bar-fill ${tone}" style="width:${pct}%"></div></div>
      `;
      els.subscoresGrid.appendChild(row);
    });

    renderOverviewHighlights();
  }

  function renderOverviewHighlights() {
    els.overviewHighlights.innerHTML = "";
    const addRow = (label, text, jumpTab) => {
      const div = document.createElement("div");
      div.className = "undo-item";
      const left = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = label + " ";
      const span = document.createElement("span");
      span.className = "muted";
      span.textContent = text;
      left.append(strong, span);
      div.appendChild(left);
      if (jumpTab) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = "Open";
        btn.addEventListener("click", () => switchTab(jumpTab));
        div.appendChild(btn);
      }
      els.overviewHighlights.appendChild(div);
    };

    if (state.predict && state.predict.sufficient_data) {
      const ramF = state.predict.forecasts.find((f) => f.metric === "ram_used_pct");
      addRow(
        "Forecast:",
        ramF && ramF.threshold_warning ? ramF.threshold_warning : `Overall trend confidence ${Math.round(state.predict.overall_confidence * 100)}% across ${state.predict.sample_count} samples.`,
        "predict"
      );
    } else {
      addRow("Forecast:", "Collecting Digital Twin samples for short-term forecast.", "predict");
    }

    if (state.detective && state.detective.incidents.length) {
      const latest = state.detective.incidents[0];
      addRow("Latest Incident:", `${latest.summary}${latest.culprit ? " (" + latest.culprit + ")" : ""}`, "detective");
    } else {
      addRow("Incident Detective:", "No abnormal spikes logged yet.", "detective");
    }

    if (state.advisor) {
      addRow("Next Step:", state.advisor.headline, "advisor");
    }
  }

  function renderTwinChart(t) {
    const samples = (t && t.recent_samples) || [];
    if (!samples.length) {
      els.twinChartEmpty.classList.remove("hidden");
      els.twinChartWrap.classList.add("hidden");
      return;
    }
    els.twinChartEmpty.classList.add("hidden");
    els.twinChartWrap.classList.remove("hidden");

    const canvas = document.getElementById("chart-twin-trends");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-twin-trends");
    const tk = themeTokens();
    state.charts["chart-twin-trends"] = new window.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: samples.map((s) => fmtTime(s.ts)),
        datasets: [
          { label: "RAM Used (%)", data: samples.map((s) => s.ram_used_pct), borderColor: tk.ok, backgroundColor: tk.ok, tension: 0.25, pointRadius: 3 },
          { label: "CPU Load (%)", data: samples.map((s) => s.cpu_pct), borderColor: tk.warn, backgroundColor: tk.warn, tension: 0.25, pointRadius: 3 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 320 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted, maxRotation: 0, autoSkip: true }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderTwin() {
    const t = state.twin;
    if (!t) return;
    const b = t.baseline;
    const readyText = b.ready ? "Calibrated" : `Learning (${b.sample_count}/5 samples)`;
    els.twinStatusLine.textContent = `Device ${b.device_id} • ${b.sample_count} samples • Updated ${fmtTime(b.updated_ts)}`;
    els.twinCalibBadge.className = `badge ${b.ready ? "badge-live" : "badge-neutral"}`;
    els.twinCalibBadge.textContent = readyText;
    els.twinSourceTag.textContent = state.simulate ? "simulated telemetry" : "live sqlite telemetry";

    els.twinKpis.innerHTML = "";
    els.twinKpis.append(
      makeKpiItem("RAM P50 / P95", `${b.ram_used_p50}% / ${b.ram_used_p95}%`),
      makeKpiItem("CPU P50 / P95", `${b.cpu_p50}% / ${b.cpu_p95}%`),
      makeKpiItem("Paging P50 / P95", `${b.paging_p50} / ${b.paging_p95}/s`),
      makeKpiItem("Startup Baseline", `${b.startup_baseline} items`),
      makeKpiItem("Top Apps", (b.top_memory_apps && b.top_memory_apps.length) ? b.top_memory_apps.slice(0, 3).join(", ") : "None yet")
    );

    renderTwinChart(t);

    els.twinDriftGrid.innerHTML = "";
    if (!(t.drift || []).length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No drift data yet. Run a scan or click Sample now.";
      els.twinDriftGrid.appendChild(p);
    } else {
      const metricNames = {
        ram_used_pct: "RAM Used (%)",
        cpu_pct: "CPU Load (%)",
        paging_per_s: "Disk Paging (/s)",
      };
      t.drift.forEach((d) => {
        const div = document.createElement("div");
        div.className = "subscore-row";
        const friendly = metricNames[d.metric] || d.metric;
        const valStr = d.current_val === null ? "Unavailable" : `${d.current_val} (${d.delta_pct >= 0 ? "+" : ""}${d.delta_pct}%)`;
        const cls = d.status === "abnormal" ? "danger" : d.status === "elevated" ? "warn" : "";
        const fill = d.status === "abnormal" ? 95 : d.status === "elevated" ? 65 : d.status === "unavailable" ? 0 : 25;
        div.innerHTML = `
          <div class="subscore-top">
            <span>${friendly} (${d.status})</span>
            <span>${valStr}</span>
          </div>
          <div class="bar-track"><div class="bar-fill ${cls}" style="width:${fill}%"></div></div>
        `;
        els.twinDriftGrid.appendChild(div);
      });
    }

    els.twinIncidentsList.innerHTML = "";
    if (!state.incidents.length) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent = "No abnormal slowdown incidents recorded.";
      els.twinIncidentsList.appendChild(li);
    } else {
      state.incidents.slice(0, 10).forEach((inc) => {
        const li = document.createElement("li");
        li.textContent = `[${inc.severity.toUpperCase()} · ${fmtTime(inc.ts_start)}] ${inc.summary}${inc.culprit ? " — Top: " + inc.culprit : ""}`;
        els.twinIncidentsList.appendChild(li);
      });
    }
  }

  // Feature 10: Predictive Doctor
  function renderPredictChart(pr) {
    const samples = (state.twin && state.twin.recent_samples) || [];
    const ramF = pr.forecasts.find((f) => f.metric === "ram_used_pct");
    const cpuF = pr.forecasts.find((f) => f.metric === "cpu_pct");
    const canvas = document.getElementById("chart-predict-trends");
    if (!canvas || typeof window.Chart !== "function" || !samples.length) return;
    destroyChart("chart-predict-trends");
    const tk = themeTokens();

    const histSlice = samples.slice(-10);
    const histLabels = histSlice.map((s) => fmtTime(s.ts));
    const futHorizons = (ramF && ramF.horizons) || (cpuF && cpuF.horizons) || [];
    const futLabels = futHorizons.map((h) => `+${h.horizon_min}m (est)`);
    const allLabels = [...histLabels, ...futLabels];

    const padHist = (arr) => [...arr, ...new Array(futLabels.length).fill(null)];
    const buildFut = (lastVal, forecastObj) => {
      if (!forecastObj || !forecastObj.horizons.length) return [];
      return [
        ...new Array(Math.max(0, histSlice.length - 1)).fill(null),
        lastVal,
        ...forecastObj.horizons.map((h) => h.predicted),
      ];
    };

    const datasets = [
      { label: "RAM Actual (%)", data: padHist(histSlice.map((s) => s.ram_used_pct)), borderColor: tk.ok, backgroundColor: tk.ok, tension: 0.25, pointRadius: 3 },
      { label: "CPU Actual (%)", data: padHist(histSlice.map((s) => s.cpu_pct)), borderColor: tk.clay, backgroundColor: tk.clay, tension: 0.25, pointRadius: 3 },
    ];
    if (ramF && ramF.horizons.length) {
      datasets.push({ label: "RAM Projected (%)", data: buildFut(histSlice[histSlice.length - 1].ram_used_pct, ramF), borderColor: tk.danger, borderDash: [6, 4], tension: 0.2, pointRadius: 4 });
    }
    if (cpuF && cpuF.horizons.length) {
      datasets.push({ label: "CPU Projected (%)", data: buildFut(histSlice[histSlice.length - 1].cpu_pct, cpuF), borderColor: tk.warn, borderDash: [6, 4], tension: 0.2, pointRadius: 4 });
    }

    state.charts["chart-predict-trends"] = new window.Chart(canvas.getContext("2d"), {
      type: "line",
      data: { labels: allLabels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 320 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted, autoSkip: true }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderPredict() {
    const pr = state.predict;
    if (!pr) return;
    els.predictSufficiencyBadge.className = `badge ${pr.sufficient_data ? "badge-live" : "badge-warn"}`;
    els.predictSufficiencyBadge.textContent = pr.sufficient_data ? `${pr.sample_count} samples (Ready)` : `${pr.sample_count}/4 samples`;
    els.predictConfidenceBadge.textContent = `Confidence: ${Math.round(pr.overall_confidence * 100)}%`;
    els.predictMethodology.textContent = pr.methodology;
    els.predictSourceTag.textContent = pr.simulated ? "simulated estimates" : "estimated from live samples";

    const warnings = pr.forecasts.map((f) => f.threshold_warning).filter(Boolean);
    if (pr.pressure_rising || warnings.length) {
      els.predictWarningBanner.textContent = warnings.join(" ");
      els.predictWarningBanner.classList.remove("hidden");
    } else {
      els.predictWarningBanner.classList.add("hidden");
    }

    if (!pr.sufficient_data) {
      els.predictEmpty.classList.remove("hidden");
      els.predictContent.classList.add("hidden");
      return;
    }
    els.predictEmpty.classList.add("hidden");
    els.predictContent.classList.remove("hidden");

    renderPredictChart(pr);

    els.predictCardsGrid.innerHTML = "";
    pr.forecasts.forEach((f) => {
      const card = document.createElement("div");
      card.className = "card";
      const head = document.createElement("div");
      head.className = "chart-head";
      const h3 = document.createElement("h3");
      h3.textContent = f.label;
      const badge = document.createElement("span");
      const bCls = f.trend === "rising" && f.threshold_warning ? "tag-danger" : f.trend === "unavailable" || f.trend === "insufficient_data" ? "badge-neutral" : "tag-estimated";
      badge.className = `tag ${bCls}`;
      badge.textContent = `${f.trend} • ${Math.round(f.confidence * 100)}% conf`;
      head.append(h3, badge);

      const cur = document.createElement("p");
      cur.innerHTML = `<strong>Current:</strong> ${f.current_val === null ? "Unavailable" : f.current_val + f.unit} ${f.slope_per_min !== null ? `(${f.slope_per_min >= 0 ? "+" : ""}${f.slope_per_min}${f.unit}/min)` : ""}`;

      const note = document.createElement("p");
      note.className = "muted";
      note.textContent = f.threshold_warning || f.note;

      card.append(head, cur, note);

      if (f.horizons && f.horizons.length) {
        const kpi = document.createElement("div");
        kpi.className = "kpi-strip";
        f.horizons.forEach((h) => {
          kpi.appendChild(makeKpiItem(`+${h.horizon_min} min (est)`, `${h.predicted}${f.unit} [${h.low}–${h.high}]`));
        });
        card.appendChild(kpi);
      }
      els.predictCardsGrid.appendChild(card);
    });
  }

  // Feature 13: Fleet Intelligence
  function renderFleetDeviceDetail(dev) {
    if (!dev) return;
    state.selectedFleetId = dev.device_id;
    els.fleetDetailTitle.textContent = `${dev.hostname} — ${dev.role}`;
    els.fleetDetailKpis.innerHTML = "";
    els.fleetDetailKpis.append(
      makeKpiItem("Health Score", `${dev.score} / 100`),
      makeKpiItem("OS (Simulated)", dev.os_name),
      makeKpiItem("RAM", `${dev.ram_used_pct}% (${dev.ram_total_mb} MB)`),
      makeKpiItem("CPU Load", `${dev.cpu_pct}%`),
      makeKpiItem("Disk / Paging", `${dev.disk_io_mb_s} MB/s · ${dev.paging_per_s}/s`),
      makeKpiItem("Startup / Top", `${dev.startup_count} · ${dev.top_process}`)
    );
    els.fleetDetailNote.textContent = dev.alert || "No active simulated alerts on this device.";

    const canvas = document.getElementById("chart-fleet-detail");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-fleet-detail");
    const tk = themeTokens();
    state.charts["chart-fleet-detail"] = new window.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: dev.score_history.map((_, i) => `T-${dev.score_history.length - 1 - i}`),
        datasets: [{ label: "Health Score Trend (Simulated)", data: dev.score_history, borderColor: tk.primary, backgroundColor: tk.clay, tension: 0.25, pointRadius: 4 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 280 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderFleetCharts() {
    const fl = state.fleet;
    if (!fl) return;
    const canvas = document.getElementById("chart-fleet-scores");
    if (canvas && typeof window.Chart === "function") {
      destroyChart("chart-fleet-scores");
      const tk = themeTokens();
      state.charts["chart-fleet-scores"] = new window.Chart(canvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: fl.devices.map((d) => d.hostname.replace(" (Active Session)", "")),
          datasets: [{
            label: "Simulated Score (/100)",
            data: fl.devices.map((d) => d.score),
            backgroundColor: fl.devices.map((d) => d.status === "critical" ? tk.danger : d.status === "watch" ? tk.warn : tk.ok),
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: prefersReducedMotion() ? 0 : 300 },
          plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
          scales: {
            x: { ticks: { color: tk.textMuted }, grid: { display: false } },
            y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
          },
        },
      });
    }
    const sel = fl.devices.find((d) => d.device_id === state.selectedFleetId) || fl.devices[0];
    if (sel) renderFleetDeviceDetail(sel);
  }

  function renderFleet() {
    const fl = state.fleet;
    if (!fl) return;
    els.fleetDisclaimer.textContent = fl.disclaimer;
    const dist = fl.health_distribution || {};
    els.fleetKpis.innerHTML = "";
    els.fleetKpis.append(
      makeKpiItem("Simulated Devices", fl.total_devices),
      makeKpiItem("Matching Filter", fl.filtered_count),
      makeKpiItem("Fleet Average", `${fl.avg_score} / 100`),
      makeKpiItem("Healthy / Watch / Critical", `${dist.healthy || 0} / ${dist.watch || 0} / ${dist.critical || 0}`)
    );

    els.fleetAlertsList.innerHTML = "";
    if (!fl.fleet_alerts.length) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent = "No simulated fleet alerts.";
      els.fleetAlertsList.appendChild(li);
    } else {
      fl.fleet_alerts.forEach((a) => {
        const li = document.createElement("li");
        li.textContent = `[Simulated] ${a}`;
        els.fleetAlertsList.appendChild(li);
      });
    }

    els.fleetTbody.innerHTML = "";
    fl.devices.forEach((d) => {
      const tr = document.createElement("tr");
      const tdName = document.createElement("td");
      tdName.textContent = d.hostname;
      const tdScore = document.createElement("td");
      tdScore.textContent = `${d.score}`;
      const tdRam = document.createElement("td");
      tdRam.textContent = `${d.ram_used_pct}%`;
      const tdCpu = document.createElement("td");
      tdCpu.textContent = `${d.cpu_pct}%`;
      const tdBn = document.createElement("td");
      tdBn.textContent = d.bottleneck;
      const tdAct = document.createElement("td");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = "Inspect";
      btn.addEventListener("click", () => renderFleetDeviceDetail(d));
      tdAct.appendChild(btn);
      tr.append(tdName, tdScore, tdRam, tdCpu, tdBn, tdAct);
      els.fleetTbody.appendChild(tr);
    });

    renderFleetCharts();
  }

  // Feature 3 (Root Cause)
  function renderDiagnosisEdges() {
    const d = state.diagnosis;
    els.rcaEdgesList.innerHTML = "";
    if (!d) return;
    const nodeMap = new Map((d.nodes || []).map((n) => [n.id, n.label || n.id]));
    const filterVal = els.rcaEdgeFilter.value || "all";
    const edges = (d.edges || []).filter((e) => filterVal === "all" || e.relation_type === filterVal);
    if (!edges.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No evidence edges match this filter.";
      els.rcaEdgesList.appendChild(p);
      return;
    }
    edges.forEach((e) => {
      const card = document.createElement("div");
      card.className = "edge-card";
      const left = document.createElement("div");
      const strong = document.createElement("strong");
      const srcLabel = nodeMap.get(e.source) || e.source || "source";
      const tgtLabel = nodeMap.get(e.target) || e.target || "target";
      strong.textContent = `${srcLabel} → ${tgtLabel}`;
      const p = document.createElement("div");
      p.className = "muted";
      p.textContent = `${e.relation}: ${e.evidence}`;
      left.append(strong, p);

      const badge = document.createElement("span");
      badge.className = `tag ${e.relation_type === "measured_causation" ? "tag-measured" : "tag-estimated"}`;
      badge.textContent = `${e.relation_type} · ${Math.round(e.confidence * 100)}%`;
      card.append(left, badge);
      els.rcaEdgesList.appendChild(card);
    });
  }

  function renderDiagnosis() {
    const d = state.diagnosis;
    if (!d) {
      els.rcaEmpty.classList.remove("hidden");
      els.rcaContent.classList.add("hidden");
      return;
    }
    els.rcaEmpty.classList.add("hidden");
    els.rcaContent.classList.remove("hidden");

    els.rcaSummary.textContent = d.summary;
    if (d.incomplete_telemetry && d.incomplete_telemetry.length) {
      els.rcaIncomplete.textContent = `Incomplete telemetry notice: ${d.incomplete_telemetry.join(" ")}`;
      els.rcaIncomplete.classList.remove("hidden");
    } else {
      els.rcaIncomplete.classList.add("hidden");
    }

    els.rcaGroups.innerHTML = "";
    if (!(d.causal_groups || []).length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No heavy process groups identified.";
      els.rcaGroups.appendChild(p);
    } else {
      d.causal_groups.slice(0, 6).forEach((g) => {
        const div = document.createElement("div");
        div.className = "cause-item";
        const left = document.createElement("div");
        const title = document.createElement("strong");
        title.textContent = `${g.display_name} (${Math.round(g.confidence * 100)}% confidence)`;
        const meta = document.createElement("p");
        meta.className = "muted";
        meta.textContent = `${g.total_rss_mb.toFixed(0)} MB RAM • ${g.total_cpu_pct.toFixed(1)}% CPU • ${g.chain_summary}`;
        left.append(title, meta);

        const badge = document.createElement("span");
        badge.className = `tag ${g.protected ? "tag-estimated" : "tag-measured"}`;
        badge.textContent = g.protected ? "protected" : `${g.process_count} proc${g.has_startup_link ? " + startup" : ""}`;
        div.append(left, badge);
        els.rcaGroups.appendChild(div);
      });
    }
    renderDiagnosisEdges();
  }

  // Feature 11: Incident Detective
  function renderDetectiveChart() {
    const det = state.detective;
    if (!det || !det.incidents.length) return;
    const inc = det.incidents.find((i) => i.incident_id === state.selectedIncidentId) || det.incidents[0];
    if (!inc) return;
    const c = inc.comparison;
    const canvas = document.getElementById("chart-detective-bda");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-detective-bda");
    const tk = themeTokens();
    state.charts["chart-detective-bda"] = new window.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: ["Before", "During", "After"],
        datasets: [
          { label: "RAM (%)", data: [c.ram_before_pct ?? 0, c.ram_during_pct ?? 0, c.ram_after_pct ?? 0], backgroundColor: tk.danger, borderRadius: 6 },
          { label: "CPU (%)", data: [c.cpu_before_pct ?? 0, c.cpu_during_pct ?? 0, c.cpu_after_pct ?? 0], backgroundColor: tk.warn, borderRadius: 6 },
          { label: "Score (/100)", data: [c.score_before ?? 0, c.score_during ?? 0, c.score_after ?? 0], backgroundColor: tk.ok, borderRadius: 6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 300 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderSelectedIncident(inc) {
    state.selectedIncidentId = inc.incident_id;
    els.detectiveSevBadge.className = `tag ${inc.severity === "critical" ? "tag-danger" : "tag-estimated"}`;
    els.detectiveSevBadge.textContent = `${inc.severity.toUpperCase()} • ${Math.round(inc.confidence * 100)}% conf`;
    els.detectiveDisclaimer.textContent = inc.correlation_disclaimer;

    if (inc.missing_data && inc.missing_data.length) {
      els.detectiveMissingBanner.textContent = `Missing telemetry: ${inc.missing_data.join(" ")}`;
      els.detectiveMissingBanner.classList.remove("hidden");
    } else {
      els.detectiveMissingBanner.classList.add("hidden");
    }

    const c = inc.comparison;
    els.detectiveBdaKpis.innerHTML = "";
    els.detectiveBdaKpis.append(
      makeKpiItem("RAM Before/During/After", `${c.ram_before_pct ?? "—"}% / ${c.ram_during_pct ?? "—"}% / ${c.ram_after_pct ?? "—"}%`),
      makeKpiItem("CPU Before/During/After", `${c.cpu_before_pct ?? "—"}% / ${c.cpu_during_pct ?? "—"}% / ${c.cpu_after_pct ?? "—"}%`),
      makeKpiItem("Paging (/s)", `${c.paging_before ?? "—"} / ${c.paging_during ?? "—"} / ${c.paging_after ?? "—"}`),
      makeKpiItem("Contributing Process", (inc.contributing_processes && inc.contributing_processes.length) ? inc.contributing_processes.join(", ") : "Unattributed")
    );

    renderDetectiveChart();

    els.detectiveTimeline.innerHTML = "";
    inc.timeline.forEach((ev) => {
      const card = document.createElement("div");
      card.className = "edge-card";
      const left = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = `[${ev.phase.toUpperCase()} · ${fmtTime(ev.ts)}] ${ev.title}`;
      const p = document.createElement("div");
      p.className = "muted";
      p.textContent = ev.detail;
      left.append(strong, p);

      const badge = document.createElement("span");
      badge.className = `tag ${ev.relation_type === "measured_fact" ? "tag-measured" : "tag-estimated"}`;
      badge.textContent = ev.relation_type;
      card.append(left, badge);
      els.detectiveTimeline.appendChild(card);
    });
  }

  function renderDetective() {
    const det = state.detective;
    if (!det) return;
    if (!det.incidents.length) {
      els.detectiveEmpty.classList.remove("hidden");
      els.detectiveContent.classList.add("hidden");
      els.detectiveEmptyText.textContent = det.empty_reason || "No incidents recorded yet.";
      return;
    }
    els.detectiveEmpty.classList.add("hidden");
    els.detectiveContent.classList.remove("hidden");
    els.detectiveSummary.textContent = `Reconstructed ${det.total_incidents} incident(s) on ${det.device_id}. Select an incident to inspect its timeline.`;

    els.detectiveList.innerHTML = "";
    const curSel = det.incidents.find((i) => i.incident_id === state.selectedIncidentId) || det.incidents[0];
    det.incidents.forEach((inc) => {
      const row = document.createElement("div");
      row.className = `cause-item ${curSel && curSel.incident_id === inc.incident_id ? "selected-row" : ""}`;
      const left = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = `[${inc.severity.toUpperCase()} · ${fmtTime(inc.ts_start)}] ${inc.trigger}`;
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = inc.summary;
      left.append(strong, p);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = "Inspect";
      btn.addEventListener("click", () => {
        state.selectedIncidentId = inc.incident_id;
        renderDetective();
      });
      row.append(left, btn);
      els.detectiveList.appendChild(row);
    });
    if (curSel) renderSelectedIncident(curSel);
  }

  // Feature 15: Explainable Performance Insights
  function renderInsights() {
    const ins = state.insights;
    if (!ins) {
      els.insightsEmpty.classList.remove("hidden");
      els.insightsContent.classList.add("hidden");
      return;
    }
    els.insightsEmpty.classList.add("hidden");
    els.insightsContent.classList.remove("hidden");

    els.insightsHeadline.textContent = ins.headline;
    els.insightsQualityBadge.className = `badge ${ins.evidence_quality === "high" ? "badge-live" : "badge-warn"}`;
    els.insightsQualityBadge.textContent = `Evidence Quality: ${ins.evidence_quality}`;
    els.insightsConfBadge.textContent = `Confidence: ${Math.round(ins.confidence * 100)}%`;

    els.insightsRulesList.innerHTML = "";
    ins.triggered_rules.forEach((r) => {
      const li = document.createElement("li");
      li.textContent = r;
      els.insightsRulesList.appendChild(li);
    });

    const ev = ins.evidence;
    const buckets = [
      ["Measured Evidence", "tag-measured", ev.measured_evidence],
      ["Historical Comparison", "tag-measured", ev.historical_comparison],
      ["Structural Relationship", "badge-neutral", ev.structural_relationship],
      ["Statistical Correlation", "tag-estimated", ev.statistical_correlation],
      ["Estimated Outcomes", "tag-estimated", ev.estimated_outcome],
      ["Unavailable Information", "badge-warn", ev.unavailable_information],
    ];
    els.insightsBucketsGrid.innerHTML = "";
    buckets.forEach(([title, tagCls, items]) => {
      const card = document.createElement("div");
      card.className = "card";
      const head = document.createElement("div");
      head.className = "chart-head";
      const h3 = document.createElement("h3");
      h3.textContent = title;
      const t = document.createElement("span");
      t.className = `tag ${tagCls}`;
      t.textContent = `${items.length}`;
      head.append(h3, t);
      card.appendChild(head);

      const ul = document.createElement("ul");
      ul.className = "tags-list";
      if (!items.length) {
        const li = document.createElement("li");
        li.className = "muted";
        li.textContent = "None in this category for current scan.";
        ul.appendChild(li);
      } else {
        items.forEach((it) => {
          const li = document.createElement("li");
          li.textContent = it;
          ul.appendChild(li);
        });
      }
      card.appendChild(ul);
      els.insightsBucketsGrid.appendChild(card);
    });

    const fillUl = (ul, items) => {
      ul.innerHTML = "";
      items.forEach((it) => {
        const li = document.createElement("li");
        li.textContent = it;
        ul.appendChild(li);
      });
    };
    fillUl(els.insightsAltList, ins.alternative_hypotheses);
    fillUl(els.insightsChangeList, ins.what_would_change_conclusion);

    els.insightsRelatedIncidents.innerHTML = "";
    if (ins.related_incident_ids && ins.related_incident_ids.length) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = `View ${ins.related_incident_ids.length} Related Incident(s) in Detective`;
      btn.addEventListener("click", () => switchTab("detective"));
      els.insightsRelatedIncidents.appendChild(btn);
    }

    els.insightsRecReasoning.innerHTML = "";
    if (!ins.recommendation_reasoning.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No remediation actions ranked (system healthy or no safe targets).";
      els.insightsRecReasoning.appendChild(p);
    } else {
      ins.recommendation_reasoning.forEach((r) => {
        const div = document.createElement("div");
        div.className = "cause-item";
        const left = document.createElement("div");
        const strong = document.createElement("strong");
        strong.textContent = `#${r.rank} · ${r.label} (${r.suggested_action})`;
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = `${r.why_ranked} — Rules: ${r.triggered_rules.join(" · ")}`;
        left.append(strong, p);

        const badge = document.createElement("span");
        badge.className = `tag ${r.blocked_by_context ? "badge-warn" : "tag-measured"}`;
        badge.textContent = r.blocked_by_context ? "context guarded" : `utility ${r.utility_score}`;
        div.append(left, badge);
        els.insightsRecReasoning.appendChild(div);
      });
    }
  }

  // Feature 12: System Health Assistant
  function initAssistantPrompts() {
    els.assistantPromptsBar.innerHTML = "";
    SUGGESTED_QUESTIONS.forEach((q) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = q;
      btn.addEventListener("click", () => askAssistantQuestion(q));
      els.assistantPromptsBar.appendChild(btn);
    });
  }

  async function askAssistantQuestion(questionText) {
    const q = (questionText || "").trim();
    if (!q) return;

    const uMsg = document.createElement("div");
    uMsg.className = "assistant-msg assistant-user";
    uMsg.textContent = q;
    els.assistantFeed.appendChild(uMsg);
    els.assistantFeed.scrollTop = els.assistantFeed.scrollHeight;

    els.assistantSendBtn.disabled = true;
    els.assistantSendBtn.textContent = "Checking…";
    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      const res = await apiFetch(`/assistant/ask${query}`, {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      const bMsg = document.createElement("div");
      bMsg.className = `assistant-msg assistant-bot${res.safety_refusal ? " is-refusal" : ""}`;

      const meta = document.createElement("div");
      meta.className = "assistant-meta";
      const title = document.createElement("strong");
      title.textContent = "Revive Assistant";
      const srcTag = document.createElement("span");
      srcTag.className = `tag ${res.safety_refusal ? "tag-danger" : "tag-measured"}`;
      srcTag.textContent = `intent: ${res.intent} · data: ${res.data_source}`;
      meta.append(title, srcTag);

      const ansP = document.createElement("p");
      ansP.textContent = res.answer;

      bMsg.append(meta, ansP);

      if (res.evidence_refs && res.evidence_refs.length) {
        const refs = document.createElement("p");
        refs.className = "muted small-meta";
        refs.textContent = `Evidence: ${res.evidence_refs.join(" · ")}`;
        bMsg.appendChild(refs);
      }
      if (res.unavailable_notes && res.unavailable_notes.length) {
        const unav = document.createElement("p");
        unav.className = "muted small-meta";
        unav.textContent = `Unavailable: ${res.unavailable_notes.join(" ")}`;
        bMsg.appendChild(unav);
      }
      if (res.follow_ups && res.follow_ups.length) {
        const fRow = document.createElement("div");
        fRow.className = "chip-bar";
        res.follow_ups.forEach((fq) => {
          const fBtn = document.createElement("button");
          fBtn.type = "button";
          fBtn.className = "btn btn-secondary btn-sm";
          fBtn.textContent = fq;
          fBtn.addEventListener("click", () => askAssistantQuestion(fq));
          fRow.appendChild(fBtn);
        });
        bMsg.appendChild(fRow);
      }

      els.assistantFeed.appendChild(bMsg);
      els.assistantFeed.scrollTop = els.assistantFeed.scrollHeight;
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.assistantSendBtn.disabled = false;
      els.assistantSendBtn.textContent = "Ask";
    }
  }

  // Feature 14: Contextual Learning
  function renderLearning() {
    const cat = state.learning;
    if (!cat) return;
    const isTech = state.learningLevel === "technical";
    els.learnLevelBeginner.className = `btn btn-sm ${!isTech ? "btn-primary" : "btn-secondary"}`;
    els.learnLevelTechnical.className = `btn btn-sm ${isTech ? "btn-primary" : "btn-secondary"}`;

    els.learningTopicsGrid.innerHTML = "";
    if (!cat.topics.length) {
      const card = document.createElement("div");
      card.className = "card empty-state";
      card.innerHTML = `<h3>No matching topics</h3><p class="muted">Clear your search filter to view all ${cat.total_topics} performance concepts.</p>`;
      els.learningTopicsGrid.appendChild(card);
      return;
    }

    cat.topics.forEach((t) => {
      const card = document.createElement("div");
      card.className = "card";
      const head = document.createElement("div");
      head.className = "chart-head";
      const h3 = document.createElement("h3");
      h3.textContent = t.title;
      const tag = document.createElement("span");
      tag.className = `tag ${t.relevant_now ? "tag-danger" : "badge-neutral"}`;
      tag.textContent = t.relevant_now ? "Active on this PC" : t.category;
      head.append(h3, tag);

      const summary = document.createElement("p");
      summary.textContent = isTech ? t.technical_summary : t.beginner_summary;

      const body = document.createElement("div");
      body.className = "muted small-meta";
      body.innerHTML = `
        <p><strong>What it means:</strong> </p>
        <p><strong>Why it matters:</strong> </p>
        <p><strong>How Revive measures it:</strong> </p>
      `;
      const ps = body.querySelectorAll("p");
      ps[0].appendChild(document.createTextNode(t.what_it_means));
      ps[1].appendChild(document.createTextNode(`${t.why_it_matters} Causes: ${t.what_causes_it}`));
      ps[2].appendChild(document.createTextNode(`${t.how_revive_measures_it} Safe actions: ${t.safe_actions.join(" ")}`));

      card.append(head, summary);
      if (t.live_context) {
        const liveDiv = document.createElement("div");
        liveDiv.className = "analogy-box";
        liveDiv.textContent = `Live reading: ${t.live_context}`;
        card.appendChild(liveDiv);
      }
      card.appendChild(body);

      if (t.examples && t.examples.length) {
        const det = document.createElement("details");
        det.className = "learn-wrap";
        const sum = document.createElement("summary");
        sum.textContent = "Example & Related Features";
        const exP = document.createElement("p");
        exP.className = "muted small-meta";
        exP.textContent = t.examples.join(" · ");
        det.append(sum, exP);

        const row = document.createElement("div");
        row.className = "chip-bar";
        t.related_tabs.forEach((tabKey) => {
          if (!els.panels[tabKey]) return;
          const jBtn = document.createElement("button");
          jBtn.type = "button";
          jBtn.className = "btn btn-secondary btn-sm";
          jBtn.textContent = `Open ${tabKey}`;
          jBtn.addEventListener("click", () => switchTab(tabKey));
          row.appendChild(jBtn);
        });
        det.appendChild(row);
        card.appendChild(det);
      }

      els.learningTopicsGrid.appendChild(card);
    });
  }

  // Existing Advisor, Fix, Verification, Passport, Lab
  function actionLabel(actionType) {
    if (actionType === "disable_startup") return "Disable startup";
    if (actionType === "lower_priority") return "Lower priority";
    if (actionType === "suspend") return "Pause idle app";
    return "Inspect";
  }

  function lockSvg() {
    return '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><rect x="3" y="7" width="10" height="7" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M5 7V5a3 3 0 0 1 6 0v2" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
  }

  function renderAdvisorView() {
    const snap = state.snapshot;
    const adv = state.advisor;
    if (!snap || !adv) {
      els.advisorEmpty.classList.remove("hidden");
      els.advisorContent.classList.add("hidden");
      return;
    }
    els.advisorEmpty.classList.add("hidden");
    els.advisorContent.classList.remove("hidden");

    els.advisorHeadline.textContent = adv.headline;
    els.contextModeSelect.value = adv.context.active_mode || "auto";

    els.contextSignals.innerHTML = "";
    const ctx = adv.context;
    const batStr = ctx.on_battery === null ? "Desktop / Unknown" : ctx.on_battery ? `On Battery (${ctx.battery_pct ?? "?"}%)` : `AC Plugged (${ctx.battery_pct ?? 100}%)`;
    els.contextSignals.append(
      makeKpiItem("Mode", ctx.active_mode),
      makeKpiItem("Power", batStr),
      makeKpiItem("Meeting Guard", ctx.in_meeting ? `Active (${(ctx.meeting_apps || []).join(", ") || "manual"})` : "Off"),
      makeKpiItem("Foreground App", ctx.foreground_app || "Not focused / N/A")
    );

    if (adv.no_action_needed) {
      els.advisorHealthyBanner.textContent = adv.headline;
      els.advisorHealthyBanner.classList.remove("hidden");
    } else {
      els.advisorHealthyBanner.classList.add("hidden");
    }

    const recs = adv.recommendations || [];
    els.whatifBox.classList.toggle("hidden", recs.length === 0);
    els.causesList.innerHTML = "";
    if (!recs.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No safe actionable targets needed.";
      els.causesList.appendChild(p);
      return;
    }

    recs.forEach((r) => {
      const row = document.createElement("div");
      row.className = "cause-item";
      const key = `${r.suggested_action}:${r.target}`;

      const main = document.createElement("div");
      main.className = "cause-main";
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.checked = state.whatifSelected.has(key);
      chk.disabled = r.blocked_by_context;
      chk.setAttribute("aria-label", `Select ${r.label} for What-If simulation`);
      chk.addEventListener("change", () => {
        if (chk.checked) state.whatifSelected.add(key);
        else state.whatifSelected.delete(key);
      });

      const textWrap = document.createElement("div");
      textWrap.innerHTML = `<div class="cause-title-row"><strong></strong><span class="tag tag-measured">${r.risk} risk</span><span class="muted">${Math.round(r.confidence * 100)}% conf</span></div><p class="muted"></p><small class="muted"></small>`;
      textWrap.querySelector("strong").textContent = r.label;
      textWrap.querySelector("p").textContent = `${r.reason} ${r.expected_benefit}`;
      textWrap.querySelector("small").textContent = r.blocked_by_context ? (r.context_note || "Blocked by context") : `${r.relevance} • ${r.reversibility}`;
      main.append(chk, textWrap);
      row.appendChild(main);

      const appliedAlready = state.actions.some(
        (a) => a.status === "applied" && a.type === r.suggested_action && a.target === r.target
      );
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-primary btn-sm";
      btn.textContent = r.blocked_by_context ? "Guarded" : appliedAlready ? "Applied" : actionLabel(r.suggested_action);
      btn.disabled = appliedAlready || r.blocked_by_context;
      btn.addEventListener("click", () => openPreviewModal(r.suggested_action, r.target, btn));
      row.appendChild(btn);

      els.causesList.appendChild(row);
    });
  }

  function renderUndoList(container) {
    container.innerHTML = "";
    if (!state.actions.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No actions taken yet.";
      container.appendChild(p);
      return;
    }
    state.actions.slice().reverse().forEach((act) => {
      const item = document.createElement("div");
      item.className = "undo-item";
      const info = document.createElement("div");
      const statusTag = document.createElement("span");
      statusTag.className = `tag ${act.status === "applied" ? "tag-measured" : "tag-estimated"}`;
      statusTag.textContent = `${act.status} (${act.source || "manual"})`;
      const msg = document.createElement("div");
      msg.textContent = `${act.id}: ${act.message}`;
      info.append(statusTag, msg);
      item.appendChild(info);

      if (act.status === "applied") {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = "Undo";
        btn.addEventListener("click", () => handleUndo(act.id, btn));
        item.appendChild(btn);
      }
      container.appendChild(item);
    });
  }

  function renderFixView() {
    const snap = state.snapshot;
    if (!snap) {
      els.fixEmpty.classList.remove("hidden");
      els.fixContent.classList.add("hidden");
      return;
    }
    els.fixEmpty.classList.add("hidden");
    els.fixContent.classList.remove("hidden");

    const recs = (state.advisor && state.advisor.recommendations) || [];
    els.fixManualList.innerHTML = "";
    if (!recs.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No suggested remediations right now.";
      els.fixManualList.appendChild(p);
    } else {
      recs.forEach((r) => {
        const row = document.createElement("div");
        row.className = "cause-item";
        const info = document.createElement("div");
        const strong = document.createElement("strong");
        strong.textContent = r.label;
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = r.blocked_by_context ? (r.context_note || "Blocked by active context") : `${r.expected_benefit} (${r.risk} risk)`;
        info.append(strong, p);

        const appliedAlready = state.actions.some(
          (a) => a.status === "applied" && a.type === r.suggested_action && a.target === r.target
        );
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-primary btn-sm";
        btn.textContent = r.blocked_by_context ? "Guarded" : appliedAlready ? "Applied" : actionLabel(r.suggested_action);
        btn.disabled = appliedAlready || r.blocked_by_context;
        btn.addEventListener("click", () => openPreviewModal(r.suggested_action, r.target, btn));
        row.append(info, btn);
        els.fixManualList.appendChild(row);
      });
    }

    renderUndoList(els.undoList);

    const expPids = new Set((state.lab && state.lab.pids) || []);
    els.procTbody.innerHTML = "";
    snap.processes.slice(0, 10).forEach((proc) => {
      const tr = document.createElement("tr");
      const impPct = Math.min(100, Math.round((proc.impact || 0) * 100));
      const tdName = document.createElement("td");
      tdName.textContent = expPids.has(proc.pid) ? `${proc.name} [Experiment]` : proc.name;

      const tdMem = document.createElement("td");
      tdMem.textContent = `${proc.rss_mb.toFixed(0)} MB`;

      const tdCpu = document.createElement("td");
      tdCpu.textContent = `${proc.cpu_pct.toFixed(1)}%`;

      const tdImp = document.createElement("td");
      tdImp.innerHTML = `<span class="impact-mini"><span class="impact-mini-track"><span class="impact-mini-fill" style="width:${impPct}%"></span></span><span>${impPct}%</span></span>`;

      const tdAction = document.createElement("td");
      if (proc.protected) {
        const badge = document.createElement("span");
        badge.className = "protected-badge";
        badge.title = "System-critical: Revive never touches this";
        badge.setAttribute("aria-label", "System-critical: Revive never touches this");
        badge.innerHTML = `${lockSvg()}<span>Protected</span>`;
        tdAction.appendChild(badge);
      } else {
        const actType = proc.idle ? "suspend" : "lower_priority";
        const appliedAlready = state.actions.some(
          (a) => a.status === "applied" && a.type === actType && a.target === String(proc.pid)
        );
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = appliedAlready ? "Applied" : actionLabel(actType);
        btn.disabled = appliedAlready;
        btn.addEventListener("click", () => openPreviewModal(actType, String(proc.pid), btn));
        tdAction.appendChild(btn);
      }

      tr.append(tdName, tdMem, tdCpu, tdImp, tdAction);
      els.procTbody.appendChild(tr);
    });
  }

  function renderGroupedChart(canvasId, label, beforeVal, afterVal) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart(canvasId);
    const tk = themeTokens();
    state.charts[canvasId] = new window.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: [label],
        datasets: [
          { label: "Before", data: [beforeVal], backgroundColor: tk.mutedBar, borderRadius: 6 },
          { label: "After", data: [afterVal], backgroundColor: tk.ok, borderRadius: 6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 400 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderCharts(rep) {
    if (rep.before_metrics && rep.after_metrics) {
      const bm = rep.before_metrics;
      const am = rep.after_metrics;
      renderGroupedChart("chart-ram", "Free RAM (MB)", bm.avail_mb, am.avail_mb);
      renderGroupedChart("chart-paging", "Paging (/s)", bm.paging_per_s, am.paging_per_s);
      renderGroupedChart("chart-cpu", "CPU (%)", bm.cpu_pct, am.cpu_pct);
      renderGroupedChart("chart-startup", "Startup Items", bm.startup_count, am.startup_count);
      return;
    }
    const afterAvail = state.snapshot ? state.snapshot.ram.avail_mb : 0;
    const beforeAvail = Math.max(0, afterAvail - rep.deltas.avail_mb);
    const afterCpu = state.snapshot ? state.snapshot.cpu.avg_pct : 0;
    const beforeCpu = Math.max(0, Math.round((afterCpu - rep.deltas.cpu_pct) * 10) / 10);
    const afterStartup = state.snapshot ? state.snapshot.startup.length : 0;
    const beforeStartup = Math.max(0, afterStartup - rep.deltas.startup_count);
    renderGroupedChart("chart-ram", "Free RAM (MB)", beforeAvail, afterAvail);
    renderGroupedChart("chart-paging", "Paging (/s)", 0, Math.max(0, rep.deltas.swap_io_per_s));
    renderGroupedChart("chart-cpu", "CPU (%)", beforeCpu, afterCpu);
    renderGroupedChart("chart-startup", "Startup Items", beforeStartup, afterStartup);
  }

  function renderReportView() {
    const rep = state.report;
    if (!rep) {
      els.reportEmpty.classList.remove("hidden");
      els.reportContent.classList.add("hidden");
      els.copySummaryBtn.classList.add("hidden");
      els.printReportBtn.classList.add("hidden");
      return;
    }
    els.reportEmpty.classList.add("hidden");
    els.reportContent.classList.remove("hidden");
    els.copySummaryBtn.classList.remove("hidden");
    els.printReportBtn.classList.remove("hidden");

    els.repBeforeScore.textContent = String(rep.before.score);
    animateValue(els.repAfterScore, rep.before.score, rep.after.score, 260);
    const delta = rep.deltas.score;
    els.repDeltaBadge.textContent = `${delta >= 0 ? "+" : ""}${delta} pts`;
    els.repDeltaBadge.className = delta > 0 ? "delta-badge" : "delta-badge neutral";
    els.repOutcomeBadge.textContent = rep.outcome || "Improved";
    els.repOutcomeBadge.className = `tag ${rep.regressed ? "tag-estimated" : "tag-measured"}`;
    els.repBottleneckShift.textContent = `Diagnosis: ${rep.before.bottleneck} → ${rep.after.bottleneck} • Free RAM ${rep.deltas.avail_mb >= 0 ? "+" : ""}${rep.deltas.avail_mb} MB • CPU ${rep.deltas.cpu_pct >= 0 ? "+" : ""}${rep.deltas.cpu_pct}%`;

    if (rep.regressed || rep.rollback_recommended) {
      els.repRegressionBox.classList.remove("hidden");
      els.repRegressionText.textContent = rep.rolled_back_ids && rep.rolled_back_ids.length
        ? `Regression detected; auto-rolled back: ${rep.rolled_back_ids.join(", ")}`
        : "Possible regression detected after applying changes. Rollback recommended.";
      els.repRollbackBtn.classList.toggle("hidden", Boolean(rep.rolled_back_ids && rep.rolled_back_ids.length));
    } else {
      els.repRegressionBox.classList.add("hidden");
    }

    const pagingEstimated = rep.estimated.some((e) => e.toLowerCase().includes("paging"));
    els.tagPaging.className = pagingEstimated ? "tag tag-estimated" : "tag tag-measured";
    els.tagPaging.textContent = pagingEstimated ? "estimated" : "measured";

    els.repTagsList.innerHTML = "";
    const measuredLi = document.createElement("li");
    measuredLi.innerHTML = `<span class="tag tag-measured">measured</span> Outcome: ${rep.outcome || "Improved"} (${rep.before.score} → ${rep.after.score}), Free RAM delta (${rep.deltas.avail_mb} MB), CPU delta (${rep.deltas.cpu_pct}%), Startup count (${rep.deltas.startup_count}).`;
    els.repTagsList.appendChild(measuredLi);

    (rep.notes || []).forEach((n) => {
      const li = document.createElement("li");
      li.textContent = n;
      els.repTagsList.appendChild(li);
    });

    rep.estimated.forEach((item) => {
      const li = document.createElement("li");
      const tag = document.createElement("span");
      tag.className = "tag tag-estimated";
      tag.textContent = "estimated";
      li.appendChild(tag);
      li.appendChild(document.createTextNode(` ${item}`));
      els.repTagsList.appendChild(li);
    });

    els.repActionsList.innerHTML = "";
    const list = rep.actions.length ? rep.actions : state.actions.filter((a) => a.status === "applied");
    if (!list.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No applied actions recorded for this comparison.";
      els.repActionsList.appendChild(p);
    } else {
      list.forEach((act) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        const text = document.createElement("span");
        text.textContent = `${act.id}: ${act.message}`;
        row.appendChild(text);
        if (act.status === "applied" && !act.id.startsWith("sim-")) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn btn-secondary btn-sm";
          btn.textContent = "Undo";
          btn.addEventListener("click", () => handleUndo(act.id, btn));
          row.appendChild(btn);
        }
        els.repActionsList.appendChild(row);
      });
    }

    if (state.activeTab === "report") renderCharts(rep);
  }

  function renderPassportChart(pp) {
    const scored = (pp.trends || []).filter((s) => s.score !== null && s.score !== undefined);
    if (!scored.length) {
      els.passportChartEmpty.classList.remove("hidden");
      els.passportChartWrap.classList.add("hidden");
      return;
    }
    els.passportChartEmpty.classList.add("hidden");
    els.passportChartWrap.classList.remove("hidden");

    const canvas = document.getElementById("chart-passport-score");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-passport-score");
    const tk = themeTokens();
    state.charts["chart-passport-score"] = new window.Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: scored.map((s) => fmtTime(s.ts)),
        datasets: [{ label: "Health Score (/100)", data: scored.map((s) => s.score), borderColor: tk.ok, backgroundColor: tk.clay, tension: 0.25, pointRadius: 3 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 320 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted, maxRotation: 0, autoSkip: true }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderPassport() {
    const pp = state.passport;
    if (!pp) return;
    const redact = Boolean(pp.privacy_redacted);
    els.passportExportJson.href = `/passport/export?format=json&redact=${redact}`;
    els.passportExportHtml.href = `/passport/export?format=html&redact=${redact}`;
    els.passportHostTag.textContent = redact ? "privacy-redacted" : (pp.host_summary.hostname || "unredacted");
    els.passportSummary.textContent = `Passport ${pp.passport_id} • Device ${pp.device_id} • Generated ${fmtTime(pp.generated_ts)} (redact=${redact})`;

    els.passportKpis.innerHTML = "";
    const hs = pp.host_summary || {};
    els.passportKpis.append(
      makeKpiItem("OS / Host", `${hs.os || "—"} (${hs.hostname || "<redacted>"})`),
      makeKpiItem("Samples", pp.trends.length),
      makeKpiItem("Incidents", pp.incidents.length),
      makeKpiItem("Diagnoses", pp.diagnoses.length),
      makeKpiItem("Actions", pp.actions.length),
      makeKpiItem("Verifications", pp.verifications.length)
    );

    renderPassportChart(pp);

    const fillList = (container, items, formatter, emptyText) => {
      container.innerHTML = "";
      if (!items.length) {
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = emptyText;
        container.appendChild(p);
        return;
      }
      items.forEach((item) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        row.textContent = formatter(item);
        container.appendChild(row);
      });
    };

    fillList(
      els.passportVerifsList,
      pp.verifications.slice(0, 8),
      (v) => `[${fmtTime(v.ts)}] ${v.outcome}: ${v.delta_score >= 0 ? "+" : ""}${v.delta_score} pts${v.regressed ? " (REGRESSED)" : ""}`,
      "No verifications recorded yet."
    );
    fillList(
      els.passportDiagsList,
      pp.diagnoses.slice(0, 8),
      (d) => `[${fmtTime(d.ts)}] ${d.score}/100 (${d.bottleneck}): ${d.summary}`,
      "No diagnoses recorded yet."
    );
    fillList(
      els.passportActionsList,
      pp.actions.slice(0, 12),
      (a) => `[${fmtTime(a.ts)}] ${a.status} (${a.source || "manual"}): ${a.message}`,
      "No actions recorded yet."
    );
  }

  function renderLabChart(exp) {
    const stages = [
      ["Before", exp.before],
      ["During", exp.during],
      ["After", exp.after],
    ].filter(([, s]) => Boolean(s));
    if (!stages.length) {
      els.labChartEmpty.classList.remove("hidden");
      els.labChartWrap.classList.add("hidden");
      return;
    }
    els.labChartEmpty.classList.add("hidden");
    els.labChartWrap.classList.remove("hidden");
    els.labChartTag.textContent = state.simulate ? "simulated workload" : "measured workload";

    const canvas = document.getElementById("chart-lab-compare");
    if (!canvas || typeof window.Chart !== "function") return;
    destroyChart("chart-lab-compare");
    const tk = themeTokens();
    state.charts["chart-lab-compare"] = new window.Chart(canvas.getContext("2d"), {
      type: "bar",
      data: {
        labels: stages.map(([lbl]) => lbl),
        datasets: [
          { label: "RAM Used (%)", data: stages.map(([, s]) => s.ram_used_pct), backgroundColor: tk.ok, borderRadius: 6 },
          { label: "CPU Load (%)", data: stages.map(([, s]) => s.cpu_pct), backgroundColor: tk.warn, borderRadius: 6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: prefersReducedMotion() ? 0 : 320 },
        plugins: { legend: { labels: { color: tk.textMuted, boxWidth: 12 } } },
        scales: {
          x: { ticks: { color: tk.textMuted }, grid: { display: false } },
          y: { beginAtZero: true, max: 100, ticks: { color: tk.textMuted }, grid: { color: tk.grid } },
        },
      },
    });
  }

  function renderLabStatus() {
    els.labModeBadge.textContent = state.simulate ? "Simulated Safe Experiment" : "Live Bounded Experiment";
    const exp = state.lab;
    if (!exp) {
      els.labStatusText.textContent = "No experiment running.";
      els.labMetricsGrid.innerHTML = "";
      els.labStartBtn.disabled = false;
      els.labStopBtn.disabled = true;
      els.labChartEmpty.classList.remove("hidden");
      els.labChartWrap.classList.add("hidden");
    } else {
      const running = exp.state === "running";
      els.labStartBtn.disabled = running;
      els.labStopBtn.disabled = !running;
      els.labStatusText.textContent = `[${exp.state.toUpperCase()}] ${exp.preset} • PIDs: ${exp.pids.join(", ") || "in-memory"} • ${exp.message}`;
      els.labMetricsGrid.innerHTML = "";
      [["Before", exp.before], ["During", exp.during], ["After", exp.after]].forEach(([label, s]) => {
        if (!s) return;
        const div = document.createElement("div");
        div.className = "subscore-row";
        div.innerHTML = `<div class="subscore-top"><span>${label}</span><span>RAM ${s.ram_used_pct}% • CPU ${s.cpu_pct}% • Score ${s.score ?? "-"}</span></div>`;
        els.labMetricsGrid.appendChild(div);
      });
      renderLabChart(exp);
    }

    els.labHistoryList.innerHTML = "";
    if (!state.labHistory.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No past experiment runs yet.";
      els.labHistoryList.appendChild(p);
    } else {
      state.labHistory.slice(0, 8).forEach((item) => {
        const row = document.createElement("div");
        row.className = "undo-item";
        row.textContent = `[${fmtTime(item.started_ts)}] ${item.preset} (${item.state}) — ${item.message}`;
        els.labHistoryList.appendChild(row);
      });
    }
  }

  function renderPolicyUI(p) {
    if (!p) return;
    state.policy = p;
    els.polEnabled.checked = Boolean(p.enabled);
    els.polRollback.checked = Boolean(p.auto_rollback_on_regression);
    els.polSuspend.checked = Boolean(p.allow_suspend_idle);
    els.polPrio.checked = Boolean(p.allow_lower_priority);
    els.healStateBadge.className = `badge ${p.enabled ? "badge-live" : "badge-neutral"}`;
    els.healStateBadge.textContent = p.enabled ? "Enabled (Opt-In Active)" : "Disabled by Default";
    els.healLimitsLine.textContent = `Guardrails: RAM trigger ${p.ram_trigger_pct}% • CPU trigger ${p.cpu_trigger_pct}% • Undo cooldown ${p.cooldown_minutes} min • Startup disable always requires manual approval.`;
  }

  // API Refreshers
  async function refreshTwinAndContext() {
    try {
      const [tw, incs, ctx] = await Promise.all([
        apiFetch("/twin/profile"),
        apiFetch("/incidents"),
        apiFetch("/context"),
      ]);
      state.twin = tw;
      state.incidents = Array.isArray(incs) ? incs : [];
      state.context = ctx;
      els.twinIntervalSelect.value = String(Math.round(tw.sampler_interval_s || 8));
      const parts = [ctx.active_mode];
      if (ctx.on_battery) parts.push(`Battery ${ctx.battery_pct}%`);
      if (ctx.in_meeting) parts.push("Meeting Guard");
      els.contextPill.textContent = `Context: ${parts.join(" · ")}`;
      renderTwin();
    } catch (_e) {
      /* handled softly */
    }
  }

  async function refreshPredict() {
    try {
      state.predict = await apiFetch("/predict");
      renderPredict();
      if (state.snapshot) renderOverviewHighlights();
    } catch (_e) {
      /* ignore */
    }
  }

  async function refreshDetective() {
    try {
      state.detective = await apiFetch("/incidents/detective");
      renderDetective();
      if (state.snapshot) renderOverviewHighlights();
    } catch (_e) {
      /* ignore */
    }
  }

  async function refreshInsights() {
    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      state.insights = await apiFetch(`/insights${query}`).catch((e) => (e.status === 409 ? null : Promise.reject(e)));
      renderInsights();
    } catch (_e) {
      /* ignore */
    }
  }

  async function refreshFleet() {
    try {
      const bn = encodeURIComponent(els.fleetFilterBottleneck.value || "all");
      const st = encodeURIComponent(els.fleetFilterStatus.value || "all");
      const sb = encodeURIComponent(els.fleetSortSelect.value || "score_asc");
      state.fleet = await apiFetch(`/fleet?bottleneck=${bn}&status=${st}&sort_by=${sb}`);
      renderFleet();
    } catch (err) {
      showAlert(err.message);
    }
  }

  async function refreshLearning() {
    try {
      const q = encodeURIComponent(els.learningSearchInput.value || "");
      const cat = encodeURIComponent(els.learningCatSelect.value || "all");
      state.learning = await apiFetch(`/learning?q=${q}&category=${cat}`);
      renderLearning();
    } catch (_e) {
      /* ignore */
    }
  }

  async function refreshPassport() {
    try {
      state.passport = await apiFetch(`/passport?redact=${state.passportRedact}`);
      renderPassport();
    } catch (_e) {
      /* ignore */
    }
  }

  async function refreshLabStatus() {
    try {
      const [st, hist] = await Promise.all([
        apiFetch("/lab/status"),
        apiFetch("/lab/history"),
      ]);
      state.lab = st;
      state.labHistory = Array.isArray(hist) ? hist : [];
      renderLabStatus();
    } catch (_e) {
      /* ignore */
    }
  }

  async function loadPolicy() {
    try {
      const p = await apiFetch("/heal/policy");
      renderPolicyUI(p);
    } catch (_e) {
      /* ignore */
    }
  }

  async function savePolicy() {
    try {
      const updated = await apiFetch("/heal/policy", {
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
      renderPolicyUI(updated);
      showToast(updated.enabled ? "Opt-in self-healing enabled." : "Self-healing disabled (kill switch active).");
    } catch (err) {
      showAlert(err.message);
    }
  }

  async function refreshState() {
    try {
      const [snap, an, acts, diag, adv] = await Promise.all([
        apiFetch("/snapshot").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch("/analysis").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch("/actions"),
        apiFetch("/diagnosis").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch("/advisor").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
      ]);
      state.snapshot = snap;
      state.analysis = an;
      state.actions = Array.isArray(acts) ? acts : [];
      state.diagnosis = diag;
      state.advisor = adv;
      els.statusPill.textContent = an ? `Score: ${an.score}/100 (${an.bottleneck})` : "Status: Ready";
      await Promise.all([refreshTwinAndContext(), refreshPredict(), refreshDetective(), refreshInsights(), refreshLearning(), refreshFleet()]);
      renderScanView();
      renderDiagnosis();
      renderAdvisorView();
      renderFixView();
      if (state.report) renderReportView();
    } catch (err) {
      if (!err.network) showAlert(err.message);
    }
  }

  async function checkHealth() {
    try {
      const h = await apiFetch("/health");
      state.simulate = Boolean(h.simulate);
      els.modeBadge.className = `badge ${state.simulate ? "badge-sim" : "badge-live"}`;
      els.modeBadge.textContent = state.simulate ? "Simulated mode" : `Live (${h.os})`;
      els.scenarioBar.classList.toggle("hidden", !state.simulate);
      showAlert("");
    } catch (_err) {
      els.modeBadge.className = "badge badge-neutral";
      els.modeBadge.textContent = "Offline";
    }
  }

  async function runScan() {
    showAlert("");
    els.scanBtn.disabled = true;
    els.scanBtn.textContent = "Scanning…";
    els.scanProgressWrap.classList.remove("hidden");
    els.scanProgressFill.style.width = "10%";
    els.scanProgressBar.setAttribute("aria-valuenow", "10");
    els.scanProgressLabel.textContent = "Measuring memory, PDH paging, CPU, disk, and startup load…";

    const pollId = setInterval(async () => {
      try {
        const st = await apiFetch("/scan/status");
        const pct = Math.max(10, Math.round((st.progress || 0) * 100));
        els.scanProgressFill.style.width = `${pct}%`;
        els.scanProgressBar.setAttribute("aria-valuenow", String(pct));
      } catch (_e) {
        /* ignore */
      }
    }, 500);

    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "?duration=10";
      await apiFetch(`/scan${query}`, { method: "POST" });
      els.scanProgressFill.style.width = "100%";
      els.scanProgressBar.setAttribute("aria-valuenow", "100");
      state.report = null;
      state.whatifSelected.clear();
      els.whatifMetricsRow.classList.add("hidden");
      els.whatifAssumptions.classList.add("hidden");
      await refreshState();
      await refreshPassport();
      renderReportView();
      showToast("System scan complete.");
    } catch (err) {
      showAlert(err.message);
    } finally {
      clearInterval(pollId);
      els.scanBtn.disabled = false;
      els.scanBtn.textContent = "Scan my PC";
      setTimeout(() => els.scanProgressWrap.classList.add("hidden"), 350);
    }
  }

  async function runWhatIf() {
    const actions = Array.from(state.whatifSelected).map((k) => {
      const idx = k.indexOf(":");
      return { type: k.slice(0, idx), target: k.slice(idx + 1) };
    });
    if (!actions.length) {
      showToast("Select at least one recommendation checkbox (or choose a Preset) first.");
      return;
    }
    els.whatifRunBtn.disabled = true;
    els.whatifRunBtn.textContent = "Simulating…";
    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      const res = await apiFetch(`/whatif${query}`, {
        method: "POST",
        body: JSON.stringify({ actions }),
      });
      els.whatifResultLine.textContent = `${res.disclaimer} (${res.projected_bottleneck})`;
      els.whatifMetricsRow.innerHTML = "";
      els.whatifMetricsRow.append(
        makeKpiItem("Projected Score (Est.)", `${res.current_score} → ~${res.projected_score}`),
        makeKpiItem("Conservative Range", `${res.score_range_low} – ${res.score_range_high} / 100`),
        makeKpiItem("Est. Free RAM", `${res.estimated_avail_mb_delta >= 0 ? "+" : ""}${res.estimated_avail_mb_delta} MB`),
        makeKpiItem("Est. CPU Delta", `${res.estimated_cpu_pct_delta >= 0 ? "+" : ""}${res.estimated_cpu_pct_delta}%`),
        makeKpiItem("Startup Delta", `${res.estimated_startup_delta} items`)
      );
      els.whatifMetricsRow.classList.remove("hidden");

      els.whatifAssumptions.innerHTML = "";
      res.assumptions.forEach((a) => {
        const li = document.createElement("li");
        li.textContent = `${a.target} (${a.action_type}): ${a.assumption} [${a.uncertainty}]`;
        els.whatifAssumptions.appendChild(li);
      });
      if (res.blocked_targets.length) {
        const li = document.createElement("li");
        li.textContent = `Blocked: ${res.blocked_targets.join(", ")}`;
        els.whatifAssumptions.appendChild(li);
      }
      els.whatifAssumptions.classList.remove("hidden");
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.whatifRunBtn.disabled = false;
      els.whatifRunBtn.textContent = "Simulate Selected";
    }
  }

  function applyWhatIfPreset(actionType) {
    if (!state.advisor || !state.advisor.recommendations) return;
    state.advisor.recommendations.forEach((r) => {
      if (!r.blocked_by_context && r.suggested_action === actionType) {
        state.whatifSelected.add(`${r.suggested_action}:${r.target}`);
      }
    });
    renderAdvisorView();
    if (state.whatifSelected.size) runWhatIf();
    else showToast(`No eligible ${actionType.replace("_", " ")} recommendations available.`);
  }

  function closeModal() {
    els.modal.classList.add("hidden");
    state.pendingAction = null;
    if (state.lastFocusedEl && typeof state.lastFocusedEl.focus === "function") {
      state.lastFocusedEl.focus();
    }
  }

  async function openPreviewModal(type, target, triggerEl) {
    state.lastFocusedEl = triggerEl;
    state.pendingAction = { type, target };
    els.modalPreviewText.textContent = "Checking safety preview…";
    els.modalRiskMeta.textContent = "Risk: checking…";
    els.modalApplyBtn.disabled = true;
    els.modal.classList.remove("hidden");
    els.modalCancelBtn.focus();

    try {
      const prev = await apiFetch("/actions/preview", {
        method: "POST",
        body: JSON.stringify({ type, target }),
      });
      els.modalPreviewText.textContent = prev.summary;
      els.modalRiskMeta.textContent = `Risk: ${prev.risk || "low"} • Reversible: ${prev.reversible !== false ? "Yes" : "No"}`;
      els.modalApplyBtn.disabled = !prev.can_apply;
    } catch (err) {
      els.modalPreviewText.textContent = err.message;
      els.modalApplyBtn.disabled = true;
    }
  }

  async function confirmApply() {
    if (!state.pendingAction) return;
    els.modalApplyBtn.disabled = true;
    els.modalCancelBtn.disabled = true;
    try {
      const rec = await apiFetch("/actions/apply", {
        method: "POST",
        body: JSON.stringify(state.pendingAction),
      });
      closeModal();
      await refreshState();
      await refreshPassport();
      showToast(rec.message);
      if (rec.status === "failed") showAlert(rec.message);
    } catch (err) {
      showAlert(err.message);
      closeModal();
    } finally {
      els.modalCancelBtn.disabled = false;
    }
  }

  async function handleUndo(actionId, btn) {
    if (btn) btn.disabled = true;
    try {
      const rec = await apiFetch(`/actions/undo/${encodeURIComponent(actionId)}`, { method: "POST" });
      await refreshState();
      await refreshPassport();
      showToast(rec.message);
      if (rec.status === "failed") showAlert(rec.message);
    } catch (err) {
      showAlert(err.message);
      if (btn) btn.disabled = false;
    }
  }

  async function runVerify() {
    showAlert("");
    els.verifyBtn.disabled = true;
    els.verifyBtn.textContent = "Verifying…";
    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "";
      const rep = await apiFetch(`/verify${query}`, { method: "POST" });
      state.report = rep;
      await refreshState();
      await refreshPassport();
      renderReportView();
      showToast(`Verification (${rep.outcome}): score ${rep.before.score} → ${rep.after.score}`);
    } catch (err) {
      showAlert(err.message);
    } finally {
      els.verifyBtn.disabled = false;
      els.verifyBtn.textContent = "Verify my fixes";
    }
  }

  function copySummary() {
    if (!state.report) return;
    const r = state.report;
    const lines = [
      `Revive Report (${r.outcome || "Measured"}): Score ${r.before.score}/100 -> ${r.after.score}/100 (${r.deltas.score >= 0 ? "+" : ""}${r.deltas.score} pts)`,
      `Bottleneck: ${r.before.bottleneck} -> ${r.after.bottleneck}`,
      `Deltas: Free RAM ${r.deltas.avail_mb >= 0 ? "+" : ""}${r.deltas.avail_mb} MB | CPU ${r.deltas.cpu_pct}% | Startup ${r.deltas.startup_count}`,
      `Actions applied: ${r.actions.length ? r.actions.map((a) => a.message).join("; ") : "None"}`,
      `Notes: ${r.estimated.length ? r.estimated.join("; ") : "All metrics directly measured"}`,
    ].join("\n");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(lines).then(() => showToast("5-line summary copied."));
    }
  }

  function initModal() {
    els.modalCancelBtn.addEventListener("click", closeModal);
    els.modalApplyBtn.addEventListener("click", confirmApply);
    els.modal.addEventListener("click", (ev) => {
      if (ev.target === els.modal) closeModal();
    });
    document.addEventListener("keydown", (ev) => {
      if (els.modal.classList.contains("hidden")) return;
      if (ev.key === "Escape") {
        ev.preventDefault();
        closeModal();
      } else if (ev.key === "Tab") {
        const focusable = [els.modalCancelBtn, els.modalApplyBtn].filter((el) => !el.disabled);
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (ev.shiftKey && document.activeElement === first) {
          ev.preventDefault();
          last.focus();
        } else if (!ev.shiftKey && document.activeElement === last) {
          ev.preventDefault();
          first.focus();
        }
      }
    });
  }

  function initScenarioHotkeys() {
    document.addEventListener("keydown", (ev) => {
      if (!state.simulate) return;
      if (ev.shiftKey && (ev.key === "S" || ev.key === "s")) {
        const tag = (document.activeElement && document.activeElement.tagName) || "";
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
        els.scenarioBar.classList.toggle("hidden");
      }
    });
    document.querySelectorAll(".scenario-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.scenario = btn.dataset.scenario;
        document.querySelectorAll(".scenario-btn").forEach((b) => b.classList.toggle("active", b === btn));
        runScan();
      });
    });
  }

  async function init() {
    initTheme();
    initTabs();
    initModal();
    initScenarioHotkeys();
    initAssistantPrompts();

    els.scanBtn.addEventListener("click", runScan);
    els.verifyBtn.addEventListener("click", runVerify);
    els.copySummaryBtn.addEventListener("click", copySummary);
    els.printReportBtn.addEventListener("click", () => window.print());
    els.retryHealthBtn.addEventListener("click", checkHealth);
    els.learnToggle.addEventListener("click", () => {
      const open = els.learnBody.classList.toggle("hidden") === false;
      els.learnToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    els.twinSampleBtn.addEventListener("click", async () => {
      els.twinSampleBtn.disabled = true;
      els.twinSampleBtn.textContent = "Sampling…";
      try {
        await apiFetch("/twin/sample", { method: "POST" });
        await Promise.all([refreshTwinAndContext(), refreshPredict(), refreshDetective(), refreshPassport()]);
        showToast("Digital Twin sample saved.");
      } catch (err) {
        showAlert(err.message);
      } finally {
        els.twinSampleBtn.disabled = false;
        els.twinSampleBtn.textContent = "Sample now";
      }
    });
    els.twinIntervalSelect.addEventListener("change", async () => {
      try {
        await apiFetch(`/twin/sampler?interval_s=${els.twinIntervalSelect.value}`, { method: "POST" });
        showToast(`Twin sampler interval set to ${els.twinIntervalSelect.value}s.`);
      } catch (err) {
        showAlert(err.message);
      }
    });

    els.predictRefreshBtn.addEventListener("click", refreshPredict);
    els.detectiveRefreshBtn.addEventListener("click", refreshDetective);
    els.fleetRefreshBtn.addEventListener("click", refreshFleet);
    [els.fleetFilterBottleneck, els.fleetFilterStatus, els.fleetSortSelect].forEach((el) =>
      el.addEventListener("change", refreshFleet)
    );

    els.assistantForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const val = els.assistantInput.value;
      els.assistantInput.value = "";
      askAssistantQuestion(val);
    });

    els.learnLevelBeginner.addEventListener("click", () => {
      state.learningLevel = "beginner";
      renderLearning();
    });
    els.learnLevelTechnical.addEventListener("click", () => {
      state.learningLevel = "technical";
      renderLearning();
    });
    els.learningSearchInput.addEventListener("input", refreshLearning);
    els.learningCatSelect.addEventListener("change", refreshLearning);

    els.rcaEdgeFilter.addEventListener("change", renderDiagnosisEdges);

    els.contextModeSelect.addEventListener("change", async () => {
      try {
        await apiFetch("/context/mode", { method: "POST", body: JSON.stringify({ mode: els.contextModeSelect.value }) });
        await refreshState();
        showToast(`Context mode set to ${els.contextModeSelect.value}.`);
      } catch (err) {
        showAlert(err.message);
      }
    });

    els.whatifRunBtn.addEventListener("click", runWhatIf);
    els.whatifPresetIdle.addEventListener("click", () => applyWhatIfPreset("suspend"));
    els.whatifPresetStartup.addEventListener("click", () => applyWhatIfPreset("disable_startup"));
    els.whatifClearBtn.addEventListener("click", () => {
      state.whatifSelected.clear();
      els.whatifMetricsRow.classList.add("hidden");
      els.whatifAssumptions.classList.add("hidden");
      els.whatifResultLine.textContent = "Select candidate fixes below (or pick a preset) to estimate projected score & deltas without changing OS state.";
      renderAdvisorView();
    });

    [els.polEnabled, els.polRollback, els.polSuspend, els.polPrio].forEach((el) => el.addEventListener("change", savePolicy));
    els.healRunBtn.addEventListener("click", async () => {
      els.healRunBtn.disabled = true;
      els.healRunBtn.textContent = "Running…";
      try {
        const res = await apiFetch("/heal/run", { method: "POST" });
        renderPolicyUI(res.policy);
        els.healRunResult.classList.remove("hidden");
        const execText = res.executed.length
          ? `Executed (${res.executed.length}): ${res.executed.map((a) => a.message).join("; ")}`
          : "Executed (0): None.";
        const skipText = res.skipped.length ? ` Skipped: ${res.skipped.join(" | ")}` : "";
        els.healRunResult.textContent = `${execText}${skipText}`;
        await refreshState();
        await refreshPassport();
        showToast(res.executed.length ? `Applied ${res.executed.length} policy action(s).` : (res.skipped[0] || "No policy actions executed."));
      } catch (err) {
        showAlert(err.message);
      } finally {
        els.healRunBtn.disabled = false;
        els.healRunBtn.textContent = "Run Policy Cycle";
      }
    });

    els.repRollbackBtn.addEventListener("click", async () => {
      try {
        const res = await apiFetch("/verify/rollback", { method: "POST" });
        await refreshState();
        await refreshPassport();
        showToast(`Rolled back: ${res.rolled_back_ids.join(", ") || "none"}`);
      } catch (err) {
        showAlert(err.message);
      }
    });

    els.passportRefreshBtn.addEventListener("click", refreshPassport);
    els.passportRedactChk.addEventListener("change", () => {
      state.passportRedact = els.passportRedactChk.checked;
      refreshPassport();
    });

    els.labStartBtn.addEventListener("click", async () => {
      els.labStartBtn.disabled = true;
      els.labStartBtn.textContent = "Starting…";
      try {
        state.lab = await apiFetch("/lab/start", {
          method: "POST",
          body: JSON.stringify({
            preset: els.labPresetSelect.value,
            duration_s: parseInt(els.labDurationInput.value || "60", 10),
          }),
        });
        await refreshLabStatus();
        showToast("Controlled experiment started.");
      } catch (err) {
        showAlert(err.message);
        els.labStartBtn.disabled = false;
      } finally {
        els.labStartBtn.textContent = "Start Experiment";
      }
    });
    els.labStopBtn.addEventListener("click", async () => {
      els.labStopBtn.disabled = true;
      els.labStartBtn.disabled = false;
      els.labStopBtn.textContent = "Stopping…";
      try {
        state.lab = await apiFetch("/lab/stop", { method: "POST" });
        await refreshLabStatus();
        await refreshTwinAndContext();
        showToast("Experiment stopped and cleaned up.");
      } catch (err) {
        showAlert(err.message);
      } finally {
        els.labStopBtn.textContent = "Stop & Clean Up";
      }
    });

    await checkHealth();
    await loadPolicy();
    await Promise.all([refreshTwinAndContext(), refreshPredict(), refreshDetective(), refreshFleet(), refreshLearning(), refreshPassport(), refreshLabStatus()]);
    try {
      const st = await apiFetch("/scan/status");
      if (st.state === "done") {
        await refreshState();
        const rep = await apiFetch("/report").catch((e) => (e.status === 409 ? null : Promise.reject(e)));
        if (rep) {
          state.report = rep;
          renderReportView();
        }
      } else {
        renderScanView();
        renderDiagnosis();
        renderInsights();
        renderAdvisorView();
        renderFixView();
        renderReportView();
      }
    } catch (_e) {
      /* offline handled */
    }
  }

  init();
})();
