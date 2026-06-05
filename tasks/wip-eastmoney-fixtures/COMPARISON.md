# PRD-A vs PRD-B 对比

## 评分(每项 1–5,5 为最优)

| 维度 | PRD-A: WIP Eastmoney fixtures | PRD-B: iPad Phantom 能力面 |
|------|------------------------------|-----------------------------|
| 价值(对核心目标贡献) | 4 — 提升 live_trade gate 测试覆盖,关 2 处 TODO | 5 — 跨平台 Phantom parity,直击 PRD 路线图 |
| 可达性(1 轮可完成) | 5 — fixture 增量 + 删 ignore | 1 — 需 2–3 轮 / 需 macOS / 需 Swift 桥 |
| 安全契合度 | 5 — 不改 production,#[cfg(test)] | 4 — 只读优先,桥路径需严格 allowlist |
| 可测试性 | 5 — `cargo test` 即可,无真机 | 2 — 模拟器/物理设备依赖 |
| 风险 | 1(低) — 仅测试代码,git revert 即可 | 3(中) — 新 capability 表面 + 桥调用 |

**总分: PRD-A = 20, PRD-B = 15**

## 选优结论

**本轮选 PRD-A。**

理由:
- 价值虽 PRD-B 略高,但 PRD-B scope 跨多轮且需 macOS/物理设备,本轮单跑完不现实
- PRD-A 把"已完成但未验收"的代码路径补齐,让 CI 默认守护 live_trade gate
- PRD-B 写完 PRD 入库,作为 backlog 留给后续轮次(已落到 `PRD-B-ipad-phantom.md`)

## PRD-A 实施顺序

1. 加 3 个 XML fixture 常量
2. 调 submit 测试 `responses`
3. 调 cancel 测试 `responses`
4. 删 2 处 `#[ignore]` 与 TODO 注释
5. 跑 `cargo test` 验证
6. commit + push + GH Actions
