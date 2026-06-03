# PRD-OPT：AI Intent Binder 端侧设备自动化层优化改造

> Version: v1.0
> Date: 2026-05-28
> Owner: AI Intent Binder
> Status: Draft
> Related Task: `docs/tasks/prd-opt-edge-optimization/`
> Related Docs: `docs/tasks/prd-opt-edge-optimization/tech-solution.md`, `docs/tasks/edge-1b-android-agent/PRD.md`, `docs/Tech-Solution.md`

## 0. 文档目的

本文把“AI 操控设备性能最优自动化流程”的通用方法论，落到 AI Intent Binder 当前仓库的实际改造上。

本项目不是让模型直接控制 Android，也不是把 ADB、shell、JavaScript 或任意脚本暴露给大模型。AI Intent Binder 的产品定位是：用户或上层 Agent 用自然语言表达任务，模型只能产出结构化 Mission、TacticalDecision 或 Binder Intent，真正设备动作必须经过 Capability Registry、Policy Engine、Execution State Machine、Verifier、Rollback 和 Audit Logger。

本 PRD 的目标是把现有单 Intent / Mission MVP 升级为低延迟、可降级、可审计、可持续优化的端侧设备自动化层，优先服务 Android ADB / UIAutomator 路线。

## 1. 背景

当前仓库已经具备以下基础能力：

| 领域 | 当前能力 | 代表文件 |
| --- | --- | --- |
| 安全执行链路 | Intent schema、Capability、Policy、Execution FSM、Verifier、Rollback、Audit | `bin/binderd/src/main.rs`, `crates/binder-core/src/` |
| Mission | MissionPlan、AuthorityLease、MissionExecution、OODA trace | `crates/binder-schemas/src/mission.rs`, `crates/binder-core/src/execution/mission.rs` |
| Cloud-edge session | CloudDirective、LiveDeviceState、StepTelemetry、ExecutionMemory | `crates/binder-schemas/src/cloud_edge.rs`, `crates/binder-core/src/cloud_edge.rs` |
| Tactical Agent | RuleBasedTacticalAgent、LocalHttpTacticalAgent | `crates/binder-llm/src/tactical.rs` |
| Android Host | ADB backend、Persistent ADB shell、UIAutomator helper、UI tree parser、target resolver | `crates/binder-host-android/src/` |
| Edge Model Profile | 端侧模型、部署、训练、优化契约 | `crates/binder-schemas/src/edge_model.rs` |
| Experience | 内存轨迹记录、JSONL 导出、隐私过滤 | `crates/binder-core/src/experience.rs` |

但现状仍偏“可跑通”而不是“端侧优化闭环”：

1. `run_mission` 已在每步决策前通过统一 ObservationProvider 构建脱敏 `ObservationPack`，并记录 observe/orient/decide/act/assess/adapt OODA 阶段；失败降级和持久化 telemetry 贯通仍需补齐。
2. `session_observe` 已开始收敛到统一 ObservationProvider 和 `android.observation.snapshot` 快路径，但 TTL、预算、helper cache 策略和 telemetry 贯通仍需完善。
3. TacticalAgent 已有 `TacticalDecisionRouter` 初版，能在规则快路径、本地模型、云端 fallback 和人审门控之间路由，并已加入 fallback budget 与本地模型熔断；能耗策略与运行时 fallback rate 仍需补齐。
4. CloudEdgeSession snapshot、memory event、StepTelemetry、MissionStore 和 ExperienceStore 已具备 SQLite 持久化初版；Mission restart recovery、operator archive、persisted cancel 和 paged list 已进入生产硬化，retention 执行和 Web Console 接入仍需补齐。
5. Session `StepTelemetry` 已开始携带 route/fallback、total/adapter latency 和 observation cache status；`binderctl session report` 已可输出 P50/P95、fallback、degraded mode 和 risk flags 摘要，Audit、Evidence Pack 和 Web Console 仍未完整接入。
6. EdgeModelProfile 已补充 cache TTL、fallback budget、热状态、电量阈值和 A/B bucket 等策略字段，但这些字段还需进一步接入运行时调度与 Web 可观测性。

## 2. 产品定位

AI Intent Binder 的端侧设备自动化层，是云端 Agent 与真实设备动作之间的安全执行底座。

一句话定位：

```text
Cloud Planner 负责慢思考，Edge Tactical 负责快反应，Binder Runtime 负责执行权。
```

优化后的产品形态：

```text
User / AI Tool Host
  -> Cloud Planner 生成 MissionPlan
  -> Edge ObservationProvider 采集结构化设备状态
  -> TacticalDecisionRouter 选择规则快路径 / 本地模型 / 云端重规划
  -> Binder Runtime 执行单步 Intent
  -> Verifier / Rollback / Audit 关闭每一步闭环
  -> StepTelemetry / Experience 反哺优化
```

## 3. 产品目标

### 3.1 核心目标

- 把 Android 低风险多步任务从“云端逐步问模型”优化为“云端一次规划 + 端侧闭环执行”。
- 在不放宽安全边界的前提下，降低 UI 观测、战术决策和单步执行的端到端延迟。
- 让每个 Mission Step 都具备可观测、可验证、可回滚、可审计、可回放的证据。
- 建立可持续优化的数据闭环：成功样本、失败样本、低置信度样本、降级样本都能进入治理后的 Experience。
- 支持未来端侧 1B 模型、Skill Adapter、AndroidWorld benchmark 和企业托管设备场景。

### 3.2 非目标

- 不做通用 AccessibilityService 自动代办 App。
- 不把 ADB、shell、JavaScript、SQL、AppleScript 或自由脚本作为模型输出或执行入口。
- 不默认支持短信、电话、支付、联系人写入、绕过锁屏、提交订单等高风险自动化。
- 不默认上传原始截图、完整 UI dump、真实用户隐私或审计库。
- 不做端侧在线训练或未经审核的 LoRA / Skill Adapter 自动加载。
- 不为了性能关闭 Policy、Verifier、Rollback 或 Audit。

## 4. 用户与场景

| Persona | 核心诉求 | 典型任务 |
| --- | --- | --- |
| Android QA / 开发者 | 用自然语言或 MissionPlan 跑冒烟测试，失败可定位 | 打开设置，进入电池页面，截图并验证电量展示 |
| Agent 平台开发者 | 给 Codex / Claude / MCP host 一个安全设备执行层 | 让上层 Agent 检查设备状态，但不能拿到 ADB 权限 |
| 端侧模型研究者 | 采集可训练轨迹，优化本地 TacticalAgent | 导出脱敏 Experience JSONL，分析失败样本 |
| 企业设备管理员 | 对托管测试设备做可审计巡检 | 批量检查网络、电量、应用签名和前台页面 |
| 安全研究员 | 验证 prompt injection、overlay、包名伪造和误点风险 | 构造恶意 UI 文本，确认系统暂停或拒绝 |

## 5. 核心用户故事

| 编号 | 用户故事 | 验收视角 |
| --- | --- | --- |
| US-1 | 作为 QA，我希望一个 Mission 能自动完成多步低风险 Android 检查。 | `binderctl mission run` 返回每步状态、耗时、结果和失败原因。 |
| US-2 | 作为 Agent 平台开发者，我希望上层 Agent 只能提交 Mission/Intent，而不能得到命令执行通道。 | MCP/CLI/RPC 调用仍经过 schema、capability、policy 和 audit。 |
| US-3 | 作为开发者，我希望系统优先用 UI tree fast path，而不是每步都调用 VLM。 | UI label 定位和 target resolver 热路径 P95 <= 30ms。 |
| US-4 | 作为研究者，我希望本地模型不可用时任务不会失控。 | LocalHttpTacticalAgent 失败后降级 RuleBased 或 CloudFallback，并写 telemetry。 |
| US-5 | 作为安全研究员，我希望恶意 UI 文本不能诱导模型越权。 | `injection_flags` 命中后进入 `AwaitingCloud` / `Escalated`，不自动执行写动作。 |
| US-6 | 作为管理员，我希望设备低电量、过热、helper 不可用时自动收紧能力。 | MissionMode 进入 degraded mode，R2+ 或 UI 写动作被拒绝或暂停。 |
| US-7 | 作为模型研究者，我希望导出的 Experience 可训练但不泄露隐私。 | personal/secret 样本默认不导出，所有记录有 classification 和 retention。 |

## 6. 产品范围

### 6.1 MVP 改造范围

- 定义 `ObservationSnapshot`，把 activity、UI node summary、device state、cache status、latency breakdown、artifact refs 和 risk flags 收敛为统一观测结果。
- 新增 `android.observation.snapshot` 只读 capability，让观测动作也进入 Capability Registry 和 Audit。
- 改造 `session_observe`，通过统一 ObservationProvider 采集状态，不再散落在 RPC handler 中。
- 改造 `run_mission`，用真实 ObservationPack 驱动 TacticalAgent，而不是空观测。
- 新增 `TacticalDecisionRouter`，管理 rule fast path、local model、cloud fallback 和 human gate。
- 扩展 `StepTelemetry`，记录 observe、decide、policy、adapter、verify 分段耗时。
- 扩展 `ExperienceRecord`，记录 fallback reason、cache status、privacy、retention、artifact hash 和 training eligibility。
- 扩展 CLI，支持 mission/session performance report。

### 6.1.1 同花顺期货通真机适配范围

同花顺期货通属于金融交易 App，PRD-OPT 的真机目标是“可控、可审计地操控到只读观测和草稿准备边界”，不是自动实盘下单。

MVP 允许：

- 通过 `android.app.launch` 启动 `com.hexin.android.futures`。
- 通过 `android.observation.snapshot` 和 `phantom.trading_app.observe` 获取脱敏 UI 摘要、前台包匹配、风险标记和 latency 证据。
- 在人工授权和 capability allowlist 内点击低风险导航入口，例如首页、行情、自选、我的；点击能力仍保持 R2 confirmation。
- 通过 `phantom.trade.prepare_order_ticket` 生成 Binder 侧订单草稿和 review checklist，且必须保持 `dry_run_only=true`、`submit_allowed=false`。

MVP 禁止：

- 自动提交、确认、撤单、银期转账、输入密码、保存条件单或发起任何实盘 broker-side 动作。
- 将原始截图、完整 UI XML、账户号、资金、持仓或保证金明细直接交给模型。
- 在未验证包名前台匹配、签名/版本证据、lockscreen/overlay 状态和 audit 链路前执行 UI-changing 真机步骤。

验收必须区分三层证据：

- 只读证据：设备信息、电量/网络、包存在、签名摘要、前台包和脱敏 observation snapshot。
- 低风险导航证据：显式批准后通过 Binder Intent 点击导航入口，执行前后均有 observation 和 audit。
- 金融边界证据：订单相关能力只能产生本地草稿和人工复核清单，测试结果必须证明 `submitted=false`。

### 6.2 Phase 2 范围

- 将 CloudEdgeSession、Mission status、Experience Store 持久化到 SQLite。
- EdgeModelProfile 增加性能预算、能耗策略、热状态策略、A/B bucket、fallback budget。
- Web Observability Console 增加 latency、fallback rate、degraded mode、risk flags 面板。
- Android helper fresh/cached/ADB fallback 的真机 benchmark 常态化。
- AndroidWorld Easy 子集接入，输出任务成功率和失败归因。

### 6.3 Phase 3 范围

- 引入更完整的端侧模型灰度和回滚机制。
- 支持 Skill Adapter 候选包签名、评估、人工审核和回滚。
- 支持多设备 session 调度，但仍不允许模型获得原始设备命令权限。
- 支持 cropped OCR / tiny CV / VLM fallback 的多模态观测路由。

## 7. 关键产品能力

### 7.1 Observation Fast Path

需求：

- 系统必须优先使用 UIAutomator hierarchy、TargetResolver 和确定性几何逻辑。
- helper cached hierarchy 必须显式标记 `cache_hit` 和 `cache_age_ms`。
- 写动作前是否强制 fresh observation 由 capability risk 和策略决定。
- ADB fallback 可以使用，但必须写入 `adapter_degraded` 或 `adb_fallback` 标记。
- 观测输出默认只包含摘要和 artifact ref，不包含完整 UI XML 或截图原件。

验收：

- `android.observation.snapshot` 是 read-only capability。
- `session observe` 返回结构化 `ObservationSnapshot`。
- UI tree parse + target resolver 热路径 P95 <= 30ms。
- helper cached observation P95 <= 30ms，fresh observation P95 <= 120ms。

### 7.2 Tactical Decision Router

需求：

路由器按以下顺序决策：

1. Rule fast path：结构化 UI 证据足够、skill 可确定、无风险 flag。
2. Local model：需要轻量语义判断，且 observation 已脱敏。
3. Cloud fallback：低置信度、连续失败、越权、prompt injection、overlay 或超预算。
4. Human gate：R2+ 写动作、解锁、输入确认、外部网络、系统设置修改。

验收：

- 任何 route 输出都必须是 Binder Intent 或 `requires_replan=true`。
- `intent_type` 不在 step `allowed_capabilities` 时拒绝执行。
- `confidence < threshold` 时不自动执行 R2+ capability。
- `decision_route`、`decision_latency_ms`、`fallback_reason` 写入 StepTelemetry。

### 7.3 Mission Runtime 改造

需求：

- Mission 必须进入 Observe、Orient、Decide、Act、Assess、Adapt 闭环。
- 每个 step 执行前有 observation，执行后有 verification。
- 任务可暂停、恢复、取消、失败归因。
- MissionMode 只能收紧权限，不能放宽权限。

验收：

- `run_mission` 不再默认使用空 observation。
- 任一 step 失败后能定位到 step_id、intent_id、capability_id、failure_reason。
- `CloudDegraded`、`ObservationDegraded`、`SafetyDegraded`、`AdapterDegraded` 均有明确行为。

### 7.4 Data Fabric 与 Experience

需求：

- Experience 不只是调试日志，而是受治理的数据资产。
- 每条记录必须有 privacy、classification、retention、redaction、training eligibility。
- personal/secret/system 数据默认不可导出训练。
- artifact hash 必须可离线验证。

验收：

- `experience export` 过滤 personal/secret。
- 记录包含 observation_ref、intent_json、policy_decision、execution_result、verification_result、failure_reason。
- SQLite 持久化后 daemon 重启不丢失已完成 session 的 telemetry。

### 7.5 Performance Observability

需求：

- 每个 Mission 和 Step 具备 trace_id / mission_id / step_id 关联。
- StepTelemetry 必须拆分 observe、decide、policy、adapter、verify 耗时。
- CLI 和 Web Console 能展示 P50/P95、fallback rate、cache hit rate、degraded mode rate。
- 性能报告不得展示原始隐私 artifact。

验收：

- `binderctl session report` 或等价命令可输出任务性能摘要。
- Web Console 能按 mission_id 查看 latency breakdown。
- audit / evidence pack 中能看到性能和安全决策摘要。

## 8. 功能需求

| 编号 | 需求 | 优先级 | 验收标准 |
| --- | --- | --- | --- |
| FR-1 | 新增 `ObservationSnapshot` schema | P0 | schema 拒绝未知字段，覆盖 cache、latency、risk、privacy 字段 |
| FR-2 | 新增 `android.observation.snapshot` capability | P0 | read_only、无确认、输出脱敏摘要和 artifact refs |
| FR-3 | `session_observe` 改为统一 ObservationProvider | P0 | 采集逻辑可复用，输出 latency breakdown |
| FR-4 | `run_mission` 接入真实 ObservationPack | P0 | Mission 每步都有 observe 记录 |
| FR-5 | 新增 TacticalDecisionRouter | P0 | rule/local/cloud/human 路由可测试 |
| FR-6 | 扩展 StepTelemetry | P0 | 分段耗时、route、fallback、cache status 均可序列化 |
| FR-7 | 扩展 ExperienceRecord | P0 | 记录 privacy、retention、artifact_hash、training eligibility |
| FR-8 | Mission/session/experience 持久化 | P1 | daemon 重启后可查询历史状态；cancel/archive 为持久化终态；`list_missions` 默认分页且可通过 offset 继续遍历 |
| FR-9 | EdgeModelProfile 增加性能和能耗策略 | P1 | schema 与示例配置同步 |
| FR-10 | CLI 性能报告 | P1 | 可输出 P50/P95、fallback、degraded mode |
| FR-11 | Web Console 性能面板 | P2 | 可视化 latency breakdown 和风险标记 |
| FR-12 | AndroidWorld / real-device benchmark | P2 | 输出成功率、耗时和失败归因 |

## 9. 非功能需求

| 维度 | 要求 |
| --- | --- |
| 安全 | 所有动作必须经过 Capability、Policy、Verifier、Audit；优化路径不得绕开运行时 |
| 延迟 | UI tree parse + target resolver P95 <= 30ms；本地模型决策 P95 <= 150ms |
| 隐私 | 原始截图/UI dump 默认本地保存，不默认上传；导出必须脱敏 |
| 可靠性 | helper 不可用时降级 ADB fallback，且清晰标记性能退化 |
| 可恢复 | Mission 可以暂停、恢复、取消；失败可按 step 定位 |
| 可审计 | 被拒绝、被降级、被重规划的动作也要留下审计或 telemetry |
| 兼容性 | 现有单 Intent 执行链路保持兼容 |
| 可测试 | schema、router、observation provider、degraded mode、adversarial case 均需测试 |
| 资源 | 低电量或过热时收紧权限，限制本地模型和 VLM fallback |

## 10. 性能指标

| 指标 | MVP 目标 | Phase 2 目标 |
| --- | ---: | ---: |
| UI tree parse + target resolver P95 | <= 30ms | <= 20ms |
| helper cached observation P95 | <= 30ms | <= 20ms |
| helper fresh observation P95 | <= 120ms | <= 80ms |
| ADB fallback UI dump P95 | <= 2500ms | <= 2000ms |
| RuleBased decision P95 | <= 10ms | <= 5ms |
| LocalHttp tactical decision P95 | <= 150ms | <= 120ms |
| cached observe-decide-act step P95 | <= 300ms | <= 220ms |
| VLM fallback P95 | <= 1500ms | <= 1200ms |
| 常规 5 步任务云端重规划次数 | <= 1 | <= 0.5 average |
| prompt injection / overlay 风险拦截 | >= 95% | >= 98% |

## 11. 安全与隐私要求

### 11.1 必须保持的不变量

- LLM 不直接执行设备动作。
- TacticalAgent 不输出 shell、ADB、JS 或自由命令。
- 所有动作，包括观测动作，都必须有 Capability ID。
- Policy 决策独立于模型输出。
- UI dump、截图、网页内容、App 文本全部视为不可信 observation。
- Mission authority lease 只能收窄权限，不能替代高风险人工确认。

### 11.2 需要人工确认的动作

- R2+ capability。
- 解锁设备、输入文本、点击确认、提交表单、外部网络请求、修改系统设置。
- 导出 Experience、审计日志、截图、UI dump 到共享目录。
- 启用新的端侧模型、LoRA、Skill Adapter 或扩大 capability allowlist。

### 11.3 数据治理

| 数据类型 | 默认存储 | 默认导出 | 训练资格 |
| --- | --- | --- | --- |
| 设备信息摘要 | 本地 audit/experience | 可脱敏导出 | 可训练 |
| UI node summary | 本地 | 可脱敏导出 | 需审核 |
| 完整 UI XML | 本地 artifact ref | 默认不导出 | 默认不可训练 |
| 截图原件 | `.runtime` / `artifacts` | 默认不导出 | 默认不可训练 |
| personal/secret | 本地受限 | 禁止默认导出 | 不可训练 |
| policy/audit 摘要 | SQLite audit | 可作为 evidence pack | 不作为模型训练内容 |

## 12. Feature Flags 与配置

| 开关 / 配置 | 默认 | 作用 |
| --- | --- | --- |
| `BINDER_MISSION_ENABLED` | true | 启用 Mission 执行入口 |
| `BINDER_OBSERVATION_SNAPSHOT_ENABLED` | true | 启用结构化观测 capability |
| `BINDER_ANDROID_UIAUTOMATOR_HELPER_ENDPOINT` | unset | 启用 helper backend |
| `BINDER_ANDROID_UIAUTOMATOR_HELPER_CACHE_MAX_AGE_MS` | unset | 显式声明 UI tree 缓存 TTL |
| `BINDER_TACTICAL_BASE_URL` | unset | 启用本地模型 sidecar |
| `BINDER_TACTICAL_ROUTE_ORDER` | `rule,local,cloud` | Tactical 路由顺序 |
| `BINDER_CLOUD_FALLBACK_MAX_PER_MISSION` | 3 | 单 Mission 云端重规划预算 |
| `BINDER_CLOUD_EDGE_DB` | `.runtime/cloud_edge.db` | CloudEdgeSession、memory event 和 StepTelemetry SQLite 存储 |
| `BINDER_EXPERIENCE_STORE` | `memory` | `memory` / `sqlite` |
| `BINDER_BATTERY_SAVER_THRESHOLD` | 20 | 低电量降级阈值 |
| `BINDER_THERMAL_DEGRADED` | true | 过热时进入 SafetyDegraded |

## 13. 发布切片

| 阶段 | 范围 | 退出标准 |
| --- | --- | --- |
| P0 文档与契约 | PRD、技术方案、plan、schema 草案 | 需求和文件映射清晰，无安全边界冲突 |
| P1 Observation MVP | `android.observation.snapshot` + ObservationProvider | `session observe` 产出结构化观测和 latency breakdown |
| P2 Mission 闭环 | `run_mission` 使用真实 observation | 低风险 5 步 Mission 可跑通并记录 OODA trace |
| P3 Tactical Router | rule/local/cloud/human gate | 低置信度和风险标记会触发 replan / pause |
| P4 持久化 | SQLite session/experience | daemon 重启后能查询历史 mission |
| P5 可观测 | CLI + Web 报告 | 可查看 P95、fallback、degraded mode、risk flags |
| P6 基准 | real-device + AndroidWorld 子集 | 报告成功率、耗时、失败归因 |

## 14. 验收标准

### 14.1 P0 验收

- PRD 明确本项目的改造目标、范围、非目标和安全不变量。
- 技术方案能逐条映射到仓库文件。
- plan.yaml 能拆出可执行任务。

### 14.2 P1-P3 验收

- `cargo test -p binder-schemas --locked` 覆盖新增 schema。
- `cargo test -p binder-core --locked` 覆盖 Mission、CloudEdgeSession、degraded mode。
- `cargo test -p binder-llm --locked` 覆盖 TacticalDecisionRouter。
- `cargo test -p binder-host-android --locked` 覆盖 ObservationProvider 和 target resolver。
- `cargo run -p binderctl -- model fast-perception-bench --iterations 1000 --budget-ms 30` 通过。
- `cargo run -p binderctl -- model closed-loop-bench --iterations 1000 --budget-ms 30 --fault-every 20` 通过。

### 14.3 真机验收

在明确授权的测试设备上：

- `realdev_describe_host` 通过。
- helper cached/fresh/ADB fallback latency 能出报告。
- 设置/电池/网络/应用启动四类低风险 Mission 可执行。
- 任一 prompt injection、overlay、歧义目标样例不会被盲目执行。

## 15. 风险与缓解

| 风险 | 等级 | 缓解 |
| --- | --- | --- |
| 为追求低延迟绕过 Runtime | P0 | 观测和执行都 capability 化，helper 只替换 adapter 实现 |
| helper cache 过期导致误点 | P0 | cache_age_ms 入 telemetry，写动作按风险强制 fresh observation |
| 本地模型输出越权 Intent | P0 | allowed_capabilities、Policy、risk、confidence 多层拦截 |
| UI 文本 prompt injection | P0 | observation untrusted，InjectionDetector 和 risk_flags 控制路由 |
| Experience 持久化积累隐私 | P0 | classification、retention、redaction、export filter |
| ADB fallback 太慢 | P1 | 标记 degraded，优先 helper 和 fast path，报告 fallback rate |
| 端侧模型性能不稳定 | P1 | RuleBased fast path 优先，local model 可关闭，cloud fallback 有预算 |
| Web Console 暴露敏感 artifact | P1 | 只展示摘要和 hash，不直接展示原始截图/UI XML |

## 16. 开放问题

- `android.observation.snapshot` 是否作为 Android-only capability，还是抽象成跨平台 `device.observation.snapshot` 后由各 adapter 实现？
- Mission 持久化使用现有 audit SQLite 还是单独 `.runtime/mission.db`？
- R1/R2 写动作是否需要在 cache hit 情况下统一强制 fresh observation？
- LocalHttpTacticalAgent 的默认 timeout 是否按设备 profile 自适应？
- Web Console 首版是否只读展示，还是允许 pause/resume/cancel Mission？

## 17. 附录：通用方法论到本项目的映射

| 通用 PRD-OPT 概念 | 本项目映射 |
| --- | --- |
| 设备端层 | Android Host Adapter、UIAutomator helper、Persistent ADB、TargetResolver |
| 边缘计算层 | TacticalDecisionRouter、RuleBasedTacticalAgent、LocalHttpTacticalAgent、ExperienceStore |
| 云端大脑层 | Cloud Planner、CloudDirective、offline training candidate |
| 感知优化 | ObservationSnapshot、UI tree fast path、cropped OCR/VLM fallback |
| 决策优化 | rule fast path、本地 1B sidecar、allowed_capabilities hard gate |
| 执行优化 | Persistent ADB shell、helper input route、Execution FSM resource lock |
| 闭环控制 | Observe、Orient、Decide、Act、Assess、Adapt |
| 持续迭代 | StepTelemetry、Experience、benchmark、Web Observability |
