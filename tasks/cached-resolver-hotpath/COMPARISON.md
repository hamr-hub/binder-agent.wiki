# 候选 PRD 对比

## 候选列表(本轮)

| 候选 | 范围 | 风险 | 可达性 | 价值 |
|------|------|------|--------|------|
| **PRD-X**: 收尾 CachedResolver + SchemaValidator WIP | 6 文件, 收口 commit | 低(已 working) | 高(workspace 编译过) | 高(兑现 CHANGELOG 承诺 + 解 release-plz 阻塞) |
| PRD-Y: 修 binderd 6 dead_code 警告(file-level allow) | 1-2 文件 | 极低 | 高 | 低(纯 lint 收口) |
| PRD-Z: PRD-B iPad Phantom | 6+ 文件 / 多轮 | 中(新 capability 表面) | 低(本轮单跑不完) | 高(跨平台 parity) |

## 评分

| 维度 | PRD-X | PRD-Y | PRD-Z |
|------|-------|-------|-------|
| 价值 | 5 | 2 | 5 |
| 可达性 | 5 | 5 | 1 |
| 安全契合度 | 5 | 5 | 4 |
| 可测试性 | 5 | 3 | 2 |
| 风险 | 2 | 1 | 3 |
| **总分** | **22** | **16** | **15** |

## 选优

**本轮选 PRD-X**:
- WIP 已经在工作树(commit-ready),零额外实施成本
- 兑现 e35632e CHANGELOG 承诺
- workspace 编译通过(刚验证)
- 解 release-plz 因 binderd 编译错误被卡的阻塞
- 后续 PRD-Y / PRD-Z 留作下轮候选

## 备选 PRD-Y 概要(留待下轮)

```yaml
bin/binderd/src/main.rs:
  - 在 module 顶部加 #![allow(dead_code)] (针对 Phase 5/6 合约代码区域)
  - 或者逐个 #[allow(dead_code)] 加在未使用函数上
```

预计 1-2 行改动。
