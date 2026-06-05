# 候选对比

## 候选列表

| 候选 | 范围 | 节省 | 风险 |
|------|------|------|------|
| **PRD-α**: capture_screenshot 3-op → 1-op | 1 文件, ~30 行 | 200-400ms / 截图 | 低(模式已生产验证) |
| PRD-β: evaluate_live_trade OnceLock 缓存 | 1 文件, ~40 行 | ~1µs / dispatch (1 stat syscall) | 中(测试需 invalidate hook) |
| PRD-γ: PolicyEngine::decide_with_schema Cow<'static, str> | 1 文件, ~50 行 | 微(小字符串分配) | 中(API 改动) |
| PRD-δ: hot-reload watcher 1Hz → 事件驱动 | 1 文件, 50+ 行 | 1 syscall / 1000ms | 高(架构改动) |

## 评分(1-5)

| 维度 | PRD-α | PRD-β | PRD-γ | PRD-δ |
|------|-------|-------|-------|-------|
| 价值 | 5 | 3 | 2 | 3 |
| 可达性 | 5 | 3 | 3 | 1 |
| 安全契合度 | 5 | 4 | 3 | 2 |
| 可测试性 | 5 | 3 | 3 | 2 |
| 风险 | 1 | 3 | 3 | 4 |
| **总分** | **21** | **16** | **13** | **12** |

## 选优

**本轮选 PRD-α**:

- capture_screenshot 是 observation 路径的常驻热路径(每次 observation 都会截图)
- 200-400ms/截图 的省时是真金白银
- 模式已存在于 pull_screenshot,直接套用
- 风险极低(单 op 改 3 op 的反向操作,生产已验证)
- 后续 PRD-β (live trade cache) / PRD-γ (Cow) 留作下轮
