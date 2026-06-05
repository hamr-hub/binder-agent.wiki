# PRD-A: 关闭 binder-host-android 2 个 WIP Eastmoney live-trader 测试

> status: candidate
> 范围: 仓库内 fixture/test 改动,不修改 production 代码。

## 1. 目标

`crates/binder-host-android/src/lib.rs` 内 2 个 `#[ignore]` 测试 `// TODO(round-N+1)` 自检完成度。原代码已写好,只缺 4 个 UI dump XML fixture。完成本 PRD 后:

- `test_eastmoney_submit_order_ticket_executes_submit_and_detects_pending_growth` 走通完整 5 步:initial-check → tap 提交 → tap 确定 → capture-baseline-pending → poll-pending-growth
- `test_eastmoney_cancel_pending_order_executes_tap_and_confirms_disappearance` 走通 4 步:initial-pending → tap 撤单 → confirm-dialog(确定/确认) → post-cancel-pending-empty
- 移除两条 `#[ignore = "WIP: ..."]` 标签,让 CI 默认执行

## 2. 范围 / 不做

**做:**

- 在 `crates/binder-host-android/src/lib.rs` 测试模块顶部新增常量:
  - `TEST_EASTMONEY_ORDER_TICKET_CONFIRM_XML`(带"确定"按钮的订单确认弹窗)
  - `TEST_EASTMONEY_ORDER_TICKET_WITH_DIALOG_XML`(订单确认弹窗 + 提交按钮)
  - `TEST_EASTMONEY_CANCEL_CONFIRM_DIALOG_XML`(撤单确认弹窗,带"确定/确认/撤销"按钮)
- 把 `ScriptedDumpBackend` 的 `responses` 列表按真实 production flow 顺序填充
- 删除 2 处 `// TODO(round-N+1)` 与对应 `#[ignore = "WIP: ..."]`
- 跑 `cargo test -p binder-host-android --lib eastmoney` 全绿

**不做:**

- 不动 `eastmoney.trade.submit_order_ticket` / `cancel_pending_order` 的 production 函数
- 不引入新依赖、不改 schema、不改 capability YAML
- 不触碰 Policy / Verifier / Rollback / Audit
- 不创建真机测试(脚本 backend 足以覆盖代码路径)

## 3. 接口契约 (delta)

无新接口。只在 `#[cfg(test)] mod tests` 内新增 3 个 XML fixture 常量 + 调整 2 处 `responses` 数组。

## 4. 安全边界

测试模块本身 `#[cfg(test)]`,不进入 release 产物。`scripted backend` 走 mock,不触达真机,`has_tap` 断言校验的是 `input tap` 命令字符串而非真实点击。生产路径上的 `pin_source` / `live_*_yuan` / 双重 daily-cap 检查全部保留 — 测试只是补齐 fixture 让现有断言能跑通。

## 5. 测试计划

- `cargo test -p binder-host-android --lib eastmoney` 全绿
- `cargo check --tests --workspace` 仍无 warning(尤其保留 `live_trade: false`)
- `cargo clippy -p binder-host-android --tests -- -D warnings` 通过
- 维持现有 `bin/binderd` 6 个 dead_code 警告(已知,不动)

## 6. 验收清单

- [ ] `test_eastmoney_submit_order_ticket_executes_submit_and_detects_pending_growth` 默认执行
- [ ] `test_eastmoney_cancel_pending_order_executes_tap_and_confirms_disappearance` 默认执行
- [ ] `cargo test -p binder-host-android --lib` 全绿(除已 ignore 的非 WIP 测试)
- [ ] `cargo clippy -p binder-host-android --tests -- -D warnings` 通过
- [ ] `git diff` 仅含 `crates/binder-host-android/src/lib.rs`(测试模块内)

## 7. 风险与回滚

- 风险: fixture XML 错位 → production flow 中某些 `tap_any_text` 走错分支 → 测试失败但不破坏 production
- 回滚: `git revert <commit>`,或保留 `#[ignore]` 不动

## 8. 依赖与外延

- 无外部依赖
- 不阻塞其他任务
- 完成本 PRD 后,`bin/binderd` 的 live_trade gate 测试覆盖度提升;为后续同花顺期货通 / 多账户 / 跨券商扩展铺平

## 9. 实施拆分

1. 新增 `TEST_EASTMONEY_ORDER_TICKET_CONFIRM_XML`(订单确认弹窗)
2. 新增 `TEST_EASTMONEY_CANCEL_CONFIRM_DIALOG_XML`(撤单确认弹窗)
3. 调整 submit 测试 `responses`:加入 initial → confirm dialog → baseline pending → after pending
4. 调整 cancel 测试 `responses`:加入 confirm dialog 步骤
5. 删除 2 条 `#[ignore = "WIP: ..."]` 标签与对应 TODO 注释
6. 跑 `cargo test`,迭代直到全绿
