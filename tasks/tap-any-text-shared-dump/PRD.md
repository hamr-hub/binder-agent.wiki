# PRD-η: tap_any_text 多 label 共享 1 dump

> status: candidate
> 范围: crates/binder-host-android/src/lib.rs (单函数)

## 1. 目标

`AndroidAdapter::tap_any_text(labels: &[&str])` 当前对每个 label 都调用
`eastmoney_navigate::tap_text(self, label)`,每次都做 1 次 fresh UI dump。
当 labels 有 N 个候选时(典型: `["提交", "下单", "提交订单", "submit", "place order"]`),
会有 N 次重复 dump,每次 dump 在 Eastmoney home 屏因 banner 持续动画
会 retry 5 次,实际 ADB round-trip 1-3s × N,极端情况浪费 6-9s。

参考 `c4b6f8a` 已经在 `prepare_order_ticket` 路径用
`eastmoney_dump_snapshot` + `tap_text_with_dump` 解决同一问题,把同模式
套到 `tap_any_text` 即可。

## 2. 范围 / 不做

**做:**

- 改 `tap_any_text` 内部: 先 1 次 `eastmoney_dump_snapshot`,然后用
  `tap_text_with_dump(self, label, &dump)` 依次尝试所有 label
- 行为等价(任一 label 命中即返回,否则 None)
- 验证 WIP 测试(test_eastmoney_submit_order_ticket_..., test_eastmoney_cancel_pending_order_...)
  的 queue 映射仍然对得上(可能要调整 queue 边界)

**不做:**

- 不动 `tap_text` 本身(避免 test fragility,defer)
- 不动 `prepare_order_ticket` 已有优化
- 不引入新依赖
- 不改 production 行为

## 3. 接口契约 (delta)

`tap_any_text` 私有方法签名不变。

## 4. 安全边界

- Audit 链路: `tap_text_with_dump` 已经保留 dump.source,audit chain
  仍能区分 fresh / cached 来源
- Verifier 看到的是同一个 dump,行为等价
- 失败时 (所有 label 都未命中) 仍返回 Ok(None),与原行为一致

## 5. 测试计划

- `cargo test -p binder-host-android --lib` 全绿
- 现有 WIP 测试的 `responses` 队列可能需要微调(因为 dump 数量变化)
- `cargo clippy -p binder-host-android --tests -- -D warnings` 干净
- `cargo fmt --all --check` 干净

## 6. 验收清单

- [ ] `tap_any_text` 改用 single-dump + N × `tap_text_with_dump`
- [ ] `cargo test -p binder-host-android --lib` 100/100 绿
- [ ] `cargo clippy -p binder-host-android --tests -- -D warnings` 干净
- [ ] `cargo fmt --all --check` 干净
- [ ] 提交信息含 `perf:` 前缀
- [ ] docs submodule 同步

## 7. 风险与回滚

- 风险: WIP 测试 queue mapping 边界可能偏移 → 微调 responses
- 风险: dump.source 在 audit 中标记为 "file_ui_dump" 而非 "fresh"
  (语义上等价,但 chain hash 可能不同)
- 回滚: 单 `git revert`

## 8. 依赖与外延

- 与 c4b6f8a (prepare_order_ticket 同样优化) 一致
- 完成后 `prd-opt-edge-optimization` 性能清单可进一步勾掉

## 9. 实施拆分

1. 改 `tap_any_text` 实现
2. 跑测试,微调 queue 边界
3. clippy + fmt
4. 提交 + push
