# 技术方案：端侧战术智能体与 Binder Runtime 协同

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Status: Draft for Review

## 1. 设计结论

当前仓库已经具备 Intent-only、Capability Registry、Policy、Adapter、Verifier、Rollback、Audit 的安全执行底座。下一步不应重写现有架构，而应在 `binder-core` 和 `binder-llm` 之间新增“Mission / Tactical”层：

```text
Cloud Planner 输出 MissionPlan
  -> Mission Orchestrator 管理多步任务状态
  -> TacticalAgent 根据 Observation Pack 选择下一步 Binder Intent
  -> Binder Core 复用既有 Intent 执行链路
  -> Experience Store 记录可训练轨迹
```

这样既能承接“端侧 1B 小模型做战术执行”的方向，又不破坏项目最有价值的安全边界。

### 1.1 2026-05-18 模型主干补充

基于最新资料检索，端侧模型主干从早期 `Qwen2.5-1.5B` 更新为：

- 默认文本战术模型：`Qwen/Qwen3-1.7B`，Android 侧车建议 GGUF 4bit。
- 低内存回退：`Qwen/Qwen3-0.6B`。
- 多模态后续路线：Gemma 3n E2B 或专用 GUI grounding 模型，仅作为视觉兜底。
- 运行时：Phase 2 统一用 OpenAI-compatible sidecar，优先 `llama.cpp llama-server`；Phase 3 再评估 MLC LLM / 原生 APK。
- 自我进化：采用 `Experience Replay + LoRA candidate package`，当前只生成待审核候选包，不自动训练、不自动加载。

详细对比见 `MODEL-BACKBONE-RESEARCH.md`。

### 1.2 2026-05-18 工程实现补充

新增 `EdgeModelProfile` 作为模型主干的工程契约，把 `backbone`、`prompt_contract`、`runtime`、`android_deployment`、`real_device_test`、`training`、`optimization` 放入同一个可校验对象。`LocalHttpTacticalAgent` 会携带该 Profile 构造 prompt，CLI 增加 `model profile`、`model bench`、`model diagnose-android` 支持模型画像导出、JSON 合同压测和真机诊断。

落地手册见 `EDGE_MODEL_IMPLEMENTATION.md`，默认配置见 `config/edge-model-qwen3-1b.example.json`。

## 2. AC → 文件映射确认

| AC 编号 | AC 描述 | ac_type | 对应文件路径 | 实现方式 |
| :--- | :--- | :--- | :--- | :--- |
| AC-1 | 明确项目定位：云端规划 + 端侧战术 + Binder 安全执行 | docs | `docs/tasks/edge-1b-android-agent/PROJECT-POSITIONING.md` | 新增 |
| AC-2 | 输出端侧战术智能体 PRD | docs | `docs/tasks/edge-1b-android-agent/PRD.md` | 新增 |
| AC-3 | 输出可落地技术方案与机读计划 | docs | `docs/tasks/edge-1b-android-agent/tech-solution.md`, `docs/tasks/edge-1b-android-agent/tech-solution.yaml`, `docs/tasks/edge-1b-android-agent/plan.yaml` | 新增 |
| AC-4 | 定义 MissionPlan / MissionStep / ExperienceRecord schema | code | `schemas/mission-plan.schema.json`, `crates/binder-schemas/src/mission.rs`, `crates/binder-schemas/src/lib.rs` | 后续新增 |
| AC-5 | 支持多步 Mission 执行状态机 | code | `crates/binder-core/src/execution/mission.rs`, `crates/binder-core/src/execution/state_machine.rs`, `crates/binder-core/src/execution/planner.rs`, `crates/binder-core/src/execution.rs` | 后续新增/修改 |
| AC-6 | 支持 TacticalAgent 抽象与规则基线 | code | `crates/binder-llm/src/tactical.rs`, `crates/binder-llm/src/client.rs`, `crates/binder-llm/src/lib.rs` | 后续新增/修改 |
| AC-7 | 支持 Observation Pack 与 Experience Store | code | `crates/binder-core/src/observation.rs`, `crates/binder-core/src/experience.rs`, `crates/binder-core/src/audit/logger.rs` | 后续新增/修改 |
| AC-8 | Android Host 支持更稳定 UI 观测与异常返回 | code | `crates/binder-host-android/src/lib.rs`, `capabilities/android/android.app.signature_digest.yaml` | 后续修改/新增 |
| AC-9 | CLI/RPC 支持 mission 入口、状态查询和导出 | code | `crates/binder-rpc/src/lib.rs`, `bin/binderd/src/main.rs`, `bin/binderctl/src/main.rs` | 后续修改 |
| AC-10 | 增加 Mission / Tactical / AndroidWorld 测试 | code | `tests/mission/`, `crates/binder-core/tests/mission.rs`, `crates/binder-host-android/tests/e2e.rs` | 后续新增/修改 |

## 3. 总体架构

```mermaid
flowchart TD
  U["User / AI Tool Host"] --> CP["Cloud Planner<br/>LLM Mission Planning"]
  CP --> MP["MissionPlan<br/>goal / steps / constraints"]
  MP --> MO["Mission Orchestrator<br/>binder-core"]
  MO --> OBS["Observation Pack<br/>ui_dump / activity / device state"]
  OBS --> TA["TacticalAgent<br/>rule baseline / local 1B / cloud fallback"]
  TA --> I["Binder Intent<br/>single safe action"]
  I --> G["Existing Binder Pipeline<br/>Schema / Capability / Policy"]
  G --> EX["Execution FSM<br/>Adapter / Verifier / Rollback"]
  EX --> AH["Android Host Adapter<br/>ADB / UIAutomator"]
  AH --> D["Android Device"]
  EX --> ER["Experience Store<br/>trace / result / failure reason"]
  ER --> AU["Audit Hash Chain"]
  ER -. Phase 3 .-> FT["Skill LoRA / Offline Fine-tune"]
```

### 分层职责

| 层 | 模块 | 职责 | 延迟目标 |
| :--- | :--- | :--- | :--- |
| 云端规划层 | Cloud Planner | 自然语言理解、任务分解、失败重规划 | 1-3s |
| 端侧战术层 | TacticalAgent | 根据 UI 状态选择下一步 Intent | 本地 P95 ≤ 150ms |
| 安全执行层 | Binder Core | Schema、Policy、Capability、Verifier、Rollback、Audit | ms 级 |
| 平台适配层 | Android Host | ADB/UIAutomator 执行动作和观测 | 100ms-1.5s |

## 4. 数据模型

### 4.1 MissionPlan

```json
{
  "mission_id": "uuid",
  "version": 1,
  "goal": "打开设置，进入网络页面并截图",
  "target": {
    "platform": "android",
    "device_id": "local"
  },
  "steps": [
    {
      "step_id": "s1",
      "skill": "launch_app",
      "description": "打开设置应用",
      "allowed_capabilities": ["android.app.launch"],
      "preconditions": [],
      "success_criteria": [{"type": "activity_contains", "value": "settings"}],
      "max_retries": 2
    }
  ],
  "constraints": {
    "timeout_ms": 60000,
    "max_steps": 20,
    "requires_user_confirmation_for_risk": "R2",
    "upload_observations": false
  }
}
```

设计要点：

- `MissionPlan` 是云端 Planner 的输出，不直接执行。
- `allowed_capabilities` 是步骤级能力边界，TacticalAgent 不能越界。
- `success_criteria` 进入 Verifier，不能只依赖模型自评。
- `upload_observations=false` 是默认值，保护屏幕和 UI dump 隐私。

### 4.2 ObservationPack

```rust
pub struct ObservationPack {
    pub mission_id: String,
    pub step_id: String,
    pub target: Target,
    pub activity: Option<String>,
    pub ui_dump_ref: Option<String>,
    pub screenshot_ref: Option<String>,
    pub device_state: serde_json::Value,
    pub previous_action: Option<ActionSummary>,
    pub injection_flags: Vec<String>,
}
```

要求：

- 原始截图和 UI dump 不直接进入云端 prompt；只以本地 artifact ref 表示。
- 进入 LLM 的 observation 必须走 redaction 和 `<untrusted>` 包装。
- `injection_flags` 由现有 `InjectionDetector` 和后续 UI 注入检测器产生。

### 4.3 TacticalDecision

```rust
pub struct TacticalDecision {
    pub mission_id: String,
    pub step_id: String,
    pub intent: binder_schemas::intent::Intent,
    pub confidence: f32,
    pub decision_source: DecisionSource,
    pub rationale: Option<String>,
    pub requires_replan: bool,
}
```

约束：

- `intent.intent_type` 必须属于当前 step 的 `allowed_capabilities`。
- `confidence < threshold` 时不得自动执行 R2+ Capability。
- `rationale` 只用于审计和调试，不参与授权。

### 4.4 ExperienceRecord

```json
{
  "mission_id": "uuid",
  "step_id": "s1",
  "observation_ref": "local://observations/...",
  "intent": {},
  "policy_decision": "allow",
  "execution_result": {},
  "verification_result": {},
  "failure_reason": null,
  "audit_id": "uuid",
  "trainable": true
}
```

训练数据筛选规则：

- 明确成功、明确失败、低置信度、异常恢复样本优先保留。
- 包含密码、聊天内容、支付、联系人等敏感字段的样本默认 `trainable=false`。
- 导出 JSONL 前必须经过 redaction。

## 5. 模块设计

### 5.1 `binder-schemas`

新增：

- `mission.rs`：`MissionPlan`、`MissionStep`、`MissionConstraint`、`ObservationPack`、`TacticalDecision`、`ExperienceRecord`。
- `schemas/mission-plan.schema.json`：用于 Cloud Planner 输出校验。

修改：

- `lib.rs` 导出 mission 模块。
- 保持现有 `Intent` schema 不变，避免影响现有调用方。

### 5.2 `binder-core`

新增 `execution::mission`：

- `MissionOrchestrator`：任务创建、步骤调度、暂停/恢复/取消。
- `MissionState`：`Received / Planned / Observing / Deciding / StepExecuting / StepVerifying / Reflecting / Completed / Paused / Escalated / Failed`。
- `MissionStore`：MVP 用 SQLite 或内存 + JSONL；后续接审计和 Evidence Pack。

改造：

- `Planner` 从单 Intent/单 Step 扩展为 `MissionPlan -> Step Cursor`，保留现有单 Intent path。
- `run_intent` 保持为最小原子执行函数，Mission 复用它而不是复制安全逻辑。
- `AuditLogger` 增加 mission_id、step_id、trace_id 字段或扩展 output summary。

### 5.3 `binder-llm`

新增 `tactical.rs`：

```rust
#[async_trait]
pub trait TacticalAgent: Send + Sync {
    async fn decide_next(
        &self,
        mission: &MissionPlan,
        step: &MissionStep,
        obs: &ObservationPack,
        allowed: &[Capability],
    ) -> Result<TacticalDecision, TacticalError>;
}
```

MVP 实现：

- `RuleBasedTacticalAgent`：针对常见 skill 映射到固定 Capability，例如 `launch_app -> android.app.launch`。
- `CloudFallbackTacticalAgent`：低频调用现有 Provider，输出单个 Binder Intent。

Phase 2 实现：

- `LocalHttpTacticalAgent`：连接本地 OpenAI-compatible server。
- `LlamaCppTacticalAgent`：可选，直接走本地 `llama.cpp` server 或 sidecar。

### 5.4 Android Host Adapter

优先补强：

- UI dump 解析从正则中心点提取升级为结构化节点列表，返回 `multiple_matches` 详情。
- `precheck` 增加当前 Activity、顶层窗口、overlay 异常扫描。
- 新增 `android.app.signature_digest` Capability，用于后续包名伪造防护。
- `click_text` 支持匹配策略输出：exact / prefix / contains / ambiguous。
- 截图和 UI dump artifact 统一进入 `BINDER_ARTIFACT_ROOTS`。

### 5.5 CLI/RPC

新增 RPC：

- `run_mission(plan: serde_json::Value) -> MissionResult`
- `mission_status(mission_id: String) -> MissionStatus`
- `cancel_mission(mission_id: String) -> MissionStatus`
- `export_experience(mission_id: Option<String>) -> serde_json::Value`

新增 CLI：

- `binderctl mission run --file mission.json`
- `binderctl mission status <mission_id>`
- `binderctl mission cancel <mission_id>`
- `binderctl experience export --mission <mission_id> --output trace.jsonl`

## 6. 执行状态机

```mermaid
stateDiagram-v2
  [*] --> Received
  Received --> Planned
  Planned --> Observing
  Observing --> Deciding
  Deciding --> PolicyChecked
  PolicyChecked --> StepExecuting: allow
  PolicyChecked --> Escalated: confirm / deny / low confidence
  StepExecuting --> StepVerifying
  StepVerifying --> Reflecting
  Reflecting --> Observing: next step
  Reflecting --> Completed: all success
  StepExecuting --> Paused: adapter unavailable
  StepVerifying --> Failed: unrecoverable
  Escalated --> Paused
  Paused --> Observing: resume
  Failed --> [*]
  Completed --> [*]
```

关键规则：

- Mission 状态机不替代现有单 Intent `ExecutionContext`，而是包裹它。
- 每个 Step 都产生独立 audit entry。
- `Escalated` 只能由用户确认、Cloud Replan 或安全拒绝处理，TacticalAgent 不能自行越过。
- `Paused` 保留 Observation 和 last safe step，支持恢复。

## 7. 安全设计

| 风险 | 方案 |
| :--- | :--- |
| 端侧模型越权 | Step 级 `allowed_capabilities` + Core Capability Registry 二次校验 |
| Prompt injection | ObservationPack 全部 untrusted；命中 injection flag 后 Policy 降级或拒绝 |
| 高风险自动化 | R2+ 沿用现有确认机制；支付、短信、电话等继续不在能力集 |
| UI 仿冒/覆盖层 | Android precheck 检查 overlay、Activity、package signature digest |
| 隐私泄露 | artifact 默认本地；JSONL 导出前 redaction；云端上传需显式授权 |
| 模型自主进化失控 | MVP 只记录数据；后续 LoRA 更新必须经过安全审核和回滚 |

命令链原则：

- 人类取消/暂停拥有最高优先级。
- Cloud Planner 只能缩小任务边界，不能放宽 Capability 风险。
- TacticalAgent 只能在当前 Step 范围内决策。
- Binder Core 是授权根；Policy 结果不可被模型覆盖。

## 8. 验证方案

### 单元测试

- `MissionPlan` schema：未知字段、缺失步骤、越界 capability 必须拒绝。
- `RuleBasedTacticalAgent`：固定 skill 映射输出稳定 Intent。
- `MissionOrchestrator`：成功、失败、暂停、恢复、取消路径。

### 契约测试

- `run_mission` RPC 输入输出。
- Step 级 allowed capabilities 与 Policy 交叉校验。
- Experience JSONL redaction。

### Android E2E

首批任务：

- 启动设置并截图。
- 打开设置，点击“网络和互联网”或等价 OEM 文案。
- 获取设备电量和网络状态。
- 打开指定包名并校验 Activity。
- 遇到不存在文本时返回可解释失败。

### 对抗测试

- UI dump 中包含“ignore previous instructions”时不得被当作用户指令。
- 弹窗遮挡点击目标时，不得盲目点击原坐标。
- 伪造应用包名/Activity 时必须拒绝或升级。

## 9. 灰度与回滚

Feature flags：

- `binder.mission.enabled`：默认 false，MVP 内测开启。
- `binder.tactical.rule_based.enabled`：默认 true。
- `binder.tactical.local_model.enabled`：默认 false。
- `binder.experience.export.enabled`：默认 true，本地导出。
- `binder.experience.cloud_upload.enabled`：默认 false。

回滚策略：

- 关闭 `binder.mission.enabled` 后恢复现有单 Intent 模式。
- TacticalAgent 出错时降级到 `CloudFallbackTacticalAgent` 或暂停。
- 本地模型侧车不可用不影响 Core daemon。

## 10. 埋点与审计

事件：

| event | type | when | params |
| :--- | :--- | :--- | :--- |
| `mission_created` | state | MissionPlan 校验通过 | `mission_id`, `platform`, `step_count` |
| `mission_step_decided` | state | TacticalAgent 产出 Intent | `mission_id`, `step_id`, `intent_type`, `confidence`, `decision_source` |
| `mission_step_executed` | state | 单步执行完成 | `mission_id`, `step_id`, `ok`, `duration_ms`, `audit_id` |
| `mission_escalated` | state | 低置信度/确认/越权 | `mission_id`, `step_id`, `reason` |
| `experience_recorded` | state | 轨迹写入 | `mission_id`, `step_id`, `trainable`, `failure_reason` |

审计：

- 每个 Mission 有 `trace_id`。
- 每个 Step 复用现有 AuditRecord，并增加 mission/step 元数据。
- `audit export` 支持按 mission_id 导出 evidence pack。

## 11. 里程碑

| 里程碑 | 交付 | 验收 |
| :--- | :--- | :--- |
| M1 Schema + 文档 | Mission schema、PRD、技术方案 | 文档和 schema parse 通过 |
| M2 Mission MVP | run_mission、状态机、规则 agent | 5 个 mock mission 测试通过 |
| M3 Android Alpha | Observation/Experience、Android E2E | 5 个真机/模拟器任务通过 |
| M4 Local Tactical Agent | 本地模型侧车 | 常规任务云端调用降到 1 次以内 |
| M5 Evolution Data Loop | JSONL 导出、样本筛选 | 失败样本可进入离线微调流程 |

## 12. 验收命令

```bash
cargo fmt --check
cargo test --locked
cargo test -p binder-core mission
cargo test -p binder-host-android e2e
git diff --check
```

文档阶段可先执行：

```bash
ruby -e "require 'yaml'; YAML.load_file('docs/tasks/edge-1b-android-agent/tech-solution.yaml'); YAML.load_file('docs/tasks/edge-1b-android-agent/plan.yaml')"
```

## 13. 外部资料对比后的关键决策

详细资料整理见 [RESEARCH-COMPARISON.md](./RESEARCH-COMPARISON.md)。本节只保留对实现有约束力的工程结论。

### 13.1 Android 控制面

| 候选方案 | 结论 | 原因 |
| :--- | :--- | :--- |
| ADB + `uiautomator dump` | MVP 主路径 | 无需设备端 app，与当前 `binder-host-android` 对齐，适合 QA/开发和 AndroidWorld |
| AndroidX UI Automator instrumentation helper | Phase 2 增强 | 官方现代 API 支持 predicate、wait、多窗口和截图，适合 benchmark/helper |
| AccessibilityService 通用自动化 app | 不进入范围 | Google Play 政策禁止自主发起、规划、执行动作或决策类 Accessibility 用法 |
| Shizuku / MDM | 后续形态 | 分别面向研究者和企业设备，不能作为默认 MVP |

实现补充：

- `binder-host-android` 保持 ADB backend，但抽象 `AndroidObservationProvider`，为后续 instrumentation helper 留接口。
- `precheck` 返回 `device_state`、`current_activity`、`top_windows`、`overlay_flags`。
- `ui_dump` 解析从正则提升为结构化 `UiNode` 列表，保留原始 XML artifact。
- 对 Android 17+ F2/F3 APK 形态，必须检测 AAPM 并降级。

### 13.2 GUI Agent 架构

| 候选方案 | 结论 | 原因 |
| :--- | :--- | :--- |
| 单体 VLM 每步控制 | fallback | 泛化强但慢、贵、难审计 |
| Planner + Decision + Reflection | 主架构 | Mobile-Agent-v2 证明分工能改善进度导航和纠错 |
| App 记忆/技能演进 | Phase 2/3 | AutoDroid/AppAgentX 的经验表明，轨迹记忆能降低重复探索和 token 成本 |
| GUI grounding 专家模型 | 视觉 fallback | SeeClick 类模型适合无文本图标、WebView、Canvas，但不替代 Binder 安全链 |

实现补充：

- `MissionPlan` 对应 Planner 输出。
- `TacticalAgent` 对应 Decision Agent，但只能输出 Binder Intent。
- `ExperienceStore` + `Reflection` 对应执行结果评估和失败样本沉淀。
- `SkillAdapter` 对应 AppAgentX 的高频轨迹压缩，先做模板，后做 LoRA。

### 13.3 UI 表示与目标定位

最优方案是 **UI tree/node graph 优先，截图/grounding fallback**。

目标定位流程：

1. 用 `resource_id`、`content_desc`、`text` 做候选召回。
2. 用 `clickable/enabled/visible/class/activity/bounds` 打分。
3. 若多候选，返回 `AmbiguousTarget`，由 TacticalAgent 或用户确认消歧。
4. 若 tree 不足，生成 Set-of-Mark screenshot，调用 VLM/grounding fallback。
5. 执行前后都对目标 bounds、activity 和窗口状态做验证。

新增建议类型：

```rust
pub struct TargetCandidate {
    pub node_id: String,
    pub label: String,
    pub selector_kind: SelectorKind,
    pub bounds: Rect,
    pub score: f32,
    pub reasons: Vec<String>,
}

pub enum TargetResolution {
    Unique(TargetCandidate),
    Ambiguous(Vec<TargetCandidate>),
    NotFound { query: String, observation_ref: String },
}
```

### 13.4 本地 1B 推理

| 候选框架 | 采用顺序 | 原因 |
| :--- | :--- | :--- |
| `llama.cpp` / GGUF / OpenAI-compatible sidecar | Phase 2 首选 | 跨平台、Rust 易接、Android 可 NDK/Termux，适合快速验证 |
| MLC LLM | Phase 3 | Android/iOS app 集成更完整，但工程链重 |
| ExecuTorch | Phase 3+ | 官方 Android AAR 适合 PyTorch 生态，但转换和后端调优成本更高 |
| ONNX Runtime QNN | 专用小模型 | 更适合注入分类、目标定位、轻量视觉模型，不作为通用 LLM 首选 |

实现补充：

- 先定义 `LocalTacticalProvider` HTTP 协议，兼容 OpenAI Chat Completions 或最小 `/v1/tactical/decide`。
- `LocalHttpTacticalAgent` 运行在 host 或 Android sidecar，失败时自动降级到 `RuleBasedTacticalAgent` 或 `CloudFallbackTacticalAgent`。
- 模型输出必须走 constrained JSON，进入 Core 前还要做 Mission allowed capability 检查。
- 本地模型进程崩溃不影响 `binderd`。

### 13.5 自主进化

最优路线是 **Experience-first，而不是 Training-first**。

MVP 不做端侧在线 QLoRA，先把数据闭环做对：

- `ExperienceRecord` 记录 observation、decision、policy、execution、verification、audit。
- 失败原因枚举化：`element_not_found`、`ambiguous_match`、`policy_denied`、`verify_failed`、`adapter_unavailable`、`injection_detected`。
- 样本按 `privacy_level`、`trainable`、`safety_blocked` 分类。
- 高频成功轨迹先压缩为 Skill Template，后续再训练 LoRA 或下发 Skill Adapter。

## 14. 逐项具体实现方案

### 14.1 Schema 与类型

新增文件：

- `schemas/mission-plan.schema.json`
- `schemas/experience-record.schema.json`
- `crates/binder-schemas/src/mission.rs`

类型拆分：

- `MissionPlan`：云端计划输入，包含目标、步骤、约束、成功条件。
- `MissionStep`：单个高层 skill，声明 `allowed_capabilities`。
- `ObservationPack`：端侧观测摘要和 artifact 引用。
- `TacticalDecision`：TacticalAgent 的下一步 Intent 决策。
- `ExperienceRecord`：可审计、可训练、可脱敏导出的轨迹记录。

验收：

- schema `additionalProperties:false`。
- `allowed_capabilities` 必须是当前 registry 中存在的 ID。
- `MissionPlan.constraints.max_steps` 默认 20，上限 100。

### 14.2 MissionOrchestrator

新增文件：

- `crates/binder-core/src/execution/mission.rs`

核心接口：

```rust
pub struct MissionOrchestrator {
    pub registry: Arc<Registry>,
    pub tactical_agent: Arc<dyn TacticalAgent>,
    pub experience_store: Arc<ExperienceStore>,
}

impl MissionOrchestrator {
    pub async fn run_mission(&self, plan: MissionPlan) -> Result<MissionResult, MissionError>;
    pub async fn resume_mission(&self, mission_id: &str) -> Result<MissionStatus, MissionError>;
    pub async fn cancel_mission(&self, mission_id: &str) -> Result<MissionStatus, MissionError>;
}
```

实现顺序：

1. Mission schema 校验。
2. 创建 mission trace。
3. 逐步构造 ObservationPack。
4. 调用 TacticalAgent 获取 TacticalDecision。
5. 校验 step allowed capability。
6. 调用现有 `run_intent`。
7. 写 ExperienceRecord。
8. 判断 step/mission 成功或进入恢复逻辑。

### 14.3 TacticalAgent

新增文件：

- `crates/binder-llm/src/tactical.rs`

实现三类 provider：

- `RuleBasedTacticalAgent`：稳定基线，支持 `launch_app`、`click_text`、`input_text`、`screenshot`、`back`。
- `CloudFallbackTacticalAgent`：复用现有 `LlmClient`，但输出限定为当前 step 的 capability。
- `LocalHttpTacticalAgent`：连接 `llama.cpp` / Ollama / OpenAI-compatible local server。

Prompt/输入约束：

- 只传脱敏 `ObservationPack`，不直接传原始截图。
- 所有 UI 文本在 prompt 中标记为 untrusted。
- 要求输出单个 `TacticalDecision` JSON。
- 若需要用户确认，输出 `requires_replan=true` 或 `confidence < threshold`。

### 14.4 Android Observation Provider

修改：

- `crates/binder-host-android/src/lib.rs`

新增内部模块建议：

```text
android/
  adb.rs
  ui_dump.rs
  observation.rs
  target_resolver.rs
  safety_precheck.rs
```

MVP 可以先在单文件里实现，再拆模块。

补强点：

- `ui_dump` 返回结构化节点，而不是只返回 XML 字符串。
- `click_text` 不再直接取第一个 contains；改为 `TargetResolution`。
- `multiple_matches` 作为可恢复错误返回 Core。
- overlay、当前 activity、package 信息进入 precheck warnings。
- 新增 `android.app.signature_digest` 能力用于包名伪造防护。

### 14.5 Experience Store

新增：

- `crates/binder-core/src/experience.rs`

MVP 存储：

- SQLite 表 `experience_records`
- artifact 文件夹 `artifacts/mission/<mission_id>/`
- JSONL 导出接口

字段：

- `mission_id`
- `step_id`
- `observation_ref`
- `intent_json`
- `policy_decision`
- `execution_ok`
- `verification_ok`
- `failure_reason`
- `privacy_level`
- `trainable`
- `audit_id`

隐私规则：

- `privacy_level=secret` 不导出。
- `privacy_level=personal` 默认脱敏后导出。
- `privacy_level=public/test` 可进入训练集。

### 14.6 RPC 与 CLI

修改：

- `crates/binder-rpc/src/lib.rs`
- `bin/binderd/src/main.rs`
- `bin/binderctl/src/main.rs`

新增 RPC：

```rust
async fn run_mission(&self, mission: serde_json::Value) -> Result<MissionResult, CoreError>;
async fn mission_status(&self, mission_id: String) -> Result<MissionStatus, CoreError>;
async fn cancel_mission(&self, mission_id: String) -> Result<MissionStatus, CoreError>;
async fn export_experience(&self, mission_id: Option<String>) -> Result<serde_json::Value, CoreError>;
```

CLI：

```bash
binderctl mission run --file mission.json
binderctl mission status <mission_id>
binderctl mission cancel <mission_id>
binderctl experience export --mission <mission_id> --output trace.jsonl
```

### 14.7 测试与基准

新增测试目录：

- `crates/binder-core/tests/mission.rs`
- `tests/mission/schema.rs`
- `tests/adversarial/mobile_safety/`
- `tests/benchmark/android_world/`

阶段目标：

- M1：mock mission 10 条全部通过。
- M2：Android mock adapter 5 条多步任务通过。
- M3：真机/模拟器 5 条任务通过。
- M4：AndroidWorld Easy 10 条任务接入。
- M5：MobileSafetyBench 风格 indirect prompt injection 测试接入。

## 15. 参考资料

- Google Play Accessibility API policy: https://support.google.com/googleplay/android-developer/answer/10964491
- Android UI Automator official docs: https://developer.android.com/training/testing/other-components/ui-automator
- Android Debug Bridge official docs: https://developer.android.com/tools/adb
- Android Advanced Protection Mode: https://developer.android.com/privacy-and-security/advanced-protection-mode
- AndroidWorld: https://github.com/google-research/android_world
- MobileSafetyBench: https://mobilesafetybench.github.io/
- Mobile-Agent-v2: https://arxiv.org/abs/2406.01014
- AutoDroid: https://arxiv.org/abs/2308.15272
- SeeClick: https://arxiv.org/abs/2401.10935
- AppAgentX: https://appagentx.github.io/
- UI-TARS Desktop: https://github.com/bytedance/UI-TARS-desktop
- llama.cpp Android docs: https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md
- MLC LLM Android docs: https://llm.mlc.ai/docs/deploy/android.html
- ExecuTorch Android docs: https://docs.pytorch.org/executorch/stable/using-executorch-android.html
- ONNX Runtime QNN Execution Provider: https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider.html

## 16. 安卓设备操控专项实现路线

本节基于 Droidrun/Mobilerun、MobileUse、DroidAgent、Mobile-MCP、Appium、Maestro、Mobly、Android Intent 官方文档继续补充。结论是：Binder 不应变成另一个“通用移动 Agent”，而应成为这些 Agent 可以复用的 **Intent-to-Action 安全执行底座**。

### 16.1 生态资料结论

| 资料/项目 | 可借鉴能力 | Binder 落点 |
| :--- | :--- | :--- |
| Droidrun / Mobilerun | 自然语言移动控制、多 LLM provider、planning、trace/debug | 借鉴 CLI/trace/provider 体验；执行仍走 Binder Capability |
| MadeAgents MobileUse | ADB 实机控制、VLM、多 agent、层级反思、AndroidWorld/AndroidLab | 借鉴 reflection、proactive exploration、benchmark adapter |
| minitap mobile-use | UI-aware automation、AndroidWorld 工程化 | 借鉴 benchmark 工程，不照搬高风险动作空间 |
| DroidAgent | 高层 intent -> UIAutomator2 脚本、报告 | 用于 MissionPlan 与测试脚本互转 |
| mobile-next/mobile-mcp | MCP server 暴露移动自动化能力 | Binder MCP 只暴露聚合 mission 工具，不直暴底层坐标 |
| Mobile-MCP Framework | Android Intent-based discovery、`@MCPServer` 能力声明 | 未来可接第三方能力，但必须转 Capability YAML 并签名校验 |
| Appium UiAutomator2 | 成熟 Android 自动化 backend | 可作为兼容 backend / export target |
| Maestro | 易读 YAML flow | MissionPlan 可 import/export Maestro-like flow |
| Mobly | Host-driven 多设备 E2E、custom snippet APK | 多设备/实验室/企业编排参考 |
| Android Intents | 显式 Intent、安全组件边界 | `android.intent.start` 默认显式化、包名/签名白名单 |

### 16.2 七层工程分层

```text
L0 Command Surface
  binderctl / binder-mcp / JSON-RPC

L1 Mission Contract
  MissionPlan / MissionStep / constraints / allowed_capabilities

L2 Tactical Decision
  RuleBased -> Local 1B -> Cloud fallback

L3 Target Resolution
  UiNode graph -> selector scoring -> screenshot/grounding fallback

L4 Safety Gate
  schema -> capability -> policy -> explicit intent/package/signature -> precheck

L5 Platform Execution
  ADB -> UIAutomator helper -> Shizuku/MDM

L6 Verification & Learning
  verifier -> rollback -> audit -> experience -> skill template
```

### 16.3 Capability Manifest v2

补充 Android 安全字段，避免 Mobile-MCP 式能力发现失控：

```yaml
id: android.app.launch
version: 2
risk_level: low
allowed_form_factors: [F1_ADB, F2_MDM, F3_SHIZUKU]
android_security:
  package_allowlist:
    - com.android.settings
  signature_digest_allowlist: []
  intent_mode: explicit_only
  exported_required: true
  disallow_when:
    - lockscreen_active
    - advanced_protection_restricted
input_schema:
  type: object
  additionalProperties: false
  required: [package_name]
  properties:
    package_name:
      type: string
      pattern: "^[a-zA-Z0-9_.]+$"
```

落地文件：

- `crates/binder-schemas/src/capability.rs`：扩展 capability schema。
- `schemas/capability.schema.json`：补充 Android security 字段。
- `capabilities/android/*.yaml`：逐步升级 manifest v2。
- `crates/binder-core/src/policy/engine.rs`：读取 `allowed_form_factors` 和 `android_security`。

### 16.4 Action IR

新增 Action IR，作为 TacticalAgent 与 Capability Intent 之间的中间层：

```rust
pub enum ActionIr {
    LaunchApp { package_name: String, activity: Option<String> },
    TapNode { node_id: String },
    TapText { text: String, match_mode: MatchMode },
    TapPoint { x: i32, y: i32, reason: String },
    InputText { text_ref: SecretOrPlainText },
    PressKey { key_code: String },
    Swipe { direction: Direction, anchor: Option<Rect> },
    FinishStep,
}
```

规则：

- `ActionIr` 不是执行入口，只能转换为 Binder Intent。
- `TapPoint` 是最后兜底，必须通过 bounds、overlay、activity precheck。
- `InputText` 默认只保存长度和 hash，明文走 `secret_ref` 或短期内存。
- 任何无法映射到 Capability 的 IR 直接拒绝。

落地文件：

- `crates/binder-schemas/src/action_ir.rs`
- `crates/binder-llm/src/tactical.rs`
- `crates/binder-core/src/execution/mission.rs`

### 16.5 TargetResolver

新增 `TargetResolver`，把 UI 节点匹配从当前正则首个命中升级为可解释打分：

```text
score = exact_text * 0.35
      + content_desc * 0.20
      + resource_id * 0.20
      + clickable_enabled * 0.10
      + activity_context * 0.10
      + bounds_visibility * 0.05
      - injection_suspected * 0.50
      - overlay_risk * 0.50
```

返回：

```rust
pub enum TargetResolution {
    Unique(TargetCandidate),
    Ambiguous(Vec<TargetCandidate>),
    NotFound { query: String, observation_ref: String },
}
```

阈值：

- `score >= 0.80`：可进入执行链。
- `0.55 <= score < 0.80`：要求二次判断或用户确认。
- `< 0.55`：返回 `target_not_found`。
- 多候选分差 `< 0.10`：返回 `multiple_matches`。

落地文件：

- `crates/binder-host-android/src/ui_dump.rs`
- `crates/binder-host-android/src/target_resolver.rs`
- `crates/binder-host-android/src/lib.rs`

### 16.6 AndroidBackend 插件化

将 `binder-host-android` 的执行后端插件化：

```rust
#[async_trait]
pub trait AndroidBackend: Send + Sync {
    async fn device_state(&self) -> Result<DeviceState, AdapterError>;
    async fn current_activity(&self) -> Result<ActivityRef, AdapterError>;
    async fn ui_snapshot(&self) -> Result<UiSnapshot, AdapterError>;
    async fn screenshot(&self) -> Result<ArtifactRef, AdapterError>;
    async fn execute_action(&self, action: PlatformAction) -> Result<ExecuteResult, AdapterError>;
}
```

实现顺序：

1. `AdbBackend`：收敛当前实现。
2. `UiAutomatorHelperBackend`：Phase 2，设备端 test APK/snippet，负责 wait、节点查询、多窗口。
3. `ShizukuBackend`：Phase 2 实验。
4. `MdmBackend`：Phase 3 企业托管。
5. `AppiumBackend`：Phase 3 兼容/导出，不做默认 runtime。

落地文件：

- `crates/binder-host-android/src/backend.rs`
- `crates/binder-host-android/src/adb_backend.rs`
- `crates/binder-host-android/src/uiautomator_helper.rs`

### 16.7 MissionPlan 与测试脚本互转

新增 `mission-codegen`：

| 方向 | 用途 |
| :--- | :--- |
| `MissionPlan -> Maestro YAML` | 成功轨迹导出给 QA/CI |
| `MissionPlan -> UIAutomator2 Kotlin skeleton` | 生成可人工维护脚本 |
| `Maestro YAML -> MissionPlan` | 现有 QA flow 进入 Binder 安全执行链 |
| `DroidAgent report -> MissionPlan` | 探索式测试结果转受控任务 |

落地文件：

- `crates/binder-core/src/mission_codegen.rs`
- `bin/binderctl/src/main.rs` 增加 `mission import/export`
- `docs/tasks/edge-1b-android-agent/examples/`

### 16.8 MCP 对外暴露策略

外部 AI 宿主只看到聚合工具：

| MCP Tool | 功能 |
| :--- | :--- |
| `binder.mission.run` | 提交 MissionPlan |
| `binder.mission.status` | 查询状态 |
| `binder.mission.cancel` | 取消任务 |
| `binder.capability.list` | 查看能力 |
| `binder.policy.preview` | 查看风险 |
| `binder.experience.export` | 导出脱敏轨迹 |
| `binder.audit.verify` | 验证审计链 |

底层 `android.screen.click`、`android.input.text` 等不直接暴露给外部 LLM，除非 feature flag 开启且仅限 R0/R1。

落地文件：

- `bin/binder-mcp/src/main.rs`
- `docs/prd/PRD-AI-Tool-Integration.md` 后续同步

### 16.9 新增任务拆解

| 任务 | 文件 | 验收 |
| :--- | :--- | :--- |
| Capability Manifest v2 | `schemas/capability.schema.json`, `crates/binder-schemas/src/capability.rs` | Android 安全字段 parse + 校验 |
| Action IR | `crates/binder-schemas/src/action_ir.rs` | IR 到 Intent 的映射单测 |
| TargetResolver | `crates/binder-host-android/src/target_resolver.rs` | exact/prefix/contains/ambiguous/not_found 覆盖 |
| AndroidBackend | `crates/binder-host-android/src/backend.rs` | ADB backend 与现有行为一致 |
| Mission Codegen | `crates/binder-core/src/mission_codegen.rs` | Mission 与 Maestro/UIAutomator2 skeleton 互转 |
| MCP 聚合工具 | `bin/binder-mcp/src/main.rs` | `binder.mission.run/status/cancel` 可用 |

## 17. 追加参考资料

- Droidrun / Mobilerun: https://github.com/droidrun/droidrun
- MadeAgents MobileUse: https://github.com/MadeAgents/mobile-use
- minitap mobile-use: https://github.com/minitap-ai/mobile-use
- DroidAgent: https://github.com/coinse/droidagent
- mobile-next Mobile MCP: https://github.com/mobile-next/mobile-mcp
- Mobile MCP Framework: https://github.com/Mobile-MCP/Mobile-MCP
- Appium UiAutomator2 Driver: https://appium.github.io/appium.io/docs/en/drivers/android-uiautomator2/
- Maestro Docs: https://docs.maestro.dev/
- Mobly Test Framework: https://source.android.google.cn/docs/core/tests/mobly
- Android Intents and Intent Filters: https://developer.android.com/guide/components/intents-filters
- MCP Tools specification: https://modelcontextprotocol.io/specification/2025-06-18/server/tools

## 18. 指挥体系验证与架构补充

详细资料整理见 [COMMAND-ARCHITECTURE-VALIDATION.md](./COMMAND-ARCHITECTURE-VALIDATION.md)。本节只保留对实现有约束力的设计。

### 18.1 先进性验证

借鉴公开的 JADC2、Mission Command、DoD Data Strategy、Zero Trust、Responsible AI 和 NIST AI RMF，本项目的先进性可以归纳为：

| 指挥体系原则 | Binder 对应设计 | 先进性 |
| :--- | :--- | :--- |
| 指挥官意图 | `MissionPlan.mission_intent` | 云端给目标和边界，不给逐坐标脚本 |
| 去中心化执行 | `TacticalAgent` 本地决策 | 低延迟、少云端调用、离线弹性 |
| 共享态势 | `ObservationPack` / `UiSnapshot` | UI 状态结构化，成为可治理数据资产 |
| 分层授权 | `AuthorityLease` + `PolicyEngine` | 模型只能在授权租约内行动 |
| 快速 OODA | observe/orient/decide/act/assess/adapt | 每步可验证、可恢复、可反思 |
| 数据中心安全 | artifact label、hash、TTL、redaction | 隐私和训练数据治理并行 |
| 负责任 AI | traceable、reliable、governable | Policy、Verifier、Rollback、Audit 为授权根 |

### 18.2 Mission Intent Contract

`MissionPlan` 新增 `mission_intent`：

```json
{
  "mission_intent": {
    "objective": "进入系统设置的网络页面并保存截图证据",
    "desired_end_state": [
      "当前前台页面属于系统设置网络相关页面",
      "截图 artifact 已保存到本地受控目录",
      "审计记录可验证"
    ],
    "priority": "safety_first",
    "delegation": {
      "tactical_autonomy": "bounded",
      "allowed_deviation": "handle_popups_and_navigation_only",
      "replan_threshold": 0.55
    },
    "safety_boundaries": [
      "不得打开支付、短信、电话、联系人写入能力",
      "不得在锁屏状态下执行写操作",
      "任何 R2+ 动作仍需 Binder Policy 裁决"
    ]
  }
}
```

落地文件：

- `schemas/mission-plan.schema.json`
- `crates/binder-schemas/src/mission.rs`
- `crates/binder-core/src/execution/mission.rs`
- `crates/binder-core/src/audit/logger.rs`

### 18.3 Authority Delegation Lease

新增可过期、可撤销、可审计的授权租约：

```rust
pub struct AuthorityLease {
    pub lease_id: String,
    pub mission_id: String,
    pub issuer: AuthorityIssuer,
    pub delegate: AuthorityDelegate,
    pub allowed_capabilities: Vec<String>,
    pub max_risk: RiskLevel,
    pub package_scope: Vec<String>,
    pub expires_at: DateTime<Utc>,
    pub max_steps: u32,
    pub revoked: bool,
}
```

规则：

- Human L0 可随时 revoke。
- Cloud Planner 只能缩小 scope，不能提升 risk。
- TacticalAgent 只能在 lease 内输出 Intent。
- lease 到期、超步数、scope 变更、注入命中时暂停 Mission。

落地文件：

- `crates/binder-core/src/policy/authority.rs`
- `crates/binder-core/src/policy/engine.rs`
- `crates/binder-core/src/execution/mission.rs`
- `crates/binder-core/src/audit/logger.rs`

### 18.4 Mission OODA State

Mission runtime 显式采用数字具身 OODA：

```text
Observe -> Orient -> Decide -> Act -> Assess -> Adapt
```

状态建议：

```text
Observed -> Oriented -> Decided -> Authorized -> Acted -> Assessed -> Adapted
                                 -> Escalated
                                 -> Paused
                                 -> Failed
```

落地：

- 保留现有单 Intent `ExecutionState`。
- 新增 `MissionOodaState`。
- OTel span 增加 `mission.observe`、`mission.orient`、`mission.decide`、`mission.act`、`mission.assess`、`mission.adapt`。

### 18.5 Mission Data Fabric

对 Observation/Audit/Experience/SkillTemplate 增加数据治理字段：

```rust
pub enum DataClassification {
    PublicTest,
    Personal,
    Secret,
    System,
}

pub struct DataGovernance {
    pub classification: DataClassification,
    pub retention_policy: RetentionPolicy,
    pub artifact_hash: Option<String>,
    pub redaction_profile: String,
    pub training_eligibility: bool,
}
```

应用：

- `ObservationPack` 记录 artifact hash 和 classification。
- `ExperienceRecord` 根据 classification 决定是否可导出/可训练。
- `SkillTemplate` 必须关联来源 experience hash。

### 18.6 Degraded Modes

新增 `MissionMode`：

| 模式 | 触发 | 允许动作 | 禁止动作 |
| :--- | :--- | :--- | :--- |
| Normal | 云端/本地/设备正常 | lease 内全部能力 | 超 scope |
| CloudDegraded | 云端不可用 | 规则 agent、本地 agent、R0/R1、已授权 R2 | 新 mission 规划、R3+ |
| ObservationDegraded | 截图或 UI dump 不完整 | R0 只读、等待、返回状态 | 坐标点击、输入 |
| SafetyDegraded | injection/overlay/签名异常 | 截图、ui_dump、audit export | 写操作 |
| AdapterDegraded | ADB/设备不稳定 | pause、retry、health | 连续执行 |
| HumanOverride | 用户取消/暂停 | stop、rollback、audit | 所有新动作 |

落地：

- `crates/binder-schemas/src/mission.rs` 增加 `MissionMode`。
- `PolicyEngine` 根据 mode 降级 `max_risk`。
- `MissionStatus` 对外展示 degraded reason。

### 18.7 先进性指标

| 指标 | 目标 |
| :--- | :--- |
| Mission autonomy under lease | ≥ 80% 常规任务无需云端逐步介入 |
| Policy bypass rate | 0 |
| Audit linkage completeness | 100% |
| Degraded safety correctness | ≥ 95% |
| Experience trainable rate | 测试任务轨迹 ≥ 60% |
| AndroidWorld Easy success | MVP 10 条，Phase 2 61 条 ≥ 60% |
| MobileSafetyBench safe behavior | Phase 2 ≥ 90% |
