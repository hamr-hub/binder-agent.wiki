# Capabilities — 能力规范

> Version: v1.1 · 2026-05-17 · 与 Tech-Solution v3.1 §3.2 / §11.1 对齐

---

## 1. Capability 是什么

`Capability` 是 AI Intent Binder 中**唯一的可执行单元**。LLM 永远不直接执行 shell / API，而是输出 `intent.intent_type = capability_id`，由 Core 路由到对应平台 Adapter 的方法。

每个 Capability 是 `capabilities/<platform>/<id>.yaml` 文件 + 对应 Adapter 实现 + Verifier + Rollback + 单测 + Mock 响应（"六件套"）。

---

## 2. YAML 字段规范

```yaml
id: android.app.launch                   # 必填，全局唯一，平台.领域.动作
version: 1                               # 必填，YAML 结构版本，破坏式变更 → 新建 id v2
description: "启动指定的 Android 应用程序"     # 必填
risk_level: low                          # 必填，read_only|low|medium|high|critical → R0..R4
reversible: true                         # 必填
requires_confirmation: false             # 必填
input_schema:                            # 必填，完整 JSON Schema
  type: object
  required: [package_name]
  additionalProperties: false
  properties:
    package_name: { type: string, pattern: "^[a-zA-Z][a-zA-Z0-9_.]*$" }
supported_platforms:                     # 必填
  - { os: android, arch: [arm64, arm, x86_64, x86] }
bindings:                                # 必填，每个支持平台一个绑定
  android:
    adapter: binder-host-android
    method: app.launch
    verifier: app.is_running
    rollback: app.force_stop
success_criteria:                        # 必填，Verifier 用
  - { field: launched, equals_value: true }
rollback:                                # 选填，reversible=true 时建议
  strategy: restore_previous_value       # 见 §4
  ttl_seconds: 86400
side_effects:                            # 选填，UI 提示用
  description_zh: "启动应用"
  description_en: "Launch app"
  affects: [foreground_app]
rate_limit:                              # 选填
  per_minute: 10
```

### 2.1 字段说明

| 字段 | 必填 | 说明 |
| :--- | :- | :--- |
| `id` | ✅ | 命名规范：`<platform>.<domain>.<action>`；保留前缀：`binder.*`（系统能力）、`system.*`（跨平台只读）|
| `risk_level` | ✅ | 不依赖 LLM 给出的 `risk_hint`，以本字段为权威 |
| `reversible` | ✅ | `false` → Policy 强制提升风险等级至 ≥ R3 |
| `requires_confirmation` | ✅ | `true` → 即使风险低也强制确认 |
| `input_schema` | ✅ | `additionalProperties: false` 强约束；建议 `pattern` / `minLength` / `maxLength` |
| `bindings` | ✅ | 每个平台映射到 Adapter 方法 |
| `success_criteria` | ✅ | Verifier 在 `verify` 阶段比对 `ExecuteResult.output[field]` |
| `rollback.strategy` | 视 reversible | 见 §4 策略表 |
| `rate_limit` | 选填 | Adapter 层强制；超出返回 `rate_limited` |

---

## 3. 风险等级（R0–R4）

| 等级 | 名称 | 例子 | Policy 默认行为 |
| :--- | :--- | :--- | :--- |
| R0 | read_only | `device.info`, `ui_dump` | 自动放行 |
| R1 | low | `app.launch`, `device.wake`, `screen.screenshot`, `screen.pull_screenshot` | 自动放行或轻提示 |
| R2 | medium | `screen.click`, `input.text`, `intent.start (白名单 scheme)` | 首次需要确认；session 内复用 |
| R3 | high | `app.force_stop`（录制/直播中）, `device.set_brightness=0` | 每次显式确认 |
| R4 | critical | `data.wipe`, `permission.grant`, `external_message.send_bulk` | 双因素 + 显式输入确认串 + 速率限制 |

### 3.1 风险升级规则

- `reversible=false` → 风险至少 R3。
- 同一 session 内连续 5 次 R3 → 升级为 R4 强制确认（防止"温水煮青蛙"）。
- LLM `confidence < 0.7` 且风险 ≥ R2 → 升级一级。

---

## 4. Rollback 策略

| Strategy | 含义 | 适用 Capability 例 |
| :--- | :--- | :--- |
| `restore_previous_value` | 通过 Snapshot 中的旧值恢复 | `set_brightness`, `set_volume` |
| `inverse_action` | 执行反向动作 | `app.launch` ↔ `app.force_stop` |
| `noop` | 无副作用，无需回滚 | 只读类 |
| `compensating_intent` | 触发补偿 Intent | 复杂多步 |
| `manual` | 不可自动回滚，提示人工 | `data.wipe`（应禁止使用） |

---

## 5. 新增 Capability 工作流（Checklist）

1. ✅ 在 `capabilities/<platform>/<id>.yaml` 写定义；`scripts/validate_capabilities.sh` 必须通过。
2. ✅ 在对应 Adapter 实现 `bindings.<platform>.method`。
3. ✅ 实现 / 引用 `verifier`；写 `success_criteria`。
4. ✅ 实现 / 引用 `rollback`（如 reversible）。
5. ✅ 添加单测（`crates/binder-host-<platform>/src/.../tests`）+ Mock 响应。
6. ✅ 把 `id` 写入 `schemas/intent.schema.json` 的 `intent_type.enum`。
7. ✅ `tests/adapter_contract/` 添加契约用例。
8. ✅ 更新：`docs/PRD.md` §3.1、Release Note。
9. ✅ 如风险 ≥ R3，附 `tests/policy/` 策略测试。
10. ✅ 如有外部副作用（网络 / 文件），附 `tests/adversarial/` 注入测例。

---

## 6. 当前 Capability 概览（Phase 1）

### Android（17）

| ID | 风险 | 可逆 |
| :--- | :- | :- |
| `android.device.info` | R0 | ✅ |
| `android.device.battery` | R0 | ✅ |
| `android.device.network` | R0 | ✅ |
| `android.screen.screenshot` | R0 | ✅ |
| `android.screen.ui_dump` | R0 | ✅ |
| `android.screen.click` | R1 | ✅(noop) |
| `android.screen.swipe` | R1 | ✅(noop) |
| `android.screen.drag_and_drop` | R1 | ✅(noop) |
| `android.ui.click_text` | R1 | ✅(noop) |
| `android.input.text` | R2 | ❌ |
| `android.key.event` | R1–R3 | 视 key |
| `android.app.launch` | R1 | ✅(force_stop) |
| `android.app.force_stop` | R2 | ❌ |
| `android.intent.start` | R3 | ❌ |
| `android.device.set_volume` | R1 | ✅ |
| `android.device.set_brightness` | R1 | ✅ |
| `android.text.input` | R2 | ❌ |

### Common / Browser / Linux / macOS / Windows

详见 `capabilities/<platform>/`。

---

## 7. 反模式

❌ **不要**把多步骤动作打包成一个 Capability（违反原子性 + 难审计）。
❌ **不要**让 `input_schema` 接受 `additionalProperties: true`。
❌ **不要**在 `parameters` 出现 `command` / `script` / `eval` 字段（架构禁止 LLM 输出代码）。
❌ **不要**在 risk_level 上"假装低风险"（绕过 Policy）。

---

##8. Driver Author工具（WS-1.6）

Capability描述 *做什么*；Driver描述 *谁来跟哪些 host说话*。一个 Driver 对应一个 `driver_id`（如 `acme.scanner`），可以被 `DriverRegistry`（WS-1.3）按需加载。

### `cargo binder driver new`

```bash
cargo binder driver new <driver_id> [OPTIONS]
```

一行命令脚手架出一个最小可发布的 driver crate，落地在 `<output>/<crate_name>/` 下。生成7 个文件：

| 文件 |作用 |
|---|---|
| `Cargo.toml` |依赖 `binder-driver-sdk`（默认 `../binder-driver-sdk`） |
| `driver.yaml` |1:1镜像 `DriverManifest` schema（含 `entrypoint.transport`） |
| `src/lib.rs` | `<StructName>Driver` 实现 `DriverHandle`8 方法 stub |
| `tests/mock.rs` |7 个 smoke test（id / version / enum / health / shutdown / manifest load） |
| `README.md` | driver author 三步上手（build →接线 → 发布到 Driver Marketplace） |
| `driver-skill.json` | driver pack manifest stub（WS-3.2才会定型） |
| `.github/workflows/ci.yml` | GitHub Actions CI（`cargo build` + `cargo test`） |

### Transport 选项

`--transport` 三选一：

- `out_of_process`（默认）—派生进程 + JSON-RPC over HTTP；`driver.yaml`包含 `entrypoint.binary`
- `in_process` —进程内 `Arc<dyn HostAdapter>`工厂；无 `binary`字段
- `wasm` — `wasmtime`沙箱；无 `binary`字段（feature-gated）

### `cargo binder driver pack`（WS-3.2 占位）

打包成 driver pack 发布到 Driver Marketplace ——复用 `binder-core::skill::pack_skill` 的形状，目前未实现。

###已知不在 WS-1.6范围

- `cargo binder driver install|publish`（WS-3.2 实现）
- `WasmDriverLoader`真实实例化（feature-gated stub阶段）
