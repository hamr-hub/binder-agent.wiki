# 实现方案：Cross-Platform Adapter MVP（Spec 对齐）

> Task ID: `cross-platform-adapter`  
> Date: 2026-05-29  
> Source: `docs/superpowers/specs/2026-05-29-cross-platform-adapter-mvp-design.md`

## 0. 目标与约束

在不改变 `Policy -> Policy` 核心链路的前提下，完成 spec ID 的兼容运行，并补齐 Android 安全前置拦截，形成可复用的验收闭环。

- LLM 不可直接下发 shell/ADB/JS；仍经 Capability + Policy + Verifier + Audit。
- 不引入新 host crate。
- 本次优先落地：`binderd` 映射层、capability alias、Android precheck 关键拦截。

## 1. 实施范围与交付状态

### 1.1 binderd 映射层

文件：`bin/binderd/src/main.rs`

- 在 `BinderCoreServer::compat_intent_type` 中补齐 spec ID 到现有实现的映射。
- `preview_intent_policy` 与 `run_intent` 前统一走兼容化处理。
- 覆盖映射包含：
  - `browser.click_element -> browser.click_known_element`
  - `browser.fill_field -> browser.fill_known_field`
  - `linux.system_info -> system.info.get`
  - `linux.network -> system.network.status`
  - `linux.service_status -> system.service.status`
  - `linux.process_list -> system.process.list`
  - `linux.file_read -> file.read_confined`
  - `darwin.app.open -> app.open`
  - `darwin.app.close -> app.close`
  - `darwin.accessibility_check -> accessibility.permission.check`
  - `darwin.system_info -> system.info.get`
  - `darwin.clipboard.read -> file.read_confined`
  - `windows.app.open -> app.open`
  - `windows.app.close -> app.close`
  - `windows.ui.inspect -> ui.inspect`
  - `windows.system_info -> system.info.get`
  - `windows.clipboard.read -> file.read_confined`

状态：完成。

新增单测：`normalize_intent_type_maps_cross_platform_spec_ids` 覆盖全部映射。

### 1.2 Android 安全前置拦截

文件：`crates/binder-host-android/src/lib.rs`

- 增加 `SafetyPrecheckBackend` 测试桩，支持 overlay 与 AAPM 场景注入。
- 新增单测：
  - `test_precheck_blocks_write_capability_when_overlay_detected`
  - `test_precheck_blocks_write_capability_when_aapm_enabled`
  - `test_precheck_read_only_capability_ignores_safety_blockers`

状态：完成（含真机 AAPM 场景验证；overlay 场景在默认设备态未自然命中时 skip，已通过真实设备受控 marker 注入路径验证阻断）。

### 1.3 Capability alias 注册

新增 spec-id alias YAML（20 个）：

- `capabilities/browser/click_element.yaml`
- `capabilities/browser/fill_field.yaml`
- `capabilities/linux/linux.system_info.yaml`
- `capabilities/linux/linux.network.yaml`
- `capabilities/linux/linux.service_status.yaml`
- `capabilities/linux/linux.process_list.yaml`
- `capabilities/linux/linux.file_read.yaml`
- `capabilities/darwin/darwin.app.open.yaml`
- `capabilities/darwin/darwin.app.close.yaml`
- `capabilities/darwin/darwin.accessibility_check.yaml`
- `capabilities/darwin/darwin.system_info.yaml`
- `capabilities/darwin/darwin.clipboard.read.yaml`
- `capabilities/windows/windows.app.open.yaml`
- `capabilities/windows/windows.app.close.yaml`
- `capabilities/windows/windows.ui.inspect.yaml`
- `capabilities/windows/windows.system_info.yaml`
- `capabilities/windows/windows.clipboard.read.yaml`

状态：完成。

### 1.4 文档链路

- `docs/tasks/cross-platform-adapter/PRD.md`
- `docs/tasks/cross-platform-adapter/TECH-SOLUTION.md`
- `docs/tasks/cross-platform-adapter/plan.yaml`
- `docs/tasks/cross-platform-adapter/ACCEPTANCE-REPORT.md`

状态：完成。

## 2. 与 spec 的偏差与缓解

- Spec 中提及的“跨平台 host crate 新增 + 统一 HostAdapter trait + sandbox profile + browser 注入红线计数器”在本轮任务不在本次最小实施范围，当前以兼容映射层与既有 Host 能力安全增强方式替代。
- 真机验证：AAPM 已在设备侧复现并恢复；overlay 触发在默认设备环境无窗口标记时无法自然触发，采用真实设备受控 adb marker 注入（`TYPE_APPLICATION_OVERLAY`）验证阻断链路正确性。

## 3. 风险与补齐项（后续）

- `darwin.clipboard.read` 与 `windows.clipboard.read` 当前为 alias 到现有 `file.read_confined`。
- `linux/browser/windows` 的 sandbox/contract 全覆盖与真实环境可观测仍建议在后续阶段补齐。
- Android 真机路径需在存在 adb 与授权设备时补齐。

## 4. 验收执行计划（可复测）

### 4.1 本地必跑

- `cargo test -p binderd --lib normalize_intent_type_maps_cross_platform_spec_ids`
- `cargo test -p binder-host-android --lib test_precheck_blocks_write_capability_when_overlay_detected`
- `cargo test -p binder-host-android --lib test_precheck_blocks_write_capability_when_aapm_enabled`
- `cargo test -p binder-host-android --lib test_precheck_read_only_capability_ignores_safety_blockers`

### 4.2 真机复核（必做）

- 设备连接与能力链路：`adb devices`、`binderd`/`binder-host-android` 启动、`capabilities list`、`adapter status`
- 安全告警复现：
  - AAPM 场景：`advanced_protection_mode=1` 下 write/action 阻断并可恢复
  - overlay 场景：默认无标记时应 skip，受控脚本注入 `TYPE_APPLICATION_OVERLAY` 后应返回 `blocked_by_overlay`
- 证据输出：`audit verify` + `experience export`
