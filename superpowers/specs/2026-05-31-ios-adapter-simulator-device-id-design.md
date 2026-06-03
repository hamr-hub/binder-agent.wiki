# iOS Adapter PRD 对齐收紧：Simulator 必须显式 device_id

- Date: 2026-05-31
- Status: Draft
- Scope: `crates/binder-host-ios`
- Related PRD: [docs/prd/PRD-iOS.md](../../prd/PRD-iOS.md)

## 背景

当前 iOS adapter 在 `BINDER_IOS_TRANSPORT=simulator` 且未设置 `BINDER_IOS_DEVICE_ID` 时，会对 `xcrun simctl` 目标设备使用隐式默认值 `"booted"`。

该行为降低了配置摩擦，但带来以下问题：

- 目标设备不显式，执行对象依赖 Xcode/Simulator 的外部状态，不利于审计与复现。
- 多 Simulator 并存时，风险边界更模糊；同一配置可能在不同机器/会话指向不同设备。
- 与 Physical 路径（device_id 必填、precheck 明确失败）行为不一致。

## 目标

- Simulator 与 Physical 对齐：`ios.app.launch`、`ios.shortcut.run` 在执行前均要求显式 `device_id`。
- 移除隐式 `"booted"` 默认值，避免“未配置也能执行”的隐式目标选择。
- 让缺失配置在 `precheck` 阶段可见且可被上层阻断（Policy / Verifier / UI）。

## 非目标

- 不新增自动发现/选择 simulator 的能力（例如自动选择唯一 booted device、自动 list devices）。
- 不引入配置文件解析或新的配置系统；保持当前 env 读取方式。
- 不扩展 iOS 能力面（仍坚持 iOS 不提供通用控屏能力）。

## 需求与行为定义

### 1) 受影响能力

- `ios.app.launch`
- `ios.shortcut.run`

### 2) Simulator 模式 device_id 规则（收紧后）

- 当 `BINDER_IOS_TRANSPORT=simulator`：
  - `BINDER_IOS_DEVICE_ID` 必须配置且非空
  - 缺失时：
    - `precheck()` 返回 `ok=false`
    - `execute()` 通过 `precheck()` 阻断，不触发 `xcrun`

### 3) 命令拼装规则

- Simulator（收紧后）：
  - `xcrun simctl launch <device_id> <bundle_id>`
  - `xcrun simctl openurl <device_id> <shortcuts_url>`

- Physical（保持现状）：
  - `xcrun devicectl device process launch --device <device_id> <bundle_id>`
  - `xcrun devicectl device process launch --device <device_id> --payload-url <shortcuts_url> com.apple.shortcuts`

### 4) 错误与提示文案（原则）

- Adapter error / precheck reason 需要满足：
  - 明确指出缺失的 env key：`BINDER_IOS_DEVICE_ID`
  - 明确指出 transport：`simulator`
  - 不建议继续使用 `"booted"` 或其他隐式值

## 接口影响

- 对外 RPC/接口不变（仍使用 `precheck` / `execute` / `verify`）。
- 破坏性变更：
  - 任何依赖 simulator + 未配置 device_id + 默认 `"booted"` 的调用都会开始失败。

## 兼容性与迁移

- 文档与样例配置需要提示：Simulator 同样需要配置 `BINDER_IOS_DEVICE_ID`。
- 迁移步骤：
  - 设置 `BINDER_IOS_TRANSPORT=simulator`
  - 设置 `BINDER_IOS_DEVICE_ID=<simulator-udid>`

## 测试与验收

- 单元/集成测试：
  - 新增/更新测试覆盖：
    - simulator + device_id 缺失 → `precheck.ok=false`
    - simulator + device_id 存在 → `launch_args/shortcut_args` 产出包含该 device_id

- 门禁：
  - `cargo fmt --all -- --check`
  - `cargo test -p binder-host-ios --locked`

## 风险与回滚

- 风险：影响本地开发体验（必须先查 UDID）。
- 回滚：恢复 `"booted"` 默认值与原有 precheck 行为。

