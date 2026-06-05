# 候选对比

## 候选列表

| 候选 | 范围 | 节省 | 风险 |
|------|------|------|------|
| **PRD-γ**: Decision Cow<'static, str> | 1 文件 + 56 caller 适配 | 每次 policy deny 省 1× String alloc | 中(API breaking,serde 兼容) |
| PRD-η: tap_text cache-awareness | 1 文件 + 测试重构 | 1-3s/调用(屏幕未变时) | 中(test fragility 已 defer 2 轮) |
| PRD-θ: SingleFlight for *.observe | 1 文件 + 新依赖 arcache | N 并发 dispatches → 1 真实执行 | 中(新依赖) |
| PRD-ι: binderd 6 dead_code | 1-2 行 file-level allow | 0 性能(纯 lint) | 极低 |
| PRD-κ: PolicyEngine::decide_with_schema hot path | 1 文件 | 小(已很高效) | 低 |

## 评分(1-5)

| 维度 | PRD-γ | PRD-η | PRD-θ | PRD-ι | PRD-κ |
|------|-------|-------|-------|-------|-------|
| 价值 | 4 | 5 | 3 | 1 | 2 |
| 可达性 | 3 | 2 | 2 | 5 | 4 |
| 安全契合度 | 5 | 4 | 3 | 5 | 5 |
| 可测试性 | 4 | 2 | 3 | 5 | 4 |
| 风险 | 2 | 3 | 3 | 1 | 1 |
| **总分** | **18** | **16** | **13** | **17** | **16** |

## 选优

**本轮选 PRD-γ**:

- 价值 4(每次 policy deny 都受益,高频路径)
- 可达性 3(56 处需要细致 diff 但都是机械替换)
- 风险 2(API breaking 但通过 `From` impl 兼容老调用)
- 候选 PRD-η (tap_text) 已有 2 轮 defer,test fragility 尚未解
- 候选 PRD-ι (dead_code) 价值太低,本轮不浪费

## 备选 PRD-η 概要(留待下轮)

```rust
// tap_text 改为接受可选 &UiDumpSnapshot,优先用缓存
// 若缓存空,fallback 到 dump
pub async fn tap_text(adapter, text) -> Result<...> {
    if let Ok(cached) = adapter.current_ui_dump_xml().await {
        // 解析 cached,尝试 find text
        if let Some(c) = find_text(&cached.xml, text) {
            // 直接 tap,跳过 dump
        }
    }
    // fallback: dump + tap (current behavior)
}
```

需要重构测试为 content-addressed response backend(已 defer 2 轮)。
