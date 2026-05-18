# 子 PRD · iOS / iPadOS Agent

> Version: v0.1 · 2026-05-18 · Status: Draft
>
> 父文档：[../PRD.md](../PRD.md) · 关联：[PRD-Capability-Policy.md](./PRD-Capability-Policy.md)、[PRD-Security.md](./PRD-Security.md)

## 0. 定位

iOS/iPadOS 版 AI Intent Binder 是端云协同数字具身智能的 **Intent-to-Action 安全执行底座**，但它不提供通用控屏能力。iPadOS 的安全模型要求应用动作通过 App Intents / Shortcuts / MDM 等声明式或受管通道暴露，因此 iOS Host Adapter 只承接经过 Binder Core 授权的结构化 Intent。

## 1. iPad Pro (M5) 规格约束

MVP 以 iPad Pro (M5) 为目标画像：

| 项 | 11-inch | 13-inch |
| :--- | :--- | :--- |
| SoC | Apple M5 | Apple M5 |
| 256/512GB | 9-core CPU, 10-core GPU, 16-core Neural Engine, 12GB unified memory | 同左 |
| 1TB/2TB | 10-core CPU, 10-core GPU, 16-core Neural Engine, 16GB unified memory | 同左 |
| Display | 2420x1668 Ultra Retina XDR Tandem OLED | 2752x2064 Ultra Retina XDR Tandem OLED |
| Refresh | 10Hz-120Hz ProMotion | 10Hz-120Hz ProMotion |
| Wireless | Wi-Fi 7, Bluetooth 6, Thread, eSIM on cellular models | 同左 |
| Port | Thunderbolt / USB 4 | Thunderbolt / USB 4 |

实现含义：

- 本地 TacticalAgent 预算默认 P95 150ms，内存预算 12GB 机型 3GB、16GB 机型 4GB。
- Observation 默认本地脱敏；截图/UI 原文不默认上传云端。
- 不因 M5 性能更强而放宽 Capability / Policy / Confirmation / Audit 边界。

## 2. 首批 Capability

| Capability | 风险 | 说明 |
| :--- | :- | :--- |
| `ios.device.profile` | R0 | 返回 iPad M5 执行画像和安全边界 |
| `ios.security.preflight` | R0 | 检查 CoreDevice / 设备 ID / allowlist 前置条件 |
| `ios.observation.capture` | R0 | 生成不可信 observation envelope，默认不含原始屏幕 |
| `ios.app.launch` | R1 | 仅启动 allowlist 中的 bundle |
| `ios.shortcut.run` | R2 | 仅运行 allowlist 中的 Shortcuts / App Intent bridge 动作 |

## 3. 安全原则

- LLM 和 TacticalAgent 只能输出 Binder Intent，不得输出 `xcrun`、URL scheme、私有 API 或任意脚本。
- `ios.shortcut.run` 必须由 Binder Policy 确认；Bridge 侧还要校验 TTL、allowed capabilities 和本机 allowlist。
- Observation 一律标记为 untrusted；命中 prompt injection 风险时暂停或降级。
- 物理 iPad 上的生产动作应由签名 App 内的 `BinderIntentBridge` 承接，不让宿主进程持有任意设备命令通道。

## 4. 非目标

- 不做通用 Accessibility 自动代办 App。
- 不做任意坐标点击、任意 UI tree 注入或私有 API 控制。
- 不默认支持短信、电话、支付、联系人写入、锁屏绕过等高风险能力。
- 不把 Apple Intelligence / Siri 视为 Binder 授权根；授权根仍是 Binder Core。
