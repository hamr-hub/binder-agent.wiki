# AI Intent Binder · Wiki 首页

> 跨平台 AI Intent Agent + Binder Runtime — 让用户用自然语言驱动设备，由系统在受限、可验证、可回滚、可审计的边界内执行。

---

## 📚 文档索引

### 顶层文档（必读）

| 文档 | 角色 | 章节摘要 |
| :--- | :--- | :--- |
| [PRD.md](./PRD.md) | 产品 / 业务 | 产品定位、Persona、用户故事、功能范围、验收标准、KPI、路线图、风险登记簿 |
| [Tech-Solution.md](./Tech-Solution.md) | 工程 / 架构 | 总体架构、模块详设、数据模型、状态机、RPC 协议、安全实现、可观测性、测试金字塔、部署 |
| [API-Protocol.md](./API-Protocol.md) | 集成方 | Intent JSON Schema、Adapter RPC 方法、数据结构、错误码 |
<<<<<<< HEAD
=======
| [Skills.md](./Skills.md) | AI 工具接入 | 场景化 Skill 清单、调用原则、App 总结与设备观测工作流 |
>>>>>>> 00b6840 (init)

### 方向专题文档（建议按需阅读）

| 文档 | 主题 | 适合谁 |
| :--- | :--- | :--- |
| [Threat-Model.md](./Threat-Model.md) | 11 类攻击面 + 7 层纵深防御 + 缓解清单 | 安全工程师 / 红蓝队 |
| [Capabilities.md](./Capabilities.md) | Capability YAML 规范、风险等级、新增流程 | 平台开发者 |
| [Observability.md](./Observability.md) | OTel Span 树、Prometheus 指标、日志规范 | SRE / 运维 |
| [Testing-Strategy.md](./Testing-Strategy.md) | 单元/契约/对抗/基准测试 + AndroidWorld/AgentScan 接入 | QA / 测试 |
| [Roadmap.md](./Roadmap.md) | Phase 0–4 时间线、依赖、出口标准 | PM / 项目经理 |
| [Compliance-Privacy.md](./Compliance-Privacy.md) | 数据生命周期、PII、GDPR / 个保法、SBOM / 供应链 | 合规 / 法务 |

### 场景速查

| 我想… | 看哪 |
| :--- | :--- |
| 接入一个新平台（Adapter） | [Tech-Solution §11.2](./Tech-Solution.md) |
| 新增一个 Capability | [Capabilities.md](./Capabilities.md) + [Tech-Solution §11.1](./Tech-Solution.md) |
<<<<<<< HEAD
=======
| 让 AI 工具总结 App 或采集设备观测 | [Skills.md](./Skills.md) |
>>>>>>> 00b6840 (init)
| 跑一遍对抗测试 | [Testing-Strategy §3 对抗集](./Testing-Strategy.md) |
| 排查执行延迟 | [Observability §1 Span 树](./Observability.md) |
| 评估安全风险 | [Threat-Model §1 攻击面](./Threat-Model.md) |
| 知道当前 Phase 应交付什么 | [Roadmap.md](./Roadmap.md) + [PRD §9](./PRD.md) |

---

## 🚦 当前状态

| 维度 | 状态 |
| :--- | :--- |
| 文档版本 | PRD v3.1 / Tech-Solution v3.1 / API-Protocol v1.1 |
<<<<<<< HEAD
| Phase | Phase 1（MVP，Android 21 项 Capability 已落地） |
=======
| Phase | Phase 1（MVP，Android 26 项 Capability 已落地） |
>>>>>>> 00b6840 (init)
| CI | `cargo test` / `cargo clippy` / `cargo deny` |
| 基准 | AndroidWorld 子集（30）、MobileWorld 子集（20）、AgentScan 11 类、对抗集 200+ |

## 🔗 重要链接

- 仓库（私库）：`origin` → `android-binder-agent`
- 仓库（公开）：`public` → `binder-agent`
- 提交规则：见 [agent.md](../agent.md) §Git 提交推送规则
