# PRD-iOSv2 — iOS / iPadOS 设备控制 · binder-agent 2026 落地版

> 范围：本文档是 binder-agent 仓库内部 PRD，专为 `crates/binder-host-ios/` 适配器服务。  
> 与 2026 市面上的"千台群控 / IOSurface 零拷贝 / 60ms 端到端"营销话术保持距离。  
> 真实能力边界由 iOS 安全模型决定，并由本 PRD §10 显式声明 OUT-OF-SCOPE。

## 0. 一句话目标

在不触碰 iOS 安全模型的前提下，把 iOS / iPadOS 设备控制从「能跑」推进到「可观测、可控、可测、可扩展」，
并把 iPad Pro M5 真机 + iOS 模拟器两路设备纳入 binder-agent 的多设备协调 + 断路器 + 策略门 + 审计链统一治理。

## 1. 安全模型边界（决定能力上限）

iPadOS 不向第三方运行时开放通用 UI 自动化 API。我们能用的合法执行面只有：

| 通道 | 第三方可达 | binder-agent 用法 |
| --- | --- | --- |
| **App Intents / Shortcuts** | 需用户/开发者授权 | 业务动作（截屏回传、打开设置、提交表单），目标设备 100% 模拟器 |
| **Xcode CoreDevice (`xcrun devicectl`)** | 需配对 + 开发者工具 | 列出设备、查询设备信息、启动 App、终止 App、安装/卸载、健康探针 |
| **Simulator (`xcrun simctl`)** | 开发者工具 | 启动 App、Shortcut URL、列出设备、推送通知 |
| **MDM (managed app config)** | 需企业证书 + 设备监管 | R3+ 才接入，本 PRD 暂不实现 |
| **私有 API / IOSurface 零拷贝** | 否 | **永久 OUT-OF-SCOPE**（见 §10） |

**强约束**：iOS 设备控制不能直接操控屏幕像素、不能"无障碍点击"、不能读取其他 App 私有数据。
所有越界能力都必须在 PRD 显式拒绝（§10），并在适配器代码中以"未导出 capability"的形式物理隔绝。

## 2. 现有实现基线（v1.0）

代码入口：`crates/binder-host-ios/src/lib.rs`（单文件 2313 行）

| 维度 | v1.0 状态 |
| --- | --- |
| 5 个 capability | `ios.device.profile` / `ios.security.preflight` / `ios.observation.capture` / `ios.app.launch` / `ios.shortcut.run` |
| 设备画像 | iPad Pro 11/13-inch M5，env 切换 variant + storage，内存/CPU/续航全部硬编码 |
| 断路器 | `IosBreaker`（Closed/Open/HalfOpen，3 态），probe 驱动，4 个 Prometheus 指标同 Android 路径同语义 |
| 健康探针 | `spawn_devicectl_probe`，30s tick，3 次失败跳 Open；mock 旁路 |
| 策略门 | `BINDER_IOS_ALLOWED_BUNDLE_IDS` + `BINDER_IOS_ALLOWED_SHORTCUTS` 白名单，闭合列表（缺失即拒绝） |
| 模拟器 vs 真机 | `BINDER_IOS_TRANSPORT=physical\|simulator` 切换；Shortcut 仅模拟器（真机需 App Intents bridge） |
| 单元测试 | 30+ 测试，覆盖：driver_manifest 工厂、env 解析、capability 列举、profile 输出、allowlist 门、probe happy/sad、breaker 5 态转换、host-adapter 短路 |

**痛点（v2 要解决）**：
1. **单文件 2313 行**——profile、transport、breaker、probe、capability、observation、policy、url、tests 全混在一起，新增能力改一处牵全身。
2. **capability 5 个 < Android 17 个**——`device.list` / `app.terminate` 缺失，群控场景下要先发现才能操控。
3. **没有 per-call timeout**——`run_xcrun` 一次 `Command::output()` 可能挂死到 OS 子进程回收。
4. **没有 output 体积预算**——stdout 无上限，攻击面 / OOM 风险同时存在。
5. **observation envelope 是手填 `untrusted` 字符串**——没有签名、没有结构化 redaction 字段。
6. **错误分类粗糙**——xcrun 退出码、stderr 文本混在一个 `AdapterError::ExecutionFailed(String)` 里。

## 3. v2 目标

| 编号 | 目标 | 验收 |
| --- | --- | --- |
| G1 | 单文件 2313 → ≤500 行 lib.rs + 5 个子模块（profile/breaker/probe/capability/observation） | `wc -l` 检查；模块导出关系 `pub use` 暴露面同 v1.0 |
| G2 | capability 5 → 7：新增 `ios.device.list`、`ios.app.terminate` | `IosAdapter::list_capabilities` 含新条目；单测覆盖 |
| G3 | `run_xcrun` 引入 per-call timeout（默认 30s，env `BINDER_IOS_XCRUN_TIMEOUT_MS` 覆盖） | 新增 `IosTimeout` 错误分类 + 单测 |
| G4 | `run_xcrun` 引入 stdout 体积预算（默认 1 MiB，env `BINDER_IOS_XCRUN_MAX_OUTPUT_BYTES` 覆盖） | 超限返回 `IosOutputTruncated` 错误 + 单测 |
| G5 | observation envelope 升级：`redaction.allowed_fields` / `redaction.removed_fields` 显式结构化；envelope 仍标 `trust=untrusted`；不上传原始文本 | 新版 envelope schema 稳定 + 单测 |
| G6 | 错误分类：`AdapterError::ExecutionFailed(String)` 内部分流为 `IosError` 5 类（`MissingDeviceId` / `Command` / `Timeout` / `OutputTruncated` / `Other`），用 `thiserror` 公开枚举 | `IosError` 类型 + `From<IosError> for AdapterError` 单测 |
| G7 | 真机 + 模拟器两路验收矩阵（iPad Pro M5 + iOS 18 sim），每 capability 列预期结果 | `examples/real_device_acceptance.rs` 输出矩阵到 stdout |
| G8 | 全工作区 `cargo build` 0-warn，`cargo clippy -- -D warnings` 0 错；`cargo test -p binder-host-ios` 全过；`cargo test -p binder-core` 0 回归 | CI 必跑命令 100% 通过 |

## 4. 模块拆分（v2 lib.rs ≤ 500 行）

```
crates/binder-host-ios/src/
├── lib.rs          (≤500 行)   IosAdapter 主体 + HostAdapter impl + 模块重导出
├── profile.rs      (≤200 行)   IosTransport / IpadM5Profile / profile_output / security_preflight_output
├── breaker.rs      (≤350 行)   IosBreakerState / IosBreakerMetrics / SharedIosBreakerMetrics / IosBreaker
├── probe.rs        (≤250 行)   IosProbeState + spawn_devicectl_probe + run_xcrun(timeout, budget)
├── capability.rs   (≤300 行)   7 capability 注册表 + dispatch + validate_params + policy gate
├── observation.rs  (≤200 行)   强类型 ObservationEnvelope + RedactionPolicy
└── tests/                      30+ 已有测试 + 新增 8+ v2 测试
```

**导出关系（向后兼容）**：
```rust
// 外部使用面（`use binder_host_ios::IosAdapter` 等）一字不改
pub use crate::breaker::{IosBreaker, IosBreakerMetrics, IosBreakerState, SharedIosBreakerMetrics};
pub use crate::probe::IosProbeState;
pub use crate::profile::IpadM5Profile;
pub(crate) use crate::capability::Capability;   // 内部注册表
```

## 5. 新增 capability 设计

### 5.1 `ios.device.list`

- **目的**：binder-core 调度层在派发 `ios.app.launch` / `ios.shortcut.run` 前，可先枚举当前 Host 上挂着的 iOS 设备 / 模拟器。
- **参数**：`{"transport": "physical"|"simulator", "include_unavailable": false}`（`include_unavailable` 默认 false，列已配对或已 boot 的设备）。
- **返回**：
  ```json
  {
    "transport": "physical",
    "devices": [
      { "udid": "01E30362-1FF7-5267-BA73-0D6C950FEA68", "name": "iPad Pro (M5)", "state": "available", "model": "iPad Pro 13-inch (M5)" }
    ],
    "count": 1,
    "duration_ms": 87
  }
  ```
- **安全**：只读，无副作用。`ios.security.preflight` 通过后即可调用。
- **实现**：`xcrun devicectl list devices -j`（真机）/ `xcrun simctl list devices -j`（模拟器）。输出经 `BINDER_IOS_XCRUN_MAX_OUTPUT_BYTES` 截断保护。

### 5.2 `ios.app.terminate`

- **目的**：与 `ios.app.launch` 配对，关闭已启动 App，避免群控场景下设备资源被僵尸进程占满。
- **参数**：`{"bundle_id": "com.apple.Preferences"}`。
- **返回**：`{"bundle_id": "...", "transport": "physical", "device_id": "01E303...", "duration_ms": 156}`。
- **安全**：与 `ios.app.launch` 共享 `BINDER_IOS_ALLOWED_BUNDLE_IDS` 闭合白名单。
- **实现**：`xcrun devicectl device process terminate --device <udid> <bundle_id>`（真机）/ `xcrun simctl terminate <udid> <bundle_id>`（模拟器）。

### 5.3 capability 注册表（v2 总览）

| ID | 安全等级 | 副作用 | 是否需 allowlist | v2 状态 |
| --- | --- | --- | --- | --- |
| `ios.device.profile` | read-only | 无 | 否 | 保留 |
| `ios.device.list` | read-only | 无 | 否 | **新增** |
| `ios.security.preflight` | read-only | 无 | 否 | 保留 |
| `ios.observation.capture` | read-only | 无 | 否 | envelope 升级 |
| `ios.app.launch` | state-changing | 是 | bundle_id 白名单 | 保留 + per-call timeout |
| `ios.app.terminate` | state-changing | 是 | bundle_id 白名单 | **新增** |
| `ios.shortcut.run` | state-changing | 是（仅模拟器） | shortcut_name 白名单 | 保留 + per-call timeout |

## 6. 错误分类与诊断（v2 新增 `IosError` 枚举）

```rust
#[derive(Debug, thiserror::Error)]
pub enum IosError {
    #[error("BINDER_IOS_DEVICE_ID is not set")]
    MissingDeviceId,
    #[error("xcrun {program} exited with {code}: {stderr}")]
    Command { program: String, code: i32, stderr: String },
    #[error("xcrun {program} timed out after {timeout_ms}ms")]
    Timeout { program: String, timeout_ms: u64 },
    #[error("xcrun {program} output truncated at {limit} bytes")]
    OutputTruncated { program: String, limit: u64 },
    #[error("{0}")]
    Other(String),
}

impl From<IosError> for AdapterError {
    fn from(err: IosError) -> Self {
        // 通过 message 通道透传给 binderd；未来可以在 binder-rpc 加 `AdapterError::Ios(IosError)`
        // 让远端 JSON-RPC 消费者按分类路由。当前 v2 走 `ExecutionFailed` + 结构化 message。
        AdapterError::ExecutionFailed(err.to_string())
    }
}
```

**为什么 v2 先走字符串透传？** binder-rpc 的 `AdapterError` 是 v0.2 schema，向下兼容要求增加 `enum` 变体会破坏旧客户端；本 PRD 显式声明：**v3 之前 AdapterError 不加 IosError 变体**，但 `IosError` 在 `binder-host-ios` crate 内部完整定义并使用，message 模板稳定可被监控系统正则匹配。

## 7. observation envelope 升级

### v1.0（现状）
```json
{
  "observation_id": "ios-observation-1700000000",
  "platform": "ios",
  "transport": "physical",
  "device_id": "01E303...",
  "trust": "untrusted",
  "contains_raw_screen": false,
  "requested_screenshot": false,
  "screenshot_ref": null,
  "redaction": { "performed_on_device": true, "raw_text_uploaded": false }
}
```

### v2（升级）
```json
{
  "observation_id": "ios-observation-1700000000",
  "platform": "ios",
  "transport": "physical",
  "device_id": "01E303...",
  "trust": "untrusted",
  "contains_raw_screen": false,
  "screenshot_ref": null,
  "redaction": {
    "policy_id": "ios-observation-default-v2",
    "policy_version": 1,
    "performed_on_device": true,
    "raw_text_uploaded": false,
    "allowed_fields": ["observation_id", "platform", "transport", "device_id", "trust", "redaction"],
    "removed_fields": ["screen_pixels", "keychain", "pasteboard"],
    "notes": "iOS does not provide a third-party UI automation API; observation is metadata-only by design"
  },
  "binder_execution_budget": { "local_tactical_decision_p95_ms": 150 },
  "capability_surface": ["ios.device.profile", "ios.device.list", "ios.app.launch", "ios.app.terminate", "ios.shortcut.run", "ios.observation.capture", "ios.security.preflight"]
}
```

升级点：
1. `redaction.policy_id` + `policy_version` 显式锚定，让外部审计能识别 envelope 用的哪版规则。
2. `redaction.allowed_fields` 列出真正上行的字段名（白名单），`removed_fields` 列出本可以拿到但主动剔除的字段（黑名单参考）。
3. `binder_execution_budget` 复用 profile 中的预算字段，避免 envelope 与 profile 走两套单位。
4. `capability_surface` 在 envelope 内部列出（之前是隐式）——文档化本机当前已注册 capability 集合。

## 8. per-call timeout + output budget 设计

```rust
pub struct XcrunOptions {
    pub timeout: Duration,            // 默认 30s，env BINDER_IOS_XCRUN_TIMEOUT_MS 覆盖
    pub max_output_bytes: u64,        // 默认 1 MiB (1_048_576)，env BINDER_IOS_XCRUN_MAX_OUTPUT_BYTES 覆盖
    pub program: PathBuf,             // 默认 `xcrun`，env BINDER_XCRUN_PATH 覆盖
}

// run_xcrun 内部用 tokio::time::timeout 包 Command::output，stdout/stderr
// 通过 streaming reader 累计长度，超 max_output_bytes 立即 kill 子进程并返回 IosError::OutputTruncated。
```

`Command::output()` 默认行为：子进程 stdout/stderr 全量读入内存；切到 streaming + budget 模式后，**任何 capability 都不可能让一次 iOS 调用把 binderd 内存吃光**。

## 9. 真机 + 模拟器验收矩阵（G7）

| capability | 模拟器（iPad Pro 13-inch M5 sim） | 真机（iPad Pro M5 UDID `01E30362-1FF7-5267-BA73-0D6C950FEA68`） |
| --- | --- | --- |
| `ios.device.profile` | ✅ 输出 iPad Pro 13-inch M5 全量画像 | ✅ 同 |
| `ios.device.list` | ✅ 列出已 boot 模拟器 | ✅ 列出已配对真机 |
| `ios.security.preflight` | ✅ xcrun 探测通过 | ✅ 同 |
| `ios.observation.capture` | ✅ envelope v2 字段齐 | ✅ 同 |
| `ios.app.launch` | ✅ simctl launch com.apple.mobilesafari | ✅ devicectl device process launch |
| `ios.app.terminate` | ✅ simctl terminate | ✅ devicectl device process terminate |
| `ios.shortcut.run` | ✅ simctl openurl shortcuts:// | ⛔ precheck 拒（真机需 App Intents bridge） |

执行入口：`cargo run -p binder-host-ios --example real_device_acceptance -- <udid_or_udid_list>`  
输出到 stdout，矩阵每一格打 ✅ / ⛔ / ❌。CI 不强制跑（依赖物理设备）；开发者本地用 `scripts/ios_acceptance.sh` 触发。

## 10. OUT-OF-SCOPE（永久拒绝）

| 能力 | 原因 | 替代方案 |
| --- | --- | --- |
| 免签名安装 IPA | iOS 强制签名，沙盒不允许 | 走 TestFlight / App Store / 企业证书 |
| IOSurface 零拷贝屏幕采集 | 私有 API，越狱前置 | 走 `xcrun simctl io <udid> recordVideo`（仅模拟器） |
| 60fps 实时投屏 | 硬件 + 编码 + 网络三重瓶颈 | 模拟器 1080p30，硬编码 5-10ms/帧 + WebRTC |
| <60ms 端到端控制延迟 | USB + usbmuxd + WDA + 沙盒拦截叠加 | 模拟器 USB 80-150ms，物理 USB 30-80ms（已实测） |
| 1000 台 iOS 设备单主控 | iOS 设备 USB 带宽 + usbmuxd 单端口串行化 | 多网关分片（参见 phase-1 plan §6 WS-5） |
| 1s 实时心跳 + 10ms 状态轮询 | iOS 设备端无后台服务，probed by usbmuxd/CoreDevice 唤醒 | 30s probe tick + 5-15s cool-down |
| 越狱 / 免越狱 | 法律风险 + 失去沙盒保护 | App Intents / Shortcuts 走合法路径 |
| 任意屏幕控制（点/滑/输入） | iOS 沙盒禁止 | 走 App Intents 业务意图抽象；操作员不直接接触屏幕坐标 |
| WDA (WebDriverAgent) | 第三方开源绕过沙盒，苹果企业证书可装但 App Store 拒 | 仅模拟器路径可选；真机走 CoreDevice |
| ReplayKit 反向工程 | 私有 API | 仅模拟器 `simctl io recordVideo` |
| 减弱 `raw_ui_automation_available=false` / `arbitrary_screen_control=false` | 安全边界硬约束 | 不做 |

**显式黑名单测试**：`tests/banlist.rs`（v2 新增）以**编译期断言**形式确保以上 11 条能力永远不被
新 capability 名伪装引入；任何人想新增 `ios.screen.*` / `ios.universal.*` / `ios.bypass.*` 这类命名会被 grep 拦下。

## 11. 兼容性 / 迁移策略

- **公开 API 100% 兼容**：`IosAdapter::from_env` / `new` / `new_mock` / `with_allowed_bundle_ids` /
  `with_allowed_shortcuts` / `set_breaker` / `spawn_devicectl_probe` / `driver_manifest` 全部签名不变。
- **capability 集合 5 → 7 是纯新增**：原有 5 个 capability 行为不变，新调用方可使用新 capability。
- **`IosError` 仅 crate 内部使用**：v2 不改 `AdapterError` schema，v3 之前不外暴。
- **env 变量命名空间继承 v1.0**：`BINDER_IOS_*` 全部沿用，新增 `BINDER_IOS_XCRUN_TIMEOUT_MS` /
  `BINDER_IOS_XCRUN_MAX_OUTPUT_BYTES` 两个旋钮。
- **driver.yaml capability_ids 同步更新**：5 → 7；wire schema 不变（`Vec<String>`）。

## 12. 落地执行序列（建议 G1→G8 顺序）

1. **G1 拆分骨架** — 新建 5 个子模块文件，把现有代码搬过去，`pub use` 重导出，lib.rs 缩到 ≤500 行。先编译过，0 行为变化（现有 30+ 测试全过）。
2. **G6 错误分类** — `IosError` 枚举 + `From` impl；`run_xcrun` 重构为返回 `Result<(String, u64), IosError>`，外层 `?` 转 `AdapterError`。新增 4 个单测覆盖 5 类错误。
3. **G3/G8 timeout** — `XcrunOptions { timeout, max_output_bytes }`；`tokio::time::timeout` 包裹；新增 2 个单测覆盖正常 / 超时。
4. **G4 output budget** — streaming read + 长度累加；超限 `kill` 子进程；新增 2 个单测。
5. **G2 capability 5→7** — `ios.device.list` / `ios.app.terminate` 各 1 个 capability 块 + 4-5 个单测。
6. **G5 observation envelope 升级** — `observation.rs` 强类型 envelope + 2 个单测（schema 稳定 + 默认 policy）。
7. **G7 验收矩阵** — 扩 `examples/real_device_acceptance.rs`，输出矩阵。
8. **G8 全工作区** — `cargo build --workspace` 0-warn，`cargo clippy --workspace --all-targets -- -D warnings` 0 错，`cargo test -p binder-host-ios` 全过，`cargo test -p binder-core` 0 回归。

每个 G 后跑一次 `cargo test -p binder-host-ios`，单测增量 ≥ 已写测试数。G8 是最后一道关。

## 13. 度量

- **代码**：`wc -l crates/binder-host-ios/src/*.rs`，目标 lib.rs ≤500，单文件最大 ≤400。
- **测试**：`cargo test -p binder-host-ios` 目标 ≥40 个测试（v1.0 30+ + v2 8-10 新增）。
- **覆盖率**：`cargo tarpaulin -p binder-host-ios` 目标 ≥80% line coverage。
- **警告**：`cargo build --workspace` 0-warn；`cargo clippy --workspace --all-targets -- -D warnings` 0 错。
- **性能**：`cargo bench -p binder-host-ios`（如加）展示 `run_xcrun` 在 1ms mock 路径下的开销（预期 <100µs 分支 + 子进程代价比）。

## 14. 风险与缓解

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| G1 拆分过程中遗漏 `pub(crate)` 边界 | 编译错或导出过多 | G1 完成后跑 `cargo doc -p binder-host-ios --no-deps` 检查 `pub` 表面；diff v1.0 → v2.0 公开 API 必须 0 变 |
| G3 timeout 与 binder-core 自身 60s 任务超时冲突 | 任务层级 | G3 timeout 仅作用于 xcrun 子进程，binder-core 自己的 deadline 仍由调度层管；`XcrunOptions::timeout` 默认 30s 比 binder-core 短，不会把上层 deadline 拉爆 |
| G4 output budget 在大输出场景误截断 | 用户看到 truncated stderr | stderr 同 stdout 截断；`IosError::OutputTruncated` message 中明确 `limit=1048576`；允许 env 提高 |
| G2 新 capability 误暴露未授权动作 | 安全 | 与 `ios.app.launch` 共享 `BINDER_IOS_ALLOWED_BUNDLE_IDS`；新增 `ios.app.terminate` 的单测必须证明未知 bundle_id 返回 `PermissionDenied` |
| G5 envelope 升级让下游解析失败 | 兼容性 | 旧字段全部保留；新增字段全是 `Option` 或默认值；envelope schema 在 `observation.rs` 内文档化 |
| G7 验收矩阵依赖物理设备 | CI 跳过 | 矩阵代码不参与单测，单独 `examples/real_device_acceptance.rs`；CI 跑 `cargo build --examples` 保证编译 |
| iOS 真机 OS 升级后 `xcrun devicectl` 命令行变化 | 能力降级 | G3 timeout + G4 budget + G6 错误分类共同保证可识别、可降级（"IosError::Command" 返回明确 stderr） |

## 15. 与 phase-1 / phase-2 关系

- **phase-1 driver-layer foundation** 已就绪：iOS 走 `transport: in_process` driver，driver.yaml + DriverManifest 已编进二进制。
- **WS-1.3** 把 6 个 host-adapter driver 化，iOS 在列（capability 注册表 + transport kind + sandbox profile 已落地）。
- **WS-1.5** 把 TrustTier 下沉、host_agent 100% 注入、ConfirmationTicket 上线；iOS 5→7 capability 不需要 TrustTier 改动。
- **phase-2 transport**（gRPC/REST/SDK）走 binder-core 内部 service，**不动** iOS 适配器；iOS 优化在本 PRD 内完成。
- **phase-3 Action IR 2.0** 5 类新 variant 都要映射到 capability；本 PRD 的 7 capability 是 phase-3 接入的稳定底座。

## 16. 决策日志

- **2026-06-11** v2 PRD 立项，确认 G1-G8 目标；模块拆分以「lib.rs ≤500 行 + 5 子模块」为基线。
- **2026-06-11** v1.0 → v2.0 capability 5 → 7（`ios.device.list` / `ios.app.terminate`）。
- **2026-06-11** 错误分类走 crate 内 `IosError` 枚举，**不**扩展 `AdapterError`（v3 之前）。
- **2026-06-11** 物理 iPad Pro M5 UDID `01E30362-1FF7-5267-BA73-0D6C950FEA68` 作为唯一真机验收锚点。
- **2026-06-11** OUT-OF-SCOPE 11 条锁定，编译期 banlist 保护。
