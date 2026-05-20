# AI Intent Binder · 自动化框架对比

> Version: v1.0 · 2026-05-20
>
> 本文说明 AI Intent Binder 与 Playwright、Computer Use、Appium / UIAutomator、Selenium、传统 RPA、通用 MCP 工具等自动化方案的边界差异，并总结本项目的核心优势。

---

## 1. 核心定位

AI Intent Binder 不是一个新的"点击库"或"浏览器测试框架"，而是一个面向 AI Agent 的 **Intent Runtime + 安全控制平面**。

```
用户自然语言
  → LLM 只产出结构化 Intent
  → Schema / Capability / Policy / State Machine
  → 平台 Adapter 调用 Playwright、ADB、UIAutomator、系统 API 等执行后端
  → Verifier / Rollback / Audit
```

因此，Playwright、UIAutomator、ADB、系统 API 可以成为 Binder 的底层执行后端；Binder 的价值在于把这些后端包进统一、可授权、可验证、可审计的执行边界里。

一句话区分：

| 方案 | 本质 |
| :--- | :--- |
| Playwright / Selenium | 浏览器自动化与 Web E2E 测试框架 |
| Appium / UIAutomator | 移动端 UI 自动化执行后端 |
| Computer Use / GUI Agent | 模型看截图后决定点击、输入、滚动 |
| 传统 RPA | 录制 / 编排固定业务流程 |
| MCP / Tool Calling | 给模型暴露可调用工具 |
| **AI Intent Binder** | 让模型只能提交受限 Intent，由 Runtime 完成策略、验证、回滚和审计 |

---

## 2. 总体对比

| 维度 | Playwright / Selenium | Appium / UIAutomator | Computer Use / GUI Agent | 传统 RPA | **AI Intent Binder** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 核心抽象 | 页面、选择器、断言 | 设备、控件、手势 | 截图、坐标、动作 | 流程、任务机器人 | Intent、Capability、Policy |
| 主要目标 | 稳定 Web 测试 / 浏览器自动化 | 移动端测试 | 泛化操作未知 GUI | 企业流程自动化 | AI 可调用的安全执行层 |
| 谁决定动作 | 测试脚本 / 开发者 | 测试脚本 / 开发者 | LLM | 流程设计器 / 规则 | LLM 只提 Intent，Runtime 决策是否执行 |
| 可执行面 | 浏览器 API 较完整 | 设备 UI / 系统调试接口 | 取决于工具暴露范围 | 取决于机器人权限 | 仅注册 Capability 可执行 |
| 参数约束 | 脚本自行约束 | 脚本自行约束 | 依赖 prompt / 工具描述 | 表单和流程规则 | JSON Schema + Capability input_schema 双校验 |
| 风险治理 | 不内置风险等级 | 不内置风险等级 | 多依赖模型自我约束 | 依赖平台权限配置 | Capability 声明 risk，Policy Engine 单方裁决 |
| 验证 | 测试断言 | 测试断言 | 通常是观察下一帧 | 流程节点状态 | 每个 Capability 绑定 Verifier / success_criteria |
| 回滚 | 测试脚本自写 | 测试脚本自写 | 通常不内置 | 视平台而定 | Snapshot + rollback strategy |
| 审计 | 测试报告 / trace | 测试日志 | 会话日志 | 平台日志 | Append-only audit + 哈希链 + evidence pack |
| 抗 prompt injection | 不处理 LLM 输入 | 不处理 LLM 输入 | 高度相关，需要额外防护 | 低相关 | observation untrusted + Capability lock + 对抗测试 |
| 跨平台统一 | Web 为主 | 移动为主 | 取决于宿主 | 取决于厂商 | Android / Browser / Desktop 同一 Core |
| 最适合 | Web 回归测试 | 移动 QA 自动化 | 探索式桌面操作 | 稳定企业流程 | 高信任边界下的 AI 执行与审计 |

---

## 3. 与 Playwright 的区别

Playwright 适合做确定性的浏览器自动化：打开页面、定位元素、点击、填写、断言。它的优势是快、稳定、生态成熟，适合工程师直接写测试脚本。

AI Intent Binder 不与 Playwright 竞争底层浏览器能力。Binder 的 Browser Adapter 可以使用 Playwright 或同类引擎，但不会把 `page.click(selector)`、`page.evaluate()`、任意 URL 跳转等能力直接暴露给 LLM。LLM 只能提交类似 `browser.open_url`、`browser.click_known_element`、`browser.fill_known_field` 这样的受限 Capability，参数还要经过 URL alias、element allowlist、schema、policy 和 verifier。

Binder 相比直接使用 Playwright 的优势：

- **AI 安全边界更清晰**：模型不能临时生成 JavaScript、选择器或自由浏览器命令。
- **执行意图可治理**：每个动作都有 Capability ID、风险等级、输入 schema、成功标准和回滚策略。
- **适合被 MCP / Agent 调用**：外部 AI 工具只看到受控 Intent 入口，而不是完整浏览器控制权。
- **审计和合规更完整**：每次执行都有结构化审计记录，可导出证据包。
- **可跨平台编排**：浏览器动作可以与 Android、桌面、系统能力在同一 Mission 中被 Core 编排。

结论：Web E2E 测试直接用 Playwright 更轻；需要让 LLM 安全调用浏览器并留下审计证据时，用 Binder 包一层更合适。

---

## 4. 与 Computer Use / GUI Agent 的区别

Computer Use 类方案的典型路径是：模型观察截图或 accessibility tree，然后选择下一步点击、输入、滚动。它的优势是泛化能力强，面对未知界面也能尝试完成任务。

AI Intent Binder 的设计选择更保守：观察结果一律视为 `untrusted`，不能直接变成新的执行权限；模型不能说"我看见按钮了所以点击任意坐标"，只能提交一个已注册、已授权、可验证的 Capability。比如 Android 点击必须落到 `android.screen.click` 这类能力，并满足风险、scope、确认、artifact 路径、审计等约束。

Binder 相比通用 Computer Use 的优势：

- **更低的越权风险**：屏幕上的恶意文案、网页 prompt injection、通知内容不能绕过 Capability Registry。
- **更容易复现和问责**：每一步都有规范化 Intent、状态机、执行结果、验证结果和审计链。
- **更适合企业和受监管场景**：可以回答"谁在什么时候授权了什么能力，是否验证成功，失败后如何回滚"。
- **更适合 Android 合规路线**：MVP 使用 ADB / UIAutomator 调试设备路线，不做面向普通用户的通用 AccessibilityService 自动代办。
- **更容易做最小权限**：Capability 可以声明平台、风险、允许形态、参数范围和速率限制。

结论：未知 GUI 探索可以用 Computer Use 做辅助观察；真正执行高风险或需要审计的设备动作，应收敛到 Binder 的 Intent / Capability 管线。

---

## 5. 与其他自动化框架的区别

### Appium / UIAutomator

Appium 和 UIAutomator 是成熟的移动端测试执行后端，适合 QA 编写脚本或录制用例。Binder 可以复用它们的设备发现、UI dump、点击、输入能力，但把"能不能做、谁批准、风险多高、如何验证、失败怎么处理"上移到 Core。

Binder 的优势是把移动端自动化从脚本层提升为可治理的 Intent 层，避免 LLM 直接生成 ADB 命令、坐标点击或 Appium 脚本。

### Selenium

Selenium 与 Playwright 类似，主要解决浏览器自动化问题。Binder 不替代 Selenium 的 WebDriver 能力，而是在 AI 场景下限制可执行浏览器动作，补上 policy、rollback、audit 和跨平台 Mission 编排。

### 传统 RPA

传统 RPA 擅长稳定流程的录制、排程和企业系统集成，但通常依赖固定 UI、流程配置和机器人账号权限。Binder 更适合自然语言驱动、多平台、多风险等级的 Agent 场景：任务可由 LLM 规划，但执行边界由 Capability 和 Policy 控制。

### 通用 MCP / Tool Calling

MCP 和 function calling 解决"模型怎么调用工具"的问题，但不天然保证工具本身安全。Binder 可以作为一个受控 MCP server 暴露给 Claude Code、Codex、Gemini、Qwen、Cursor、Cline 等宿主；宿主只能提交 Binder Intent，不能绕过 Binder 的 schema、policy、verifier 和 audit。

---

## 6. 本项目的核心优势

| 优势 | 说明 |
| :--- | :--- |
| **Intent-only LLM** | LLM 只输出结构化 Intent，不输出 shell、ADB、JavaScript 或自由命令 |
| **Capability 注册制** | 所有动作必须映射到 `capabilities/` 中声明的 Capability ID，未知能力默认拒绝 |
| **双层 schema 校验** | Intent 通用 schema + Capability input_schema 同时约束参数 |
| **Policy Engine 单方裁决** | 风险等级来自 Capability，不能被模型降低 |
| **Execution State Machine** | 执行过程有明确状态：预检、授权、执行、验证、提交、失败、回滚 |
| **Verifier / Rollback 内建** | 不把"执行成功了吗"和"失败怎么恢复"留给 prompt 猜测 |
| **哈希链审计** | 审计日志可校验、可导出、可用于合规 evidence pack |
| **跨平台统一 Core** | Android、Browser、Linux、macOS、Windows 共享同一套 Intent / Policy / Audit 模型 |
| **适合 Agent 生态集成** | 可通过 MCP / Skill / Subagent 暴露给外部 AI 工具，但不放宽安全模型 |
| **Android 合规边界明确** | 不把通用 AccessibilityService 自动代办作为消费级产品路线 |

---

## 7. 什么时候直接用其他框架

Binder 不是所有自动化任务的最轻解。

| 场景 | 更推荐 |
| :--- | :--- |
| 纯 Web 回归测试，工程师维护脚本 | Playwright / Selenium |
| 移动 App 标准 UI 自动化测试 | Appium / UIAutomator |
| 临时探索未知桌面 UI | Computer Use / GUI Agent |
| 固定后台流程排程 | RPA / 工作流引擎 |
| 需要 LLM 安全控制设备、跨平台编排、审计和回滚 | **AI Intent Binder** |

最佳实践是组合使用：用 Playwright、UIAutomator、ADB、系统 API 做可靠执行后端，用 Binder 统一承载 AI 入口、安全策略、验证、回滚和审计。

