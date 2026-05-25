# Browser Phase 2 Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current `BrowserAdapter` mock with a real Playwright-driven engine to enable real-world browser automation while maintaining Binder's safety boundaries.

**Architecture:** Introduce a `BrowserBackend` trait to decouple host logic from the engine, then implement a `PlaywrightEngine` that handles browser process lifecycle, ephemeral context management, and interaction.

**Tech Stack:** Rust, `playwright` crate, `tokio`.

---

### Task 1: Project Setup & Dependencies

**Files:**
- Modify: `crates/binder-host-browser/Cargo.toml`

- [ ] **Step 1: Add Playwright dependency**
Add `playwright = "0.0.21"` (or latest stable) to `[dependencies]`.

- [ ] **Step 2: Update workspace and verify compilation**
Run: `cargo check -p binder-host-browser`
Expected: PASS (dependencies downloaded)

- [ ] **Step 3: Commit**
```bash
git add crates/binder-host-browser/Cargo.toml
git commit -m "chore: add playwright dependency to binder-host-browser"
```

---

### Task 2: Define BrowserBackend Trait

**Files:**
- Create: `crates/binder-host-browser/src/backend.rs`
- Modify: `crates/binder-host-browser/src/lib.rs`

- [ ] **Step 1: Create backend.rs with Trait definition**
```rust
use async_trait::async_trait;
use binder_rpc::AdapterError;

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

- [ ] **Step 2: Export backend module in lib.rs**
Add `pub mod backend;` to `lib.rs`.

- [ ] **Step 3: Commit**
```bash
git add crates/binder-host-browser/src/backend.rs crates/binder-host-browser/src/lib.rs
git commit -m "feat: define BrowserBackend trait"
```

---

### Task 3: Stub PlaywrightEngine Implementation

**Files:**
- Create: `crates/binder-host-browser/src/playwright_engine.rs`
- Modify: `crates/binder-host-browser/src/lib.rs`

- [ ] **Step 1: Create playwright_engine.rs with stub**
```rust
use async_trait::async_trait;
use crate::backend::BrowserBackend;
use binder_rpc::AdapterError;

pub struct PlaywrightEngine;

#[async_trait]
impl BrowserBackend for PlaywrightEngine {
    async fn launch(&self) -> Result<(), AdapterError> { Ok(()) }
    async fn open_url(&self, _url: &str) -> Result<(), AdapterError> { Ok(()) }
    async fn click_element(&self, _selector: &str) -> Result<(), AdapterError> { Ok(()) }
    async fn fill_field(&self, _selector: &str, _value: &str) -> Result<(), AdapterError> { Ok(()) }
    async fn verify_text(&self, _text: &str) -> Result<bool, AdapterError> { Ok(true) }
    async fn capture_screenshot(&self, _path: &str) -> Result<Vec<u8>, AdapterError> { Ok(vec![]) }
    async fn close(&self) -> Result<(), AdapterError> { Ok(()) }
}
```

- [ ] **Step 2: Export module in lib.rs**
Add `pub mod playwright_engine;` to `lib.rs`.

- [ ] **Step 3: Commit**
```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: add stub PlaywrightEngine implementation"
```

---

### Task 4: Refactor BrowserAdapter to use Backend

**Files:**
- Modify: `crates/binder-host-browser/src/lib.rs`

- [ ] **Step 1: Update BrowserAdapter struct**
Change `pub struct BrowserAdapter;` to:
```rust
use crate::backend::BrowserBackend;
use crate::playwright_engine::PlaywrightEngine;
use std::sync::Arc;

pub struct BrowserAdapter {
    backend: Arc<dyn BrowserBackend>,
}

impl Default for BrowserAdapter {
    fn default() -> Self {
        Self {
            backend: Arc::new(PlaywrightEngine),
        }
    }
}
```

- [ ] **Step 2: Update HostAdapter methods to call backend**
Update `execute`, `verify`, etc., to use `self.backend`. 
Example for `open_url`:
```rust
// In execute match
"browser.open_url" => {
    let alias = Self::param_string(params, "url_alias").unwrap();
    let url = Self::url_for_alias(alias).unwrap();
    self.backend.open_url(url).await?; // Call real backend
    // ... rest of result construction
}
```

- [ ] **Step 3: Update tests to use the new struct**
Replace `let adapter = BrowserAdapter;` with `let adapter = BrowserAdapter::default();`.

- [ ] **Step 4: Verify compilation**
Run: `cargo test -p binder-host-browser`
Expected: PASS (stubs called)

- [ ] **Step 5: Commit**
```bash
git add crates/binder-host-browser/src/lib.rs
git commit -m "refactor: use BrowserBackend in BrowserAdapter"
```

---

### Task 5: Implement Playwright Lifecycle (Launch/Close)

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Add Playwright fields to PlaywrightEngine**
```rust
use playwright::Playwright;
use tokio::sync::Mutex;

pub struct PlaywrightEngine {
    playwright: Mutex<Option<Playwright>>,
}

impl PlaywrightEngine {
    pub fn new() -> Self {
        Self { playwright: Mutex::new(None) }
    }
}
```

- [ ] **Step 2: Implement launch()**
```rust
async fn launch(&self) -> Result<(), AdapterError> {
    let mut lock = self.playwright.lock().await;
    if lock.is_none() {
        let p = Playwright::initialize().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        p.prepare().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        *lock = Some(p);
    }
    Ok(())
}
```

- [ ] **Step 3: Implement close()**
Ensure browsers are terminated.

- [ ] **Step 4: Commit**
```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: implement Playwright lifecycle management"
```

---

### Task 6: Implement Navigation and Interaction

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Implement open_url()**
Create a context/page and navigate.

- [ ] **Step 2: Implement verify_text()**
Use `page.content()` or locators to check for text presence.

- [ ] **Step 3: Implement interaction (click/fill)**
Use Playwright locators to find and act on elements.

- [ ] **Step 4: Commit**
```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: implement real navigation and interaction in PlaywrightEngine"
```

---

### Task 7: Verification & Trace Support

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`
- Modify: `crates/binder-host-browser/src/lib.rs`

- [ ] **Step 1: Add Screenshot support**
Implement `capture_screenshot` calling `page.screenshot()`.

- [ ] **Step 2: Add Trace Recording**
Enable tracing in `BrowserContext` for R2+ actions.

- [ ] **Step 3: Final E2E test on local machine**
Run: `cargo test -p binder-host-browser` (with real playwright installed)
Expected: PASS (real browser actions executed)

- [ ] **Step 4: Commit**
```bash
git commit -m "feat: add screenshot and tracing support to Browser Agent"
```
