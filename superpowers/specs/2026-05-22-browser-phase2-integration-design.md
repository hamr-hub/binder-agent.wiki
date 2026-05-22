# Design Spec: Browser Agent Phase 2 Integration (Playwright)

> Version: v1.0 · 2026-05-22
> Status: **Draft**
> Design for: Real browser engine integration for Phase 2 iteration.

## 1. Goal
Transition the Browser Agent from a deterministic alias-based mock to a real, functional browser engine using Playwright. This enables real-world automation on a local developer machine while strictly adhering to Binder's safety and security invariants (Intent-only output, Alias-only navigation, isolation).

## 2. Architecture

### 2.1 BrowserBackend Trait
Introduce a trait to decouple `HostAdapter` from the underlying engine.

```rust
#[async_trait]
pub trait BrowserBackend: Send + Sync {
    async fn launch(&self) -> Result<(), AdapterError>;
    async fn open_url(&self, url: &str) -> Result<(), AdapterError>;
    async fn click_element(&self, selector: &str) -> Result<(), AdapterError>;
    async fn fill_field(&self, selector: &str, value: &str) -> Result<(), AdapterError>;
    async fn verify_text(&self, text: &str) -> Result<bool, AdapterError>;
    async fn capture_screenshot(&self, path: &str) -> Result<Vec<u8>, AdapterError>;
    async fn close(&self) -> Result<(), AdapterError>;
}
```

### 2.2 PlaywrightEngine Implementation
- Implementation of `BrowserBackend` using `playwright-rust`.
- Manages `playwright::Playwright` and `playwright::Browser` instances.
- **Context Management**: 
    - R2+ (Write) actions: Create a fresh `BrowserContext` per Intent, destroyed on completion.
    - R0 (Read) actions: Reuse a long-lived shared context (no cookies persisted).

## 3. Data Flow & Security

### 3.1 Strict Alias Resolution
The `BrowserAdapter` (HostAdapter) remains the gatekeeper.
1. LLM provides `alias`.
2. `BrowserAdapter` resolves `alias` to `URL` or `Selector` using the Capability Registry YAMLs.
3. Only resolved strings are passed to `PlaywrightEngine`. Raw LLM input NEVER reaches the browser's navigation/selector APIs.

### 3.2 Multimodal Pipeline
- **Observation**: `Snapshot` captures the current page URL (alias) and optionally a simplified DOM tree.
- **Redaction**: Elements marked as `sensitive` (e.g., `password_input`) are redacted from DOM dumps and masked in screenshots before being returned to the LLM.

### 3.3 Credential Isolation
- `secret_ref` resolution happens in `BrowserAdapter` using host environment variables.
- Plaintext values are passed directly to `PlaywrightEngine::fill_field` and never logged or echoed in `ExecuteResult`.

## 4. Lifecycle & Error Handling

### 4.1 Process Safety
- `BrowserAdapter` will hold a shared state for the active browser process.
- Implement `Drop` or an explicit `shutdown` signal to ensure no orphan Chromium processes remain on the host machine.

### 4.2 Timeouts
- Navigation: 30s timeout.
- Interaction: 10s timeout for element visibility.
- Fast-path verification: Check for `expected_text_pattern` within 500ms of action completion.

### 4.3 Observability
- Video/Trace recording for R2+ actions, saved to `.runtime/browser/traces/<intent_id>/`.

## 5. Success Criteria
- [ ] `browser.open_url` successfully navigates to an internal dashboard.
- [ ] `browser.fill_known_field` uses a `secret_ref` to input a test password without leaking it to the LLM.
- [ ] `browser.click_known_element` triggers a page change verified by `verify_text`.
- [ ] Cleanup leaves no running `chromium` or `playwright` processes.

## 6. Self-Review
- **Placeholders**: None.
- **Consistency**: Matches `PRD-Browser.md` v1.0.
- **Scope**: Focused on local machine integration; does not include containerization logic.
- **Ambiguity**: Context reuse vs creation is explicitly split by risk level.
