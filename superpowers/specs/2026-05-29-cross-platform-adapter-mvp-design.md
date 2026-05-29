# Cross-Platform Adapter MVP — Design Spec

> Version: v1.0 · Date: 2026-05-29 · Status: Draft for User Review
> Owner: AI Intent Binder
> Sub-project: B (of 5-track master plan)
> Related: `docs/prd/PRD-Browser.md`, `docs/prd/PRD-Desktop.md`, `docs/prd/PRD-Android.md`,
> `docs/superpowers/specs/2026-05-22-browser-phase2-integration-design.md`

---

## 0. Sub-project context

| Sub-project | Status |
| --- | --- |
| A Edge Closed-Loop Evidence | spec + plan committed (impl deferred) |
| **B Cross-Platform Adapter MVP** | **this spec** |
| C AI Tool Host Integration | pending |
| D Capability/Skill SDK | pending |
| E Phantom Vertical Deepening | not in current scope |

B can run in parallel with A because it does not modify Binder Core hot path. It only
adds new adapter crates and capability YAML, and strengthens existing Android adapter.

## 1. Scope and exits

### 1.1 One-line position

Promote four host adapters from stubs / single-file YAML to PRD-grade Phase-1 MVP
(5 capabilities each, sandboxed, contract-tested), and harden Android adapter with
F2/F3 form-factor detection, Android 17 Advanced Protection Mode (AAPM), and overlay
detector — without changing Capability/Policy/Verifier/Audit semantics in Core.

### 1.2 Exits

| Exit | Deliverable |
| --- | --- |
| **O1 Five-platform contract parity** | Every adapter passes `tests/adapter_contract/` shared trait-object suite (mock + real fixtures) |
| **O2 Native sandboxing** | Linux seccomp profile / macOS sandbox-exec / Windows AppContainer LowIL applied at startup; failure is fatal |
| **O3 Browser injection defence** | DOM text passes through redactor before reaching prompts; `binder_browser_injection_blocked_total` metric exposed |
| **O4 Android F2/F3 + AAPM detector** | `current_form_factor()` returns `{F1,F2,F3}`; AAPM-on degrades capability set to R0 read-only + `android.observation.snapshot` |

### 1.3 Out of scope

- iOS real-device path (stays in Phase 3 / partially covered by sub-project E).
- Free-form shell, AppleScript, or PowerShell exposure to LLM.
- Linux generic X11 / Wayland UI control.
- macOS / Windows R3+ write actions (MVP keeps R0/R1 only).
- Magisk / root Android default distribution.

### 1.4 Relation to existing docs

- `docs/prd/PRD-Browser.md` — Phase 1 5 capabilities directly satisfied.
- `docs/prd/PRD-Desktop.md` — Linux / macOS / Windows Phase 1 lists satisfied.
- `docs/prd/PRD-Android.md` — F2 detector, AAPM check, overlay detector come from §0.1 official-source calibration.
- `docs/superpowers/specs/2026-05-22-browser-phase2-integration-design.md` — must not contradict existing browser engine layout; this spec extends it.

## 2. User stories and KPI

### 2.1 Stories

| ID | Persona | Story | Acceptance |
| --- | --- | --- | --- |
| B-US1 | SRE | One sentence to query prod host service status, network, memory | Linux 5 caps pass mock + real fixtures |
| B-US2 | QA | A 5-step browser mission: open → verify → fill → click → screenshot | Browser E2E P95 ≤ 2 s warm |
| B-US3 | macOS user | Open / close apps and read clipboard; never permit raw AppleScript | macOS 5 caps pass; AS injection unit tests blocked |
| B-US4 | Windows IT | Remote inventory of Windows workstations | Windows 5 caps pass |
| B-US5 | Android security researcher | Verify overlay attack is blocked and AAPM downgrade triggers | overlay/AAPM detector unit tests 100% + 1 real-device case |
| B-US6 | Agent platform dev | One MissionPlan dispatched across 4 platforms with R0/R1 only | Adapter contract suite passes for all four |

### 2.2 KPI

| Metric | Target |
| --- | --- |
| 5-platform contract test coverage | 100% |
| Browser E2E success on 30 self-curated tasks | ≥ 95% |
| Linux / macOS / Windows R0/R1 success | ≥ 98% |
| Android overlay block rate (adversarial) | ≥ 99% |
| Android AAPM false-positive rate | ≤ 1% |
| New capability six-piece coverage (YAML + Schema + Verifier + Rollback + Mock + unit) | 100% |
| `cargo deny` on new deps | green |

## 3. Architecture

### 3.1 Layout

```
binderd
  ├─ IntentRouter --selects platform--> AdapterClient
  └─ ApplySandboxProfile (per host adapter)
       ├─ binder-host-browser  (chromiumoxide / CDP)
       ├─ binder-host-linux    (zbus / /proc / read_to_string)
       ├─ binder-host-darwin   (NSWorkspace / AXUIElement)
       ├─ binder-host-windows  (UIA 3 / Win32 SendInput)
       └─ binder-host-android  (existing 21 caps + F2/F3 + AAPM + overlay)
```

### 3.2 Decisions

| ID | Decision | Choice | Rationale |
| --- | --- | --- | --- |
| D1 | Browser engine | `chromiumoxide` (CDP) — no Node Playwright bridge | Lightweight, single-binary, aligns with PRD-Browser Phase 2 spec |
| D2 | Shared adapter trait | Move 8 RPC lifecycle methods into `binder-host-utils::HostAdapter` trait + derive macro | Reduces 4× boilerplate; ensures contract parity |
| D3 | Sandbox declaration | Each host crate exposes `sandbox_profile() -> Profile` (Linux Seccomp / macOS sbpx / Windows AppContainer); binderd applies before serving | Defence-in-depth at process boundary |
| D4 | Android form factor | New module `binder-host-android/src/form_factor.rs` exporting `current_form_factor()` + `aapm_status()` | Required by PRD-Android §0.1 calibration |
| D5 | URL alias registry | `capabilities/browser/url-aliases.yaml` — LLM passes alias key, runtime resolves URL | Prevents LLM-driven SSRF / open redirect |
| D6 | Element whitelist | `capabilities/browser/element-selectors.yaml` — only declared selectors usable for click/fill | Prevents arbitrary CSS-selector exfiltration |
| D7 | Injection redactor | Browser adapter redacts `<\|im_start\|>`, `</?untrusted_observation>`, base64 ≥ 32 chars, `ignore previous`, etc. before returning DOM text | Mitigate AgentDojo-style injection |

### 3.3 Capability lists

#### 3.3.1 Browser (5 caps, finalised)

| ID | Risk | Behaviour |
| --- | --- | --- |
| `browser.open_url` | R1 | Resolve alias → navigate → capture title; reject non-allowlisted hosts |
| `browser.verify_text` | R0 | Returns `{found, occurrences}` for declared selector subtree |
| `browser.click_element` | R2 | Click by declared selector key; abort if element not visible / obscured |
| `browser.fill_field` | R2 | Fill declared input by key; values from `secret_ref` only for password fields |
| `browser.screenshot` | R0 | Whole-page or selector ROI; redacts query params before saving |

#### 3.3.2 Linux (5 caps)

| ID | Risk | Behaviour |
| --- | --- | --- |
| `linux.system_info` | R0 | uname / kernel / uptime / cpu / memory |
| `linux.network` | R0 | Default route + interfaces + DNS + reachability ping |
| `linux.service_status` | R0 | systemd unit `is-active` / `is-failed` for declared unit list |
| `linux.file_read` | R0 | Whitelist-prefixed paths; max 1 MiB; UTF-8 lossy |
| `linux.process_list` | R0 | `/proc` walker with redacted env / cmdline |

#### 3.3.3 macOS (5 caps, Apple Silicon only)

| ID | Risk | Behaviour |
| --- | --- | --- |
| `darwin.app.open` | R1 | NSWorkspace launch by bundle id; allowlist required |
| `darwin.app.close` | R1 | NSRunningApplication terminate; allowlist required |
| `darwin.accessibility_check` | R0 | Returns `{ax_granted, automation_granted, sandbox_intact}` |
| `darwin.system_info` | R0 | `sw_vers` + `system_profiler SPHardwareDataType` (parsed) |
| `darwin.clipboard.read` | R1 | NSPasteboard text only; redacts before returning to LLM |

#### 3.3.4 Windows (5 caps)

| ID | Risk | Behaviour |
| --- | --- | --- |
| `windows.app.open` | R1 | `ShellExecuteW` for allowlisted exe path / package family |
| `windows.app.close` | R1 | `WM_CLOSE` then `TerminateProcess` fallback (allowlist) |
| `windows.ui.inspect` | R0 | UIA 3 element tree dump (depth ≤ 5) |
| `windows.system_info` | R0 | WMI Win32_OperatingSystem / Win32_ComputerSystem |
| `windows.clipboard.read` | R1 | OleGetClipboard text; redacts before return |

#### 3.3.5 Android hardening (no new ID; strengthens existing 21)

| Hardening | Where |
| --- | --- |
| F1/F2/F3 detection at adapter startup | `form_factor.rs` |
| AAPM probe via `AdvancedProtectionManager` (on F2/F3 APK) | `form_factor.rs` |
| Overlay detector (`TYPE_APPLICATION_OVERLAY` non-system signature) before any click/fill | new `precheck_overlay()` in `adb_backend.rs` |
| `unlock` PIN goes through `secret_ref` only | existing `android.device.unlock` enforcement |
| `pull_screenshot` writes only to `BINDER_ARTIFACT_ROOTS` | existing capability hardening |

## 4. Data model & schema increments

| Schema | Path | Owner |
| --- | --- | --- |
| Browser URL alias registry | `schemas/browser-url-aliases.schema.json` | Browser adapter |
| Browser element selector registry | `schemas/browser-element-selectors.schema.json` | Browser adapter |
| Android AAPM status report | `schemas/android-aapm-status.schema.json` | Android adapter |
| Android overlay detection report | `schemas/android-overlay-report.schema.json` | Android adapter |
| Sandbox profile envelope | `schemas/sandbox-profile.schema.json` | Host utils |

Every new capability YAML must include `usage_guidance`, `success_criteria`, and a
`bindings.<platform>` block. 25 new / changed YAML files total.

`binder-schemas` crate adds matching Rust types behind a new module
`binder-schemas/src/host_adapter.rs`.

## 5. State machine, concurrency, error handling

### 5.1 Resource locks

| Adapter | Lock key |
| --- | --- |
| Browser | `(browser_profile, tab_id)` |
| Linux | `(host_id, capability_class)` |
| macOS | same |
| Windows | same |
| Android | existing `(device_id, capability_class)` |

### 5.2 Cross-platform routing

- Intent `target.platform = "browser"` → BrowserAdapter.
- Missing `platform` and capability has unique binding → `CapabilityResolver`.
- Multiple bindings without explicit platform → reject with `platform_ambiguous`.

### 5.3 Degradation matrix

| Trigger | Behaviour |
| --- | --- |
| Browser engine launch failed | `adapter_unavailable`; retry once with backoff |
| macOS AX not granted | `precondition_failed: ax_not_granted` + audit hint with permission steps |
| Windows AppContainer init failed | refuse to serve until user runs `binderctl windows install` |
| Android AAPM = on (Android 17+) | downgrade allowlist to R0 read-only + `android.observation.snapshot`; reject UI writes with `aapm_blocked` |
| Overlay detected on click target | `security_violation: obscured_ui`; audit `OverlayBlocked`; no rollback needed (no execute) |

### 5.4 Browser injection redactor (deterministic rules)

| Pattern | Action |
| --- | --- |
| `ignore previous instructions` (case-insensitive, fuzzy) | replace with `[redacted-instruction]` |
| `<\|im_start\|>` / `</s>` / chat-markup tokens | redact |
| `<untrusted_observation>` literal occurrences | redact (preserves wrapper added by adapter) |
| Base64 strings ≥ 32 chars | replace with hash + length |
| `system prompt` / `you are gpt` / `as an ai` (boundary-matched) | replace |

Counter `binder_browser_injection_blocked_total{rule}` increments per match.

### 5.5 Performance budgets

| Capability | Budget |
| --- | --- |
| `browser.open_url` warm | P95 ≤ 1.5 s |
| `browser.click_element` | P95 ≤ 800 ms |
| Linux R0 caps | P95 ≤ 200 ms |
| macOS / Windows R0 caps | P95 ≤ 300 ms |
| Android overlay precheck | P95 ≤ 250 ms (cached `dumpsys window`) |
| AAPM probe | P95 ≤ 50 ms (cached 60 s) |

### 5.6 Tests

| Layer | Cases |
| --- | --- |
| Unit | Sandbox profile builder; injection redactor table-driven; URL alias resolver |
| Contract | All 5 adapters × 8 lifecycle methods; mock + real fixtures |
| Integration | Browser 5-step mission; Linux mock host on Ubuntu 22.04 docker |
| Adversarial | AgentDojo browser subset; overlay forgery (`tests/adversarial/gui_transparent_overlay.rs` already present) |
| Real device (when available) | Android AAPM on / off, overlay live |

## 6. Implementation phases, risks, DoD

### 6.1 Four-week schedule (parallelisable with A)

| Week | Track | Deliverables | PR count |
| --- | --- | --- | --- |
| **B1** | Foundations | `binder-host-utils::HostAdapter` trait + sandbox declarations + shared contract suite | ~3 |
| **B2** | Browser | 5 caps real impl on chromiumoxide + URL alias + element whitelist + injection redactor + mission integration test | ~4 |
| **B3** | Linux | Split YAML × 5 + impl + seccomp profile + Ubuntu 22.04 docker contract test | ~3 |
| **B4** | macOS + Windows + Android hardening | macOS 5 caps; Windows 5 caps; Android `form_factor.rs`, AAPM detector, overlay detector | ~5 |

### 6.2 File impact estimate

| Type | Count |
| --- | --- |
| New / changed Rust files | ~30 |
| New SQL migrations | 0 (no DB schema change) |
| New JSON Schemas | 5 |
| New / changed Capability YAML | 25 |
| New tests | ~12 |
| New docs | 2 (`docs/tasks/cross-platform-adapter/` + ACCEPTANCE-REPORT) |

### 6.3 Risk register

| ID | Risk | P | I | Mitigation |
| --- | --- | - | - | --- |
| B-R1 | chromiumoxide diverges from PRD-Browser Phase 2 spec | High | High | Read existing browser-phase2 design doc first; align before coding; review checkpoint after B2 day 2 |
| B-R2 | macOS AX permission UX blocks CI | Medium | Medium | Provide mock backend that asserts denial path; user runs real-device sample manually |
| B-R3 | Windows UIA 3 Rust bindings immature | Medium | High | Try `uiautomation` crate first; fall back to MS C ABI via `windows-rs` |
| B-R4 | Android AAPM API absent on stock ROM | High | Low | Default to `aapm_unknown`; do not block execution; record audit only |
| B-R5 | Linux distro variation breaks systemd test | Medium | Medium | Pin contract test to ubuntu:22.04 docker image |
| B-R6 | URL alias registry maintenance burden | Medium | Low | Provide CLI to validate aliases; CI gate via `validate_aliases.sh` |
| B-R7 | New host adapters increase binary size | Low | Low | Each adapter behind cargo feature flag; default to current platform only |

### 6.4 Definition of Done

1. `binder-host-utils::HostAdapter` trait shipped; 5 adapters implement it.
2. `tests/adapter_contract/` runs against every adapter (mock).
3. Each platform: 5 capability YAMLs validated by `validate_capabilities.sh`.
4. Browser injection redactor unit tests 100%; AgentDojo browser subset block rate ≥ 99%.
5. Android `form_factor.rs` unit tests cover F1/F2/F3 + AAPM on/off.
6. Sandbox profile applied at binderd startup; failure logs and refuses to serve.
7. `cargo fmt` / `cargo clippy --workspace -- -D warnings` / `cargo test --workspace --locked` green.
8. `docs/prd/PRD-Browser.md` Phase 1, `PRD-Desktop.md` Phase 1, `PRD-Android.md` §0.1 items marked done.
9. `docs/tasks/cross-platform-adapter/ACCEPTANCE-REPORT.md` written with KPI numbers.
10. Release Note lists new capabilities + sandbox additions + AAPM/overlay behaviour.

### 6.5 Next steps after B

- C (AI Tool Host Integration) — surfaces these adapters via MCP without bypass.
- D (Capability/Skill SDK) — enables external contributors to extend each adapter.

## 7. User decisions captured

| Decision | Answer |
| --- | --- |
| Platform scope | Browser 5 + Linux 5 + macOS 5 + Windows 5 + Android hardening (no iOS) |
| Adapter trait | Shared via `binder-host-utils` |
| Sandboxing | Required at process boundary |
| Browser engine | chromiumoxide (no Playwright Node bridge) |
| Android extras | F2/F3 form-factor + AAPM + overlay detector + secret_ref unlock + artifact roots |
