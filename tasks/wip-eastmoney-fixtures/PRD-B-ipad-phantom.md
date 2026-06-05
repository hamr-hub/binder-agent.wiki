# PRD-B: iPad Phantom Eastmoney 能力面

> status: candidate (backlog)
> 范围: 跨 iOS host + App Intents bridge,多轮 scope。

## 1. 目标

Android Phantom (东方财富) 已经在 21+ capability / 真机验收完成。iOS 端仅 5 个 generic capability,`tests/mission/eastmoney_ipad_observation_then_trade.json` fixture 已就绪但无对应实现。补齐 iPad 端 Phantom 能力面,达成跨平台 parity:

- `ios.observation.capture` 已在(`contains_raw_screen=false`)
- 缺:`ios.eastmoney.account.observe` / `ios.eastmoney.trade.pending_orders.observe` / `ios.eastmoney.trade.prepare_order_ticket` / `ios.eastmoney.trade.draft_condition_order`
- 通过 `ios.shortcut.run` 走 App Intents Shortcut 桥

## 2. 范围 / 不做

**做:**

- `capabilities/ios/ios.eastmoney.*` YAML 套件
- `crates/binder-host-ios/src/lib.rs` 内 4 个 execute 分支(只读优先,确认弹窗,无密码录入)
- `ios/BinderIntentBridge/Sources/...` Shortcut 桥 Swift 实现
- `tests/mission/eastmoney_ipad_observation_then_trade.json` 端到端 dry-run 通过

**不做:**

- 不支持 `submitted=true`(iOS 端始终 dry-run)
- 不写 PIN / 密码(只走 Shortcut + binderctl 显式确认)
- 不引入新 sidecar

## 3. 接口契约 (delta)

只读 capability 3 个 + 半只写 1 个。schema 与 Android 端对齐,host 字段固定为 `ios`。

## 4. 安全边界

- 所有 capability 标注 `live_trade: false` 或 `read_only: true`
- Broker-side 字段填充强制走 `ios.shortcut.run` allowlist(`BINDER_IOS_ALLOWED_SHORTCUTS`)
- 物理 iPad 路径要求 signed App Intents bridge(开发期 dry-run 默认拒绝)
- Audit hash chain / OODA trace 完整记录 Shortcut name 与 redacted params

## 5. 测试计划

- `cargo test -p binder-host-ios`
- `cargo test --test mission eastmoney_ipad_observation_then_trade`
- macOS 模拟器:启动 Eastmoney iPad + xcrun simctl,跑 guarded validator
- 物理 iPad:需 Mac + 签名证书,CI 不强制(标 skip)

## 6. 验收清单

- [ ] 4 个新 capability YAML 加载通过
- [ ] 4 个新 execute 分支在 scripted backend 下全绿
- [ ] mission fixture 端到端跑通
- [ ] 不引入新外部依赖
- [ ] 不改 Intent / Policy / Verifier

## 7. 风险与回滚

- 风险: iOS 端 App Intents / Shortcut 链路与 Android 端行为偏差;桥调用需异步等待完成
- 回滚: capability YAML 删除 + 路由分支 dead_code 即可

## 8. 依赖与外延

- 需 macOS 主机做模拟器测试(Linux 环境只跑 dry-run)
- 阻塞:`PRD-Capability-Policy` 的 financial_broker 子类细化
- 估算:2–3 轮 optimize-loop 才能完成

## 9. 实施拆分(多轮)

1. Round N: capability YAML 套件 + schema 增量
2. Round N+1: iOS host 4 个只读分支 + scripted backend
3. Round N+2: Shortcut 桥 Swift 实现 + 模拟器端到端
