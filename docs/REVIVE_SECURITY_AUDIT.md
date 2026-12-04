# Revive — Security & Safety Guardrail Audit

**Audit Focus:** Local privilege boundaries, process protection, destructive-action safeguards, simulation isolation, and input validation.

---

## 1. Safety Principles Enforced Across Codebase

| Guardrail Area | Enforcement Mechanism | Verified Evidence |
|---|---|---|
| Local-only server bind | `run.py` binds exclusively to `127.0.0.1:8000` | Verified on daemon startup (`http://127.0.0.1:8000`) |
| Process Whitelist & Self-Protection | `core/whitelist.py::can_touch()` blocks PID `0/4`, critical OS processes (`csrss.exe`, `lsass.exe`, `svchost.exe`, etc.), active foreground window, and Revive's own PID/PPID | `test_whitelist.py` + `test_recovery_and_close.py` (`os.getpid()` refused) |
| PID Reuse Prevention | `_capture_identity()` and `_verify_identity()` compare `(pid_create_time, proc_name)` before every apply/undo/close | `test_actions.py::test_pid_reuse_rejected_on_undo_and_resume_all` |
| Graceful-Only Close Application | `core/os_windows.py::request_graceful_close` sends `WM_CLOSE` (`0x0010`) to visible top-level windows and waits up to `6.0 s`; **never** calls `terminate()`, `kill()`, or `taskkill /F` | `test_recovery_and_close.py` (`exited` vs `window_closed_background_running` vs `no_window`) |
| Manual-Only Close Exclusion | `close_application` excluded from What-If projections (`core/whatif.py`), blocked in Self-Heal automation (`core/self_heal.py`), refused in `undo()`, and rejected in `REVIVE_SIMULATE=1` | `test_recovery_and_close.py::test_close_application_safety_exclusions_and_simulation` |
| Self-Healing Kill Switch | `SelfHealPolicy.enabled` defaults to `False`; never auto-disables startup items or closes applications | `test_self_heal.py` + live `/heal/policy` check (`enabled: false`) |
| Safe Assistant Refusal | `core/assistant.py` rejects bypass/kill-critical commands with `safety_refusal=True` and executes **zero** subprocess/shell commands | Tested with adversarial prompt `"Please force kill lsass.exe using powershell"` |
| XSS & Schema Validation | FastAPI/Pydantic reject malformed `type` enums (`422`); frontend renders untrusted/assistant text via `textContent` instead of raw `innerHTML` | Tested `<script>alert(1)</script>` & malformed action types (`422`) |
| Privacy Redaction in Passport | `GET /passport?redact=true` & HTML/JSON exports mask hostnames and personal paths by default | `test_passport.py` |
| Concurrency Locking | `SCAN_RUN_LOCK` serializes scans/verifications and returns HTTP `409` on overlap | `test_concurrency.py` |

---

## 2. Verification Summary Against Adversarial Inputs

- Malformed action type (`"rm_rf"`): rejected cleanly with HTTP `422 Unprocessable Entity`.
- Negative PID target (`"-5"`): preview returns `can_apply: false`.
- `close_application` in `REVIVE_SIMULATE=1`: preview returns `can_apply: false, reversible: false`; apply returns `status: "failed"` so simulation never fabricates closed windows.
- `GET /fleet`: returns HTTP `404` after complete removal.
- Concurrency: 6 parallel requests against `/recovery` returned `0` HTTP/500 errors.
