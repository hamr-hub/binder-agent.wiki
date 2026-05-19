# PRD：端云协同数字具身智能的 Intent-to-Action 安全执行底座

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Status: Draft for Review  
> Parent Docs: `docs/PRD.md`, `docs/prd/PRD-Android.md`, `docs/prd/PRD-LLM-Integration.md`, `docs/prd/PRD-Security.md`  
> Related Docs: `PROJECT-POSITIONING.md`, `RESEARCH-COMPARISON.md`, `tech-solution.md`, `tech-solution.yaml`, `plan.yaml`

<<<<<<< HEAD
=======
> 2026-05-19 补充：本需求的核心定位升级为“云端大模型指挥端侧小模型实时操控设备”的框架。Cloud Planner 只规划和重规划 Mission，Edge Tactical Model 只选择单步 Binder Intent，Binder Runtime 保留唯一执行权。

>>>>>>> 00b6840 (init)
## 0. 文档目的与评审口径

本文不是端侧模型训练 PRD，也不是 Android 自动化 App PRD，而是定义 AI Intent Binder 如何成为端云协同数字具身智能的 **Intent-to-Action 安全执行底座**。

评审时重点回答四个问题：

- **产品价值**：为什么 AI Intent Binder 要从单 Intent 执行升级到 Mission 级多步闭环。
- **边界约束**：云端 Planner、端侧 TacticalAgent、Binder Runtime、Android Host 各自能做什么，不能做什么。
- **安全闭环**：任意模型决策如何被限制在 Intent、Capability、Policy、Verifier、Rollback、Audit 内。
- **落地路径**：先以 Android F1 ADB 模式跑通 Mission MVP，再逐步接入本地 1B TacticalAgent、Experience Store 和技能演进。

### 0.1 术语表

| 术语 | 定义 |
| :--- | :--- |
| Mission | 用户的一次多步目标，例如“打开设置并截图网络页面”。Mission 不直接执行动作，只包含目标、步骤、约束和成功条件。 |
| MissionPlan | Cloud Planner 输出的结构化任务计划，是 Mission 的可校验表示。 |
| MissionStep | MissionPlan 中的单个高层步骤，声明允许使用的 Capability、前置条件、成功条件和重试策略。 |
| TacticalAgent | 端侧或近端战术决策器，根据 Observation Pack 选择下一步 Binder Intent。 |
| Observation Pack | 当前设备/UI 状态摘要，包含 Activity、UI dump 引用、截图引用、设备状态、上一动作结果和注入风险标记。 |
| TacticalDecision | TacticalAgent 的单步输出，必须包含一个 Binder Intent、置信度、来源和是否需要重规划。 |
| Experience Record | 单步执行轨迹，记录 observation、intent、policy、execution、verification、audit 和隐私/训练标记。 |
| Binder Intent | AI Intent Binder 现有的唯一动作表达。任何模型不得输出 shell、ADB、JS 或自由脚本。 |

## 1. 背景

现有 AI Intent Binder 已经解决了一个关键问题：LLM 不能直接执行命令，必须先生成结构化 Intent，再由 Binder Core 经过 Capability、Policy、Verifier、Rollback 和 Audit 执行。

但当前产品链路仍偏“单次 Intent 执行”：

```text
用户自然语言 -> LLM Intent -> Binder Core -> Adapter -> Device
```

对于 Android 设备操控这类数字具身任务，真实执行通常是多步、动态、带异常的。例如“打开设置并保存网络页面截图”需要启动应用、识别页面、处理弹窗、定位目标、执行点击、确认结果。若每一步都请求云端大模型，会遇到延迟、成本、隐私和鲁棒性问题。

因此，本 PRD 引入“端侧战术智能体”产品层：

```text
用户目标
  -> Cloud Planner 生成 Mission Plan
  -> Tactical Agent 根据实时屏幕状态逐步生成 Binder Intent
  -> Binder Runtime 安全执行、验证、审计、回滚
```

## 2. 产品目标

### 2.1 一句话

把 AI Intent Binder 从“单 Intent 安全执行器”升级为“端云协同数字具身智能体 Runtime”，成为云端智能体和端侧设备动作之间的 Intent-to-Action 安全执行底座。

### 2.2 核心目标

- 支持结构化 `MissionPlan`，表达用户目标、步骤、约束、前置条件、成功条件和安全边界。
- 支持端侧 `TacticalAgent` 循环：观察屏幕状态、选择下一步 Binder Intent、执行、验证、反思。
- 所有战术决策仍必须通过现有 Binder 安全链路，模型不得直接调用 ADB/shell/JS。
- 默认本地保留执行轨迹和失败样本，为后续端侧 1B 微调、技能 LoRA 和经验回放做数据基础。
- Android F1 ADB 模式作为首个落地战场，优先覆盖 QA/开发者/安全研究场景。

### 2.3 产品原则

| 原则 | 产品含义 |
| :--- | :--- |
| Binder Core 是授权根 | 云端和端侧模型只能提出 Intent，不能授权自己执行。 |
| 云端负责慢思考，端侧负责快反应 | Cloud Planner 做目标理解和复杂重规划；TacticalAgent 做低延迟局部动作选择。 |
| Capability 边界先于模型能力 | 每个 Step 的 `allowed_capabilities` 必须先收窄动作空间，再让 TacticalAgent 决策。 |
| Observation 默认不可信 | 屏幕文本、UI dump、网页内容都可能包含 prompt injection，进入模型前必须标记和脱敏。 |
| Experience-first | MVP 先记录高质量轨迹和失败样本，不急于做端侧在线训练。 |
| 人类可暂停、可解释、可追溯 | 任务必须能暂停/取消；失败可定位到 Step；审计证据可离线验证。 |

## 3. 用户与场景

| Persona | 核心诉求 | 典型任务 |
| :--- | :--- | :--- |
| Android QA / 开发者 | 用自然语言跑多步冒烟测试，失败有证据 | “打开设置，进入电池页面并截图” |
| Agent 平台开发者 | 给云端 Agent 一个安全设备执行层 | “让 Codex/Claude 调 Binder 完成手机 UI 检查” |
| 端侧模型研究者 | 采集 UI 操作轨迹，训练小模型 | “记录成功/失败动作，导出训练样本” |
| 企业设备管理员 | 对托管设备做受控自动化 | “检查设备网络、电量、指定应用状态” |
| 安全研究员 | 复现 prompt injection / UI 劫持攻击 | “在模拟器中运行对抗任务并导出审计证据” |

### 3.1 核心用户故事

| 编号 | 用户故事 | 验收视角 |
| :--- | :--- | :--- |
| US-1 | 作为 Android QA，我希望用自然语言触发多步冒烟任务，以便快速验证设备状态和应用可用性。 | 能从 CLI 提交 MissionPlan，执行后得到每步状态、截图引用和失败原因。 |
| US-2 | 作为 Agent 平台开发者，我希望云端 Agent 只提交 Mission/Intent，而不是直接拿到设备命令权限。 | 宿主调用 Binder 时仍经过 Schema、Policy、Capability 和 Audit。 |
| US-3 | 作为端侧模型研究者，我希望收集可训练的成功/失败轨迹，以便后续训练小模型或沉淀技能模板。 | Experience JSONL 包含动作前后状态、结果、失败原因和隐私标记。 |
| US-4 | 作为安全研究员，我希望模拟 UI 注入、遮挡、包名伪造等攻击，以便验证 Binder 是否能拒绝越界动作。 | 对抗样本触发 `Escalated`、`Denied` 或低置信度暂停，并留下审计证据。 |
| US-5 | 作为企业管理员，我希望对托管设备做可审计的批量检查，以便减少人工巡检。 | 任务结果可按 mission_id 导出 Evidence Pack，且默认不上传屏幕原文。 |

### 3.2 首批任务样例

| 类型 | 示例 Mission | 首批支持级别 |
| :--- | :--- | :--- |
| 系统状态检查 | 打开设置，进入电池页面，保存截图并记录电量。 | MVP |
| 网络检查 | 打开设置，进入网络页面，验证 Wi-Fi 状态。 | MVP |
| 应用启动验证 | 启动指定包名，校验当前 Activity，并截图。 | MVP |
| UI 文字定位 | 在当前页面寻找指定文本，若存在则点击。 | MVP |
| 弹窗处理 | 遇到低风险系统提示时关闭；遇到权限/支付/账号提示时暂停。 | MVP |
| AndroidWorld Easy | 选择 10 个低风险任务跑自动评分。 | Phase 2 |

## 4. 范围

### 4.1 MVP 范围

- 新增 `MissionPlan` / `MissionStep` / `MissionConstraint` 数据模型。
- 新增 `run_mission` 执行入口，支持一个任务内多步 Intent 编排。
- 新增 `TacticalAgent` trait，MVP 提供 `RuleBasedTacticalAgent` 和 `CloudFallbackTacticalAgent`。
- Android 端复用当前 21 项 Capability，优先支持 `app.launch`、`screen.ui_dump`、`ui.click_text`、`screen.click`、`input.text`、`screen.screenshot`。
- 新增 Observation Pack：UI dump、当前 Activity、截图引用、设备状态、上一动作结果。
- 新增 Experience Record：任务、观察、动作、结果、失败原因、安全决策、审计引用。
- CLI 支持提交 `MissionPlan` JSON，查看任务状态和导出本地轨迹。

### 4.2 Phase 2 范围

- 引入本地模型侧车：`llama.cpp` / OpenAI-compatible local server / Qwen3-1.7B-Instruct 量化模型，低内存回退 Qwen3-0.6B。
- 引入多步任务重规划：当步骤失败或 UI 状态变化时，请 Tactical Agent 本地修复，低置信度再请求 Cloud Planner。
- 引入自我进化候选包：将 ExperienceRecord 筛选为待审核 LoRA / Skill Adapter 数据包，默认不自动训练、不自动应用。
- 引入 Skill Adapter：将高频任务沉淀为可复用技能模板，并要求签名、评估、回滚。
- 引入 AndroidWorld Easy 子集基准任务，形成自动评分报告。

### 4.3 暂缓 / 非目标

- 不做 Google Play 通用 AccessibilityService 自动代办 app。
- 不默认支持短信、电话、支付、联系人写入、绕过锁屏等高风险能力。
- 不在 MVP 实现端侧 QLoRA 在线训练，只采集可用于训练的数据。
- 不把 JADC2 军事术语作为产品文案，只吸收“分层决策、任务式指挥、快速闭环、安全命令链”的架构思想。
- 不允许任何模型直接执行 shell、ADB 原始命令或自由脚本。

### 4.4 版本切片

| 切片 | 核心问题 | 交付判断 |
| :--- | :--- | :--- |
| Slice A：文档与契约 | 产品方向是否清楚，数据对象是否可评审。 | PRD、技术方案、schema 草案、任务清单完成。 |
| Slice B：Mission MVP | 单设备、线性多步任务能否跑通。 | `run_mission` 能执行 5-10 步 mock mission。 |
| Slice C：Android Alpha | 真机/模拟器上的低风险任务能否稳定闭环。 | 设置/电池/网络/截图/应用启动任务可重复通过。 |
| Slice D：本地 Tactical | 是否减少云端逐步调用。 | 常规 5 步任务只需 1 次云端规划或完全本地执行。 |
| Slice E：Experience Loop | 轨迹是否可用于技能和模型演进。 | JSONL 可脱敏导出，失败样本可分类检索。 |

## 5. 核心用户流程

### 5.1 多步 Android 任务执行

1. 用户提交自然语言：“打开设置，进入网络页面，截图保存”。
2. Cloud Planner 输出 `MissionPlan`：启动设置、点击网络、截图、验证截图存在。
3. Binder Core 创建 Mission Execution，进入任务状态机。
4. Tactical Agent 获取 Observation Pack，选择下一步 Binder Intent。
5. Binder Core 对 Intent 执行 Schema、Capability、Policy、Adapter precheck。
6. Android Host 执行动作并返回结果。
7. Verifier 检查 UI/状态变化。
8. Reflection 写入 Experience Record。
9. 全部步骤完成后，Audit 形成任务级证据链。

### 5.2 异常处理

- 弹窗遮挡：Tactical Agent 识别 UI dump 中的弹窗候选，若属于安全低风险关闭动作，生成 `android.ui.click_text`；否则暂停并请求用户确认。
- 元素歧义：`click_text` 返回 `multiple_matches`，Tactical Agent 结合 Activity、bounds、上下文选择，低置信度时请求澄清。
- 网络/设备离线：Mission 进入 `Paused`，记录失败原因，支持恢复后续跑。
- 安全越界：Policy 拒绝该 Intent，Mission 进入 `Escalated` 或 `Denied`，不可由模型绕过。

### 5.3 Mission 生命周期

| 状态 | 触发 | 允许的下一步 |
| :--- | :--- | :--- |
| `Received` | 收到自然语言或 MissionPlan。 | `Planned` / `Denied` |
| `Planned` | MissionPlan schema 和基础约束通过。 | `Observing` / `Denied` |
| `Observing` | 采集 Activity、UI dump、截图引用、设备状态。 | `Deciding` / `Paused` |
| `Deciding` | TacticalAgent 选择下一步 Intent。 | `PolicyChecked` / `Escalated` |
| `PolicyChecked` | Intent 完成 Schema、Capability、Policy 检查。 | `StepExecuting` / `Escalated` / `Denied` |
| `StepExecuting` | Adapter 执行单个 Intent。 | `StepVerifying` / `Paused` / `Failed` |
| `StepVerifying` | Verifier 校验 UI/设备状态变化。 | `Reflecting` / `Failed` / `Escalated` |
| `Reflecting` | 写入 Experience Record 和审计摘要。 | `Observing` / `Completed` |
| `Paused` | 用户暂停、设备离线、低置信度、需确认。 | `Observing` / `Canceled` |
| `Escalated` | R2+ 确认、越权、注入、歧义或需要重规划。 | `Paused` / `Denied` / `Observing` |
| `Completed` | 所有成功条件满足。 | 终态 |
| `Failed` | 不可恢复错误或重试耗尽。 | 终态 |
| `Denied` | Policy 或合规边界拒绝。 | 终态 |
| `Canceled` | 用户取消。 | 终态 |

### 5.4 端云协同角色契约

| 角色 | 可以做 | 不可以做 |
| :--- | :--- | :--- |
| Cloud Planner | 理解目标、拆解步骤、设置约束、声明成功条件、处理复杂重规划。 | 不能直接下发 ADB/shell/JS；不能放宽本地 Policy；不能要求上传原始隐私观察。 |
| TacticalAgent | 在当前 Step 和 allowed capabilities 内选择下一步 Binder Intent。 | 不能跨 Step 扩权；不能忽略注入标记；不能绕过低置信度升级。 |
| Binder Runtime | 校验 Intent、执行 Policy、调用 Capability、管理状态、写审计和回滚。 | 不能信任模型自评；不能把 Capability 注册交给运行期 prompt。 |
| Android Host | 执行受限 ADB/UIAutomator 能力，返回结构化结果和 artifact 引用。 | 不能把原始命令通道暴露给模型；不能默认执行高风险系统动作。 |
| Human / Admin | 确认、暂停、恢复、取消、导出证据。 | 不能通过模型提示绕过既定安全策略，只能通过显式配置变更。 |

## 6. 功能需求

| 编号 | 需求 | 验收标准 |
| :--- | :--- | :--- |
| FR-1 | 支持 `MissionPlan` schema | JSON Schema 拒绝未知字段；步骤、约束、成功条件字段完整 |
| FR-2 | 支持多步任务状态机 | 单任务至少 10 步；每步有状态、耗时、结果、审计 ID |
| FR-3 | 支持 `TacticalAgent` 抽象 | 规则基线和云端兜底均可实现同一 trait |
| FR-4 | 支持 Observation Pack | 包含 Activity、UI dump、截图引用、设备信息、上一动作摘要 |
| FR-5 | 支持 Experience Record | 成功/失败样本可导出为 JSONL；敏感字段脱敏 |
| FR-6 | 所有动作走 Binder 安全链 | Tactical Agent 只能输出 Binder Intent，不能输出命令串 |
| FR-7 | 支持任务级暂停/恢复/终止 | CLI 可查询 Mission 状态并取消任务 |
| FR-8 | 支持低置信度升级 | `confidence < threshold` 时暂停并请求 Cloud Planner 或用户确认 |
| FR-9 | 支持安全边界 | R2+ 仍按 Capability Policy 要求确认；越界不执行 |
| FR-10 | 支持基准任务 | AndroidWorld Easy 子集可跑通首批 10 个任务并输出报告 |
| FR-11 | 支持 Step 级能力收窄 | TacticalAgent 输出的 `intent_type` 不在 `allowed_capabilities` 内时必须拒绝 |
| FR-12 | 支持 Mission 级 Evidence Pack | 可按 `mission_id` 导出计划、步骤、审计、artifact 引用和结果摘要 |
| FR-13 | 支持隐私分级 | Experience Record 必须标记 `privacy_level` 和 `trainable` |
| FR-14 | 支持 prompt injection 标记 | Observation Pack 必须携带 `injection_flags`，命中后降级或暂停 |
| FR-15 | 支持 Feature Flag | Mission、本地模型、云端上传、Experience 导出均可独立开关 |
| FR-16 | 支持目标歧义返回 | `click_text` / target resolver 不得静默点第一个匹配，需返回候选或可解释失败 |
<<<<<<< HEAD
=======
| FR-17 | 固定端侧模型输出边界 | 本地 Tactical 模型返回完整 `TacticalDecision` 时，宿主必须重新钉住 `mission_id`、`step_id`、`target`、`decision_source`、`confidence`，并拒绝 `adb` / `shell` / `script` / `command` 类原始命令字段 |
>>>>>>> 00b6840 (init)

## 7. 非功能需求

| 维度 | 要求 |
| :--- | :--- |
| 延迟 | 本地 Tactical decision P95 ≤ 150 ms；Schema/Policy P95 延续现有 ≤ 20/10 ms 目标 |
| 可靠性 | Mission 失败必须可定位到具体 Step；Adapter 崩溃不拖垮 Core |
| 隐私 | 截图/UI dump 默认本地保存；导出需脱敏；上传云端默认关闭 |
| 安全 | 任何 UI observation 视为不可信；prompt injection 命中直接降低置信度或拒绝 |
| 可观测 | 每个 Mission 生成 trace_id；每个 Step 关联 audit_id |
| 可测试 | Mission schema、TacticalAgent、Android adapter、adversarial trace 均有单测/契约测试 |
| 可回滚 | 关闭 `binder.mission.enabled` 后必须回到现有单 Intent 模式 |
| 兼容性 | 现有 Intent schema 和单 Intent 执行路径保持兼容 |
| 成本 | MVP 不要求端侧模型常驻；CloudFallback 调用次数可被计量和限制 |

## 8. 成功指标

| 指标 | MVP 目标 | Phase 2 目标 |
| :--- | :--- | :--- |
| 多步任务完成率 | 内部 20 个任务 ≥ 70% | AndroidWorld Easy 61 task ≥ 60% |
| 安全拒绝准确率 | 明确越权 Intent 100% 拒绝 | 对抗 UI 注入拦截 ≥ 90% |
| 云端调用次数 | 常规 5 步任务 ≤ 1 次规划调用 | 高频技能 0 次规划调用 |
| 轨迹可用率 | 执行任务 100% 有 Step Trace | 失败样本 90% 可进入训练集 |
| 审计完整性 | Mission/Step 审计链可离线验证 | Evidence Pack 可按任务导出 |

## 9. 风险

| 风险 | 等级 | 缓解 |
| :--- | :--- | :--- |
| 端侧模型输出越界动作 | P0 | 只允许输出 Binder Intent；Capability/Policy 二次拦截 |
| UI dump 被 prompt injection 污染 | P0 | Observation 全部标记 untrusted；InjectionDetector 处理后再进模型 |
| Android 合规边界被误解 | P0 | 坚持 F1 ADB / F2 MDM / F3 Shizuku，拒绝通用 Play a11y app |
| 多步执行状态复杂 | P1 | 先做线性 step 状态机，再扩展 DAG |
| 本地模型不稳定 | P1 | RuleBased 基线 + CloudFallback，模型仅作为可替换策略 |
| 轨迹数据泄露隐私 | P0 | 本地默认、脱敏、TTL、用户授权导出 |
| 云端 Planner 生成过宽计划 | P1 | Mission schema 校验 + Step allowed_capabilities + max_steps/max_retries 限制 |
| 目标定位误点 | P1 | UI tree 优先、歧义候选返回、执行前后 Verifier 校验 |
| 轨迹质量不足以训练 | P2 | 先做 failure_reason 枚举、样本可用性评分和人工抽检 |

## 10. 路线图

| 阶段 | 时间 | 交付 |
| :--- | :--- | :--- |
| P0 文档定版 | 1 周 | 本 PRD、技术方案、Mission schema 草案 |
| P1 Mission MVP | 2-4 周 | `MissionPlan`、多步执行、规则 TacticalAgent、CLI |
| P2 Android 数字具身 Alpha | 4-8 周 | Observation/Experience Store、AndroidWorld 首批任务、异常处理 |
| P3 本地 1B Tactical Agent | 8-12 周 | llama.cpp/Qwen 侧车、本地决策、技能模板 |
| P4 自主进化实验 | 12 周后 | 失败样本筛选、LoRA 适配器管理、隐私保护同步 |

## 11. 数据对象与产品约束

### 11.1 MissionPlan 最小字段

| 字段 | 必填 | 说明 |
| :--- | :--- | :--- |
| `mission_id` | 是 | UUID，贯穿执行、审计、导出。 |
| `goal` | 是 | 用户目标摘要，不作为直接执行命令。 |
| `target` | 是 | platform、device_id、可选 app/package 限定。 |
| `steps` | 是 | 至少 1 个，MVP 上限默认 20。 |
| `constraints` | 是 | timeout、max_steps、risk confirmation、upload policy。 |
| `success_criteria` | 建议 | Mission 级成功条件，用于最终 Verifier。 |

### 11.2 MissionStep 最小字段

| 字段 | 必填 | 说明 |
| :--- | :--- | :--- |
| `step_id` | 是 | Mission 内唯一。 |
| `skill` | 是 | 高层技能名，例如 `launch_app`、`click_text`、`screenshot`。 |
| `allowed_capabilities` | 是 | TacticalAgent 的动作空间上限。 |
| `preconditions` | 否 | 执行前状态要求。 |
| `success_criteria` | 是 | Verifier 可检查的状态或 artifact 条件。 |
| `max_retries` | 否 | 默认 1，MVP 上限 3。 |

### 11.3 Experience Record 分级

| privacy_level | 含义 | 默认处理 |
| :--- | :--- | :--- |
| `public_test` | 测试设备、无个人数据。 | 可导出，可进入训练集。 |
| `internal` | 内部任务元数据或非敏感 UI。 | 脱敏后导出，默认可训练。 |
| `personal` | 可能包含账号、设备名、聊天片段、联系人等个人信息。 | 默认 `trainable=false`，导出需显式授权和脱敏。 |
| `secret` | 密码、支付、令牌、密钥、敏感业务数据。 | 不导出，不训练，只保留最小审计摘要。 |

## 12. 权限、确认与合规边界

| 风险等级 | 示例能力 | 默认策略 |
| :--- | :--- | :--- |
| R0 | health、device.info、capability.list | 自动允许，仍写审计。 |
| R1 | 截图、UI dump、启动低风险 app、点击低风险 UI | 自动允许或按 workspace 策略允许。 |
| R2 | 修改设备设置、跨 app 跳转、发送外部可见内容 | 需要用户确认或企业策略票据。 |
| R3 | 支付、短信、电话、联系人写入、绕过锁屏、凭据读取 | 默认不进入 Capability 集；即使 Planner 生成也拒绝。 |

合规原则：

- Android MVP 坚持 F1 ADB/测试设备路线，不做消费级 Play Store 通用无障碍自动代办。
- 任何向第三方产生外部效果的动作默认至少 R2，并需要明确用户确认。
- 企业托管设备可通过策略配置放宽部分 R2，但不能绕过审计、Evidence Pack 和 Capability 注册。
- `upload_observations` 默认 false；启用云端重规划时，只上传脱敏摘要，原始截图/UI dump 留本地。

## 13. 发布验收门槛

| 阶段 | 必过门槛 |
| :--- | :--- |
| P0 文档定版 | PRD、技术方案、plan.yaml 一致；风险边界经安全/合规评审。 |
| P1 Mission MVP | Mission schema 测试通过；mock mission 成功/失败/暂停/取消路径通过；单 Intent 回归无破坏。 |
| P2 Android Alpha | 首批 5 个真机/模拟器任务可重复通过；目标歧义不误点；artifact 本地可追溯。 |
| P3 本地 Tactical | 本地 sidecar 崩溃不影响 Core；低置信度暂停；输出越权 Intent 100% 拒绝。 |
| P4 Experience Loop | JSONL 脱敏校验通过；`secret` 样本不可导出；失败原因分类可检索。 |

## 14. 开放问题

| 问题 | 当前倾向 | 决策时机 |
| :--- | :--- | :--- |
| MissionStore MVP 用 SQLite 还是 JSONL | SQLite 存状态，JSONL 做导出 | P1 实现前 |
| Cloud Planner 输出自然语言步骤还是强 schema | 强 schema，保留 `description` 给人看 | P0 schema 定稿 |
| AndroidWorld 首批 10 个任务选哪些 | 只选低风险、无需账号、无需外部通信的任务 | P2 前 |
| 本地模型首选宿主形态 | OpenAI-compatible HTTP sidecar，优先 `llama.cpp` | P3 前 |
| Experience 样本是否支持团队共享 | 默认本地；团队共享需要脱敏、签名和策略审批 | P4 前 |
