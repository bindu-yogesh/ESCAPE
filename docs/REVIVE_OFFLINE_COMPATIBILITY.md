# Revive — Offline Compatibility & Local Architecture Validation

**Project:** Revive — Explainable Computer Health Intelligence & Performance Recovery Platform
**Status:** 100% Offline-Capable Local Runtime (Zero External Cloud Calls)

---

## 1. Local Dependency Surface

Revive installs only standard local Python packages declared in `requirements.txt`:

1. `psutil` — local OS CPU, RAM, swap, disk I/O, battery, and process metrics
2. `fastapi` — local HTTP/JSON API server
3. `uvicorn[standard]` — local ASGI server bound strictly to `127.0.0.1`
4. `pydantic` — strict typed request/response schema validation
5. `pytest` — local automated test runner
6. `requests` — local HTTP client used in tests/scripts

There are **zero** LLM SDKs (`openai`, `anthropic`, `langchain`, `transformers`, etc.), zero cloud telemetry exporters, and zero external SaaS dependencies.

---

## 2. Static Source & Frontend Bundle Verification

Automated static scans across `.py`, `.html`, `.js`, `.css`, and `.txt` files (excluding third-party license comments inside `web/vendor/chart.min.js`) verified:

- **Zero External CDNs / Fonts / Trackers:**
  - All UI typography uses local system font stacks (`Segoe UI`, system UI monospace/serif fallbacks) with zero Google Fonts or remote stylesheets.
  - All charting renders from locally bundled `web/vendor/chart.min.js` (`205,889` bytes).
  - The only URL patterns inside application code are the standard W3C SVG XML namespace (`http://www.w3.org/2000/svg`), inline `data:image/svg+xml` favicon, and the local server bind URL (`http://127.0.0.1:8000`).
- **Passport HTML Export Offline Check:**
  - Inspected `GET /passport/export?format=html&redact=true`: generated self-contained HTML contains **zero** `http://` or `https://` external resource links.
- **Zero Pure `#FFFFFF` / `#000000` Violations & Zero AI Branding:**
  - Automated check (`test_oatstone_ui_horizontal_nav_and_zero_forbidden_colors`) verified Oatstone Warm Neutrals palette adherence and absence of AI/ML branding across `web/index.html`, `web/style.css`, and `web/app.js`.

---

## 3. Local Persistence & Environment Modes

- **SQLite Storage (`REVIVE_DATA_DIR` or `data/`):** Single local WAL-mode SQLite file (`revive.sqlite`) stores telemetry samples, calibrated baselines, incidents, diagnoses, verification reports, recoveries, experiment history, and opt-in policy state.
- **Simulated vs Real OS Operation:**
  - `REVIVE_SIMULATE=1` keeps all telemetry, scanning, recovery verification, and experiments isolated in memory (`SimulateState`) with zero writes to real Windows registry/processes.
  - `REVIVE_SIMULATE=0` collects read-only local Windows/Linux telemetry and writes only user-approved reversible changes (with opt-in disabled by default).
