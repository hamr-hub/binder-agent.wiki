# PRD-γ: Decision 变体改 Cow<'static, str> 零分配

> status: candidate
> 范围: crates/binder-core/src/policy/engine.rs (主) + 全仓 56 处 caller 适配
> 性能: 每次 policy deny 省 1× String alloc (~16-32B)

## 1. 目标

`Decision` 当前 4 个变体持 `String`:

```rust
pub enum Decision {
    Allow,
    Deny(String),
    RequireConfirmation(String),
    RequireConfirmationWithPreview(String),
    RequireExplicitTextConfirmation(String),
}
```

56 处 deny 中绝大多数 reason 是静态字符串字面量(`"injection_suspected"`、`"form_factor_not_allowed"`、`"rbac_violation"` 等),每次都 `String::from(...)` 走堆分配。改成 `Cow<'static, str>`:

```rust
pub enum Decision {
    Allow,
    Deny(Cow<'static, str>),
    RequireConfirmation(Cow<'static, str>),
    RequireConfirmationWithPreview(Cow<'static, str>),
    RequireExplicitTextConfirmation(Cow<'static, str>),
}
```

静态字面量路径:`Deny(Cow::Borrowed("injection_suspected"))` 零分配。
动态 `format!` 路径:`Deny(Cow::Owned(format!(...)))` 分配但走 `From<String>` 自动转换。

## 2. 范围 / 不做

**做:**

- `Decision` 4 个变体 `String` → `Cow<'static, str>`
- 提供 `impl From<&'static str> for Decision::Deny` 等构造函数(让现有 `"foo".to_string()` 调用继续编译)
- 56 处 caller 大部分从 `Deny("foo".to_string())` 改为 `Deny(Cow::Borrowed("foo"))` — 静态路径零分配
- 56 处 caller 的 `format!()` 路径保持 `Deny(Cow::Owned(format!(...)))` 或 `Deny(format!(...).into())`
- 测试 `matches!(d, Decision::Deny(ref reason) if reason == "...")` 继续工作(Cow `==` 与 `&str` 自动解引用)
- serde 兼容: 用 `#[serde(borrow)]` 让 Deserialize 仍可工作
- `Decision::Deny(reason) => reason.as_ref()` 适配 pattern match 内的字符串方法

**不做:**

- 不改 PolicyEngine 决策逻辑
- 不改 `evaluate_live_trade` 等具体函数
- 不引入新依赖

## 3. 接口契约 (delta)

`Decision::Deny(String)` → `Decision::Deny(Cow<'static, str>)`。**破坏性 API 变更** — 外部使用 `Decision::Deny(s)` pattern match 时需改为 `Decision::Deny(s) => s.as_ref()` 或 `s.into_owned()`。

为降低破坏:
- 提供 `impl From<String> for Cow<'static, str>`(std 自带)
- 提供 `impl From<&'static str> for Cow<'static, str>`(std 自带)
- 现有 `"foo".to_string()` 调用通过 `From<String>` 继续工作(分配仍在,但 API 不变)
- 鼓励新代码用 `Cow::Borrowed("foo")` 零分配

## 4. 安全边界

- 不改 Policy 决策结果
- 不改 Audit / Verifier / Rollback
- serde 反序列化路径:JSON → String → Cow::Owned(分配但不丢失数据)
- pattern match 兼容性: `Deny(ref r) if r == "x"` 仍然工作

## 5. 测试计划

- `cargo test --workspace` 全绿
- 现有 56 个测试调用全部继续通过
- `cargo clippy --workspace --tests -- -D warnings` 干净
- `cargo fmt --all -- --check` 干净

## 6. 验收清单

- [ ] `Decision` 4 变体改 `Cow<'static, str>`
- [ ] 56 处 caller 中静态字面量路径全部零分配(`Cow::Borrowed`)
- [ ] 56 处 caller 中 `format!` 路径用 `Cow::Owned` 或 `into()`
- [ ] 现有测试 0 失败
- [ ] `cargo clippy --workspace --tests -D warnings` 干净
- [ ] 提交信息含 `perf:` 前缀
- [ ] docs submodule 同步

## 7. 风险与回滚

- 风险: serde 兼容性(`#[serde(borrow)]` 是否需要)
- 风险: pattern match 兼容性
- 风险: 56 处改动可能引入 typo,需要细致 diff 审
- 回滚: 单个 `git revert`,Decision 是 enum 公开 API,外部影响需在 commit msg 标注 BREAKING

## 8. 依赖与外延

- 与 PRD-X (CachedResolver) / PRD-α (capture_screenshot) / PRD-β (live trade cache) 同一系列 hot-path 优化
- 完成本 PRD 后 PolicyEngine 路径 0 分配
- 不阻塞其他任务

## 9. 实施拆分

1. 改 `Decision` 定义 + 加 `From` impl
2. 改 56 处 caller 中静态字面量部分
3. 改 56 处 caller 中 format! 部分
4. 跑 cargo test 验证
5. clippy + fmt
6. commit + push
