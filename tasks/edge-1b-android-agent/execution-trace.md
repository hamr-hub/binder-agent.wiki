# 执行轨迹：端侧 1B 战术智能体与 Binder 协同 MVP

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Status: MVP GREEN

## 本次实现范围

已完成：

- T1：新增 `MissionPlan` / `ExperienceRecord` JSON Schema 与 Rust 类型。
- T2：新增线性 `MissionExecution` 状态模型，支持多步推进、完成、失败和 escalated。
- T3：新增 `TacticalAgent` trait 与 `RuleBasedTacticalAgent`，支持 `launch_app`、`click_text`、`input_text`、`screenshot`、`back`。
- T4：新增 `ObservationPack` 空观测构造与内存版 `ExperienceStore`，支持 JSONL 导出并过滤 `secret` 级样本。
- T5：扩展 RPC/CLI，增加 `run_mission`、`mission_status`、`cancel_mission`、`export_experience` 便捷入口。
- T6.1：新增 `LocalHttpTacticalAgent`，支持 OpenAI-compatible 本地 sidecar；扩展 `binderctl model probe/deploy-android/probe-android`。
- T7：新增 Mission schema、TacticalAgent、MissionExecution 的基础测试。

保留后续：

- T6：Android Host 结构化 `UiNode`、`TargetResolution`、overlay 详情、`signature_digest` capability 尚未实现。
- T6.1：本机当前缺少 Android arm64 `llama-server` 和 GGUF 模型文件，已验证 CLI 会给出明确缺失 artifact 错误；真机启动需补齐这两个文件。
- T7：AndroidWorld Easy 任务适配和 MobileSafetyBench 风格测试尚未接入。

## 关键代码变更

- `schemas/mission-plan.schema.json`
- `schemas/experience-record.schema.json`
- `crates/binder-schemas/src/mission.rs`
- `crates/binder-llm/src/tactical.rs`
- `crates/binder-core/src/execution/mission.rs`
- `crates/binder-core/src/experience.rs`
- `crates/binder-core/src/observation.rs`
- `crates/binder-rpc/src/lib.rs`
- `bin/binderd/src/main.rs`
- `bin/binderctl/src/main.rs`
- `config/local-model.example.toml`
- `crates/binder-schemas/tests/mission_schema.rs`
- `crates/binder-llm/tests/tactical.rs`
- `crates/binder-core/tests/mission.rs`

## 兼容处理

实现过程中发现工作区已有 `cloud_edge` 相关代码和 RPC，会话模型已经覆盖一部分实时协同能力。本次没有回退这些变更，而是补充独立的 `mission` schema/types 和 `run_mission` 便捷入口，使最新 PRD 的 Mission/Tactical MVP 可以直接运行，同时保留现有 `session.*` 实时协同 API。

## 验证记录

```bash
cargo test -p binder-schemas --test mission_schema
cargo test -p binder-llm --test tactical
cargo test -p binder-core --test mission
cargo test -p binderd
cargo test -p binderctl
cargo fmt --check
cargo test --workspace
BINDER_ADB_PATH=/Users/hyx/Library/Android/sdk/platform-tools/adb BINDER_ANDROID_DEVICE_ID=4ec5f067 cargo test -p binder-host-android --test real_device realdev_describe_host -- --ignored --nocapture
BINDER_ADB_PATH=/Users/hyx/Library/Android/sdk/platform-tools/adb BINDER_ANDROID_DEVICE_ID=R5CR70SRPSD cargo test -p binder-host-android --test real_device realdev_describe_host -- --ignored --nocapture
BINDER_ADB_PATH=/Users/hyx/Library/Android/sdk/platform-tools/adb BINDER_ANDROID_DEVICE_ID=4ec5f067 cargo test -p binder-host-android --test real_device realdev_battery_and_network -- --ignored --nocapture
BINDER_ADB_PATH=/Users/hyx/Library/Android/sdk/platform-tools/adb BINDER_ANDROID_DEVICE_ID=R5CR70SRPSD cargo test -p binder-host-android --test real_device realdev_battery_and_network -- --ignored --nocapture
```

结果：本地/全量测试全部通过；两台真机的 describe_host 与 battery/network 只读验证通过。模型 sidecar 端口探测未发现运行中的 `/v1/models` 服务；部署命令因缺少本地 `llama-server` 与 GGUF 文件而停止，未对设备写入模型 artifact。

## 2026-05-18 P0 安全加固复验

新增实现：

- `MissionPlan` 增加 `mission_intent`、`authority_lease`、`mission_mode`。
- `MissionExecution` 校验 Authority Lease 的过期、撤销、capability scope、package scope、max_steps 和 degraded mode 风险边界。
- `binderd run_mission` 执行 step 前拒绝超出 lease `max_risk` 或 degraded mode 允许范围的 capability。
- `binder-mcp` 默认工具收敛为 `binder.mission.run/status/cancel` 和 `binder.experience.export`；raw tools 仅在 `BINDER_MCP_ENABLE_RAW_TOOLS=true` 下暴露。
- `ExperienceRecord` 增加数据治理字段，`ExperienceStore` 默认过滤 personal/secret，`EvolutionEngine` 仅选择 eligible 且 test/public 的样本。

复验通过：

```bash
cargo fmt --check
git diff --check
cargo test -p binder-schemas --test mission_schema --locked
cargo test -p binder-core --test mission --locked
cargo test -p binder-mcp --locked
cargo test -p binder-core --lib --locked
cargo test -p binderd --locked
cargo test -p binder-llm --test tactical --locked
```

全量 `cargo test --locked` 因本机磁盘空间不足和并发 Cargo/Clippy 进程中断，未得到完整结果；定向测试未发现断言失败。

## 2026-05-18 后续验证尝试

新增完成：

- 运行 `cargo metadata --locked --no-deps`，结果通过，确认 `Cargo.lock` 与 workspace 元数据一致。
- 将 `Cargo.lock` 收敛为最小必要变更：新增 `binder-host-utils` workspace package 记录及其在 Darwin/Linux/Windows host 中的依赖关系；撤回 `cargo generate-lockfile` 带来的 `openssl` / `openssl-sys` / `winnow` 无关版本漂移。
- 运行 `git diff --check`、`cargo fmt --check`、JSON Schema 解析、PRD YAML 解析，均通过。
- 使用独立 target 运行 `cargo test -q -p binder-schemas --locked -j 1 --target-dir /tmp/codex-verify-binder-schemas`，通过：
  - 20 个 lib tests
  - 3 个 edge model schema tests
  - 4 个 mission schema tests
  - 0 个 doctests

后续阻断：

- 从 `binder-rpc` 开始继续逐包验证时，Cargo 多次被外部清理/Clippy 进程中断，进程退出码为 `-1`，没有 Rust 编译错误输出。
- 观察到外部进程执行 `kill -9 ... android-binder-agent ... cargo` 和 `rm -rf target ...`，会直接中断本轮验证进程。
- 本机可用磁盘最低降至约 517MiB，无法稳定完成 workspace 或分包冷编译。

当前判断：后续验证未暴露新的代码断言失败；剩余未完成项属于本机资源与并发进程阻断，需要在释放磁盘并停止并发 Cargo/Clippy 后继续。

## 2026-05-18 最终轻量复核

复核通过：

```bash
git diff --check
cargo fmt --check
cargo metadata --locked --no-deps
```

环境状态：

- `df -h . /tmp ~/.cargo` 显示当前可用空间约 1.8GiB。
- 当前未发现可继续稳定完成全量 workspace Rust 编译的空间余量。
- 因此本轮验证止步于轻量一致性检查和已通过的定向测试，不继续启动新的全量 `cargo test --locked`，避免因资源不足产生非代码原因失败。
