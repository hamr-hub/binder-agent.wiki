# PRD-X: 提交 CachedResolver + SchemaValidator 单飞优化

> status: candidate
> 来源: 工作树 pre-existing WIP(6 个文件,360+/173-)
> 范围: 收尾 WIP + 跑全量测试 + 提 PR

## 1. 目标

`e35632e feat(prod): Phase 5-7 close-out` 在 CHANGELOG 承诺了 CachedResolver O(1) 索引,但 binderd 热路径还在用 `registry.list_all().cloned().collect()` + 线性 scan。SchemaValidator 用 `RwLock<HashMap>` 每次 dispatch 都可能重新编译 schema。

完成本 PRD:
- `BinderCoreServer::run_intent` 用 CachedResolver O(1) 查 binding(替代 linear scan)
- `SchemaValidator::validate` 用 `Mutex<HashMap<cap_id, Arc<OnceLock<Result<Arc<Validator>, String>>>>>` 单飞编译
- 跑全量 `cargo test --workspace` 绿
- 跑 `cargo clippy --workspace --tests -- -D warnings` 干净
- 提 PR / commit 到 main

## 2. 范围 / 不做

**做:**

- 收尾 `bin/binderd/src/main.rs` 的 CachedResolver 接入(已完成 95%,只需最后验证)
- 验证 `crates/binder-core/src/capability/resolver.rs::from_core_registry` 实现正确
- 验证 `crates/binder-core/src/policy/schema.rs` SchemaValidator OnceLock 化
- fmt 漂移 fix:`crates/binder-host-android/src/eastmoney_navigate.rs` + `crates/binder-phantom-agent/src/bin/phantom-agent.rs`
- 跑 `cargo fmt --all` 收口
- 跑全量测试 + clippy
- commit + push(若 CI 恢复打 tag)

**不做:**

- 不动 production 行为,只动 performance / style
- 不改 schema / capability YAML / policy 决策
- 不引入新依赖
- 不重写 CachedResolver 本身(`e35632e` 已交付)

## 3. 接口契约 (delta)

无外部接口变更。`CachedResolver` 内部 API 加 `from_core_registry(&Registry) -> Self` 构造函数(避免中间 `Vec<Capability>` 深拷贝)。`SchemaValidator` 内部数据结构 `RwLock<HashMap>` → `Mutex<HashMap<_, Arc<OnceLock<...>>>>`(API 不变)。

## 4. 安全边界

- CachedResolver 是纯性能优化,所有 capability 解析结果一致
- SchemaValidator OnceLock 化保证 schema 只编译一次;`Err` 分支缓存错误避免重试风暴
- fmt 漂移不影响语义
- 不触碰 Policy / Verifier / Rollback / Audit 任何决策

## 5. 测试计划

- `cargo test --workspace` 全绿
- `cargo test -p binder-core --lib` 重点验证 CachedResolver 单元
- `cargo test -p binder-core --test policy` 重点验证 SchemaValidator
- `cargo clippy --workspace --tests -- -D warnings` 干净
- 跑 `cargo bench -p binder-core --bench resolver_bench` 看 O(1) 改进(可选)

## 6. 验收清单

- [ ] `cargo test --workspace` 全绿
- [ ] `cargo clippy --workspace --tests -- -D warnings` 干净
- [ ] `cargo fmt --all -- --check` 干净
- [ ] `BinderCoreServer` 全部构造点(2 处)含 `cached_resolver`
- [ ] `reload_overlay_registry` 含 `cached_resolver` 参数
- [ ] `SchemaValidator::validate` 命中后零 schema 重编译
- [ ] 提交信息含 `perf:` 前缀(性能类变更)
- [ ] docs submodule 同步(更新 `docs/tasks/cached-resolver-hotpath/ACCEPTANCE-REPORT.md`)

## 7. 风险与回滚

- 风险: CachedResolver 索引错位 → run_intent 找不到 capability → CoreError::CapabilityNotFound
  - 缓解: 现有 `e35632e` 已加 `criterion bench` + 单元测试,索引语义对齐
- 风险: SchemaValidator OnceLock 化时若 Err 分支缓存错误信息,后续修复 schema 后需重启 daemon
  - 缓解: dev 模式可加 `BINDER_SCHEMA_CACHE_RESET=1` env hook(本轮不做)
- 回滚: 单个 `git revert` 即可,production 行为不变

## 8. 依赖与外延

- 完成本 PRD 后,Phase 5 close-out 真正落地
- `prd-opt-edge-optimization` plan.yaml T5/T6 可勾掉
- 阻塞 release-plz 下一次发版(binderd 编译错误将解开)

## 9. 实施拆分

1. 跑 `cargo test --workspace` 验证当前 WIP 已可工作
2. 跑 `cargo clippy --workspace --tests -- -D warnings` 修剩余警告
3. 跑 `cargo fmt --all -- --check` 确认已 fmt
4. 跑特定 benchmark / smoke 验证 CachedResolver 行为等价
5. commit + push(若 CI 恢复打 tag)
6. 更新 docs submodule ACCEPTANCE-REPORT
