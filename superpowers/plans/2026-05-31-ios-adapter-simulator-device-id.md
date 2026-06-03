# iOS Adapter Simulator device_id 收紧 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 当 `BINDER_IOS_TRANSPORT=simulator` 时，`ios.app.launch` 与 `ios.shortcut.run` 必须显式提供 `BINDER_IOS_DEVICE_ID`，不再默认使用 `"booted"`。

**Architecture:** 在 iOS adapter 内统一收紧 device_id 的前置条件与命令拼装路径，并补充单测覆盖“缺失 device_id 时 precheck/execute 均失败”的行为。

**Tech Stack:** Rust 2021, tokio, binder-rpc, serde_json

---

## 文件结构与改动面

**Modify**
- `crates/binder-host-ios/src/lib.rs`
- `config/ipad-m5.example.toml`

**Create**
- （不新增文件；测试直接放在 `crates/binder-host-ios/src/lib.rs` 的 `#[cfg(test)]` 模块内，便于访问私有字段与私有 helper）

---

### Task 1: 收紧 precheck（Simulator 也要求 device_id）

**Files:**
- Modify: `crates/binder-host-ios/src/lib.rs`

- [ ] **Step 1: 写一个会失败的单测（precheck）**

在 `crates/binder-host-ios/src/lib.rs` 末尾新增 `#[cfg(test)] mod tests`，添加如下测试骨架：

```rust
#[tokio::test]
async fn simulator_missing_device_id_precheck_fails_for_launch_and_shortcut() {
    let adapter = IosAdapter {
        device_id: None,
        transport: IosTransport::Simulator,
        mock: true,
        profile: IpadM5Profile::ipad_pro_13(1024),
        allowed_bundle_ids: DEFAULT_ALLOWED_BUNDLE_IDS.iter().map(|v| v.to_string()).collect(),
        allowed_shortcuts: vec!["Test Shortcut".to_string()],
    };

    let launch = adapter
        .precheck("ios.app.launch", &serde_json::json!({"bundle_id":"com.apple.Preferences"}))
        .await
        .unwrap();
    assert!(!launch.ok);
    assert!(launch
        .reason
        .unwrap_or_default()
        .contains("BINDER_IOS_DEVICE_ID"));

    let shortcut = adapter
        .precheck(
            "ios.shortcut.run",
            &serde_json::json!({"shortcut_name":"Test Shortcut"}),
        )
        .await
        .unwrap();
    assert!(!shortcut.ok);
    assert!(shortcut
        .reason
        .unwrap_or_default()
        .contains("BINDER_IOS_DEVICE_ID"));
}
```

- [ ] **Step 2: 运行单测确认失败**

Run:

```bash
cargo test -p binder-host-ios --locked simulator_missing_device_id_precheck_fails_for_launch_and_shortcut -- --nocapture
```

Expected: FAIL（当前实现会对 simulator 允许 device_id 缺失）

- [ ] **Step 3: 修改 `precheck()` 实现使测试通过**

在 `precheck()` 对 `ios.app.launch` 与 `ios.shortcut.run` 的分支中加入 simulator 逻辑，与 physical 对齐：

实现要点：
- 条件改为：`if self.device_id.is_none() { ... }`，但只对 launch / shortcut 生效（不影响 profile / preflight / observation）
- `reason` 文案明确 transport：
  - `"BINDER_IOS_DEVICE_ID is required for simulator launch"`
  - `"BINDER_IOS_DEVICE_ID is required for simulator Shortcut execution"`

- [ ] **Step 4: 运行单测确认通过**

Run:

```bash
cargo test -p binder-host-ios --locked simulator_missing_device_id_precheck_fails_for_launch_and_shortcut -- --nocapture
```

Expected: PASS

- [ ] **Step 5: 本地提交（可选，需要人工确认）**

```bash
git add crates/binder-host-ios/src/lib.rs
git commit -m "fix(ios): require device id for simulator precheck"
```

---

### Task 2: 移除 `"booted"` 默认值（命令拼装必须用显式 device_id）

**Files:**
- Modify: `crates/binder-host-ios/src/lib.rs`

- [ ] **Step 1: 添加会失败的单测（execute 报错路径）**

目标：当 simulator 且 device_id 缺失时，`execute()` 应该返回 `AdapterError::PreconditionFailed`，而不是继续下发到 `xcrun`。

```rust
#[tokio::test]
async fn simulator_missing_device_id_execute_fails_fast() {
    let adapter = IosAdapter {
        device_id: None,
        transport: IosTransport::Simulator,
        mock: true,
        profile: IpadM5Profile::ipad_pro_13(1024),
        allowed_bundle_ids: DEFAULT_ALLOWED_BUNDLE_IDS.iter().map(|v| v.to_string()).collect(),
        allowed_shortcuts: vec!["Test Shortcut".to_string()],
    };

    let err = adapter
        .execute("ios.app.launch", &serde_json::json!({"bundle_id":"com.apple.Preferences"}))
        .await
        .unwrap_err();

    match err {
        binder_rpc::AdapterError::PreconditionFailed(msg) => {
            assert!(msg.contains("BINDER_IOS_DEVICE_ID"));
        }
        other => panic!("unexpected error: {other:?}"),
    }
}
```

- [ ] **Step 2: 运行单测确认失败**

Run:

```bash
cargo test -p binder-host-ios --locked simulator_missing_device_id_execute_fails_fast -- --nocapture
```

Expected: FAIL（当前 execute 只调用 precheck，不会根据 precheck.ok 终止）

- [ ] **Step 3: 在 `execute()` 中对 precheck.ok 做强制 gate**

在 `ios.app.launch` / `ios.shortcut.run` 的 execute 分支中，将：

```rust
self.precheck(capability_id, params).await?;
```

替换为：

```rust
let precheck = self.precheck(capability_id, params).await?;
if !precheck.ok {
    return Err(AdapterError::PreconditionFailed(
        precheck.reason.unwrap_or_else(|| "precheck failed".into()),
    ));
}
```

- [ ] **Step 4: 移除 `launch_args()` / `shortcut_args()` 的 `"booted"` 默认值**

将：
- `self.device_id.clone().unwrap_or_else(|| "booted".into())`

改为依赖一个新的 helper（建议与 `physical_device_id()` 同风格）：

```rust
fn simulator_device_id(&self) -> Result<&str, AdapterError> {
    self.device_id.as_deref().ok_or_else(|| {
        AdapterError::PreconditionFailed(
            "BINDER_IOS_DEVICE_ID is required for simulator execution".into(),
        )
    })
}
```

并在 `launch_args` / `shortcut_args` 的 simulator 分支使用 `self.simulator_device_id()?`。

- [ ] **Step 5: 运行单测确认通过**

Run:

```bash
cargo test -p binder-host-ios --locked simulator_missing_device_id_execute_fails_fast -- --nocapture
```

Expected: PASS

- [ ] **Step 6: 运行 crate 全量测试**

Run:

```bash
cargo test -p binder-host-ios --locked
```

Expected: PASS

- [ ] **Step 7: 本地提交（可选，需要人工确认）**

```bash
git add crates/binder-host-ios/src/lib.rs
git commit -m "fix(ios): remove implicit booted device default"
```

---

### Task 3: 更新配置样例，明确 simulator 也必须配置 device_id

**Files:**
- Modify: `config/ipad-m5.example.toml`

- [ ] **Step 1: 修改样例文案**

将：

```toml
# Required for physical devices.
device_id = "00000000-0000000000000000"
```

改为表达 physical 与 simulator 均必填（但保持不引入新的配置逻辑）：

```toml
# Required for physical and simulator targets.
# For simulator, use the Simulator UDID (Xcode > Devices and Simulators).
device_id = "00000000-0000000000000000"
```

- [ ] **Step 2: 运行格式检查与基础测试**

Run:

```bash
cargo fmt --all -- --check
cargo test -p binder-host-ios --locked
```

Expected: PASS

- [ ] **Step 3: 本地提交（可选，需要人工确认）**

```bash
git add config/ipad-m5.example.toml
git commit -m "docs(ios): require device id for simulator in example config"
```

---

## 计划自检（Self-Review）

- 覆盖性：本计划实现了“Simulator 必须显式 device_id”和“移除 booted 默认值”两条核心要求，并通过 precheck/execute 两层收敛。
- 无占位符：计划内所有步骤给出具体文件路径、具体代码骨架与具体命令。

## 执行交接

计划已写入 `docs/superpowers/plans/2026-05-31-ios-adapter-simulator-device-id.md`。两种执行方式：

1. **Subagent-Driven（推荐）**：我按 Task 拆分派发子代理逐个实现并在每个任务后 review
2. **Inline Execution**：我在当前会话按任务逐步实现，并在关键节点停下来让你 review

选哪种？

