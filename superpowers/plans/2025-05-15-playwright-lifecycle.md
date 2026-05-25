# Playwright Lifecycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Playwright initialization, launch, and close lifecycle in `PlaywrightEngine`.

**Architecture:** Use `tokio::sync::Mutex` to wrap an `Option<Playwright>` in `PlaywrightEngine`. The `launch` method will initialize and prepare Playwright if it hasn't been done yet. The `close` method will ensure resources are cleaned up by dropping the Playwright instance.

**Tech Stack:** Rust, `playwright-rust`, `tokio`.

---

### Task 1: Update PlaywrightEngine struct and constructor

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Write the failing test**

```rust
#[tokio::test]
async fn test_playwright_engine_initial_state() {
    let engine = PlaywrightEngine::new();
    let lock = engine.playwright.lock().await;
    assert!(lock.is_none());
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cargo test -p binder-host-browser`
Expected: FAIL (PlaywrightEngine has no `new` or `playwright` field)

- [ ] **Step 3: Update struct and implement `new`**

```rust
use playwright::Playwright;
use tokio::sync::Mutex;

pub struct PlaywrightEngine {
    pub(crate) playwright: Mutex<Option<Playwright>>,
}

impl PlaywrightEngine {
    pub fn new() -> Self {
        Self {
            playwright: Mutex::new(None),
        }
    }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cargo test -p binder-host-browser`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: add playwright field and new() to PlaywrightEngine"
```

### Task 2: Implement launch()

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Write the failing test**

```rust
#[tokio::test]
async fn test_playwright_engine_launch() {
    let engine = PlaywrightEngine::new();
    assert!(engine.launch().await.is_ok());
    let lock = engine.playwright.lock().await;
    assert!(lock.is_some());
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cargo test -p binder-host-browser`
Expected: FAIL (launch is currently a stub that doesn't set the field)

- [ ] **Step 3: Implement `launch`**

```rust
    async fn launch(&self) -> Result<(), AdapterError> {
        let mut lock = self.playwright.lock().await;
        if lock.is_none() {
            let p = Playwright::initialize().await
                .map_err(|e| AdapterError::Internal(e.to_string()))?;
            p.prepare().await
                .map_err(|e| AdapterError::Internal(e.to_string()))?;
            *lock = Some(p);
        }
        Ok(())
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cargo test -p binder-host-browser`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: implement launch() for PlaywrightEngine"
```

### Task 3: Implement close()

**Files:**
- Modify: `crates/binder-host-browser/src/playwright_engine.rs`

- [ ] **Step 1: Write the failing test**

```rust
#[tokio::test]
async fn test_playwright_engine_close() {
    let engine = PlaywrightEngine::new();
    engine.launch().await.unwrap();
    assert!(engine.close().await.is_ok());
    let lock = engine.playwright.lock().await;
    assert!(lock.is_none());
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cargo test -p binder-host-browser`
Expected: FAIL (close is currently a stub that doesn't reset the field)

- [ ] **Step 3: Implement `close`**

```rust
    async fn close(&self) -> Result<(), AdapterError> {
        let mut lock = self.playwright.lock().await;
        *lock = None;
        Ok(())
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cargo test -p binder-host-browser`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add crates/binder-host-browser/src/playwright_engine.rs
git commit -m "feat: implement close() for PlaywrightEngine"
```
