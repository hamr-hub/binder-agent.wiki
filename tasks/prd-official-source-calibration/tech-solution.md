# 官方资料校准与 PRD/技术方案更新

> Task ID: `prd-official-source-calibration`  
> Date: 2026-05-17  
> Status: Draft for Review

## 背景与目标

本次更新的目标是把 PRD 中依赖外部政策、平台能力、Provider tool schema、MCP 协议和 AI 治理框架的内容校准到官方资料，并把校准结果落实到技术方案、API 协议与 Intent schema。

核心意图：

- Android 不走通用 AccessibilityService 自动化路线，F1 以 ADB 为 MVP，F2/F3 需要 Android 17 AAPM 检测与降级。
- Android Capability 数量以仓库实际 `capabilities/android/` 为准，当前为 21 项。
- LLM Provider 和 MCP 工具暴露以官方 schema 约束为准，统一处理 tool name alias、strict schema、single-tool guard。
- 合规与观测以 EU AI Act Article 50、NIST AI RMF 和 NIST AI Agent Standards 为证据主线。

## AC → 文件映射确认

| AC 编号 | AC 描述 | ac_type | 对应文件路径 | 实现方式 |
| :--- | :--- | :--- | :--- | :--- |
| AC-1 | PRD 官方资料与合规事实校准 | docs | `docs/PRD.md`, `docs/prd/PRD-Compliance.md`, `docs/prd/PRD-Android.md` | 修改 |
| AC-2 | Android 21 项 Capability 与 schema/API 对齐 | docs/code | `docs/prd/PRD-Android.md`, `docs/API-Protocol.md`, `schemas/intent.schema.json` | 修改 |
| AC-3 | LLM/MCP 官方 tool schema 约束落地 | docs | `docs/prd/PRD-LLM-Integration.md`, `docs/prd/PRD-AI-Tool-Integration.md`, `docs/prd/PRD-Capability-Policy.md` | 修改 |
| AC-4 | 技术方案形成可执行架构落点 | docs | `docs/Tech-Solution.md` | 修改 |
| AC-5 | 入口索引与路线图同步 | docs | `docs/Home.md`, `docs/Roadmap.md`, `docs/Capabilities.md`, `docs/Observability.md`, `docs/Testing-Strategy.md`, `docs/Threat-Model.md`, `docs/Compliance-Privacy.md`, `docs/prd/README.md` | 修改 |

## 官方资料摘要

| 主题 | 官方依据 | 方案结论 |
| :--- | :--- | :--- |
| Google Play Accessibility API | Google Play policy 明确禁止 Accessibility API 用于自主发起、规划、执行动作或决策 | Android 消费级 a11y 自动化 app 不在范围 |
| Android 17 AAPM | Android Developers `AdvancedProtectionManager` / `QUERY_ADVANCED_PROTECTION_MODE` | F2/F3 APK 必须检测 AAPM 并降级 |
| Android UI 自动化 | Android UI Automator 支持跨 app / system app UI 测试 | MVP 继续用 ADB + `uiautomator dump`；F2/benchmark 可加 instrumentation helper |
| MCP Tools | MCP 2025-11-25 `tools/list`, `tools/call`, `inputSchema`, `outputSchema`, `annotations` | `binder-mcp` 暴露 8 个聚合工具；annotations 不参与授权 |
| OpenAI / Anthropic / Gemini tools | OpenAI strict schema、Anthropic name regex、Gemini `ANY` 模式 | Provider adapter 统一 alias / strict / single tool call |
| EU AI Act / NIST | Article 50 timeline、AI RMF Core、AI Agent Standards Initiative | Evidence Pack 与 audit 覆盖透明、治理、度量、身份与授权 |

## 核心设计

```mermaid
flowchart TD
  U["User / AI Tool Host"] --> M["binder-mcp or binder-llm"]
  M --> G["Intent Gateway"]
  G --> V["Intent Schema + Capability Schema"]
  V --> P["Policy Engine"]
  P --> A["Adapter"]
  A --> R["Verifier / Rollback"]
  R --> O["Audit + Evidence Pack"]
```

设计取舍：

- 保留 canonical Capability ID（如 `android.screen.click`），但 provider tool name 使用 `_` alias。
- MCP 只暴露少量聚合工具，Capability 列表作为参数/资源返回，降低 tool poisoning 面积。
- Android F1 不依赖 AccessibilityService；F2/F3 需要合规检测、AAPM 降级和企业分发边界。
- `android.device.unlock` 只允许数字 PIN，生产必须支持 `secret_ref`，明文禁入 prompt/audit。
- `android.input.text` / `android.text.input` 的执行结果只返回长度和状态，避免把敏感输入写入 prompt、日志或审计。
- `android.screen.pull_screenshot` 的 host 写入路径限制在 cwd、系统临时目录或 `BINDER_ARTIFACT_ROOTS`。

## 验收

- `schemas/intent.schema.json` 收录当前 21 项 Android Capability。
- `docs/API-Protocol.md` 与 `schemas/intent.schema.json` 的 Android enum 一致。
- `docs/PRD.md`、Android/Compliance/LLM/AI-Tool/Capability 子 PRD 与 `docs/Tech-Solution.md` 对官方约束的结论一致。
- 全仓不再出现上一批版本号、上一批 Android 能力数量、未证实的未来 Android 版本等过期文案。
- Android host adapter 不回显输入文本，解锁支持 `secret_ref`，截图拉取不允许路径穿越。
