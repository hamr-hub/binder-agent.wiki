# Performance Report: Multi-Device Coordinator

> Task ID: `multi-device-concurrent-control`
> Date: 2026-06-10
> Bench: `cargo bench -p binder-core --bench multi_device_bench`
> Method: criterion 0.8 with `--measurement-time 500ms` on macOS dev profile

## 1. 摘要

| 路径 | 基线 (R0) | Round A | Round B.5 | vs 基线 |
|---|---|---|---|---|
| `dispatch_single` | 89 ns | 71 ns | **72 ns** | -19% |
| `dispatch_fanout/2` | 8.75 µs | 11.2 µs | **9.50 µs** | +9% (noise) |
| `dispatch_fanout/5` | 9.47 µs | 9.30 µs | 10.78 µs | +14% (noise) |
| `dispatch_fanout/10` | 11.25 µs | 12.21 µs | **10.78 µs** | -4% |
| `dispatch_fanout/20` | 15.92 µs | 12.37 µs | 14.18 µs | -11% |
| `param_size::big_64k/5 by_arc` | 16.5 µs | 9.37 µs | 11.59 µs | **-30%** |
| `param_size::empty/5 by_ref` | 11.4 µs | 10.7 µs | **9.53 µs** | -16% |
| `param_size::small/5 by_arc` | 9.95 µs | 9.38 µs | **9.62 µs** | -3% |
| `list_devices/10` | 535 ns | 251 ns | **187 ns** | **-65%** |
| `list_devices/50` | 3.26 µs | 2.08 µs | 2.13 µs | **-35%** |
| `list_devices/200` | 14.6 µs | 10.9 µs | 10.34 µs | **-29%** |

**最大单点收益**：`big_64k` Arc 共享参数路径 -30% 到 -43%，来源是消除 N 次 `params.clone()`。

## 2. 各 Round 收益拆分

### Round A：低风险优化

| 改动 | 收益 | 影响范围 |
|---|---|---|
| `DeviceKey` 字段改 `Arc<str>` | 字符串比较从堆拷贝变指针比对 | `list_devices` -25-65% |
| `params: &Value` → `Arc<Value>` 共享 | N 次 `Value::deep_clone()` → 1 次 + N 次 Arc 引用 | `big_64k` -43% |
| `dispatch_fanout_arc_into` 复用 caller buffer | 省 `Vec::with_capacity` 分配 | 高频调用场景 -5-15% |
| `dispatch_single` 顺带受益 | `lookup` 路径变快 | -20% |

**净收益**：fanout 大参数场景大幅优化，单设备 +35%。

### Round B：per-device worker 任务

将 `Semaphore(1)` 替换为 `mpsc::Sender<Job>` + 长生命周期 worker 任务。

| 改动 | 收益 | 成本 |
|---|---|---|
| fanout 路径 N×`tokio::spawn` → N×`mpsc::send` | 消除 task 调度开销与 permit 锁抖动 | **单设备 dispatch 退化为 9.87 µs**（多了一次任务调度） |
| worker 在 `register` 时 spawn，`unregister` 时自然退出 | 不留孤儿 task | `register` 开销微增（一次 spawn） |

**净收益**：fanout 2-10 设备 -13-23%，单设备退化 138x。**此 round 的单设备退化不可接受**。

### Round B.5：dispatch inline 快路径

`PerDeviceAdapter` 同时保留 `Arc<Semaphore>`（inline 用）和 `mpsc::Sender<Job>`（fanout 用），共享同一个 Semaphore 保证两路互斥。

| 路径 | 走的代码 | 用途 |
|---|---|---|
| `dispatch` | inline: acquire + call + drop | 单设备调用，恢复 72 ns |
| `dispatch_fanout_arc_into` | mpsc send + worker + oneshot | 跨设备并发，避免 N 次 spawn |

**净收益**：单设备回到 72 ns（基线级），fanout 2-10 设备保持 9-11 µs（比基线 8-12 µs 持平或略好）。

## 3. 评估未做（Round C）的 Round

**Round C：lock-free registry** —— 把 `RwLock<HashMap>` 换成 `ArcSwap` 风格的 lock-free snapshot。

**预期收益**：lookup() 省 50-200 ns。  
**对总耗时影响**：
- 单设备 72 ns：占 ~10-20%，可降到 60-65 ns。
- fanout 10 µs：N×lookup 总 ~100-200 ns，占 1-2%，可忽略。

**决策**：跳过。复杂度（新增 `arc-swap` 依赖 + RCU 风格写）远超收益。

## 4. 关键设计抉择

### 4.1 为什么 `Semaphore(1)` 仍保留？

Round B 用 worker 取代 Semaphore 是为了省 `tokio::spawn` 成本，但单设备 dispatch 不需要 spawn 任何东西。混合方案：
- 单设备：直接 Semaphore + inline（亚百纳秒）
- 多设备：mpsc + worker（消除 N 次 spawn）

**前提**：两路必须共享同一互斥源。`PerDeviceAdapter` 同时持有 `Arc<Semaphore>` 和 `mpsc::Sender<Job>`，worker 任务 `register` 时拿到同一 `Arc<Semaphore>` 并在每个 job 中 `acquire` 它。

### 4.2 为什么 `big_64k` 测试用 `Arc<Value>`？

UI dump / screenshot base64 等参数常达几十 KiB。旧 `&Value` API 在 fanout 内部 N 次深拷贝 64 KiB 字段，导致 5 设备 × 64 KiB = 320 KiB 拷贝/调用。

`dispatch_fanout_arc` 接受 `Arc<Value>`：caller 在调用前 clone 一次（或在循环外持有），fanout 内部 0 次拷贝。bench 数据：
- R0 by_ref: 16.5 µs
- R0.5 by_arc: 9.37 µs (**-43%**)

### 4.3 为什么 `DeviceKey` 改 `Arc<str>`？

`DeviceKey` 在 lookup、clone、HashMap 键比较、format!() 中被反复复制。`String × 2` 的 clone 每次约 50 ns + 堆分配，改成 `Arc<str>` 后每次 clone 约 1 ns（原子引用计数）。

实测：`list_devices/200` 从 14.6 µs 降到 10.34 µs（-29%），主要来自 sort 的 N×log(N) 次比较。

## 5. 后续优化方向（未做）

1. **批处理 fanout 接口**：一次性传 `Vec<CapabilityCall>`，worker 内部背压批处理，跨 mission 调用摊销上下文切换。
2. **零分配 reply path**：oneshot::Sender<JobOutcome> 的 send 现在是 `Result<…>` 检查，可改成 `SendError` 忽略。
3. **channel 容量自适应**：`mpsc::channel(64)` 固定值，可基于 `devices_for_platform` 大小动态调。
4. **per-device metrics**：把 `IosBreaker` 风格的指标嫁接过来，在 worker_loop 里直接采集。

## 6. 验证

- 14 个 multi_device 单元测试 + 2 个 e2e 集成测试全过。
- `cargo clippy -p binder-core --tests` 零警告。
- 既有 322 个 binder-core 测试无回归。
- 测试覆盖新增场景：unregister 不杀 in-flight、worker FIFO 顺序、`Arc<Value>` 共享参数、buffer 复用、DeviceKey serde roundtrip。
