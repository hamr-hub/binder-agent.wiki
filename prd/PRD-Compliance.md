# 子 PRD · 合规与隐私

> Version: v1.1 · 2026-05-17 · Status: **Draft**
>
> 父文档：[../PRD.md](../PRD.md)
> 关联：[PRD-Security.md](./PRD-Security.md) · [PRD-Android.md](./PRD-Android.md) · [PRD-Browser.md](./PRD-Browser.md)
>
> 本文统一管理 AI Intent Binder 涉及的合规义务、隐私设计、数据生命周期与跨境约束。要点：**EU AI Act 已部分生效；Google Play 明确禁止 Accessibility API 被用于自主规划/执行类自动化；Android 17 AAPM 已有官方 API；NIST AI Agent Standards Initiative 已启动；中国《个保法》《数据安全法》/《生成式 AI 服务管理暂行办法》仍持续执行**。

---

## 0. 当前合规事实概要（2026 Q2）

| 法规 | 状态 | 关键时间点 | 对本项目的核心影响 |
| :--- | :--- | :--- | :--- |
| **EU AI Act**（2024/1689）Article 4（AI Literacy）| **已生效** | 2025-02-02 起 | 部署者必须确保操作员对 AI 系统有"足够素养"，本项目须提供操作员手册与训练材料 |
| EU AI Act Article 5（禁止性用途）| 已生效 | 2025-02-02 | 不得用于操控、社评分、生物特征识别等；本项目 Capability 必须排除这些用途 |
| EU AI Act Article 50（透明义务）| 即将生效 | **2026-08-02** | "AI 与用户交互"必须对用户披露；本项目 CLI / UX 必须显式标注 |
| EU AI Act Annex III 高风险用途 | 按场景适用 | 以欧盟官方时间线与 Omnibus 最终文本为准 | 若用于关键基础设施 / 雇佣 / 移民 / 司法等场景须满足全套义务；本项目默认拒绝 |
| EU AI Act 嵌入受管制产品的高风险系统 | 按场景适用 | 以欧盟官方时间线与 Omnibus 最终文本为准 | 暂不计划 |
| EU AI Act AI 生成内容透明义务 | 即将生效 | **2026-08-02** | 与本项目仅当 LLM 用于内容输出/发布时相关 |
| **Google Play** Permissions/Sensitive APIs | **已生效** | — | Accessibility API 不可用于自主发起、规划、执行动作或决策；详见 [PRD-Android.md §0](./PRD-Android.md) |
| **Android 17 Advanced Protection Mode** | 持续 | Android 17 | F2/F3 APK 必须检测 AAPM 并降级；F1 ADB 不依赖 AccessibilityService |
| **NIST AI Agent Standards Initiative** | 进行中 | 2026-02-17 启动 | 鼓励 capability attestation / agent identity；本项目应跟随 |
| **NIST AI RMF 1.0 + GenAI Profile** | 持续 | AI RMF 1.0 + NIST AI 600-1 | GOVERN / MAP / MEASURE / MANAGE 四功能须可演示 |
| **中国《生成式 AI 服务管理暂行办法》** | 已生效 | 2023-08 | 对面向公众的 GenAI 服务有备案要求 |
| **中国《个人信息保护法》（PIPL）** | 持续 | — | 跨境数据评估、最小必要、删除权 |
| **中国《数据安全法》（DSL）** | 持续 | — | 重要数据本地化 |
| **GDPR** | 持续 | — | DPIA、数据主体权利、跨境标准合同 |
| **CCPA/CPRA** | 持续 | — | 通知/选择退出 |

---

## 1. 风险/系统分级（按 EU AI Act）

| 部署场景 | EU 风险级 | 本项目处理 |
| :--- | :--- | :--- |
| 个人开发者 / QA 工程师 | Limited（透明） | 仅触发 Article 50 披露义务 |
| 企业内部 SRE 自动化 | Limited / Specific（看用途） | 不触及 Annex III；走 Article 26 deployer 义务 |
| 关键基础设施控制（电网 / 交通 / 医疗） | **High (Annex III)** | **不在范围**；Capability YAML 拒绝声明此类用途 |
| 雇佣 / HR / 员工监控 | **High (Annex III)** | **不在范围** |
| 教育 / 信用评分 | **High (Annex III)** | **不在范围** |
| 执法 / 移民 / 司法 | **High (Annex III)** | **不在范围** |
| 生物特征识别 | Prohibited / High | **不在范围**（任何 face / voice 识别 Capability 拒绝注册） |
| 操纵性 AI（"暗模式" / 阈下广告） | Prohibited | **不在范围** |

> 项目将在 README + 合规手册中明确"非高风险用途"声明；如部署者将本项目用于上述高风险场景，须自行履行 Annex III 义务；Capability 注册器应拒绝带 `high_risk_purpose: annex_iii_*` 标签的 Capability。

---

## 2. Article 50 透明义务（2026-08-02）

### 2.1 触发场景

任何"AI 系统与自然人交互"的场景都触发，包括：

- `binderctl chat` 的对话界面；
- 任何由 Intent Binder 代用户向第三方发送消息 / 邮件的 Capability（虽然本项目默认不开启此类）。

### 2.2 实现要求

- CLI 启动 banner 必含："You are interacting with an AI agent (AI Intent Binder vX.Y.Z, Provider: <provider>)."；
- UI 模式（Phase 3）每次会话首屏显示同样信息；
- 任何由 agent 替用户向他人通讯的动作（即便 R3 必确认），通讯内容尾部追加："[Sent on behalf of <user> by AI Intent Binder]"；该尾注可在企业自定义模板中调整文案，但不得移除存在事实。

### 2.3 验收

- `tests/compliance/article50/` 含 ≥ 20 个"用户交互场景"，全部应触发披露；
- 关闭披露选项需 `--i-disclose-elsewhere` 显式 flag；启用此 flag 写入审计 + 一条 CRITICAL 警告。

---

## 3. Article 4 AI Literacy（已生效）

### 3.1 责任分担

- 本项目（**Provider** of an open-source software stack）：提供
  - 操作员入门手册（Markdown，至少中英）；
  - 风险等级与 Capability 表说明；
  - 误用案例与缓解建议；
- 部署者（**Deployer**）：在企业内对操作员进行培训并保留记录。

### 3.2 交付物

- `docs/operator-handbook.md`（待创建，Phase 1 出口前）；
- 每个 Capability YAML 携带 `usage_guidance: ` 字段（人话简介 + 风险提醒）；
- README 头部声明"本项目是 Provider，部署者须自行评估 Annex III 适用性"。

---

## 4. Article 26 Deployer 义务（关键基础设施 / 高风险场景）

> 本项目**不主动追求 Annex III 高风险**，但若客户用于此类场景，需要 deployer 自负如下义务：

| 义务 | 系统对应能力 |
| :--- | :--- |
| 严格按 provider 指引部署 | `docs/operator-handbook.md` + 配置基线 |
| 指派"具备适当训练 + 权限"的人类监督员 | RBAC 中 `human_supervisor` 角色 |
| 自动生成日志保留 ≥ 6 个月 | Audit + 哈希链 + 加密备份；可配置 retention |
| 输入数据相关性评估 | Capability YAML `requires_data_classification` |
| 异常 / 严重事件 15 天内报告 | `audit export --since <event> --signed` 一键生成 |
| 信息提供给员工 / 用户 | Article 50 披露 + 内部公告模板 |
| DPIA（适用时） | `docs/compliance/dpia-template.md`（待创建） |

---

## 5. Google Play / Mobile Platform 合规

### 5.1 Google Play Accessibility API

详见 [PRD-Android.md §0.1](./PRD-Android.md)。本子 PRD 仅声明：

- **任何打包为消费 app 的 Android Adapter 都不得通过 Google Play 分发**，尤其不得把 AccessibilityService 包装成“AI 自动代办/自动点击”能力。
- 内部企业分发（F2 MDM）走 Google Play Managed Google Play 或 EMM 的 private app；不向公众开放。
- F1 / F3 形态的 binary 不分发为 Android app（用 ADB / Shizuku 形态分发）。

### 5.2 Apple App Store（Phase 3 iOS）

iOS 版本暂不计划；当 Phase 3 引入时：

- 走 App Intents SDK（声明式）+ ShortCuts，不走通用 UI 自动化；
- 严格按 App Store Review Guideline 5.x（用户隐私）申报；
- 不收集 IDFA。

### 5.3 OEM 分发（华为 AppGallery / 小米 / OPPO）

- 同样不走消费分发；
- 仅企业 / 开发者通道。

---

## 6. 数据生命周期与隐私

### 6.1 数据分类

| 类别 | 示例 | 处理 |
| :--- | :--- | :--- |
| 操作元数据 | Intent ID、capability、timestamp、device_id 哈希 | 长期保留（30 天以上） |
| 副本 / 截图 | 截图、UI dump、HTML | **本地** + 24 h TTL；不上云除非 `cloud_consent=true` |
| 内容文本 | 用户原始指令、LLM 解释 | 30 天后自动 anonymize（保留结构，去除 NER 命中） |
| 凭据 | password、token、cookie | 永不入审计；仅以 `secret_ref` 形式 |
| PII | 手机号、邮箱、身份证、IBAN、地理坐标 | 入库前字段级 redaction |
| 健康 / 生物特征 | — | 不在范围 |

### 6.2 默认 retention

| 项 | 默认 | 可配置范围 |
| :--- | :--- | :--- |
| Audit hash chain | 永久（可配置归档） | ≥ 6 个月（GDPR）/ EU AI Act Art.26 要求 |
| 截图 / dump | 24 h | 1 h – 7 天 |
| HAR / traces | 7 天 | 1 – 30 天 |
| LLM raw prompt | 7 天 | 0 – 30 天（设 0 即不落盘） |

### 6.3 数据主体权利（GDPR / PIPL）

| 权利 | 命令 |
| :--- | :--- |
| 访问 | `binderctl audit export --user <id> --format=json` |
| 删除（"被遗忘"） | `binderctl audit purge --user <id> --confirm` |
| 限制处理 | `binderctl audit freeze --user <id>` |
| 数据可携带 | `binderctl audit export --user <id> --format=json+sig` |
| 反对自动化决策 | 不适用：本项目不做"完全自动化决策"（始终有 verifier + 用户确认） |

### 6.4 加密 / 存储

| 项 | 默认 |
| :--- | :--- |
| 截图 / 文件 | AES-256-GCM；密钥由 OS keychain（Keychain / DPAPI / libsecret）派生 |
| Audit DB | SQLite WAL；可选透明加密（SQLCipher）— Phase 2 |
| Provider API key | 仅 OS keychain；启动时 short-lived 取 |
| 跨主机传输 | mTLS 1.3；证书 pinning |

### 6.5 跨境

- 本地优先：默认 LLM Provider 可指向本地（Ollama / llama.cpp）；
- Provider 区域可配置：`provider.region = us | eu | cn-mainland | self-hosted`；
- 中国境内部署时建议使用 mainland endpoint + 本地审计；
- 跨境出境前 DPIA / 标准合同 / 个保法第 38 条评估由部署者负责；项目提供"出境数据清单"自动生成器。

---

## 7. NIST AI RMF 与 Agent Identity

### 7.1 RMF 四功能映射

| 功能 | 系统对应 |
| :--- | :--- |
| **GOVERN** | Capability Registry / Policy YAML / Audit / Sigstore 签名 release |
| **MAP** | 威胁模型（[PRD-Security.md §1](./PRD-Security.md)）+ 风险登记簿（各 PRD §10） |
| **MEASURE** | OTel + Prometheus 指标；对抗基准 + 任务基准；详见 [PRD-Observability-Audit.md](./PRD-Observability-Audit.md) |
| **MANAGE** | Rollback / Rate Limit / Kill Switch / Approval Flow / 漏洞响应 |

### 7.2 Agent Identity & Authorization（NIST AI Agent Standards Initiative 跟随）

- Phase 2：每个 binderd 实例派发 X.509 + DID（去中心化标识符）；
- Phase 3：Capability 调用附 attestation chain（`signer = daemon_key, capability = X, scope = Y`）；
- Phase 3：跨 daemon 通信走 mTLS + DID-based identity，参考 NIST 《AI Agent Identity and Authorization Concept Paper》。

---

## 8. 内容标注与 AI 生成内容透明义务（EU AI Act 2026-08-02）

> 与本项目相关性较弱：项目自身不生成"原创内容"，但当 LLM 用于摘要 / 邮件草稿等场景：

- Capability 输出含"由 AI 生成"标签；
- 对图像 / 音频生成（不在范围），不做处理；
- 跟随 C2PA 标准的发展。

---

## 9. 合规验收清单

| 项 | Phase 1 | Phase 2 | Phase 3 |
| :--- | :--- | :--- | :--- |
| Article 50 banner / footer | ✅ | ✅ | ✅ |
| Operator handbook | ✅ | ✅ + 双语 | ✅ + 多语 |
| Capability `usage_guidance` | ≥ 80% | 100% | 100% |
| Audit retention ≥ 6 个月可配 | ✅ | ✅ | ✅ |
| Audit signed export | ✅ | ✅ | ✅ + 离线核对 |
| 数据主体权利 4 类命令 | 3/4 | 4/4 | 4/4 |
| Google Play 政策遵守（不分发 a11y app） | ✅ | ✅ | ✅ |
| EU 区域 LLM Provider 可选 | n/a | ✅ | ✅ |
| 中国 mainland endpoint 可选 | n/a | ✅ | ✅ |
| DPIA 模板 | n/a | ✅ | ✅ |
| Sigstore 签名 release | ✅ | ✅ | ✅ |
| SBOM + CVE 报告 | ✅ | ✅ | ✅ |
| RMF 四功能 evidence pack | n/a | 部分 | 全 |
| Agent identity (DID + X.509) | n/a | ✅ | ✅ |
| Capability attestation | n/a | n/a | ✅ |

---

## 10. 风险登记簿（合规维度）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RC-01 | 部署者将项目用于 Annex III 场景而未履行义务 | 中 | 高 | README + Capability YAML 标签 + 拒绝注册 high_risk Capability |
| RC-02 | EU AI Act 实际落地标准（如 prEN 18286）变化 | 中 | 中 | 跟踪 CEN/CENELEC JTC 21；季度合规审查 |
| RC-03 | Google Play 政策再次收紧 | 中 | 低（已不分发） | 不依赖 Play 分发 |
| RC-04 | 中国生成式 AI 备案 | 中 | 中 | 面向中国公众的部署提供备案模板与默认 mainland provider |
| RC-05 | 跨境数据合规 | 中 | 高 | DPIA 工具 + 数据出境清单 |
| RC-06 | 凭据 / PII 泄漏 | 低 | 极高 | 字段级 redaction + secret_ref + 红队验证 |
| RC-07 | 数据主体权利响应超时 | 低 | 中 | `audit purge --user` SLA ≤ 7 天 |
| RC-08 | 第三方 LLM Provider 政策变化（OpenAI / Anthropic / Gemini） | 高 | 中 | Provider trait 抽象；本地 fallback；契约测试 |

---

## 11. 参考资料

1. EU AI Act, Regulation (EU) 2024/1689, *Artificial Intelligence Act*.
2. European Commission, *AI Act* official application timeline.
3. European Commission, *Transparency obligations under the AI Act* consultation / Code of Practice materials.
4. NIST, *AI RMF 1.0* and *AI RMF Core*.
5. NIST, *AI Agent Standards Initiative*, created 2026-02-17.
6. Google Play, *Permissions and APIs that Access Sensitive Information* / *Use of the AccessibilityService API*.
7. Android Developers, *Advanced Protection Mode*.
8. China CAC, *《生成式人工智能服务管理暂行办法》*, 2023.
9. PIPL, DSL（中国）；GDPR；CCPA / CPRA；SOC2 / ISO 42001 控制框架。
