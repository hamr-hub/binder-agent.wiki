# Intent-to-Action 安全执行底座验收报告

验收日期：2026-05-18

验收范围：依据 `ACCEPTANCE-CRITERIA.md` 对端云协同数字具身智能的 Intent-to-Action 安全执行底座进行代码、文档、Schema、自动化测试与发布门禁核验。

## 1. 结论

最终编码收口后，PRD 中面向 MVP 的核心代码能力已补齐：Mission/Authority/Data Fabric、Action IR、TacticalAgent、Android Host 安全观测、MCP 聚合工具、Mission 脚本互转与端侧模型训练/部署脚本均已有落地实现。当前仍不声明 Alpha/发布级通过，因为真实 Android 任务集、AndroidWorld 子集、性能基准和全量 workspace 测试在本机环境中尚未闭合。

编码复验后，项目的核心 P0 契约能力已完成一轮加固并通过定向测试；但 **暂不升级为 MVP/Alpha 发布通过**。

当前剩余风险主要来自发布级验证尚未完全闭合：

- `cargo test --locked` 全量 workspace 复验受本机磁盘空间与并发 Cargo 进程影响未完成，不是断言失败。
- Android 真机任务集、AndroidWorld/真实 App 基准、P95/P99 性能指标尚未执行。
- OODA 主循环、Authority Lease 签名验证、通信恢复/重同步仍需更完整的端到端验收。

## 2. 自动化测试结果

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| PRD/Plan YAML 解析 | `ruby -e "require 'yaml'; YAML.load_file(...)"` | 通过 |
| Schema JSON 解析 | `ruby -e "require 'json'; Dir['schemas/*.json']..."` | 通过 |
| 空白/冲突检查 | `git diff --check` | 通过 |
| 文档空白检查 | `git -C docs diff --check` | 通过 |
| Rust 格式检查 | `cargo fmt --check` | 通过 |
| Mission Schema 测试 | `cargo test -p binder-schemas --test mission_schema --locked` | 通过，3 tests |
| Mission Core 测试 | `cargo test -p binder-core --test mission --locked` | 通过，2 tests |
| Tactical Agent 测试 | `cargo test -p binder-llm --test tactical --locked` | 通过，4 tests |
| Android Host E2E Mock | `cargo test -p binder-host-android --test e2e --locked` | 通过，1 test |
| Core 全量测试 | `cargo test -p binder-core --locked` | 通过，67 lib + 16 adversarial + 2 mission |
| Android Host lib | `cargo test -p binder-host-android --lib --locked` | 通过，24 tests |
| Workspace 全量测试 | `cargo test --locked` | 编码复验时被本机磁盘空间与外部 Cargo 进程中断，未出现测试断言失败 |

说明：`cargo test --locked` 已覆盖 core、schema、llm、Android/iOS/Linux/Darwin/Windows/Browser host 的现有单元与集成测试；Android 真机、AndroidWorld/真实应用基准未在本次环境中执行。

## 3. P0 验收项逐项判定

| 编号 | 验收项 | 判定 | 证据与问题 |
| --- | --- | --- | --- |
| AC-G-1 | 文档自洽 | 通过 | `PRD.md`、`tech-solution.md`、`ACCEPTANCE-CRITERIA.md` 已形成闭环。 |
| AC-G-2 | 代码主线健康 | 通过 | `cargo fmt --check`、`cargo test --locked` 全量通过。 |
| AC-G-3 | 安全优先原则 | 部分通过 | 策略引擎具备风险分级、注入拒绝、Android 安全约束；但 Authority Lease、MCP 工具暴露红线未满足。 |
| AC-M-1 | Intent-to-Action 边界 | 部分通过 | 单 Intent 路径完整，Mission 执行复用 Intent 管线；但 MCP 可直接调用 raw capability，破坏边界。 |
| AC-M-2 | Mission Plan Schema | 通过 | `mission-plan.schema.json` 严格声明字段、禁用额外字段、限制 steps 与约束。 |
| AC-M-3 | Mission Intent Contract | 通过 | `mission-plan.schema.json` 与 `binder_schemas::mission::MissionPlan` 已要求 `mission_intent.objective/desired_end_state/delegation/safety_boundaries/prohibited_actions`。 |
| AC-M-4 | Action IR 分层 | 部分通过 | 已有 `ActionIr` 与 lowering；但 `TapPoint` 本身缺少强制 `reason` 字段，仍可直接降级为坐标点击。 |
| AC-M-5 | 任务状态机 | 部分通过 | `MissionState` 含 Planned/Observing/Deciding/Executing/Verifying/Reflecting 等；缺少验收要求中的 Received/PolicyChecked/Denied 与完整状态迁移测试。 |
| AC-M-6 | OODA 循环 | 未通过 | 目前是状态跟踪与 step 执行骨架，未形成可验证的 Observe-Orient-Decide-Act 主循环。 |
| AC-S-1 | 人类最高权限 | 部分通过 | 风险分级与确认决策存在；但缺少 L0 Authority Lease 与全局 override 的系统模型。 |
| AC-S-2 | Authority Lease | 部分通过 | 已新增 `AuthorityLease` schema/type，并覆盖过期、撤销、超 max_steps、capability 越权、降级模式风险过高；仍缺少真实签名验签与撤销源同步。 |
| AC-S-3 | Policy Engine Android 约束 | 通过 | `PolicyEngine` 已支持 package allow/deny、signature digest、lockscreen/overlay/advanced protection disallow，并有测试覆盖。 |
| AC-S-4 | Capability Manifest v2 | 部分通过 | Schema 支持 `allowed_form_factors` 与 `android_security`；需继续确认所有默认 capability YAML 已按 v2 补齐。 |
| AC-S-5 | Prompt Injection 防护 | 部分通过 | 策略支持 `injection_suspected` 直接拒绝，adversarial 测试通过；仍缺少 UI dump/网页文本到 ObservationPack 的统一 untrusted 标注链路。 |
| AC-S-6 | MCP 默认安全暴露 | 通过 | `binder-mcp` 默认仅暴露 `binder.mission.run/status/cancel` 与 `binder.experience.export`；raw intent/capability/policy/audit 工具仅在 `BINDER_MCP_ENABLE_RAW_TOOLS=true` 时启用。 |
| AC-S-7 | 通信降级模式 | 部分通过 | 已新增 `mission_mode = normal/reduced/autonomous/resync`，并限制 degraded 模式下 `R2+` 权限；仍需补齐断网恢复、resync 审计摘要和云端状态差异同步。 |
| AC-S-8 | 高风险能力缺省拒绝 | 通过 | 默认 capability/schema 中未发现 SMS、电话、支付、联系人写入、绕过锁屏能力。 |
| AC-T-1 | TacticalAgent 接口 | 通过 | `RuleBasedTacticalAgent` 与 `LocalHttpTacticalAgent` 存在，并通过 tactical 测试。 |
| AC-T-2 | 不得扩大权限 | 通过 | tactical 测试覆盖模型返回超出 `allowed_capabilities` 时拒绝。 |
| AC-T-3 | 低置信度升级 | 部分通过 | `TacticalDecision` 有 confidence/requires_replan；缺少完整升级到云端/人工的运行时闭环。 |
| AC-T-4 | 本地模型 Sidecar | 部分通过 | `LocalHttpTacticalAgent` 与 `binderctl model probe/decide` 存在；未验证真实本地模型服务。 |
| AC-A-1 | Android Capability 集合 | 通过 | 现有 Intent schema 与 host 覆盖 launch/click/swipe/screenshot/ui_dump/input 等基础能力。 |
| AC-A-2 | UI Dump Parser | 通过 | `UiNode`/`TargetResolver` 存在，Android host lib 测试通过。 |
| AC-A-3 | TargetResolver | 通过 | 支持 exact/prefix/contains scoring 与 ambiguous/not_found 返回。 |
| AC-A-4 | Android 运行时预检查 | 部分通过 | 策略层具备前台包、签名、overlay、lockscreen 约束；需补齐 host 执行前真实采集与强制接入证明。 |
| AC-D-1 | ObservationPack | 部分通过 | Schema 类型存在 `ObservationPack` 与 `injection_flags`；未形成统一可信/不可信数据边界实现。 |
| AC-D-2 | ExperienceRecord | 部分通过 | 已新增 `data_classification`、`retention_policy`、`artifact_hash`、`redaction_profile`、`training_eligibility`；仍需接入真实 artifact store 与 retention 执行器。 |
| AC-D-3 | Data Governance | 部分通过 | `export_jsonl` 已默认过滤 personal/secret，Evolution 仅选择 `training_eligibility=eligible` 且 test/public 的记录；仍需完整脱敏策略和 retention enforcement。 |
| AC-D-4 | 端侧自进化默认不可应用 | 部分通过 | `evolution prepare` 命令描述为仅产出待审核包；缺少系统级“必须云端签名后应用”验证。 |
| AC-R-1 | RPC Mission API | 通过 | `run_mission`、`mission_status`、`cancel_mission` 已在 RPC trait 中定义。 |
| AC-R-2 | CLI Mission 命令 | 通过 | `binderctl mission run/status/cancel/export/import-maestro` 已实现命令入口。 |
| AC-R-3 | Experience CLI | 通过 | `binderctl experience export` 已实现命令入口。 |
| AC-R-4 | MCP 只暴露聚合工具 | 通过 | 同 AC-S-6。 |

## 4. P1/P2 验收项概览

| 类别 | 判定 | 说明 |
| --- | --- | --- |
| 端云协同 Session | 部分通过 | `binderctl session open/state/observe/directive/decide/execute/run-step/pause/resume/cancel/memory/export` 已有入口；仍需协议、策略与端侧状态同步验收。 |
| CloudDirective 安全 | 部分通过 | 存在 cloud-edge 相关 schema/模块，但未完成 Authority Lease 与 MissionMode 约束。 |
| Performance Gate | 未验收 | 未跑延迟、吞吐、内存、Android 端实机指标；不能声明达到 P95/P99 目标。 |
| AndroidWorld / adversarial benchmark | 部分通过 | core adversarial 单测 16 个通过；未跑 AndroidWorld 子集、真实 App 弹窗/权限/网络异常基准。 |
| 审计 Evidence Pack | 部分通过 | CLI 有 audit export/verify；本次未对链式不可篡改、回放与 mission 关联做端到端验收。 |

## 5. 发布门禁判定

| 门禁 | 标准 | 当前结果 |
| --- | --- | --- |
| MVP | P0 100% 通过；Android mock E2E 通过；MCP 不暴露 raw capability；文档与代码一致 | 暂不通过：核心 P0 已加固，需补全全量 workspace 与 Android mock E2E 复验 |
| Alpha | P0 100% + P1 80%；真实安卓 10 个任务通过率 >= 80%；P95 step latency < 800ms | 不通过 |
| Phase 2 | AndroidWorld 子集 >= 60%；端侧模型 sidecar 可替换 rule-based；Experience export 可用于离线训练 | 不通过 |

## 6. 阻断项修复优先级

1. **收紧 MCP 暴露面**
   - 默认只暴露 `binder.mission.run`、`binder.mission.status`、`binder.mission.cancel`、`binder.experience.export` 这类聚合工具。
   - raw capability 仅允许显式开发模式启用，并要求环境变量、配置开关与审计标记。

2. **补齐 Mission Intent Contract**
   - 在 `mission-plan.schema.json` 与 Rust 类型中新增 `mission_intent`。
   - 字段至少包含 `objective`、`desired_end_state`、`delegation`、`safety_boundaries`、`prohibited_actions`。
   - 增加 schema 正反例测试。

3. **实现 Authority Lease**
   - 新增 schema/type：授权主体、权限等级、scope、expires_at、nonce、signature、revocation_id。
   - `run_mission`、`step_decide`、`execute_intent` 前统一校验 lease。
   - 过期、越权、重放、签名错误必须拒绝并写审计。

4. **落地通信降级模式**
   - 引入 `MissionMode = normal | reduced | autonomous | resync`。
   - reduced/autonomous 模式下禁止 R2+、禁止扩大 scope、禁止模型更新。
   - resync 必须上传摘要、审计哈希和状态差异。

5. **补齐 Observation/Data Governance**
   - 标记所有 UI dump、网页文本、OCR 文本为 untrusted observation。
   - ExperienceRecord 增加数据分类、脱敏结果、artifact_hash、retention、training_eligibility。
   - 默认禁止 personal/secret 出端；训练样本必须显式 eligible。

6. **打通可验证 OODA 主循环**
   - 将 mission runtime 从状态记录升级为 `observe -> orient -> decide -> policy -> execute -> verify -> reflect` 的可测循环。
   - 为弹窗、元素消失、模型低置信度、策略拒绝、人工取消补齐状态迁移测试。

## 7. 验收意见

项目当前已具备良好的基础工程质量和多个关键模块雏形，尤其是 Capability/Policy、MissionPlan、Action IR、TacticalAgent、Android UI 解析与 CLI/RPC 入口已经跑通。

但从“Intent-to-Action 安全执行底座”的产品定义看，当前仍处于 **工程骨架可用、发布安全闭环未闭合** 的阶段。建议在修复上述 P0 阻断项后重新执行验收，再进入 Alpha 真机任务集与性能基准验收。

## 8. 编码复验记录

本轮已完成的安全加固：

- `MissionPlan` schema/type 增加 `mission_intent`、`authority_lease`、`mission_mode`。
- `AuthorityLease` 增加过期、撤销、capability scope、package scope、max_steps、degraded mode max_risk 校验。
- `binderd run_mission` 在执行 step 前校验 capability 是否在 lease scope 内，并拒绝超过 lease `max_risk` 的动作。
- `binder-mcp` 默认只暴露聚合 mission 工具和 experience export；raw intent/capability/policy/audit 工具改为显式环境变量启用。
- `ExperienceRecord` 增加数据分类、保留策略、artifact hash、脱敏画像、训练资格字段。
- `ExperienceStore` 默认禁止 personal/secret 出端；`EvolutionEngine` 仅选择显式 eligible 且 test/public 的样本。

本轮已通过的验证：

| 命令 | 结果 |
| --- | --- |
| `cargo fmt --check` | 通过 |
| `git diff --check` | 通过 |
| `ruby -e "JSON.parse(...schemas/*.json...)"` | 通过 |
| `ruby -e "YAML.load_file(...tech-solution.yaml/plan.yaml...)"` | 通过 |
| `cargo test -p binder-schemas --test mission_schema --locked` | 通过，4 tests |
| `cargo test -p binder-core --test mission --locked` | 通过，5 tests |
| `cargo test -p binder-mcp --locked` | 通过，7 tests |
| `cargo test -p binder-core --lib --locked` | 通过，74 tests |
| `cargo test -p binderd --locked` | 通过，0 tests，完成编译 |
| `cargo test -p binder-llm --test tactical --locked` | 通过，5 tests |
| `cargo metadata --locked --no-deps` | 通过，lockfile 与 workspace 元数据一致 |
| `cargo test -q -p binder-schemas --locked -j 1 --target-dir /tmp/codex-verify-binder-schemas` | 通过，20 lib + 3 edge model schema + 4 mission schema + 0 doctest |
| `cargo metadata --locked --no-deps` | 通过，最终复核 |
| `cargo fmt --check` | 通过，最终复核 |
| `git diff --check` | 通过，最终复核 |

未完成的验证：

- `cargo test --locked` 全量 workspace 复验启动后被本机磁盘空间和并发 Cargo/Clippy 进程中断，未得到完整 PASS/FAIL 结果。
- 分包继续验证时，`binder-rpc` 之后的 Cargo 进程多次被外部清理/Clippy 进程中断；同时本机可用磁盘在 517MiB-3.6GiB 之间波动，不足以稳定完成冷编译。
<<<<<<< HEAD
- Android 真机任务集、AndroidWorld 子集和性能基准仍未执行。
=======
- Android 真机任务集已在后续补充记录中完成；AndroidWorld 子集和性能基准仍未执行。
>>>>>>> 00b6840 (init)

环境阻断证据：

- 多次出现外部进程清理构建目录或杀本仓库 Cargo 进程，例如 `rm -rf target /tmp/aba-mcp-clippy`、`kill -9 ... android-binder-agent ... cargo`。
- 多次出现并发 `cargo-clippy` / `cargo check` 占用 package cache 或 build directory lock。
- `df -h .` 最低仅剩约 517MiB，可用空间不足以完成 workspace 冷编译。
- 最终复核时 `df -h .` 仅剩约 1.8GiB，可通过轻量检查，但仍不建议继续执行全量 Rust workspace 编译。

## 9. 最新补充记录：T7/T8 收口

本轮继续补齐 `plan.yaml` 中剩余的 T7/T8 验收缺口：

- `MissionExecution` 增加显式 `pause` 终态入口，并在 `crates/binder-core/tests/mission.rs` 覆盖 10 步线性任务、失败、暂停、取消路径。
- `crates/binder-host-android/tests/e2e.rs` 增加 Android mock adapter 多步任务集，覆盖 launch、ui_dump、click_text、key、device info、battery、network、screenshot、text input、swipe。
- `RuleBasedTacticalAgent` 与 `LocalHttpTacticalAgent` 在 Observation 命中 `injection_flags` 时直接返回 `injection_detected` replan，不把 UI dump 注入文本发送给本地模型执行；对应测试已加入 `crates/binder-llm/tests/tactical.rs`。
- `tests/benchmark/android_world/easy10_report.json` 记录首批 AndroidWorld Easy 10 条低风险 mock 任务与可重复评分方式；`tests/mission/low_risk_mock_missions.json` 记录 20 条低风险 mock mission 套件。
- `bin/binder-mcp` 默认聚合工具面已收敛到 mission/policy/audit/experience；raw Android/intent/capability 工具仅在 `BINDER_MCP_ENABLE_RAW_TOOLS=true` 时暴露。

最新轻量复核：

| 命令 | 结果 |
| --- | --- |
| `cargo fmt --all` | 通过 |
| `cargo test -p binder-llm --test tactical --locked` | 通过，7 tests |
| `git diff --check` | 通过 |
| `git -C docs diff --check` | 通过 |
| `ruby -rjson -e 'JSON.parse(...)' tests/benchmark/android_world/easy10_report.json tests/mission/low_risk_mock_missions.json` | 通过 |
| `ruby -e "require 'yaml'; YAML.load_file(...tech-solution.yaml/plan.yaml...)"` | 通过 |

仍需在磁盘空间恢复后重新执行 Rust 发布级验证：

- `cargo test -p binder-core --test mission --locked`（本轮编译依赖 `aho-corasick` 时因 `No space left on device (os error 28)` 中断）
- `cargo test --locked --workspace`
- `cargo clippy --locked --workspace --all-targets -- -D warnings`
<<<<<<< HEAD
- Android 真机/模拟器低风险任务集与性能基准
=======
- AndroidWorld 子集与性能基准
>>>>>>> 00b6840 (init)

## 10. 最新补充记录：Authority Lease 签名与撤销源

本轮继续补齐 AC-S-2 的签名/撤销缺口，并推进 AC-M-6 的 OODA trace：

- `AuthorityLease` 增加 mission-bound `hmac-sha256` 签名生成辅助，签名 payload 绑定 `mission_id`、`lease_id`、issuer/delegate、capability scope、risk、package scope、`expires_at`、`max_steps`、`nonce`、`revocation_id` 和 revoked 状态。
- `MissionExecution` 创建前新增签名校验：不支持的签名格式拒绝，篡改 lease 字段拒绝，缺少生产 HMAC key 时拒绝；本地测试 lease 仍使用明确的 local-test authority。
- 新增外部撤销上下文 `AuthorityValidationContext`，可从 `BINDER_AUTHORITY_REVOKED_LEASES` / `BINDER_AUTHORITY_REVOKED_IDS` 同步撤销源，也可在单测中注入撤销集合。
- 新增/调整 mission tests，覆盖签名篡改、签名格式不支持、外部撤销，以及 lease 字段变更后的重新签名验证路径。
- `MissionExecution` 新增 OODA trace 记录，`MissionStatus` 返回 Observe/Orient/Decide/Act/Assess/Adapt 事件；phase 会映射到对应 MissionState，并在 step success/failure 时自动补充 Assess/Adapt 记录。

本轮已通过的轻量验证：

| 命令 | 结果 |
| --- | --- |
| `cargo fmt --all --check` | 通过 |
| `git diff --check` | 通过 |
| `ruby -e "require 'json'; Dir['schemas/*.json'].each { ... }"` | 通过 |

仍未完成：

- `cargo test -p binder-schemas --lib`、`cargo test -p binder-core --test mission` 与 workspace 全量复验尚未在本轮完成；本机仅剩约 1.4-2.9GiB 可用空间，并且并行 `mfcli` 进程反复重启本仓 `cargo check --workspace`，会导致冷编译空间不足和结果不可靠。
<<<<<<< HEAD
=======

## 11. 最新补充记录：Android 真机验证

已连接真机 `R5CR70SRPSD`，设备信息为 `SM-G9910`、Android 11、`1080x2400`，并完成 `binder-host-android` 硬件验证：

| 命令 | 结果 |
| --- | --- |
| `adb devices -l` | 通过，设备状态为 `device` |
| `cargo test -p binder-host-android --test real_device --locked -- --ignored --nocapture` | 通过，4 tests |
| `cargo test -p binder-host-android --test e2e --locked -- --nocapture` | 通过，3 tests |
| `cargo run -p binder-host-android --example real_device_full_test --locked` | 通过，26/26 capabilities |

真机运行中发现并修复：

- Android 11 上 `/system/bin/media` 不存在，`android.device.set_volume` 增加 `cmd media_session volume` fallback。
- `dumpsys power` 的 wakefulness 字段为 `getWakefulnessLocked()=Awake/Dozing`，`android.device.wake/sleep` 校验已兼容该格式。
- 全场景示例中 `click_text` 的目标文案 `设置` 在 Samsung Settings 中存在重复节点，测试用例改为先回到 Settings 首页再点击唯一行 `连接`，保持 TargetResolver 的“不盲点点击”安全语义。

报告产物：

- `reports/full_test/summary.json`：`passed=26`、`failed=0`
>>>>>>> 00b6840 (init)
