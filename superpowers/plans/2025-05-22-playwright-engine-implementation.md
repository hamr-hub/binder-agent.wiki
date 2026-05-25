# PlaywrightEngine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement real navigation and interaction in `PlaywrightEngine` using Playwright.

**Architecture:** Use `Mutex<Option<T>>` to store Playwright, Browser, Context, and Page. Implement `ensure_launched` for lazy initialization.

**Tech Stack:** Rust, Playwright Rust library, Tokio.

---

### Task 1: Update Struct and Imports

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Add imports and update struct**

```rust
use playwright::api::{Browser, BrowserContext, Page};

pub struct PlaywrightEngine {
    pub(crate) playwright: Mutex<Option<Playwright>>,
    pub(crate) browser: Mutex<Option<Browser>>,
    pub(crate) context: Mutex<Option<BrowserContext>>,
    pub(crate) page: Mutex<Option<Page>>,
}

impl PlaywrightEngine {
    pub fn new() -> Self {
        Self {
            playwright: Mutex::new(None),
            browser: Mutex::new(None),
            context: Mutex::new(None),
            page: Mutex::new(None),
        }
    }
}
```

- [ ] **Step 2: Run `cargo check` to verify types and imports**

- [ ] **Step 3: Commit**

### Task 2: Implement `ensure_launched` Helper

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Implement `ensure_launched`**

```rust
impl PlaywrightEngine {
    async fn ensure_launched(&self) -> Result<(), AdapterError> {
        let mut p_lock = self.playwright.lock().await;
        if p_lock.is_none() {
            let p = Playwright::initialize().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
            p.prepare().map_err(|e| AdapterError::Internal(e.to_string()))?;
            *p_lock = Some(p);
        }
        let p = p_lock.as_ref().unwrap();

        let mut b_lock = self.browser.lock().await;
        if b_lock.is_none() {
            let b = p.chromium().launcher().launch().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
            *b_lock = Some(b);
        }
        let b = b_lock.as_ref().unwrap();

        let mut c_lock = self.context.lock().await;
        if c_lock.is_none() {
            let c = b.context_builder().build().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
            *c_lock = Some(c);
        }
        let c = c_lock.as_ref().unwrap();

        let mut pg_lock = self.page.lock().await;
        if pg_lock.is_none() {
            let pg = c.new_page().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
            *pg_lock = Some(pg);
        }

        Ok(())
    }
}
```

- [ ] **Step 2: Update `launch` to call `ensure_launched`**

- [ ] **Step 3: Commit**

### Task 3: Implement Navigation and Interaction

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Implement `open_url`**
```rust
    async fn open_url(&self, url: &str) -> Result<(), AdapterError> {
        self.ensure_launched().await?;
        let page_lock = self.page.lock().await;
        let page = page_lock.as_ref().ok_or_else(|| AdapterError::Internal("Page not initialized".to_string()))?;
        page.goto_builder(url).goto().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        Ok(())
    }
```

- [ ] **Step 2: Implement `click_element` and `fill_field`**
```rust
    async fn click_element(&self, selector: &str) -> Result<(), AdapterError> {
        self.ensure_launched().await?;
        let page_lock = self.page.lock().await;
        let page = page_lock.as_ref().ok_or_else(|| AdapterError::Internal("Page not initialized".to_string()))?;
        page.click_builder(selector).click().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        Ok(())
    }

    async fn fill_field(&self, selector: &str, _value: &str) -> Result<(), AdapterError> {
        self.ensure_launched().await?;
        let page_lock = self.page.lock().await;
        let page = page_lock.as_ref().ok_or_else(|| AdapterError::Internal("Page not initialized".to_string()))?;
        page.fill_builder(selector, _value).fill().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        Ok(())
    }
```

- [ ] **Step 3: Implement `verify_text`**
```rust
    async fn verify_text(&self, text: &str) -> Result<bool, AdapterError> {
        self.ensure_launched().await?;
        let page_lock = self.page.lock().await;
        let page = page_lock.as_ref().ok_or_else(|| AdapterError::Internal("Page not initialized".to_string()))?;
        let content = page.content().await.map_err(|e| AdapterError::Internal(e.to_string()))?;
        Ok(content.contains(text))
    }
```

- [ ] **Step 4: Update `close` to clear all options**

- [ ] **Step 5: Commit**

### Task 4: Verification

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Update tests to verify behavior**
Add a test `test_playwright_engine_navigation` that calls `open_url` and `verify_text`.

- [ ] **Step 2: Run tests**

- [ ] **Step 3: Commit**
