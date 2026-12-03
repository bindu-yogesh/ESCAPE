(() => {
  "use strict";

  const state = {
    simulate: false,
    scenario: "memory_bound",
    activeTab: "scan",
    snapshot: null,
    analysis: null,
    actions: [],
    report: null,
    pendingAction: null,
    lastFocusedEl: null,
    charts: {},
  };

  const els = {
    offlineBanner: document.getElementById("offline-banner"),
    retryHealthBtn: document.getElementById("retry-health-btn"),
    modeBadge: document.getElementById("mode-badge"),
    themeToggle: document.getElementById("theme-toggle"),
    scenarioBar: document.getElementById("scenario-bar"),
    globalAlert: document.getElementById("global-alert"),
    tabBtns: Array.from(document.querySelectorAll(".tab-btn")),
    panels: {
      scan: document.getElementById("panel-scan"),
      fix: document.getElementById("panel-fix"),
      report: document.getElementById("panel-report"),
    },
    scanBtn: document.getElementById("scan-btn"),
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
    pagefileAdvice: document.getElementById("pagefile-advice"),
    subscoresGrid: document.getElementById("subscores-grid"),
    fixEmpty: document.getElementById("fix-empty"),
    fixContent: document.getElementById("fix-content"),
    causesList: document.getElementById("causes-list"),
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
    repBottleneckShift: document.getElementById("rep-bottleneck-shift"),
    tagPaging: document.getElementById("tag-paging"),
    repTagsList: document.getElementById("rep-tags-list"),
    repActionsList: document.getElementById("rep-actions-list"),
    modal: document.getElementById("confirm-modal"),
    modalPreviewText: document.getElementById("modal-preview-text"),
    modalCancelBtn: document.getElementById("modal-cancel-btn"),
    modalApplyBtn: document.getElementById("modal-apply-btn"),
    toast: document.getElementById("toast"),
  };

  const CIRCUMFERENCE = 2 * Math.PI * 64;

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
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

  function applyTheme(theme) {
    const root = document.documentElement;
    if (theme === "light" || theme === "dark") {
      root.setAttribute("data-theme", theme);
    } else {
      root.removeAttribute("data-theme");
    }
    const label = theme === "light" ? "Light" : theme === "dark" ? "Dark" : "Auto";
    els.themeToggle.textContent = `Theme: ${label}`;
  }

  function initTheme() {
    const saved = localStorage.getItem("revive_theme") || "auto";
    applyTheme(saved);
    els.themeToggle.addEventListener("click", () => {
      const current = localStorage.getItem("revive_theme") || "auto";
      const next = current === "auto" ? "light" : current === "light" ? "dark" : "auto";
      localStorage.setItem("revive_theme", next);
      applyTheme(next);
      if (state.report) renderCharts(state.report);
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
          if (body && typeof body.detail === "string") {
            detail = body.detail;
          }
        } catch (_e) {
          /* ignore non-json error body */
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
    state.activeTab = name;
    els.tabBtns.forEach((btn) => {
      const active = btn.dataset.tab === name;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
      btn.tabIndex = active ? 0 : -1;
      if (active && focusTab) btn.focus();
    });
    Object.entries(els.panels).forEach(([key, panel]) => {
      panel.classList.toggle("hidden", key !== name);
    });
    if (name === "report" && state.report) {
      renderCharts(state.report);
    }
  }

  function initTabs() {
    els.tabBtns.forEach((btn, idx) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
      btn.addEventListener("keydown", (ev) => {
        if (ev.key === "ArrowRight") {
          ev.preventDefault();
          const next = els.tabBtns[(idx + 1) % els.tabBtns.length];
          switchTab(next.dataset.tab, true);
        } else if (ev.key === "ArrowLeft") {
          ev.preventDefault();
          const prev = els.tabBtns[(idx - 1 + els.tabBtns.length) % els.tabBtns.length];
          switchTab(prev.dataset.tab, true);
        } else if (ev.key === "Home") {
          ev.preventDefault();
          switchTab(els.tabBtns[0].dataset.tab, true);
        } else if (ev.key === "End") {
          ev.preventDefault();
          switchTab(els.tabBtns[els.tabBtns.length - 1].dataset.tab, true);
        }
      });
    });
  }

  function animateValue(el, start, end, durationMs = 260) {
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
    const offset = CIRCUMFERENCE * (1 - clamped / 100);
    els.gaugeArc.style.strokeDashoffset = String(offset);
    let color = "var(--brand)";
    let badgeClass = "verdict-label ok";
    if (clamped < 50) {
      color = "var(--accent-danger)";
      badgeClass = "verdict-label danger";
    } else if (clamped < 80) {
      color = "var(--accent-warn)";
      badgeClass = "verdict-label warn";
    }
    els.gaugeArc.style.stroke = color;
    els.bottleneckBadge.className = badgeClass;
    els.bottleneckBadge.textContent = bottleneck;
    const prev = parseInt(els.scoreValue.textContent || "0", 10) || 0;
    animateValue(els.scoreValue, prev, clamped, 280);
  }

  function renderScanView() {
    const snap = state.snapshot;
    const an = state.analysis;
    if (!snap || !an) {
      els.scanEmpty.classList.remove("hidden");
      els.scanResults.classList.add("hidden");
      return;
    }
    els.scanEmpty.classList.add("hidden");
    els.scanResults.classList.remove("hidden");

    renderGauge(an.score, an.bottleneck);
    els.systemMetaLine.textContent = `RAM ${snap.ram.used_pct}% (${snap.ram.avail_mb} MB free / ${snap.ram.total_mb} MB) • CPU ${snap.cpu.avg_pct}% • Startup ${snap.startup.length}`;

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
  }

  function actionLabel(actionType) {
    if (actionType === "disable_startup") return "Disable startup";
    if (actionType === "lower_priority") return "Lower priority";
    if (actionType === "suspend") return "Pause idle app";
    return "Inspect";
  }

  function kindSvg(kind) {
    if (kind === "startup") {
      return '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M10 2v8m-4.5-3.5a6.5 6.5 0 1 0 9 0" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    }
    return '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><rect x="3" y="4" width="14" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M6 10h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
  }

  function lockSvg() {
    return '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><rect x="3" y="7" width="10" height="7" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M5 7V5a3 3 0 0 1 6 0v2" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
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
      statusTag.textContent = act.status;
      const msg = document.createElement("div");
      msg.textContent = `${act.id}: ${act.message}`;
      info.appendChild(statusTag);
      info.appendChild(msg);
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
    const an = state.analysis;
    if (!snap || !an) {
      els.fixEmpty.classList.remove("hidden");
      els.fixContent.classList.add("hidden");
      return;
    }
    els.fixEmpty.classList.add("hidden");
    els.fixContent.classList.remove("hidden");

    els.causesList.innerHTML = "";
    if (!an.causes.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No non-protected actionable causes found.";
      els.causesList.appendChild(p);
    } else {
      an.causes.forEach((c) => {
        const row = document.createElement("div");
        row.className = "cause-item";
        const pct = Math.min(100, Math.round(c.impact * 100));
        const main = document.createElement("div");
        main.className = "cause-main";
        main.innerHTML = `
          <span class="kind-icon">${kindSvg(c.kind)}</span>
          <div>
            <div class="cause-title-row">
              <strong></strong>
              <span class="impact-mini">
                <span class="impact-mini-track"><span class="impact-mini-fill" style="width:${pct}%"></span></span>
                <span>${pct}% impact</span>
              </span>
            </div>
            <p class="muted"></p>
          </div>
        `;
        main.querySelector("strong").textContent = c.label;
        main.querySelector("p").textContent = c.reason;
        row.appendChild(main);

        if (c.suggested_action !== "none") {
          const appliedAlready = state.actions.some(
            (a) => a.status === "applied" && a.type === c.suggested_action && a.target === c.id
          );
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn btn-primary btn-sm";
          btn.textContent = appliedAlready ? "Applied" : actionLabel(c.suggested_action);
          btn.disabled = appliedAlready;
          btn.addEventListener("click", () => openPreviewModal(c.suggested_action, c.id, btn));
          row.appendChild(btn);
        }
        els.causesList.appendChild(row);
      });
    }

    renderUndoList(els.undoList);

    els.procTbody.innerHTML = "";
    snap.processes.slice(0, 10).forEach((proc) => {
      const tr = document.createElement("tr");
      const impPct = Math.min(100, Math.round((proc.impact || 0) * 100));
      const tdName = document.createElement("td");
      tdName.textContent = proc.name;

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
    if (!canvas) return;
    if (state.charts[canvasId]) {
      state.charts[canvasId].destroy();
    }
    const styles = getComputedStyle(document.documentElement);
    const brandColor = styles.getPropertyValue("--brand").trim() || "#0c7b72";
    const mutedColor = styles.getPropertyValue("--muted-bar").trim() || "#94a3b8";
    const textColor = styles.getPropertyValue("--text-muted").trim() || "#4b5c6e";
    const gridColor = styles.getPropertyValue("--border").trim() || "#d4dde7";

    if (typeof window.Chart === "function") {
      state.charts[canvasId] = new window.Chart(canvas.getContext("2d"), {
        type: "bar",
        data: {
          labels: [label],
          datasets: [
            { label: "Before", data: [beforeVal], backgroundColor: mutedColor, borderRadius: 6 },
            { label: "After", data: [afterVal], backgroundColor: brandColor, borderRadius: 6 },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: prefersReducedMotion() ? 0 : 450 },
          plugins: {
            legend: { labels: { color: textColor, boxWidth: 12 } },
          },
          scales: {
            x: { ticks: { color: textColor }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: textColor }, grid: { color: gridColor } },
          },
        },
      });
    } else {
      // Hand-written SVG fallback if Chart.js is absent
      const parent = canvas.parentElement;
      const maxVal = Math.max(beforeVal, afterVal, 1);
      const h1 = Math.round((beforeVal / maxVal) * 100);
      const h2 = Math.round((afterVal / maxVal) * 100);
      parent.innerHTML = `
        <svg viewBox="0 0 220 140" width="100%" height="100%" role="img" aria-label="${label} before ${beforeVal} after ${afterVal}">
          <rect x="45" y="${120 - h1}" width="45" height="${h1}" rx="4" fill="${mutedColor}" />
          <rect x="125" y="${120 - h2}" width="45" height="${h2}" rx="4" fill="${brandColor}" />
          <text x="67" y="135" text-anchor="middle" font-size="11" fill="${textColor}">Before (${beforeVal})</text>
          <text x="147" y="135" text-anchor="middle" font-size="11" fill="${textColor}">After (${afterVal})</text>
        </svg>
      `;
    }
  }

  function parsePagingPair(rep) {
    const extract = (text) => {
      const m = text.match(/paging activity at ([\d.]+)\/s/i) || text.match(/Paging activity is ([\d.]+)\/s/i);
      return m ? parseFloat(m[1]) : null;
    };
    const bText = extract(rep.before.explanation.text);
    const aText = extract(rep.after.explanation.text);
    if (bText !== null && aText !== null) return [bText, aText];
    const bEst = Math.round((rep.before.subscores.paging / 25) * 400);
    const aEst = Math.round((rep.after.subscores.paging / 25) * 400);
    return [bEst, aEst];
  }

  function renderCharts(rep) {
    // Reconstruct before/after Free RAM, CPU %, Startup count cleanly from snapshot + deltas
    const afterAvail = state.snapshot ? state.snapshot.ram.avail_mb : Math.max(0, 1024);
    const beforeAvail = Math.max(0, afterAvail - rep.deltas.avail_mb);
    const afterCpu = state.snapshot ? state.snapshot.cpu.avg_pct : 40;
    const beforeCpu = Math.max(0, Math.round((afterCpu - rep.deltas.cpu_pct) * 10) / 10);
    const afterStartup = state.snapshot ? state.snapshot.startup.length : 6;
    const beforeStartup = Math.max(0, afterStartup - rep.deltas.startup_count);
    const [bPaging, aPaging] = parsePagingPair(rep);

    renderGroupedChart("chart-ram", "Free RAM (MB)", beforeAvail, afterAvail);
    renderGroupedChart("chart-paging", "Paging (/s)", bPaging, aPaging);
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
    animateValue(els.repAfterScore, rep.before.score, rep.after.score, 280);
    const delta = rep.deltas.score;
    els.repDeltaBadge.textContent = `${delta >= 0 ? "+" : ""}${delta} pts`;
    els.repDeltaBadge.className = delta > 0 ? "delta-badge" : "delta-badge neutral";
    els.repBottleneckShift.textContent = `Diagnosis: ${rep.before.bottleneck} → ${rep.after.bottleneck} • Free RAM ${rep.deltas.avail_mb >= 0 ? "+" : ""}${rep.deltas.avail_mb} MB • CPU ${rep.deltas.cpu_pct >= 0 ? "+" : ""}${rep.deltas.cpu_pct}%`;

    const pagingEstimated = rep.estimated.some((e) => e.toLowerCase().includes("paging"));
    els.tagPaging.className = pagingEstimated ? "tag tag-estimated" : "tag tag-measured";
    els.tagPaging.textContent = pagingEstimated ? "estimated" : "measured";

    els.repTagsList.innerHTML = "";
    const measuredLi = document.createElement("li");
    measuredLi.innerHTML = `<span class="tag tag-measured">measured</span> Health score (${rep.before.score} → ${rep.after.score}), Free RAM delta (${rep.deltas.avail_mb} MB), CPU delta (${rep.deltas.cpu_pct}%), Startup count (${rep.deltas.startup_count}).`;
    els.repTagsList.appendChild(measuredLi);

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

    if (state.activeTab === "report") {
      renderCharts(rep);
    }
  }

  async function refreshState() {
    try {
      const [snap, an, acts] = await Promise.all([
        apiFetch("/snapshot").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch("/analysis").catch((e) => (e.status === 409 ? null : Promise.reject(e))),
        apiFetch("/actions"),
      ]);
      state.snapshot = snap;
      state.analysis = an;
      state.actions = Array.isArray(acts) ? acts : [];
      renderScanView();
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
      els.modeBadge.textContent = state.simulate ? "Simulated data" : `Live (${h.os})`;
      showAlert("");
    } catch (err) {
      els.modeBadge.className = "badge badge-neutral";
      els.modeBadge.textContent = "Offline";
    }
  }

  async function runScan() {
    showAlert("");
    els.scanBtn.disabled = true;
    els.scanProgressWrap.classList.remove("hidden");
    els.scanProgressFill.style.width = "10%";
    els.scanProgressBar.setAttribute("aria-valuenow", "10");
    els.scanProgressLabel.textContent = "Measuring memory, paging, CPU, and startup load…";

    const pollId = setInterval(async () => {
      try {
        const st = await apiFetch("/scan/status");
        const pct = Math.max(10, Math.round((st.progress || 0) * 100));
        els.scanProgressFill.style.width = `${pct}%`;
        els.scanProgressBar.setAttribute("aria-valuenow", String(pct));
      } catch (_e) {
        /* ignore transient poll error */
      }
    }, 500);

    try {
      const query = state.simulate ? `?scenario=${encodeURIComponent(state.scenario)}` : "?duration=10";
      await apiFetch(`/scan${query}`, { method: "POST" });
      els.scanProgressFill.style.width = "100%";
      els.scanProgressBar.setAttribute("aria-valuenow", "100");
      state.report = null;
      await refreshState();
      renderReportView();
      showToast("System scan complete.");
    } catch (err) {
      showAlert(err.message);
    } finally {
      clearInterval(pollId);
      els.scanBtn.disabled = false;
      setTimeout(() => els.scanProgressWrap.classList.add("hidden"), 350);
    }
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
    els.modalApplyBtn.disabled = true;
    els.modal.classList.remove("hidden");
    els.modalCancelBtn.focus();

    try {
      const prev = await apiFetch("/actions/preview", {
        method: "POST",
        body: JSON.stringify({ type, target }),
      });
      els.modalPreviewText.textContent = prev.summary;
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
      renderReportView();
      showToast(`Verification complete: score ${rep.before.score} → ${rep.after.score}`);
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
      `Revive Report: Score ${r.before.score}/100 -> ${r.after.score}/100 (${r.deltas.score >= 0 ? "+" : ""}${r.deltas.score} pts)`,
      `Bottleneck: ${r.before.bottleneck} -> ${r.after.bottleneck}`,
      `Deltas: Free RAM ${r.deltas.avail_mb >= 0 ? "+" : ""}${r.deltas.avail_mb} MB | CPU ${r.deltas.cpu_pct}% | Startup ${r.deltas.startup_count}`,
      `Actions applied: ${r.actions.length ? r.actions.map((a) => a.message).join("; ") : "None"}`,
      `Notes: ${r.estimated.length ? r.estimated.join("; ") : "All metrics directly measured"}`,
    ].join("\n");

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(lines).then(() => showToast("5-line summary copied."));
    } else {
      showToast("Summary ready in report.");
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
        return;
      }
      if (ev.key === "Tab") {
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
        if (tag === "INPUT" || tag === "TEXTAREA") return;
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

    els.scanBtn.addEventListener("click", runScan);
    els.verifyBtn.addEventListener("click", runVerify);
    els.copySummaryBtn.addEventListener("click", copySummary);
    els.printReportBtn.addEventListener("click", () => window.print());
    els.retryHealthBtn.addEventListener("click", checkHealth);
    els.learnToggle.addEventListener("click", () => {
      const open = els.learnBody.classList.toggle("hidden") === false;
      els.learnToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    await checkHealth();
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
        renderFixView();
        renderReportView();
      }
    } catch (_e) {
      /* backend offline handled by checkHealth banner */
    }
  }

  init();
})();
