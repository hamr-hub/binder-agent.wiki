# PlaywrightEngine Implementation Design

## Goal
Implement real navigation and interaction in `PlaywrightEngine` using the Playwright Rust library.

## Architecture
- `PlaywrightEngine` will hold `Playwright`, `Browser`, `BrowserContext`, and `Page` instances, each wrapped in a `Mutex<Option<T>>`.
- A helper method `ensure_launched()` will ensure that all these components are initialized before any interaction.
- Interaction methods (`open_url`, `click_element`, `fill_field`, `verify_text`) will use the `Page` instance.

## Component Details

### `PlaywrightEngine` Struct
```rust
pub struct PlaywrightEngine {
    pub(crate) playwright: Mutex<Option<Playwright>>,
    pub(crate) browser: Mutex<Option<Browser>>,
    pub(crate) context: Mutex<Option<BrowserContext>>,
    pub(crate) page: Mutex<Option<Page>>,
}
```

### `ensure_launched` Method
- Lock all mutexes.
- If `playwright` is `None`, initialize it.
- If `browser` is `None`, launch it.
- If `context` is `None`, create it.
- If `page` is `None`, create it.

### `open_url` Method
- Call `ensure_launched`.
- Call `page.goto_builder(url).goto().await`.

### `click_element` Method
- Call `ensure_launched`.
- Call `page.click_builder(selector).click().await`.

### `fill_field` Method
- Call `ensure_launched`.
- Call `page.fill_builder(selector, value).fill().await`.

### `verify_text` Method
- Call `ensure_launched`.
- Call `page.content().await`.
- Check if content contains the target text.

## Testing Strategy
- Use existing unit tests in `playwright_engine.rs`.
- Add a test that navigates to a known URL (e.g., `https://example.com`) and verifies text.
- Since we are in a restricted environment, we will continue to gracefully skip assertions if the browser fails to launch.
