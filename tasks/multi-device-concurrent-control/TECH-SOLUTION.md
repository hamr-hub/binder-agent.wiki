# Tech Solution：多设备同时自动化操控

> 配套 PRD：`PRD.md`

## 1. 架构概览

```
                        +-----------------------------+
   mission / CLI / MCP  |  MultiDeviceCoordinator     |
   --------------------▶|  (Arc<RwLock<HashMap>>)     |
                        |                             |
                        |  dispatch / dispatch_fanout |
                        |  dispatch_all_for_platform  |
                        +-------------+---------------+
                                      |
                       Arc<dyn HostAdapter> + Semaphore(1)
                                      |
                +---------------------+---------------------+
                |                     |                     |
         AndroidAdapter          AndroidAdapter         IosAdapter
         device=A                device=B               device=C
```

核心代码：`crates/binder-core/src/execution/multi_device.rs`

## 2. 关键设计

### 2.1 为什么是 `Semaphore(1)` 而不是 `Mutex<()>`？

- `tokio::sync::Mutex` 在持有时是排他的，调用方 `await` 时仍能阻塞；`Semaphore::acquire().await` 给出 `SemaphorePermit` 守卫，对外观察更显式（"permit" vs "guard"）。
- 未来要扩展成"每设备最多 K 个并发"（K=1 是特例）只需把 `new(1)` 改成 `new(K)`，无需改 API。
- `Semaphore` 在跨 `.await` 持锁时不会跨任务搬家，更适合本场景。

### 2.2 为什么 fan-out 用 `tokio::spawn` 而不是 `futures::join_all`？

- `join_all` 会让 caller task 持有 N 个 future；只要 caller 持锁就阻塞所有 N 台设备。
- `spawn` 把执行搬到 runtime 调度器，caller 立即拿到 handles，可以用 `try_join_all` / 选择性等待。
- 失败隔离更稳：单个 `tokio::spawn` 内的 panic 由 join 错误捕获，不会拖垮其他设备（测试 `fanout_reports_partial_failure_without_cancelling_others` 验证）。

### 2.3 顺序稳定性

`dispatch_fanout` 显式 `Vec<JoinHandle>` 入队、`Vec<DeviceOutcome>` 出队按入队顺序 push。无论完成顺序如何，caller 拿到的 `outcomes[i]` 永远对应 `targets[i]`，便于做结果/设备配对（`fanout_preserves_target_order` 测试验证，含不同 sleep 干扰）。

### 2.4 失败分类

- Adapter 内部 `ExecutionFailed` / `Timeout` / `PreconditionFailed` / `CapabilityNotFound` —— 业务错误。
- `tokio::spawn` panic / join 错误 —— 内部错误，包装为 `AdapterError::Internal(...)`，caller 仍能拿到 `DeviceOutcome`。
- 未知设备 —— `PreconditionFailed`，调用方可以据此决定是注册新设备还是中止。

## 3. 集成点（后续 round）

- `BinderCoreServer::run_mission` 升级为 fan-out-aware mission：当 `mission.targets` 包含多设备时，自动改走 `dispatch_fanout`。
- `session.send_directive` 在 `cloud_edge.rs` 增加 `multi_device_targets` 字段。
- `list_adapters` RPC 返回从"adapter 名列表"扩展为"device 列表"（保持向后兼容）。
- `dispatch_fanout` 在 binderd 主进程内增加一个 budget（默认无限），由 `--max-fanout` CLI flag 控制。

## 4. 测试矩阵

| 测试 | 验证目标 |
| --- | --- |
| `register_and_list_devices` | 注册/列表/平台过滤 |
| `dispatch_unknown_device_returns_precondition_failed` | 未知设备诊断 |
| `same_device_dispatches_are_serial` | 同设备串行（4×30ms ≥ 120ms） |
| `fanout_across_devices_is_concurrent` | 跨设备并发（2×50ms < 95ms） |
| `fanout_reports_partial_failure_without_cancelling_others` | 失败隔离 + 部分成功 |
| `fanout_preserves_target_order` | 输入输出顺序一致 |
| `dispatch_all_for_platform_targets_only_that_platform` | platform 过滤 |
| `unregister_breaks_future_dispatches` | 反注册后不可调用 |
| `fanout_does_not_double_register_serial_clash` | 同设备多入口 fan-out 仍串行 |
| `e2e_fleet_dispatch_runs_in_parallel_and_aggregates` | 集成测试：4 设备 fleet，混合成功/失败 |
| `e2e_unknown_device_propagates_precondition_failed` | 集成测试：未知设备诊断 |
