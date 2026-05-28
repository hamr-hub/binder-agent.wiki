# 技术方案：端侧设备自动化层性能优化

> Task ID: `prd-opt-edge-optimization`
> Source PRD: `docs/prd/PRD-OPT.md`
> Date: 2026-05-28
> Status: Draft

## 1. 设计结论

`PRD-OPT.md` 的核心诉求是端边云分层、实时闭环、低延迟、资源利用和持续迭代。结合当前仓库，优化方向不是重写 Binder Runtime，而是在既有 `Cloud Planner + Edge Tactical Model + Binder Runtime + Android Host Adapter` 之上新增一条“端侧性能面”：

```text
Observation Fast Path
  -> Tactical Decision Router
  -> Existing Intent Runtime
  -> Verifier / Rollback / Audit
  -> Edge Telemetry / Experience / Cloud Replan
```

必须保持项目核心不变量：模型只能产出结构化 Intent 或 TacticalDecision；所有真实设备动作仍走 Capability Registry、Policy、Execution FSM、Verifier、Rollback 和 Audit。

## 2. 当前仓库基础

已经可复用的能力：

| 领域 | 已有实现 | 复用方式 |
| --- | --- | --- |
| Mission | `crates/binder-schemas/src/mission.rs`, `crates/binder-core/src/execution/mission.rs` | 保留 MissionIntent、AuthorityLease、降级模式和 OODA trace |
| Cloud-edge session | `crates/binder-schemas/src/cloud_edge.rs`, `crates/binder-core/src/cloud_edge.rs` | 作为边云会话、LiveDeviceState、CloudDirective 和 StepTelemetry 的基础 |
| Tactical agent | `crates/binder-llm/src/tactical.rs` | 保留 RuleBased fast path 与 LocalHttpTacticalAgent；新增路由、预算和熔断 |
| Edge model profile | `crates/binder-schemas/src/edge_model.rs`, `config/edge-model-qwen3-1b.example.json` | 继续作为端侧模型、部署和优化契约 |
| Android fast path | `PersistentAdbBackend`, `UiAutomatorHelperBackend`, `target_resolver`, `ui_dump` | 作为低延迟观测和动作通道基础 |
| Runtime safety | `run_intent` 执行链路 | Mission 和 session step 继续复用，不复制执行权限 |
| Experience | `crates/binder-core/src/experience.rs` | 从内存 MVP 升级为可持久化、可治理的数据闭环 |

主要缺口：

1. `run_mission` 已在每步决策前通过统一 ObservationProvider 构建脱敏 `ObservationPack`，并记录 observe/orient/decide/act/assess/adapt OODA 阶段；失败降级和持久化 telemetry 贯通仍需补齐。
2. `session_observe` 已接入 `AdapterObservationProvider` 和 `android.observation.snapshot` 快路径，但 TTL、预算、helper cache 策略和 telemetry 贯通仍未完成。
3. CloudEdgeSession snapshot、memory event 和 StepTelemetry 已具备 SQLite 持久化初版，重启后可恢复 session/report/export 所需状态；传统 Mission status、ExperienceStore retention 执行仍需补齐。
4. `TacticalDecisionRouter` 初版已覆盖 rule fast path、local model、cloud fallback、human gate、fallback budget 和本地模型熔断，但能耗策略与运行时 fallback rate 可观测性尚未完整产品化。
5. Session `StepTelemetry` 已开始携带 route/fallback、total/adapter latency 和 observation cache status；`binderctl session report` 已可输出 session 级 P50/P95、fallback、degraded 和 risk flag 摘要，audit / Web observability console 仍未完整接入。

## 3. AC -> 文件映射确认

| AC 编号 | AC 描述 | ac_type | 对应文件路径 | 实现方式 |
| --- | --- | --- | --- | --- |
| AC-1 | 将 PRD-OPT 映射为本项目端侧性能优化方案 | docs | `docs/tasks/prd-opt-edge-optimization/tech-solution.md`, `docs/tasks/prd-opt-edge-optimization/tech-solution.yaml` | 新增 |
| AC-2 | 定义端侧 Observation Fast Path 和结构化观测包 | code | `crates/binder-core/src/observation.rs`, `crates/binder-schemas/src/mission.rs`, `crates/binder-schemas/src/cloud_edge.rs`, `crates/binder-host-android/src/lib.rs` | 扩展 |
| AC-3 | 新增 Android 统一观测 capability，保证观测动作也注册化 | code | `capabilities/android/android.observation.snapshot.yaml`, `crates/binder-host-android/src/lib.rs`, `schemas/intent.schema.json` | 新增/扩展 |
| AC-4 | 为 TacticalAgent 增加决策路由、预算、熔断和云端重规划触发 | code | `crates/binder-llm/src/tactical.rs`, `crates/binder-core/src/cloud_edge.rs`, `bin/binderd/src/main.rs` | 扩展 |
| AC-5 | 将 Mission 与 Session 的执行状态持久化 | code | `crates/binder-core/src/cloud_edge.rs`, `crates/binder-core/src/experience.rs`, `bin/binderd/src/main.rs` | 扩展 |
| AC-6 | 为 StepTelemetry、Audit、Experience 增加 latency/resource/fallback 指标 | code | `crates/binder-schemas/src/cloud_edge.rs`, `crates/binder-schemas/src/audit.rs`, `crates/binder-schemas/src/mission.rs`, `schemas/audit.schema.json`, `schemas/experience-record.schema.json` | 扩展 |
| AC-7 | 补齐端侧模型 Profile 的性能、能耗、A/B 和灰度字段 | code | `crates/binder-schemas/src/edge_model.rs`, `schemas/edge-model-profile.schema.json`, `config/edge-model-qwen3-1b.example.json` | 扩展 |
| AC-8 | 建立端侧性能 benchmark 与真机验收门禁 | code | `crates/binder-host-android/tests/real_device.rs`, `crates/binder-llm/tests/tactical.rs`, `tests/benchmark/android_realtime/`, `tools/edge_model/` | 扩展 |
| AC-9 | 将性能指标接入 CLI 和 Observability Console | code | `bin/binderctl/src/main.rs`, `web/` | 扩展 |

## 4. 目标架构

```mermaid
flowchart TD
  U["User / Cloud Planner"] --> S["CloudEdgeSession"]
  S --> O["ObservationProvider<br/>TTL / cache / redaction / digest"]
  O --> R["TacticalDecisionRouter<br/>rule fast path / local model / cloud fallback"]
  R --> I["Binder Intent"]
  I --> C["Binder Runtime<br/>schema / capability / policy"]
  C --> E["Execution FSM<br/>adapter / verifier / rollback"]
  E --> A["Android Host<br/>helper / persistent adb / adb fallback"]
  E --> T["StepTelemetry<br/>latency / fallback / resource"]
  T --> X["Experience Store<br/>privacy / retention / training eligibility"]
  T --> P["Cloud Planner<br/>replan / approve / pause"]
```

### 4.1 设备端层

设备端优化聚焦 Android MVP 的真实瓶颈：ADB 观测采集慢，热路径解析很快。

实施点：

- 将 `session_observe` 从散落逻辑收敛为 `ObservationProvider`，统一采集 `activity`、UI tree 摘要、设备状态、前次动作、风险标记和 artifact hash。
- 优先使用 `UiAutomatorHelperBackend` 的 cached hierarchy；明确 `cache_max_age_ms`，任何缓存命中都写入 telemetry。
- `parse_ui_nodes` 和 `resolve_text_target` 继续作为 UI label fast path；歧义、缺失、geometry drift 不自动退化为坐标点击，而是触发 reobserve 或 replan。
- 截图、OCR、VLM 只作为 fallback。默认 Mission 不上传原始截图和 UI dump；只上传脱敏摘要或本地 artifact ref。
- 动作通道继续使用 `PersistentAdbBackend` / helper 输入方法；ADB fallback 要标记 `adapter_degraded`。

### 4.1.1 同花顺期货通控制边界

`com.hexin.android.futures` 进入 Phantom trading app profile 后，Android 自动化层按金融 App 分级处理：

- R0：`android.observation.snapshot`、`phantom.trading_app.observe`、账户/委托/订单页只读观测。输出必须是脱敏摘要、digest、risk flags 和 artifact refs，不嵌入完整 UI XML。
- R1：`android.app.launch` 启动 App。执行后必须验证前台包或 UI dump package。
- R2：`android.ui.click_text` 只用于低风险导航入口，必须有 confirmation 和前后 observation。
- R4：`phantom.trade.prepare_order_ticket` 和 `phantom.trade.draft_condition_order` 只能生成 Binder 侧草稿，参数强制 `dry_run_only=true`、`submit_allowed=false`，不得点击提交、确认、撤单、银期转账或密码控件。

真机验收顺序固定为：设备只读 preflight -> 包存在/签名摘要 -> launch -> observation snapshot -> 只读 trading app observe -> 显式批准的导航点击 -> observation verify。任何下单相关验证只证明 `submitted=false` 和 review checklist，不作为 broker-side action。

新增 `tools/phantom/run_guarded_ths_futures_validation.py` 作为同花顺期货通专用入口。默认模式只执行 ADB 只读 preflight、生成 `planned-binder-intents.json` 和报告；planned Intents 必须先包含 `android.app.signature_digest`，再进入 launch 和导航链路。未提供 `--execute-approved --approval-phrase I_APPROVE_BINDER_THS_FUTURES_LOW_RISK_NAVIGATION_ON_TEST_DEVICE --approval-source user` 时必须保持 `no_ui_actions_run=true`。批准后脚本自动启动或复用 Android Adapter / `binderd`，并且所有签名读取、launch、导航点击和观测都通过 `binderctl intent --json-output` 执行，不发送 raw ADB UI 命令。

### 4.2 边缘计算层

边缘层的目标是把“能在本地确定的事”尽量本地完成，把“不确定或高风险的事”交回云端或人工确认。

新增 `TacticalDecisionRouter`：

| 路由 | 触发条件 | 输出 |
| --- | --- | --- |
| Rule fast path | 结构化 UI tree 足够、步骤 skill 可确定、无风险 flag | 单步 Binder Intent，目标 P95 <= 30ms |
| Local model | 需要轻量语义判断，且 ObservationPack 已脱敏 | TacticalDecision，目标 P95 <= 150ms |
| Cloud fallback | 低置信度、prompt injection、overlay、越权 capability、连续失败 | `requires_replan=true` 或 CloudDirective |
| Human gate | R2+ 写动作、解锁、外部网络、输入确认类动作 | Policy confirmation，不由模型自动批准 |

### 4.3 云端大脑层

云端只做慢思考：

- 生成 MissionPlan、AuthorityLease 和 allowed_capabilities。
- 根据 StepTelemetry 的失败原因、fallback rate 和风险标记做 replan。
- 离线消费脱敏 Experience，生成待审核 LoRA/Skill Adapter 候选包。
- 使用 Maestro/UIAutomator2/AndroidWorld 做数字孪生式预演，不把预演脚本绕过 Binder 直接下发。

## 5. 数据与接口设计

### 5.1 ObservationSnapshot

在 `binder-schemas` 中扩展现有 `ObservationPack` / `LiveDeviceState`，不要让 Android Host 返回只适合调试的原始大对象。

关键字段：

- `observation_id`
- `mission_id`, `step_id`, `target`
- `activity`
- `ui_tree_digest`
- `ui_node_summary`
- `cache_status`: `fresh | cache_hit | stale | adb_fallback`
- `latency_breakdown_ms`
- `artifact_refs`
- `risk_flags`
- `privacy_level`, `data_classification`, `retention_policy`

新增 `android.observation.snapshot` read-only capability，用它包装只读复合观测。这样 Mission 内部观测也保持 capability 化和 audit 化。

### 5.2 StepTelemetry 扩展

`StepTelemetry` 增加：

- `latency_breakdown_ms.observe`
- `latency_breakdown_ms.decide`
- `latency_breakdown_ms.policy`
- `latency_breakdown_ms.adapter`
- `latency_breakdown_ms.verify`
- `decision_route`
- `fallback_reason`
- `cache_status`
- `resource_usage`
- `energy_hint`

### 5.3 EdgePerformanceProfile

不单独引入新模型运行时配置，优先扩展 `EdgeModelProfile.optimization`：

- `decision_route_order`
- `cache_ttl_ms`
- `max_reobserve_count`
- `cloud_fallback_budget_per_mission`
- `thermal_policy`
- `battery_saver_threshold`
- `ab_bucket`
- `rollback_on_budget_exceeded`

## 6. 状态机

Mission 层保留 OODA，并补充性能降级分支：

```text
Observe
  -> Orient
  -> Decide
  -> Act
  -> Assess
  -> Adapt

Observe timeout      -> ObservationDegraded -> cache / reobserve / cloud
Decision low conf    -> AwaitingCloud
Policy denied        -> Escalated
Verify failed        -> Rollback -> AwaitingCloud
Budget exceeded      -> AdapterDegraded or CloudDegraded
Thermal/battery low  -> SafetyDegraded
```

降级模式只会收紧权限：

- `CloudDegraded`: 禁止扩大 allowed_capabilities，可继续本地 R0/R1。
- `ObservationDegraded`: 禁止 UI 写操作，优先重新观测。
- `SafetyDegraded`: 只允许只读观测和审计。
- `AdapterDegraded`: 暂停自动执行，等待人工或重连。

## 7. 性能目标

| 路径 | P95 目标 | 说明 |
| --- | ---: | --- |
| UI tree 解析 + target resolver | <= 30ms | 热路径，不包含观测采集 |
| helper cached observation | <= 30ms | 有显式 TTL 和 cache hit 标记 |
| helper fresh observation | <= 120ms | TCP helper / instrumentation 路径 |
| ADB fallback UI dump | <= 2500ms | 视为降级路径，不作为实时目标 |
| RuleBased decision | <= 10ms | skill 到 Action IR / Intent |
| LocalHttp tactical decision | <= 150ms | 端侧 1B sidecar |
| Cached observe-decide-act step | <= 300ms | R0/R1 或已确认 R2 |
| VLM fallback | <= 1500ms | 只处理语义视觉兜底 |

首期不追求所有真机动作 <100ms；目标是把高频 UI 观测和决策路径稳定压到百毫秒级，并让慢路径可观测、可降级、可回放。

## 8. 测试与验收

最低门禁：

```bash
cargo fmt --all -- --check
git diff --check
cargo test -p binder-schemas --locked
cargo test -p binder-core --locked
cargo test -p binder-llm --locked
cargo test -p binder-host-android --locked
```

性能与真机门禁：

```bash
cargo run -p binderctl -- model fast-perception-bench --iterations 1000 --budget-ms 30
cargo run -p binderctl -- model closed-loop-bench --iterations 1000 --budget-ms 30 --fault-every 20
cargo test -p binder-host-android --test real_device realdev_describe_host -- --ignored --nocapture
```

新增验收：

- `session observe` 产出结构化 `ObservationSnapshot`，不默认导出原始 UI dump。
- 连续缺失、歧义、overlay、prompt injection 均进入 `requires_cloud_replan`，不盲点坐标。
- StepTelemetry 可看出 observe/decide/adapter/verify 的耗时占比。
- Experience export 仍过滤 personal/secret 样本。
- 低电量、过热、helper 不可用时自动进入收紧权限的 degraded mode。

## 9. 分阶段落地

| Phase | 内容 | 结果 |
| --- | --- | --- |
| P0 | 固化本文档、YAML 和任务拆分 | 技术边界明确 |
| P1 | ObservationProvider + `android.observation.snapshot` + telemetry breakdown | 真正闭环观测 |
| P2 | TacticalDecisionRouter + budget/fallback/circuit breaker | 决策路径可控 |
| P3 | Mission/session/Experience SQLite 持久化 | 可长期运行和回放 |
| P4 | EdgeModelProfile 灰度、A/B、能耗策略 | 可持续优化 |
| P5 | Web observability + benchmark 报告 | 可运维、可验收 |

## 10. 风险与约束

- 不引入通用 AccessibilityService 自动代办路线。
- 不允许模型输出或执行 shell、ADB、JS、SQL、AppleScript 等自由命令。
- 不把 `artifacts/` 中模型、截图、审计库、训练样本提交到公开仓库。
- helper、缓存和本地模型只优化延迟，不改变 Capability / Policy / Audit 权限边界。
- 高风险动作仍必须由 Policy 和人工确认控制，Mission authority lease 不能替代用户确认。
