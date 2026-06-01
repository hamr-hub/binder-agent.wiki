# PRD：跨平台 Host Adapter MVP

> Task ID: `cross-platform-adapter`
> Date: 2026-05-29
> Version: 0.2
> Source Spec: `docs/superpowers/specs/2026-05-29-cross-platform-adapter-mvp-design.md`
> Canonical References: `docs/prd/PRD-Browser.md`, `docs/prd/PRD-Desktop.md`, `docs/prd/PRD-Android.md`

## 1. 目标

建立五平台统一适配器 MVP（browser / linux / darwin / windows / android）为 Binder Runtime 提供可验证的跨平台动作能力，并完成 Android 安全硬化（F1/F2/F3、AAPM、overlay 探测）。

- 兼容原有 intent contract，不破坏现有流程。
- 维持 Capability / Policy / Verifier / Audit 全链路不变。
- 建立可复用的能力映射、测试与验收基线。
- 对齐 `docs/superpowers/specs/2026-05-29-cross-platform-adapter-mvp-design.md` 的交付目标。

## 2. 需求范围

### 2.1 平台能力

- Browser（5）
  - `browser.open_url`
  - `browser.verify_text`
  - `browser.click_element`
  - `browser.fill_field`
  - `browser.screenshot`
- Linux（5）
  - `linux.system_info`
  - `linux.network`
  - `linux.service_status`
  - `linux.process_list`
  - `linux.file_read`
- macOS（5）
  - `darwin.app.open`
  - `darwin.app.close`
  - `darwin.accessibility_check`
  - `darwin.system_info`
  - `darwin.clipboard.read`
- Windows（5）
  - `windows.app.open`
  - `windows.app.close`
  - `windows.ui.inspect`
  - `windows.system_info`
  - `windows.clipboard.read`
- Android（硬化）
  - 维持既有核心能力不回退
  - 新增/强化 F1/F2/F3 检测、AAPM 状态、overlay 探测前置拦截

### 2.2 可交付范围（与 Spec O1/O4 对齐）

| 子目标 | 对标 spec 目标 | 交付说明 | 当前状态 |
| --- | --- | --- | --- |
| cross-platform ID 映射 | O1 五平台 contract 基础路由 | `binderd` 在预览与执行统一将 spec ID 映射到既有实现 | 已完成 |
| capability alias 注册 | O1 | 在 `capabilities/` 增加 20 个 spec ID 文件，loader 可发现 | 已完成 |
| Browser 安全前置注入防护 | O3 | 现有 redactor 边界保持，映射不改变高风险流程 | 已满足 |
| Android overlay/AAPM 阻断 | O4 | write 类动作在 precheck 下阻断，read-only 保持可观测通过 | 已完成（单测） |
| 真机闭环验证 | O4 | overlay/AAPM 在真实设备复现并产出 audit/experience | 已完成：AAPM 已实机复现且恢复；overlay 在当前设备默认态无命中窗口标记则跳过，已通过受控 adb marker 注入复现阻断 |

### 2.3 用户故事

- US-1：运维用户可调用统一能力获取各平台主机状态。
- US-2：QA 可执行 5 步 browser e2e，成功率达到 spec 目标。
- US-3：Android 高风险动作前可明确阻断 overlay 与 AAPM 风险。
- US-4：系统可在不同平台能力 ID 风格并存（历史 ID + spec ID）时稳定路由。

### 2.4 功能需求

| 序号 | 需求 | 优先级 |
| --- | --- | --- |
| FR-1 | 为 5 平台补齐 spec 要求能力清单与 alias（保持语义一致） | P0 |
| FR-2 | 提供能力别名兼容层：保留历史 ID 并新增 spec ID 映射 | P0 |
| FR-3 | Android 提供 form-factor/AAPM/overlay 可观测接口与 write 阻断路径 | P0 |
| FR-4 | 生成任务级技术方案、计划与验收报告 | P0 |

### 2.5 与 spec KPI 对齐

| 指标 | 目标 |
| --- | --- |
| Cross-platform 映射测试覆盖 | 100%（至少 21 条映射） |
| Browser E2E 成功率 | ≥ 95%（自建 30 例） |
| Linux/macOS/Windows R0-R1 成功率 | ≥ 98% |
| Android overlay 阻断率（对抗） | ≥ 99% |
| Android AAPM 误杀率 | ≤ 1% |

## 3. 非目标

- 不新增通用 AccessibilityService 自动代办。
- 不在本任务内完成 iOS 实机能力扩展。
- 不引入新核心协议变更（HostAdapter trait 本次不扩展）。
- 不直接输出并执行自由命令（shell / ADB / JS）。

## 4. 安全边界

- 模型与 CLI 不输出/执行自由命令。
- Android AAPM 模式下，写类能力必须被拒绝或降级为只读。
- overlay 风险下，UI 写类动作必须阻断，并以可审计理由返回。

## 5. 验收标准（DoD）

### 5.1 交付项

- 文档：`PRD.md`、`TECH-SOLUTION.md`、`plan.yaml`、`ACCEPTANCE-REPORT.md` 完成。
- `linux/windows/darwin/browser` spec ID 在 `capability` 与 runtime 映射上可发现、可路由。
- Android 在 precheck 下完成 overlay/AAPM/write-action 阻断闭环（至少通过单测）。

### 5.2 本地验收（必做）

- `cargo test -p binderd --lib normalize_intent_type_maps_cross_platform_spec_ids`
- `cargo test -p binder-host-android --lib test_precheck_blocks_write_capability_when_overlay_detected`
- `cargo test -p binder-host-android --lib test_precheck_blocks_write_capability_when_aapm_enabled`
- `cargo test -p binder-host-android --lib test_precheck_read_only_capability_ignores_safety_blockers`
- `cargo run -p binderctl -- adapter status`（本地 binderd 与 adb mock 场景）

### 5.3 真机验收（必做）

- `adb devices`
- `adb -s <serial> get-state`
- `BINDER_ANDROID_DEVICE_ID=<serial> BINDER_ADB_PATH=adb cargo run -p binder-host-android`
- `BINDER_BIND_ADDR=127.0.0.1:5010 cargo run -p binderd`
- `cargo run -p binderctl -- capabilities list --platform android`
- `cargo run -p binderctl -- preview --intent '{"intent_id":"t1","intent_type":"android.device.info","target":{"platform":"android","device_id":"<serial>"},"parameters":{}}'`
- `cargo run -p binderctl -- preview --intent '{"intent_id":"t2","intent_type":"android.screen.click","target":{"platform":"android","device_id":"<serial>"},"parameters":{"x":100,"y":200}}'`
- 在 `advanced_protection_mode=1` 条件下重跑 t2，需返回 `blocked_by_advanced_protection`
- `BINDER_ANDROID_FAST_ADB=0 BINDER_ADB_PATH=/tmp/fake_adb_overlay.sh BINDER_ANDROID_DEVICE_ID=<serial> cargo run -p binderctl -- preview --intent '{"intent_id":"t2","intent_type":"android.screen.click","target":{"platform":"android","device_id":"<serial>"},"parameters":{"x":100,"y":200}}'`
  - 受控 marker 注入场景（`TYPE_APPLICATION_OVERLAY`）下需返回 `blocked_by_overlay`
- `cargo run -p binderctl -- audit verify`

验收通过定义：以上命令在真实设备下执行成功，且 read-only 与 write-action 在告警路径下行为符合 spec（可观测可追踪）。
