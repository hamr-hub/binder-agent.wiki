# AI Intent Binder 项目定位：端云协同数字具身智能的安全执行底座

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Status: Draft for Review

## 一句话定位

AI Intent Binder 不是一个简单的“AI 控屏幕”工具，也不是端侧 1B 模型训练框架本身，而是面向端云协同智能体的 **Intent-to-Action 安全执行底座**：云端大模型负责理解目标和生成高层任务计划，端侧战术智能体负责实时状态判断和动作翻译，Binder Runtime 负责把每一步执行约束在可验证、可回滚、可审计的 Capability 边界内。

## 当前项目最适合站住的位置

本项目已经具备三类核心资产：

- **强约束执行管线**：`binder-llm` 只输出 Intent，`binder-core` 通过 Schema、Capability Registry、Policy Engine、Execution State Machine、Verifier、Rollback、Audit 逐层约束执行。
- **Android 数字具身接口**：`binder-host-android` 以 ADB/UIAutomator 为 MVP 路线，支持 21 项 Android Capability，符合当前 PRD 中“不做 Google Play 通用 Accessibility 自动化 app”的合规边界。
- **安全和合规文档体系**：现有 PRD、安全、合规、Threat Model、Observability、Testing Strategy 已经围绕 prompt injection、Capability 注册、哈希链审计、Evidence Pack 建立了系统化约束。

因此，本项目的最佳定位不是“做一个端侧模型”，而是：

> **云端大模型与端侧 1B 战术模型之间的任务绑定层、能力边界层和安全审计层。**

## 与用户思考过程的映射

| 思考关键词 | 本项目中的落点 | 结论 |
| :--- | :--- | :--- |
| 大模型慢思考，小模型快反应 | `binder-llm` 做 Intent/计划抽取，新增 `TacticalAgent` 做逐步决策 | Binder 成为大小模型衔接协议和执行管线 |
| JADC2 式任务式指挥 | 云端只下达目标、约束、步骤候选；端侧根据屏幕实时状态执行 | 采用“任务式指挥”思想，但限定在民用设备自动化与安全控制语境 |
| 端侧 1B 自主进化 | 新增 Experience Store / Reflection / Skill Adapter 管理 | Phase 2 先采集失败样本，Phase 3 再接 LoRA/本地模型 |
| 命令安全最高优先级 | 现有 7 层防御 + Policy Engine + Audit Hash Chain | 安全模块不可被模型绕过，所有动作必须来自 Capability |
| Android 操控是数字具身入门 | 当前 Android Host 已是 F1 ADB 模式 | Android 是本项目验证端侧战术智能体的第一主战场 |

## 产品边界

### 是什么

- 一个跨平台设备控制 Runtime。
- 一个云端任务计划和端侧战术执行之间的标准协议层。
- 一个安全命令链：Capability 注册、权限决策、执行验证、失败回滚、不可篡改审计。
- 一个用于采集 Android 操作轨迹、失败案例和安全基准的数字具身实验平台。

### 不是什么

- 不是 Google Play 上架的通用 Accessibility 自动代办 app。
- 不是允许 LLM 直接输出 shell/ADB/JS 的自由执行器。
- 不是绕过锁屏、支付、短信、电话、联系人等系统安全边界的工具。
- 不是 MVP 阶段就要完成端侧 QLoRA 在线微调的训练平台。
- 不是军用系统；JADC2 只作为“分层决策、任务式指挥、快速闭环”的架构类比。

## 推荐产品命名层次

| 层级 | 推荐名称 | 职责 |
| :--- | :--- | :--- |
| L1 云端战略层 | Cloud Planner | 自然语言理解、任务分解、复杂异常重规划 |
| L2 端侧战术层 | Tactical Agent | 屏幕/UI 状态理解、下一步动作决策、异常处理 |
| L3 安全执行层 | Binder Runtime | Intent 校验、Policy、Capability 执行、Verifier、Rollback、Audit |
| L4 平台适配层 | Host Adapter | Android/Browser/Desktop 原生动作执行 |

## 核心价值主张

1. **实时性**：常规任务不再每步请求云端，端侧战术层可以在本地循环决策。
2. **安全性**：端侧模型只产生 Binder Intent，不直接执行命令；所有动作经过 Policy 和 Capability 二次校验。
3. **隐私性**：屏幕截图、UI dump、失败轨迹默认本地保存并脱敏，只有摘要或用户授权样本上传。
4. **可进化**：执行轨迹天然形成训练数据，后续可用于本地技能 LoRA、离线微调和群体经验蒸馏。
5. **可商业化**：Binder 将模型能力、平台权限和合规证据拆开，适合 QA、企业设备管理、安全研究、Agent 平台集成。

## 近期战略判断

短期不应急于把 1B 模型直接塞进 Android 设备里训练。更务实的路线是：

1. 先把 **Mission Plan → 多步 Binder Intent 执行** 跑通。
2. 用规则基线或云端小模型模拟 Tactical Agent，沉淀数据结构和状态机。
3. 再引入本地 `llama.cpp` / Qwen2.5-1.5B 侧车进程，替代规则基线。
4. 最后把失败样本、经验回放、LoRA 适配器管理接入安全审核链。

这条路线最贴合当前代码资产，也避免一上来被模型训练、端侧算力和合规问题拖住。
