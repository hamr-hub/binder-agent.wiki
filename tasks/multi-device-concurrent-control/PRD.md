# PRD：多设备同时自动化操控

> Task ID: `multi-device-concurrent-control`
> Date: 2026-06-10
> Version: 0.1
> Source Spec: `docs/superpowers/specs/2026-06-10-multi-device-concurrent-control-design.md`

## 1. 目标

在 Binder Runtime 中引入"多设备同时自动化操控"能力，让 N 台 Android / iOS 设备可以并发地执行同一组 Intent / Capability，而不需要为每台设备开一个 host-adapter 进程。

核心场景：

- **实验室回归**：5-10 台手机同时跑同一组 mission，缩短端到端测试时间。
- **批量运维**：在所有已注册设备上同步下发 profile、reboot、OTA 校验。
- **实时协同**：`session.stream_state` / `session.send_directive` 在多设备上的横向 fan-out。

## 2. 范围

### 2.1 核心抽象

- `DeviceKey = (platform, device_id)` 二元组，平台为 `"android"` / `"ios"` 等，device_id 为 ADB serial / iOS UDID / 主机名。
- `MultiDeviceCoordinator`：中央注册表 + 调度器。
  - `register(platform, device_id, adapter)` / `unregister` / `list_devices` / `devices_for_platform`
  - `dispatch(device, capability, params)`：单设备串行执行
  - `dispatch_fanout(targets, capability, params)`：跨设备并发，返回 `DispatchReport`
  - `dispatch_all_for_platform(platform, capability, params)`：fleet-wide 调用
- `DeviceOutcome { device, result, duration_ms }`
- `DispatchReport { outcomes, all_ok, any_ok, failed() }`

### 2.2 并发模型

- **同设备内串行**：每台设备持有一个 `Semaphore(1)`，确保 UI 事件不会交错。
- **跨设备并发**：通过 `tokio::spawn` 派发到 N 个设备，互不阻塞。
- **失败隔离**：单台失败不影响其他设备；`DispatchReport.failed()` 暴露失败清单。
- **顺序稳定**：`outcomes` 顺序与输入 `targets` 一致，便于调用方做结果-设备映射。

### 2.3 兼容既有契约

- 不修改 `HostAdapter` trait，新增 `MultiDeviceCoordinator` 作为上层封装。
- `IosBreaker`、`RpcAdapterClient::CircuitBreaker` 保持原位，本层只做路由与串行化。
- Capability Registry / Policy Engine / Verifier / Rollback / Audit 不变；审计行天然按设备分裂。

### 2.4 非目标

- 不在 `MultiDeviceCoordinator` 内引入新的 circuit breaker。
- 不替代既有"多 host 进程"模式——`RpcAdapterClient` 仍可独立部署。
- 不在 `dispatch_fanout` 内部做全局超时，由调用方在 `params` 中携带 deadline。

## 3. 验收标准

1. `cargo test -p binder-core` 全套通过（≥ 322 个测试）。
2. `cargo test -p binder-core --test multi_device_e2e` 通过（2 个集成测试）。
3. 9 个并发/隔离形状测试覆盖：
   - 注册/列表/反注册
   - 未知设备 → `PreconditionFailed`
   - 同设备 N 次串行（总耗时 ≥ N × 单次耗时）
   - 跨设备并发（总耗时 ≪ N × 单次耗时）
   - 部分失败 → 报告里能看到失败设备，其他设备结果仍落地
   - `targets` 顺序与 `outcomes` 顺序一致
   - 同设备多入口 fan-out 仍按设备串行
4. clippy 零警告（`cargo clippy -p binder-core --tests`）。
5. 不修改 `HostAdapter`、Capability Registry、Policy、Audit 任何既有签名。
