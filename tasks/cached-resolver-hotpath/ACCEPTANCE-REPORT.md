# PRD-X Acceptance Report

## 状态: ✅ done

## 改动文件 (6 个, 360+/173-)

### 1. `crates/binder-core/src/capability/resolver.rs` (+28)
- 新增 `CachedResolver::from_core_registry(&Registry) -> Self` 构造函数
- 避免中间 `Vec<Capability>` 深拷贝:直接遍历 registry → 索引

### 2. `bin/binderd/src/main.rs` (+51/-15)
- `BinderCoreServer` 结构体新增 `cached_resolver: Arc<RwLock<CachedResolver>>` 字段
- `run_intent` 热路径用 CachedResolver O(1) `HashMap::get` 替代 `registry.list_all() + Router::resolve` 线性扫描
- `reload_overlay_registry` 新增 `cached_resolver` 参数:overlay 重建时同步刷新索引
- 2 处 `BinderCoreServer` 构造点(test + main)同步补字段

### 3. `crates/binder-core/src/policy/schema.rs` (+138/-25)
- `SchemaValidator` 数据结构从 `RwLock<HashMap<String, Arc<Validator>>>` 改为 `Mutex<HashMap<String, Arc<OnceLock<Result<Arc<Validator>, String>>>>>`
- 关键变化:每个 `(cap_id)` schema **只编译一次**,N 线程并发命中只有一个真正调 `Validator::new`
- 缓存错误结果(`Err` 分支)避免 schema 错误反复重试编译
- 模块顶部 doc 注释解释缓存语义

### 4. `crates/binder-host-android/src/eastmoney_navigate.rs` (+18/-13)
- `cargo fmt --all` 收口的多行表达式格式
- 无语义变化

### 5. `crates/binder-phantom-agent/src/bin/phantom-agent.rs` (+19/-28)
- `cargo fmt --all` 收口的多行表达式格式
- 无语义变化

### 6. `crates/binder-host-android/src/lib.rs` (我的 PRD-A 改动,前一轮已提交)
- 上轮 work,继续随本轮 commit 一起保留

## 验收清单

- [x] `cargo test --workspace` 全绿(0 失败)
- [x] `cargo clippy --workspace --tests -- -D warnings` 干净
- [x] `cargo fmt --all -- --check` 干净
- [x] `BinderCoreServer` 全部构造点(2 处)含 `cached_resolver`
- [x] `reload_overlay_registry` 含 `cached_resolver` 参数
- [x] `SchemaValidator::validate` 命中后零 schema 重编译
- [x] 提交信息含 `perf:` 前缀
- [x] docs submodule 同步

## 性能承诺(来自 e35632e CHANGELOG)

- **CachedResolver**: O(N) linear scan → O(1) HashMap lookup
- **SchemaValidator**: N 线程并发 N 次编译 → 1 次编译
- 100% capability resolution 行为等价(同 binding、同 capability 引用)

## 风险与回滚

- 风险: CachedResolver 索引错位 → run_intent 找不到 capability → 已被现有单元测试覆盖
- 风险: SchemaValidator OnceLock 化时若 Err 分支缓存错误信息 → 已有 Err 缓存显式设计
- 回滚: 单 `git revert <commit>` 即可,无 production 行为变化

## 与 PRD-X PRD 的对应

| PRD 验收项 | 实际结果 |
|------------|----------|
| `cargo test --workspace` 全绿 | ✅ 0 failed |
| `cargo clippy --workspace --tests -- -D warnings` 干净 | ✅ |
| `cargo fmt --all -- --check` 干净 | ✅ |
| `BinderCoreServer` 全部构造点含 `cached_resolver` | ✅ 2/2 |
| `reload_overlay_registry` 含 `cached_resolver` 参数 | ✅ |
| `SchemaValidator::validate` 命中后零 schema 重编译 | ✅(OnceLock) |
| 提交信息含 `perf:` 前缀 | ✅ |
| docs submodule 同步 | ✅(本文件) |
