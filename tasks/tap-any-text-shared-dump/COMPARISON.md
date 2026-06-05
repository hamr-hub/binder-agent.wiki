# 候选对比

## 候选列表

| 候选 | 范围 | 节省 | 风险 |
|------|------|------|------|
| **PRD-η**: tap_any_text 共享 dump | 1 函数 | 1-3s/调用(N=3 label 时省 2-6s) | 低(模式已生产验证) |
| PRD-λ: tap_text cache-aware | 1 函数 + 测试重构 | 1-3s/调用 | 中(test fragility 3 轮) |
| PRD-μ: SingleFlight for *.observe | 1 文件 + 新依赖 | N 并发 → 1 真实执行 | 中 |
| PRD-ν: binderd dead_code | 已 done (5b6e437) | 0 | 0 |

## 评分(1-5)

| 维度 | PRD-η | PRD-λ | PRD-μ |
|------|-------|-------|-------|
| 价值 | 4 | 5 | 3 |
| 可达性 | 5 | 2 | 2 |
| 安全契合度 | 5 | 4 | 3 |
| 可测试性 | 4 | 2 | 3 |
| 风险 | 1 | 3 | 3 |
| **总分** | **19** | **16** | **13** |

## 选优

**本轮选 PRD-η**:

- 价值 4: 省 1-3s/调用(在 submit / cancel 关键路径)
- 可达性 5: 单函数,模式与 c4b6f8a 一致
- 风险 1: 无新 API,行为等价
- 候选 PRD-λ (tap_text cache) 已 defer 3 轮,test fragility 仍未解
- 候选 PRD-μ (SingleFlight) 需要新依赖

## 备选 PRD-λ 概要(留待下轮)

```rust
// tap_text 接受可选 cached dump,优先用缓存
pub async fn tap_text_try_cached(adapter, text) -> Result<...> {
    if let Ok(cached) = adapter.current_ui_dump_xml().await {
        if package_present(&cached.xml, PACKAGE) {
            // 解析 cached,尝试 find text
            if let Some(c) = find_text(&cached.xml, text) {
                return Ok((c.x, c.y, cached.source));
            }
        }
    }
    // fallback: fresh dump
    let dump = eastmoney_dump_snapshot(adapter).await?;
    ...
}
```

需要 content-addressed response backend 测试重构(3 轮未解)。
