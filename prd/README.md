# PRD 索引

> 主 PRD：[../PRD.md](../PRD.md)（v3.1 · 2026-05-17）
>
> 本目录是 AI Intent Binder 的子 PRD 集合。子 PRD 与主 PRD 共同构成完整产品需求契约。
> 修改任一子 PRD 影响主 PRD 范围 / KPI / 路线图时，必须**双 PR 同步**评审。

---

## 一览

| 文件 | 主题 | 核心章节 |
| :--- | :--- | :--- |
| [PRD-Android.md](./PRD-Android.md) | Android Agent | §0 Google Play 2026-01-28 政策；§2 F1/F2/F3 部署形态；§3 Capability 列表 |
| [PRD-Desktop.md](./PRD-Desktop.md) | Linux / macOS / Windows Agent | §2 守护进程；§3 Capability；§5 文件白/黑名单 |
| [PRD-Browser.md](./PRD-Browser.md) | Browser Agent | §4 URL alias；§5 element 白名单；§7 凭据隔离 + SSRF 防御 |
| [PRD-Security.md](./PRD-Security.md) | 威胁模型与防御 | §1 18 类攻击面；§2 7 层防御；§3 prompt injection 专项；§5 MCP 接入约束 |
| [PRD-Compliance.md](./PRD-Compliance.md) | 合规与隐私 | §0 2026 合规事实；§2 Article 50；§5 Google Play；§6 数据生命周期 |
| [PRD-Capability-Policy.md](./PRD-Capability-Policy.md) | Capability + Policy Engine | §1 YAML schema；§3 Risk 升级模型；§4 决策模型；§6 Policy YAML |
| [PRD-Observability-Audit.md](./PRD-Observability-Audit.md) | 可观测性 + 审计 | §1 四类信号；§2 Audit Schema；§3 Evidence Pack；§6 SLO |
| [PRD-LLM-Integration.md](./PRD-LLM-Integration.md) | LLM 集成 | §2 trait；§3 Prompt 模板；§4 Function Calling；§7 fallback；§8 本地模型 |
| [PRD-AI-Tool-Integration.md](./PRD-AI-Tool-Integration.md) | AI 工具集成（Skill / Subagent / MCP） | §1 三种暴露模式；§3 binder-mcp 协议；§4 11 家宿主对照；§5 Trust Tier；§6 教学层规范 |

---

## 阅读顺序建议

新成员入门：

1. 主 [PRD.md](../PRD.md) — 总览定位与范围
2. [PRD-Capability-Policy.md](./PRD-Capability-Policy.md) — 理解核心抽象
3. [PRD-Security.md](./PRD-Security.md) — 理解为什么这么设计
4. 负责平台对应子 PRD（Android / Desktop / Browser）

按职能：

| 角色 | 优先阅读 |
| :--- | :--- |
| 产品 / PM | 主 PRD + Compliance |
| Core 开发 | Capability-Policy + Security + Observability-Audit |
| Android 开发 | Android + Security §5 |
| Desktop / Browser 开发 | Desktop + Browser + Security |
| LLM / Provider 开发 | LLM-Integration + Capability-Policy + AI-Tool-Integration |
| 集成 / 生态 / DevRel | AI-Tool-Integration + LLM-Integration + Capability-Policy |
| 安全 / 红队 | Security + Compliance |
| 合规 / 法务 | Compliance + Observability-Audit §3 |
| SRE / 运维 | Observability-Audit + Desktop §2 |

---

## 版本与维护

- 当前批次：v3.1（2026-05-17），官方资料校准 + Android Capability/技术方案对齐。
- 后续修改：
  - **小幅修订**（typo / 内部一致性 / 文案）— 单 PR；
  - **范围 / Capability / KPI / 路线图变化** — 必须同时更新主 PRD 对应章节；
  - **威胁模型新增条目** — 必须同时更新 [Security §1](./PRD-Security.md) 和对应平台子 PRD 风险登记簿；
  - **合规事实变化（法规更新）** — 必须更新 [Compliance §0](./PRD-Compliance.md) 表格并打 `compliance-update` label。

- 每个 Phase 出口前，主 PRD §8 路线图 + 各子 PRD §4 验收标准必须一致核对。
