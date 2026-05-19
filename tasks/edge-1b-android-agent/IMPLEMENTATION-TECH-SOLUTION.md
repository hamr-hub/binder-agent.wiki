# 实现版技术方案：Mission MVP 编码落地

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Scope: 按 PRD 先落地可编译、可测试的 Mission MVP，后续再扩展本地 1B、TargetResolver、AndroidBackend 插件化。

## 1. 本次实现范围

本次编码实现聚焦最小闭环：

```text
MissionPlan JSON
  -> MissionPlanValidator
  -> RuleBasedTacticalAgent
  -> Binder Intent
  -> 现有 run_intent 安全链路
  -> ExperienceRecord
  -> binderctl mission / experience
```

未在本轮直接实现：

- Android `TargetResolver` 结构化节点打分。
- `AndroidBackend` 插件化。
- Capability Manifest v2 的完整 schema 扩展。
- Mission 与 Maestro/UIAutomator2 的互转。

这些已在 `plan.yaml` 中拆为后续任务。

## 2. 已落地模块

| 模块 | 文件 | 说明 |
| :--- | :--- | :--- |
| Mission schema | `schemas/mission-plan.schema.json` | 约束 MissionPlan，拒绝未知字段 |
| Experience schema | `schemas/experience-record.schema.json` | 约束可导出的执行轨迹 |
| Mission 类型 | `crates/binder-schemas/src/mission.rs` | `MissionPlan` / `MissionStep` / `ObservationPack` / `TacticalDecision` / `ExperienceRecord` |
| Mission 状态机 | `crates/binder-core/src/execution/mission.rs` | 线性多步任务状态、成功/失败/升级/取消 |
| Experience Store | `crates/binder-core/src/experience.rs` | 内存轨迹记录与 JSONL 导出 |
| Observation helper | `crates/binder-core/src/observation.rs` | MVP 空观测包 |
| Tactical Agent | `crates/binder-llm/src/tactical.rs` | 规则基线：`launch_app` / `click_text` / `input_text` / `screenshot` / `back` |
| Local Tactical sidecar | `crates/binder-llm/src/tactical.rs`, `config/local-model.example.toml` | OpenAI-compatible 本地模型接口；不可用时降级规则基线 |
| Edge model profile | `crates/binder-schemas/src/edge_model.rs`, `schemas/edge-model-profile.schema.json`, `config/edge-model-qwen3-1b.example.json` | 端侧 1B 主干、prompt 合同、Android 部署、真机验收、训练优化统一契约 |
| RPC | `crates/binder-rpc/src/lib.rs` | `run_mission` / `mission_status` / `cancel_mission` / `export_experience` |
| Daemon | `bin/binderd/src/main.rs` | Mission 入口复用现有 `run_intent`，记录 Experience |
| CLI | `bin/binderctl/src/main.rs` | `mission run/status/cancel`、`experience export`、`model profile/probe/bench/deploy-android/deploy-profile/probe-android/diagnose-android` |
| Training/deployment tools | `tools/edge_model/experience_to_sft.py`, `tools/edge_model/train_qlora.py`, `tools/edge_model/build_android_bundle.py` | Experience 转 SFT、离线 QLoRA 训练启动、Android 部署 bundle 生成 |
| 测试 | `crates/binder-core/tests/mission.rs`, `crates/binder-schemas/tests/mission_schema.rs`, `crates/binder-llm/tests/tactical.rs` | 覆盖 schema、状态机、规则 agent |

## 3. 安全关键点

- TacticalAgent 只输出 Binder `Intent`，不执行动作。
- 每个 Mission Step 通过 `allowed_capabilities` 限制可选能力。
- 每个 Intent 继续走现有 Schema、Capability、Policy、Adapter、Verifier、Audit 链路。
- R2+ 能力仍会被现有 Policy 拦截或要求确认；Mission 不绕过确认机制。
- Experience 导出跳过 `privacy_level=secret` 记录。
- LocalHttpTacticalAgent 输出的 `intent_type` 若不在 step `allowed_capabilities` 内，直接转为 replan，不进入执行链。
<<<<<<< HEAD
=======
- LocalHttpTacticalAgent 即使收到完整 `TacticalDecision`，也会由宿主重新钉住 `mission_id`、`step_id`、`target`、`decision_source=edge_model` 和 confidence，避免端侧模型伪造上下文或来源。
- TacticalAgent 参数会递归拒绝 `adb`、`shell`、`script`、`command`、`javascript` 等原始命令字段；命中后返回 `requires_replan=true`，不进入执行链。
>>>>>>> 00b6840 (init)

## 4. 当前限制

- `run_mission` 是同步执行入口，不是后台任务队列；`cancel_mission` 当前主要用于已记录状态。
- MVP ObservationPack 为空观测，尚未接 Android UI dump/screenshot artifact。
- 规则 TacticalAgent 只覆盖少数 skill。
- 本地模型 sidecar 已有 HTTP 接口和 Android 部署命令，但本机当前缺少 Android arm64 `llama-server` 和 GGUF 模型文件，真机启动需补齐 artifact。
- Experience Store 是内存实现，daemon 重启后丢失。
- `audit_id` 暂未从现有 AuditLogger 回传，Experience 中使用占位或空值。

## 5. 下一步编码顺序

1. 将 `run_mission` 改造成后台任务，返回 `mission_id` 后异步执行。
2. 接入 Android ObservationPack：activity、ui_dump_ref、screenshot_ref、device_state。
3. 增加 `TargetResolver`，替代 `click_text` 首个 contains 命中。
4. 升级 Capability Manifest v2，加入 Android package/signature/form factor 安全字段。
5. 补齐 `llama-server` Android arm64 构建产物和 GGUF 模型后，执行真机 sidecar 启动与 Mission 端到端验证。
