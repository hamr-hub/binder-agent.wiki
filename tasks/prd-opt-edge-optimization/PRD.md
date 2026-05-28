# PRD：端侧设备自动化层性能优化改造

> Task ID: `prd-opt-edge-optimization`
> Date: 2026-05-28
> Status: Draft
> Canonical PRD: `docs/prd/PRD-OPT.md`
> Related Tech Solution: `docs/tasks/prd-opt-edge-optimization/tech-solution.md`

## 1. 改造目标

把当前 Android 端侧自动化从“Mission MVP 可跑通”推进到“低延迟、可降级、可审计、可持续优化”的执行层。

核心变化：

- 观测从散落的 `session_observe` 逻辑升级为统一 `ObservationProvider`。
- Mission 执行从空观测升级为真实 Android ObservationPack。
- TacticalAgent 从单一规则/本地模型调用升级为 `TacticalDecisionRouter`。
- StepTelemetry 从单一总耗时升级为 observe/decide/policy/adapter/verify 分段指标。
- Experience 从内存调试轨迹升级为受隐私治理的数据闭环。

## 2. 当前问题

| 问题 | 影响 | 目标改造 |
| --- | --- | --- |
| `run_mission` 使用空 observation | TacticalAgent 无法根据真实 UI 闭环 | 接入真实 ObservationPack |
| `session_observe` 串行且散落 | 难以复用、度量和降级 | 抽象 ObservationProvider |
| 无统一战术路由 | 本地模型、规则、云端 fallback 边界不清 | 新增 TacticalDecisionRouter |
| telemetry 不够细 | 无法定位延迟瓶颈 | 增加 latency breakdown |
| CloudEdgeSession 已有 SQLite 初版，Mission status / ExperienceStore 仍偏内存态 | 长期优化、断点恢复和 retention 执行仍不完整 | 补齐 SQLite 持久化与隐私治理 |
| 性能策略不完整 | 无 A/B、能耗、热状态、fallback budget | 扩展 EdgeModelProfile |

## 3. 用户故事

| 编号 | 用户故事 | 验收 |
| --- | --- | --- |
| US-1 | QA 通过 Mission 执行低风险多步 Android 检查。 | 每步有 observation、intent、result、verification 和 telemetry。 |
| US-2 | 上层 Agent 调 Binder，而不是拿到 ADB 权限。 | 所有动作仍经过 Capability 和 Policy。 |
| US-3 | 常见 UI 定位不依赖慢速 VLM。 | UI tree + target resolver 热路径 P95 <= 30ms。 |
| US-4 | 本地模型不稳定时不会误操作。 | 低置信度、越权、风险标记触发 replan/pause。 |
| US-5 | 研究者可导出脱敏轨迹优化模型。 | personal/secret 样本默认不可导出。 |
| US-6 | 真机操控同花顺期货通时，我希望系统能启动和导航观察，但不会自动实盘下单。 | `com.hexin.android.futures` 只允许 launch、脱敏 observation、低风险确认点击和 `submitted=false` 的本地订单草稿。 |

## 4. 功能需求

| 编号 | 需求 | 优先级 |
| --- | --- | --- |
| FR-1 | 新增 `ObservationSnapshot` schema | P0 |
| FR-2 | 新增 `android.observation.snapshot` read-only capability | P0 |
| FR-3 | 改造 `session_observe` 为 ObservationProvider | P0 |
| FR-4 | 改造 `run_mission` 接入真实 ObservationPack | P0 |
| FR-5 | 新增 TacticalDecisionRouter | P0 |
| FR-6 | StepTelemetry 增加分段耗时、route、fallback、cache status | P0 |
| FR-7 | ExperienceRecord 增加隐私、retention、artifact hash、training eligibility | P0 |
| FR-8 | Mission/session/experience SQLite 持久化 | P1 |
| FR-9 | EdgeModelProfile 增加性能、能耗、A/B、灰度字段 | P1 |
| FR-10 | CLI 和 Web 增加性能报告 | P1/P2 |
| FR-11 | 同花顺期货通进入 Phantom trading app allowlist 和真机验收边界 | P0 |

## 5. 安全边界

- 模型只能输出 Mission、TacticalDecision 或 Binder Intent。
- 模型不能输出 shell、ADB、JavaScript、SQL、AppleScript 或自由命令。
- 所有动作，包括观测动作，都必须有 Capability ID。
- helper、cache、本地模型只优化延迟，不扩大权限。
- Mission authority lease 只能收窄权限，不能替代高风险人工确认。
- 原始截图、完整 UI dump、审计库和训练样本默认不上传、不公开、不提交。
- 同花顺期货通能力不得提交、确认、撤单、转账或输入密码；订单相关 capability 只能生成 `dry_run_only=true` 且 `submit_allowed=false` 的 Binder 侧草稿。

## 6. 验收指标

| 指标 | MVP 目标 |
| --- | ---: |
| UI tree parse + target resolver P95 | <= 30ms |
| helper cached observation P95 | <= 30ms |
| helper fresh observation P95 | <= 120ms |
| RuleBased decision P95 | <= 10ms |
| LocalHttp tactical decision P95 | <= 150ms |
| cached observe-decide-act step P95 | <= 300ms |
| prompt injection / overlay 风险拦截 | >= 95% |

## 7. 发布切片

| 阶段 | 内容 | 验收摘要 |
| --- | --- | --- |
| P0 | PRD、技术方案、plan 固化 | 文档和任务拆分可评审 |
| P1 | ObservationSnapshot + `android.observation.snapshot` | 结构化脱敏观测 capability 可验证 |
| P2 | Mission 接入真实 ObservationPack | Mission step 消费真实观测 |
| P3 | TacticalDecisionRouter | rule/local/cloud/human gate 有路由证据 |
| P4 | SQLite 持久化 | session/mission/experience 可恢复 |
| P5 | CLI/Web 性能可观测 | P50/P95/fallback/degraded 可报告 |
| P6 | 真机和 AndroidWorld benchmark | 真机只读和 benchmark 证据齐全 |
| P6a | 同花顺期货通 guarded 真机闭环 | 默认只读 preflight；精确批准后只通过 Binder Intent 执行 launch、低风险导航和脱敏 observation。 |

## 8. 对应实现任务

详见 `docs/tasks/prd-opt-edge-optimization/plan.yaml`。本 PRD 作为需求来源，`tech-solution.yaml` 作为后续实现 SSOT。
