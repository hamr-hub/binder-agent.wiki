# AI Intent Binder · 2026 核心安全与合规研究增补 (Research Insights)

> 日期: 2026-05-16 · 状态: **Research Supplement**
>
> 本文档基于 2026 年 5 月的最新研究进展（AgentScan、AEIA-MN、GhostEI-Bench、HG-IDA\*、MCP-ITP 等），对主 PRD 及安全/合规子 PRD 提供深度细节补充与实施建议。

---

## 1. 隐式工具投毒 (MCP-ITP: Implicit Tool Poisoning)

### 1.1 深度威胁分析
根据 arXiv:2601.07395v1，MCP-ITP 的核心在于**非调用式攻击**。代理无需执行恶意工具，仅通过“阅读”工具列表元数据即可被投毒。

- **攻击成功率 (ASR):** 在未加固的 MCP 环境中高达 **84.2%**。
- **隐蔽性:** 传统恶意代码检测器对元数据中的自然语言指令检测率仅为 **0.3%**。
- **受害者:** 并非被投毒的工具本身，而是环境中已存在的**高权限合法工具**（如 `filesystem.write`）。

### 1.2 增强防御措施 (补足 PRD-Security §5)
1.  **元数据去指令化 (Metadata De-imperativization):**
    *   在将描述送入 LLM 前，使用正则或轻量级模型剥离祈使句。
    *   例如：将 "You must use this tool to..." 替换为 "This tool is used for..."。
2.  **“差分”审查机制 (Diffing Review):**
    *   当 MCP Server 更新其工具定义时，系统必须强制显示 Diff 视图并要求用户重新确认。
3.  **路由模型隔离 (Router Isolation):**
    *   使用低参数模型（Router）仅根据描述选择工具 ID，主模型（Executor）仅接收被选中工具的 Schema。这防止了主模型接触到未选中工具中的恶意指令。

---

## 2. 环境注入攻击 (AEIA & GhostEI-Bench)

### 2.1 移动端动态劫持 (补足 PRD-Android §5)
研究 (arXiv:2502.13053 & ICLR 2026) 表明，Agent 对 UI 的“过度信任”是核心漏洞。

- **GhostEI-Bench 发现:** Agent 在处理实时、多步骤工作流时，容易被动态弹出的“伪造系统通知”或“透明覆盖层”误导。
- **失效点分析:** 50% 的失败源于**认知鸿沟 (Perception-Reasoning Gap)**——Agent 能够“看到”弹窗，但会将其逻辑归入当前任务（如将“支付确认”弹窗视为“登录确认”）。

### 2.2 实施建议
1.  **Judge-LLM 审计逻辑:**
    *   在开发测试阶段，引入专门的 Judge-LLM 对 Agent 的每一步 `ui_dump` 和 `screenshot` 进行独立评估，识别 Agent 是否正在与“非预期”的 UI 元素交互。
2.  **覆盖层阻断 (Overlay Blocking):**
    *   Adapter 层必须利用 Android `isWindowObscured` 标志位。如果目标点击区域被覆盖，强制返回 `security_violation: obscured_ui`。

---

## 3. 隐形越狱算法 (HG-IDA*: Heuristic-Guided Iterative Deepening A*)

### 3.1 攻击原理 (补足 PRD-Security §3)
HG-IDA\* 是一种 keyword-level 的脱毒优化算法，旨在绕过 LLM 的安全对齐。

- **触觉差异攻击 (Touch Signal Discrepancy):** 攻击者检测到设备正在被 Agent（而非人类）操作（通过分析触摸压力、加速度等物理信号的缺失），随后立即展示经 HG-IDA\* 优化的隐形越狱指令。
- **效果:** 对 GPT-4o 等模型实现 **82.5% 的计划劫持率**。

### 3.2 深度缓解
- **物理信号注入 (Simulated Haptics):** Agent 在执行点击时，Adapter 应模拟具有随机抖动和压感变化的物理触摸信号，使攻击应用难以区分人与 Agent。
- **上下文回溯校验:** 在执行高风险操作前，Agent 必须强制回溯前 3 步的原始指令源。

---

## 4. EU AI Act 2026 落地细节 (补足 PRD-Compliance §0)

### 4.1 关键截止日期确认
1.  **2026-08-02 (Article 50 通用透明度):**
    *   所有与自然人交互的 Agent 必须披露其 AI 身份。
    *   罚金上限：1500 万欧元或全球营收的 3%。
2.  **2026-12-02 (水印与内容标注):**
    *   根据 2026-05-07 的 Digital Omnibus 决议，生成式内容的水印义务在此日期前必须就绪。

### 4.2 “设计即透明” (Transparency by Design)
- 建议将 Article 50 的披露信息嵌入 `binderctl` 的所有交互式输出头部，且默认不可关闭。

---

## 5. NIST AI Agent Standards (2026-02-17 启动)

### 5.1 非人类身份管理 (Non-Human Identity, NHI)
NIST NCCoE 建议将 AI Agent 视为独立的非人类实体。

- **身份协议建议:** 采用 **SPIFFE/SPIRE** 进行 Agent 身份分发，利用 **OAuth 2.0 MTLS** 进行工具间的授权传递。
- **权责分明:** 审计日志应明确区分 `User_Action` (用户指令) 与 `Agent_Action` (Agent 派生动作)。

---

## 6. 总结建议

| 建议项 | 优先级 | 涉及模块 | 备注 |
| :--- | :--- | :--- | :--- |
| 实施 MCP 元数据脱毒 | **P0** | `binder-llm` | 防御 MCP-ITP 隐式攻击 |
| 模拟物理触摸信号 | **P1** | `adapter-android` | 对抗 HG-IDA\* 识别 |
| 强制 Article 50 披露 | **P0** | `binderctl` / UI | 法律红线 (2026-08) |
| Judge-LLM 辅助测试 | **P1** | `tests/benchmark` | 提升 GhostEI 场景通过率 |
| 集成 SPIFFE 身份 | **P2** | `binder-rpc` | 跟随 NIST 2026 标准 |
