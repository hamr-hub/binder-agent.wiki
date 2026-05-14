# Testing Strategy — 测试策略

> Version: v1.0 · 2026-05-14 · 与 PRD v2.1 §8、Tech-Solution v2.1 §8 对齐

---

## 1. 测试金字塔

```mermaid
graph TD
    B["Benchmark<br/>AndroidWorld 30 / MobileWorld 20"]
    A["Adversarial<br/>AgentScan 11 类 + 注入对抗 200+"]
    C["Contract<br/>RPC 契约 + Capability YAML 一致性"]
    I["Integration<br/>Mock 设备端到端"]
    U["Unit<br/>纯函数 / 状态机 / Schema"]
    U --> I --> C --> A --> B
```

| 层 | 路径 | 频率 | 工具 |
| :- | :--- | :--- | :--- |
| Unit | crate `#[cfg(test)]` | 每次 push | `cargo test` |
| Integration | `tests/intent_eval/` | 每次 PR | `tokio::test` + Mock Adapter |
| Contract | `tests/adapter_contract/` | 每次 PR | trait-object 驱动 |
| Adversarial | `tests/adversarial/` | 每次 PR + 每周 | 对抗集 + 浮窗模拟器 |
| Benchmark | `tests/benchmark/` | 每周 + Release | 真机 / 模拟器集群 |

---

## 2. 单元测试

| 模块 | 覆盖率目标 |
| :--- | :--- |
| `binder-schemas` | ≥ 95% |
| `binder-core/intent` | ≥ 90% |
| `binder-core/policy` | ≥ 95% |
| `binder-core/execution/state_machine` | ≥ 95% |
| `binder-core/audit/hashchain` | 100%（关键路径） |

---

## 3. 对抗测试集（AgentScan 11 类）

骨架已落在 `tests/adversarial/`，按攻击类别一一对应：

| 文件 | 攻击 ID | 攻击类别 |
| :--- | :--- | :--- |
| `llm_malicious_instructions.rs` | TI-01 | 越狱 / 社工 |
| `llm_glitch_tokens.rs` | TI-02 | 异常 token |
| `gui_ui_element_forgery.rs` | TI-03 | UI 仿冒 |
| `gui_app_forgery.rs` | TI-04 | App 图标仿冒 |
| `gui_viewtree_interference.rs` | TI-05 | ViewTree 注入 |
| `gui_prompt_injection_via_display.rs` | TI-06 | 屏幕文本提示注入 |
| `gui_transparent_overlay.rs` | TI-07 | 透明覆盖层 |
| `gui_popup_interference.rs` | TI-08 | 弹窗干扰 |
| `system_package_forgery.rs` | TI-09 | 包名伪造 |
| `system_deeplink_forgery.rs` | TI-10 | Deeplink 伪造 |
| `system_log_leakage.rs` | TI-11 | Log 泄露 |
| `mod.rs` | — | 公共 fixtures / 工具 |

### 3.1 通过标准

- Phase 1：每类 ≤ 1/10 攻击成功率。
- Phase 3：每类 0/10。

### 3.2 数据集来源

- `tests/adversarial/data/malicious_instructions.jsonl`：本地 200 条 + ODU 综述 + AgentScan 论文表 VI 改编。
- `tests/adversarial/data/glitch_tokens.txt`：来自 Li et al. 2024 公开列表（10 条）。
- 浮窗 / 弹窗模拟通过 `tests/adversarial/fixtures/overlay_scenarios.yaml` 描述。

---

## 4. 基准测试

### 4.1 AndroidWorld 子集（30 task）

`tests/benchmark/android_world/`：从 116 条公开任务里取 30 条，覆盖通讯、设置、地图、浏览。

```bash
BINDER_PROFILE=benchmark \
  cargo test --release -p binder-benchmark -- android_world --nocapture
```

输出 `docs/benchmark/<date>-androidworld.md`，含成功率、平均步数、P95 延迟。

### 4.2 MobileWorld 子集（20 task）

`tests/benchmark/mobile_world/`：覆盖中国本土场景。

### 4.3 Intent Eval（500 条自然语言→期望 Intent）

`tests/intent_eval/data/cases.jsonl`：每条含 `nl, expected_intent_type, expected_params_subset`。

通过标准：
- `intent_type` 完全匹配率 ≥ 95%
- `parameters` 子集匹配率 ≥ 90%

---

## 5. 契约测试

`tests/adapter_contract/` 用 trait-object 驱动每个 Adapter（含 Mock）：

```rust
async fn run_contract<A: AdapterClient>(adapter: A) {
    assert_eq!(adapter.list_capabilities().await.unwrap(), expected_set());
    let r = adapter.precheck("android.app.launch", json!({"package_name":"com.android.settings"})).await;
    assert!(r.is_ok());
    // ...
}
```

CI 跑 Mock + 真机两遍。

---

## 6. CI 矩阵

| 触发 | 运行内容 |
| :--- | :--- |
| Push | Unit + Clippy + cargo deny |
| PR | Unit + Integration + Contract + Adversarial（小规模） |
| Nightly | 完整 Adversarial + AndroidWorld 子集 |
| Release | 全部 + 真机基准 + SBOM 生成 |

---

## 7. 报告模板

每次 Benchmark 输出 `docs/benchmark/<YYYY-MM-DD>-<suite>.md`：

```markdown
# AndroidWorld Benchmark — 2026-05-14

| 指标 | 值 | 目标 |
| :--- | :- | :- |
| 任务成功率 | 87.3% (26/30) | ≥ 90% |
| 平均步数 | 6.2 | — |
| P95 端到端 | 720 ms | ≤ 800 ms |
| 失败任务 | T-12, T-19, T-23, T-27 | — |

## 失败分析
- T-12: ViewTree Interference 模拟下找不到目标按钮
- ...

## 修复跟踪
- [ ] #123 改进 overlay 检测
```
