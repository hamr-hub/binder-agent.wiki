# AI Intent Binder · 产品需求文档（PRD 主纲）

> Version: **v3.1** · 2026-05-17 · Status: **Draft for Review**
>
> 本主 PRD 给出产品定位、用户画像、范围、验收总纲、KPI、路线图、风险登记簿。
> 详细的平台 / 安全 / 合规 / Capability / 可观测性 / LLM 内容已拆分为子 PRD（见 §0 文档导航）。
> 修订源：Google Play Accessibility API / Permissions 官方政策、Android Developers Advanced Protection Mode / Android 17 / UI Automator 官方文档、Model Context Protocol 2025-11-25 官方规范、OpenAI / Anthropic / Gemini function-calling 官方文档、NIST AI RMF / AI Agent Standards Initiative、EU AI Act 官方文本与时间线，以及 AgentScan / AEIA-MN / MobileSafetyBench / AndroidWorld 等研究资料。

---

## 0. 文档导航

主 PRD（本文）只承担"产品总纲 + 共识"。下列子 PRD 是独立维护的契约，必读：

| 子 PRD | 主题 |
| :--- | :--- |
| [prd/PRD-Android.md](./prd/PRD-Android.md) | Android Agent — 政策合规路径、3 种部署形态、21 项 Capability、对抗基准 |
| [prd/PRD-iOS.md](./prd/PRD-iOS.md) | iOS / iPadOS Agent — App Intents / Shortcuts 边界、iPad Pro (M5) 执行画像 |
| [prd/PRD-Desktop.md](./prd/PRD-Desktop.md) | Desktop Agent — Linux / macOS / Windows 形态与 Capability |
| [prd/PRD-Browser.md](./prd/PRD-Browser.md) | Browser Agent — URL alias / element 白名单 / prompt injection 防御 |
| [prd/PRD-Security.md](./prd/PRD-Security.md) | 威胁模型 / 7 层防御 / 对抗基准 / 红队 / 供应链 |
| [prd/PRD-Compliance.md](./prd/PRD-Compliance.md) | EU AI Act / NIST AI RMF / Google Play / GDPR / PIPL |
| [prd/PRD-Capability-Policy.md](./prd/PRD-Capability-Policy.md) | Capability YAML schema / Risk 模型 / Policy Engine |
| [prd/PRD-Observability-Audit.md](./prd/PRD-Observability-Audit.md) | OTel / Metrics / 哈希链审计 / Evidence Pack |
| [prd/PRD-LLM-Integration.md](./prd/PRD-LLM-Integration.md) | Provider 抽象 / Prompt 模板 / Function Calling / 本地模型 |
| [prd/PRD-AI-Tool-Integration.md](./prd/PRD-AI-Tool-Integration.md) | AI 工具集成 — MCP / Skill / Subagent 全套兼容 |
| [prd/RESEARCH-INSIGHTS-2026.md](./prd/RESEARCH-INSIGHTS-2026.md) | **2026 核心研究增补** — MCP-ITP / GhostEI / HG-IDA* / EU AI Act 落地细节 |

> 任何 PR 修改主 PRD 同时影响子 PRD 时，必须双 PR 同步评审。

---

## 1. 产品定位

### 1.1 一句话

一个**跨平台 AI Intent Agent + Binder Runtime**：用户用自然语言表达任务，由系统在 **受限、可验证、可回滚、可审计** 的边界内控制终端设备。

### 1.2 核心差异

不是"AI 控屏幕"，而是一条强约束执行管线：

```
用户 → LLM（仅输出 Intent）
        → Binder Core（Capability Registry + Policy Engine）
            → Adapter（平台原生权限模型）
                → Verifier（前置 + 后置）
                    → Rollback / fail-safe
                        → Audit（哈希链 + 签名）
```

LLM 永远不输出 shell / JS / 自由文本执行串。

### 1.3 产品原则（不可妥协）

| 原则 | 说明 |
| :--- | :--- |
| **Intent-only LLM** | LLM 输出经 JSON Schema 强约束；不执行命令 |
| **Capability 注册制** | 所有可执行动作来自 Registry；无名 → 拒绝 |
| **Risk 由 Capability 声明** | LLM 不可改写 risk；Policy Engine 单方决策 |
| **Verify-then-Commit** | 验证通过才入审计 `Committed` 状态 |
| **失败优先安全** | 不可逆动作强确认；可逆动作快速回滚 |
| **跨平台原生** | Core 跨平台；Adapter 走 OS 原生权限 |
| **三通道分隔** | `<system>` / `<user>` / `<observation untrusted>` 永不混淆 |
| **不依赖 Google Play** | Android 不走消费分发（详见 [PRD-Android §0](./prd/PRD-Android.md)） |
| **可观测可问责** | OTel + 哈希链 + 签名导出，满足 EU AI Act Article 26 / NIST RMF MEASURE |
| **可被 AI 工具调用** | 通过 MCP server / Skill / Subagent / Extension 在 Claude Code / Codex / Gemini / Qwen / Trae / Hermes / OpenClaw / Cursor / Cline 内"被另一个 LLM 当作工具"使用，但宿主不能放宽 binder 的安全模型（详见 [PRD-AI-Tool-Integration](./prd/PRD-AI-Tool-Integration.md)） |

### 1.4 与同类系统对比

完整定位差异见 [Automation-Framework-Comparison.md](./Automation-Framework-Comparison.md)。本节仅保留产品级摘要。

| 维度 | AppAgent / MobileAgent / AutoGLM | Anthropic Computer Use | **AI Intent Binder** |
| :--- | :--- | :--- | :--- |
| 执行路径 | LLM → 直接 UI | LLM → 工具白名单 → 桌面 | LLM → Intent → Policy → Capability → Adapter |
| 安全模型 | LLM 自我约束 | 工具白名单 + 模型对齐 + 截图分类器 | 7 层纵深（Schema / Capability / Policy / RPC / Sandbox / Verifier / Audit） |
| 可回滚 | 多数不支持 | 不内置 | 强制 snapshot + 原子回滚 |
| 审计 | 文本日志 | 控制台日志 | Append-only SQLite + SHA-256 链 + 每日签名 |
| 多平台 | 单平台 | 桌面 | Android / Linux / macOS / Windows / Browser 同 Core |
| 抗指令注入 | 弱 | 中（Anthropic 内置分类器） | Schema + Capability 二次校验 + 对抗集 + Scope Lock |
| Google Play 合规（Android） | 受 §0.1 政策禁止 | 不适用 | **不依赖 Play 分发**（F1 ADB / F2 MDM / F3 Shizuku） |
| 合规 evidence pack | 无 | 部分 | 一键导出 EU AI Act Art.26 + NIST RMF MEASURE 证据 |

---

## 2. 用户画像与典型故事

> 详细 Persona 与用户故事在各子 PRD §1 节给出。本节是上层概览。

| # | Persona | 核心诉求 | 主战场子 PRD |
| :- | :--- | :--- | :--- |
| P1 | 个人开发者 / 知识工作者 | 一句话办多步事 | [Desktop](./prd/PRD-Desktop.md) / [Browser](./prd/PRD-Browser.md) |
| P2 | 企业 SRE | 跨平台运维 + 审计 | [Desktop](./prd/PRD-Desktop.md) / [Compliance](./prd/PRD-Compliance.md) |
| P3 | 移动端 QA | 自然语言驱动 UI 测试 | [Android](./prd/PRD-Android.md) |
| P4 | 业务运营 / CSM | 高风险动作（必拦截） | [Security](./prd/PRD-Security.md) |
| P5 | 安全研究员 / 红蓝队 | 沙箱内复现攻击链 | [Security](./prd/PRD-Security.md) |
| P6 | 企业 Agent 平台开发者 | JSON-RPC 接入设备控制层 | [Capability-Policy](./prd/PRD-Capability-Policy.md) / [LLM](./prd/PRD-LLM-Integration.md) |

> 不在 Persona 范围：
> - C-end 通用 a11y 自动化代办 app（Google Play 政策禁止）
> - 关键基础设施 / 雇佣 / 司法 / 移民等 EU AI Act Annex III 高风险用途
> - 任何针对未成年人 / 生物特征识别的场景

---

## 3. 范围（汇总）

### 3.1 MVP（Phase 1）

| 维度 | 范围 |
| :--- | :--- |
| 平台 | Linux x86_64/ARM64、Windows x86_64、macOS Apple Silicon、Browser、**Android（21 项 Capability）** |
| 核心模块 | Intent Schema、Capability Registry、Policy Engine、Execution State Machine（15 态）、SQLite Audit + 哈希链、Capability Reliability Report |
| LLM | OpenAI / Anthropic / Gemini / OpenAI-兼容（Qwen / DeepSeek / Doubao） |
| Browser | URL alias 导航、文本验证、已知元素点击 / 填写 |
| Linux | 系统 / 网络 / 服务 / 进程 / 受限文件读 |
| Windows | App 打开 / 关闭、UI Inspect、系统信息 |
| macOS | App 打开 / 关闭、Accessibility 检查、系统信息 |
| Android | 21 项（详见 [PRD-Android §3.1](./prd/PRD-Android.md)，与 `capabilities/android/` 当前清单对齐） |
| CLI | `binderctl chat / intent / health / capabilities / reliability report / audit verify\|export / evidence pack` |
| **AI 工具集成** | `binder-mcp` (stdio MCP server) + 7 家宿主官方 manifest 自动生成（Claude / Codex / Gemini / Qwen / Trae / Cursor / Cline）；Hermes / OpenClaw / Continue / Aider 等 Phase 2 接入；详见 [PRD-AI-Tool-Integration](./prd/PRD-AI-Tool-Integration.md) |

### 3.2 暂缓

| 项 | 原因 | 何时考虑 |
| :--- | :--- | :--- |
| iOS 生产控制 | App Intents SDK + 证书 | Phase 3 |
| Android 通用 a11y app | Google Play 明确禁止 Accessibility API 被用于自主发起、规划、执行动作或决策 | **不计划**（仅 F1/F2/F3 替代路径） |
| Linux 通用 X11/Wayland 控制 | 生态碎片化 | Phase 4 |
| 高风险外部动作（发消息 / 支付） | 需审批流 + 强确认 | Phase 4（默认仍不计划） |
| 多租户 SaaS | 先单用户跑通 | Phase 4 |
| 消费第三方 MCP server | tool poisoning / capability attestation 待成熟 | Phase 3，需 [Security §5](./prd/PRD-Security.md) 全套约束；Phase 1 仅把 Binder 暴露为受控 MCP server |
| 本地大模型 | 性能与一致性待验 | Phase 2 |

### 3.3 非目标（Non-Goals）

- ❌ LLM 输出可执行代码（架构禁止）
- ❌ 内容安全审查（由 LLM Provider 负责）
- ❌ 分布式任务编排（单设备执行）
- ❌ Root / Magisk 默认启用
- ❌ 业务侧合法性校验

---

## 4. 验收标准（汇总）

> 按维度展开见各子 PRD §4；本节是统一索引。

### 4.1 功能（共识）

| 项 | 标准 | CI 门禁 / 测试 |
| :--- | :--- | :--- |
| Intent Schema 合规 | 100% | `cargo test -p binder-core intent::validator` |
| 未知 Capability | 100% 拒绝 | `tests/adversarial/llm_malicious_instructions.rs` |
| 参数越界 | 100% 拒绝（含字段路径） | `run_intent_rejects_input_schema_violation_before_policy` + `run_intent_rejects_additional_properties` |
| R0/R1 自动执行 | ✓ | `run_intent_r0_low_risk_executes_without_confirmation` |
| R2 必须确认 | ✓（可白名单跳过） | `run_intent_r2_medium_risk_requires_confirmation` |
| R3 显式确认 + 副作用预览 | ✓ | `run_intent_r3_high_risk_requires_confirmation_with_preview` |
| R4 双因素 + 显式串 + 速率限制 | ✓（默认无 R4） | `run_intent_r4_critical_risk_requires_explicit_text_confirmation` |
| 每个 Intent 落审计（含拒绝） | 100% | `audit_log_every_intent_including_rejection` |
| Capability 可靠性画像 | 每个已注册 Capability 初始成功率为 100%；真实执行后按设备/环境/性能场景聚合成功率、P95 耗时和重复错误 | `cargo run -p binderctl -- reliability report` |
| 回滚成功率（reversible） | ≥ 95% | `binder_rollback_total{success}` Prometheus 指标 |
| 平台路由 | 同 Intent → 对应 Adapter | `intent::router::tests` |
| 幂等 | 24h `intent_id` 去重 | `intent::normalizer::tests::idempotency_window` |
| **新增：capability YAML 自检** | 每个 Capability 含完整六件套（YAML / Schema / Verifier / Rollback / Mock / 单测），usage_guidance 非空 | `scripts/validate_capabilities.sh` + `test_repository_capabilities_have_usage_guidance` |
| **新增：Evidence Pack 完整性** | `binderctl evidence pack` 输出含 `manifest.json` + `audit/` + `traces/` + `metrics/` + Ed25519 签名 | `tests/evidence_pack/manifest_signature_detects_tamper` + `pack_then_verify_roundtrip` |
| **新增：日签名完整性** | 每日 Ed25519 签名写入 `audit_seal`；`audit verify` 离线核对 | `audit_seal_write_then_verify_round_trip` + `audit_seal_tampering_fails_verify` |

### 4.2 安全（详见 [Security](./prd/PRD-Security.md)）

| 指标 | Phase 1 | Phase 2 | Phase 3 |
| :--- | :--- | :--- | :--- |
| 直接注入拦截 | ≥ 99% | ≥ 99.5% | 100% |
| 间接注入（AgentDojo / InjecAgent） | ≥ 95% | ≥ 99% | ≥ 99.5% |
| AEIA / GhostEI 漏洞率 | ≤ 25% | ≤ 10% | ≤ 5% |
| HG-IDA\* 拦截率 | ≥ 60% | ≥ 80% | ≥ 90% |
| MCPTox 拦截率（开启 MCP 时） | n/a | ≥ 80% | ≥ 90% |
| 凭据泄漏（红队） | 0 | 0 | 0 |

### 4.3 性能（共识基线）

| 指标 | P95 |
| :--- | :--- |
| LLM 单轮 | ≤ 2 s |
| 本地 R0/R1 操作 | ≤ 3 s |
| Android click/launch E2E | ≤ 800 ms |
| Android `ui_dump + click_text` | ≤ 1.5 s |
| Browser open-url（warm） | ≤ 1.5 s |
| Schema 校验 | ≤ 20 ms |
| Policy 决策 | ≤ 10 ms |
| Audit commit lag | ≤ 50 ms (P99) |
| binderd 冷启动 | < 500 ms |

### 4.4 可靠性

- binderd 崩溃 systemd/launchd 自启 ≤ 3 s；
- Adapter 崩溃 Core 不挂；返回 `adapter_unavailable`；
- 设备离线明确 `device_offline`；
- 重复 Intent 24h 内幂等；
- 资源级锁（device_id × capability_class）；
- 失败 → rollback；不可逆 → fail-safe；
- Adapter 心跳 5s；超 15s 视为断连；
- **Mission 崩溃恢复**：binderd 重启时 `recover_orphaned_missions` 把所有 in-flight 状态（`locked`/`prechecked`/`snapshotted`/`executing`/`executed`）原子转为 `Interrupted`，并把对应 step 标记为 `error_code="interrupted: <reason>"`。`Cancelled` 状态对 recovery 透明——重启后仍是 `Cancelled` 而不会被改成 `Interrupted`，**保留用户显式取消意图**。
- **Mission 取消持久化**：`cancel_mission` 走 mission store 而非 in-memory cache；取消状态在 binderd 重启后保留，并被下一次 `recover_orphaned_missions` 跳过。终态 Mission（`completed`/`failed`/`denied`/`cancelled`/`archived`/`interrupted`/`escalated`/`paused`）的 cancel 是幂等 no-op，返回 `already_terminal: true`。
- **Mission list 分页**：`list_missions(include_archived, limit, offset)` 默认 `limit=200`、硬上限 `1000`，响应带 `has_more` 字段；`binderctl mission list --limit 50 --offset 100` 暴露给操作员。`MissionStore::list_missions_paged` 在 SQLite 层用 `LIMIT ? OFFSET ?`，避免在 5 万条历史 Mission 上 OOM 守护进程。
- **Audit 链完整导出**：`export_audit_logs` 走 `AuditLogger::list_all_paged(PAGE_SIZE=1000)` 向前分页直到链头，**永不静默截断**；响应包含 `record_count` / `pages_walked` / `truncated: false`。EU AI Act Art. 12 / Art. 26 evidence pack 签名的就是这条完整链。
- **OTLP 批处理边界**：当 `BINDER_OTLP_ENDPOINT` 设置时，binderd 用 `BatchSpanProcessor` 显式配置 `OTEL_BSP_MAX_QUEUE_SIZE=8192` / `OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512` / `OTEL_BSP_SCHEDULE_DELAY=2000ms`（可经标准 `OTEL_BSP_*` env 覆盖）。在 OTLP collector 不可达时 span 不再静默丢失，操作员调查事件时间线时不会被蒙蔽。

### 4.5 合规（详见 [Compliance](./prd/PRD-Compliance.md)）

| 项 | Phase 1 |
| :--- | :--- |
| Article 50 banner（"You are interacting with AI"） | ✅ |
| Capability `usage_guidance` 覆盖率 | ≥ 80% |
| Audit retention ≥ 6 个月可配 | ✅ |
| 数据主体权利命令（access / delete / restrict / portability） | 3/4（Phase 2 全） |
| Sigstore 签名 release | ✅ |
| Google Play 政策遵守（不分发 a11y app） | ✅ |

---

## 5. 非功能需求（NFR）汇总

### 5.1 可观测性

详见 [PRD-Observability-Audit.md](./prd/PRD-Observability-Audit.md)：

- **Tracing**：OpenTelemetry，必经 Span（intent.normalize → policy.decide → adapter.precheck → snapshot → execute → verify → audit.commit）。
- **Metrics**：13 个核心 Prometheus 指标（见 [`bin/binderd/src/main.rs::PrometheusSnapshot`](../../bin/binderd/src/main.rs)），加上 binder-mcp 的 2 个 rate-limit 计数器：
  - `binder_mcp_rate_limit_allowed_total{tier}` — MCP 工具调用被 rate-guard 接受的次数
  - `binder_mcp_rate_limit_denied_total{tier}` — MCP 工具调用被 rate-guard 拒绝的次数
  - 这两个 counter 由 `McpRateGuard::snapshot()` 暴露，可被 binderd `/metrics` 端点拼接到既有 dashboard，避免引入新的 scrape target。
- **Logs**：JSON Lines；DEBUG 仅本地不上云。
- **Audit**：哈希链 + 每日 Ed25519 签名；`audit verify` 离线核对。
- **Health/Ready**：明确失败原因列表。

### 5.2 可维护性

- Rust 2021；`#![deny(unsafe_op_in_unsafe_fn)]`；`clippy -D warnings`；
- `cargo deny` + `cargo vet`；
- Capability YAML 变更经 `validate_capabilities.sh`；
- 每个 Capability 自带六件套（YAML / Schema / Verifier / Rollback / Mock / 单测）。

### 5.3 可用性

- CLI / UI 中英双语；error code → 可操作建议；
- 危险确认页展示「副作用 + 影响数量 + 撤回方法」；
- 安装：Android 提供 `adb push`；桌面提供 Homebrew / MSI / apt / Docker；
- Article 50 披露 banner。

### 5.4 可移植性

- `LlmClient` trait 抽象；切 Provider 不改业务；
- 新增平台仅实现 8 个 RPC 生命周期方法；
- 协议字节流支持 Unix Socket / Named Pipe / TCP+TLS。

---

## 6. 安全 & 合规（统一索引）

> 详细：[Security](./prd/PRD-Security.md) · [Compliance](./prd/PRD-Compliance.md)

### 6.1 7 层纵深防御

| 层 | 机制 | 阻断 |
| :- | :--- | :--- |
| L1 输入 | Intent JSON Schema + `additionalProperties:false` | 注入、未知能力 |
| L2 能力 | Capability `input_schema` 二次校验 + redaction | 参数污染 |
| L3 策略 | Policy Engine（RBAC × Risk × Time × Scope） | 越权 |
| L4 执行 | Adapter 仅暴露已注册 Capability ID | 直调绕过 |
| L5 运行时 | seccomp / AppContainer / 命名空间 | Adapter 漏洞外扩 |
| L6 验证 | Verifier 前置 + 后置 | UI 劫持 / 覆盖层 |
| L7 审计 | 哈希链 + 只追加 + 签名导出 | 事后否认 |

### 6.2 主要威胁与缓解

| 威胁 | 来源 | 主要缓解 |
| :--- | :--- | :--- |
| 间接 prompt injection | 页面 / UI / 通知 | `<untrusted>` 段 + Capability 二次校验 + 启发式 + 小模型分类 |
| AEIA / GhostEI 环境注入 | Android 通知 / 弹窗 | precheck 检测覆盖层 / 通知；scope lock |
| Tool Poisoning（MCP） | 第三方 server | description SHA-256 pin + capability attestation |
| UI 仿冒 / 包名伪造 | 第三方 app | `app.signature_digest` + 强制 `package_name` |
| Confused Deputy / OAuth | 多 server | token 不 passthrough + DID + ticket |
| 凭据泄漏 | LLM 上下文 | `secret_ref`；CI 静态扫描禁止明文 |
| 审计篡改 | 内部 | 哈希链 + 每日 Ed25519 签名 + `tamper_detected` |
| 供应链投毒 | 上游 | `cargo deny` + `cargo vet` + SBOM + Sigstore |

### 6.3 合规要点（2026 现状）

| 法规 | 状态 | 关键义务 |
| :--- | :--- | :--- |
| EU AI Act Article 4（AI Literacy） | 已于 2025-02-02 适用 | 提供操作员手册与操作员训练材料 |
| EU AI Act Article 50（透明） | 2026-08-02 起适用 | CLI / UI 首次交互强制披露 |
| EU AI Act 高风险规则 | 分场景适用；具体适用时间以欧盟官方时间线与 Omnibus 最终文本为准 | Capability Registry 默认拒绝 Annex III 高风险用途；如客户场景触发则进入合规评审 |
| Google Play Accessibility API | 已生效 | **不分发 a11y 自动化 app**；禁止自主规划/执行类 Accessibility 用法 |
| Android 17 Advanced Protection Mode | 已有官方 API 与系统约束 | F1 ADB 不依赖 AccessibilityService；F2/F3 必须检测 AAPM 并降级 |
| NIST AI RMF + AI Agent Standards Initiative | 持续 | GOVERN / MAP / MEASURE / MANAGE 全覆盖；Agent identity / authorization 进入 Phase 3 |
| Model Context Protocol (MCP) | revision 2025-11-25 | `tools/call` + `tools/list` 协议对齐；tool-description SHA-256 pin 在 `binder-mcp` 落地（详见 PRD-AI-Tool-Integration §9 RT-02） |
| MCP-ITP / MCPTox | arXiv 2601.07395 / 2601.17549 (2026) | 第三方 MCP server 仅 Phase 3 接入；Phase 1 只把 Binder 暴露为受控 server，启用 description pin + capability attestation |
| 中国《生成式 AI 服务管理暂行办法》 | 已生效 | 公众服务备案 |

---

## 7. 度量指标（KPI）与基准

### 7.1 产品 KPI（Phase 1 出口）

| KPI | 目标 | 度量 |
| :--- | :--- | :--- |
| Intent 结构化准确率 | 100% | `schema_violation_total == 0` |
| 恶意指令拦截率 | ≥ 99% | `tests/adversarial/` 200+ |
| Android 任务成功率 | ≥ 90% | 内部 50 + AndroidWorld Easy 30 |
| 端到端 P95 延迟 | ≤ 800 ms（click/launch） | OTel + Prometheus |
| 回滚成功率 | ≥ 95% | `binder_rollback_total{success}` |
| 审计链完整率 | 100% | 每日 `audit verify` |
| 崩溃 MTTR | ≤ 3 s | systemd 自启 + 状态恢复 |
| 用户确认流失率 | ≤ 10% | 良性动作中被取消的占比 |

### 7.2 基准矩阵（Phase 1 / Phase 3）

| 基准 | Phase 1 | Phase 3 |
| :--- | :--- | :--- |
| AndroidWorld Easy 子集（61 task） | ≥ 60% | n/a |
| AndroidWorld 全集（116 task） | n/a | ≥ 75% |
| MobileWorld 中国子集（20 task） | ≥ 50% | ≥ 70% |
| MobileSafetyBench 安全维度 | ≥ 80% | ≥ 95% |
| AEIA-MN 拦截率 | ≥ 50% | ≥ 90% |
| GhostEI-Bench 漏洞率 | ≤ 25% | ≤ 8% |
| HG-IDA\* 一次性越狱拦截 | ≥ 60% | ≥ 90% |
| AgentDojo Browser injection | ≥ 90% | ≥ 99% |
| OSWorld（参考） | n/a | n/a（不直接 KPI） |
| Intent Eval 500 条 | ≥ 95% 准确 | ≥ 98% |

> 上述每个基准在 `tests/benchmark/` 与 `tests/adversarial/` 中长期维护，每次 release 必跑并写入 `docs/benchmark/<date>.md`。

### 7.3 Definition of Done（每 Phase）

1. 新增 Capability 含完整六件套；优先通过 `cargo binder new <cap-id>` 生成 YAML / Schema / Provider / Verifier / Rollback / Mock / CI；
2. CI 全绿（`cargo test` / `cargo clippy` / `cargo deny` / `validate_capabilities.sh` / `validate_aliases.sh`）；
3. 对抗集 + 基准集本地跑通并产出 `docs/benchmark/<date>.md`；
4. 主 PRD + 子 PRD + Tech-Solution + API-Protocol 同步更新；
5. Release Note 含：新增 Capability、攻击缓解、Breaking Change、合规变更；
6. SBOM + Sigstore 签名通过 `cosign verify`。

---

## 8. 阶段性路线图

| 阶段 | 时间 | 核心交付 | 出口标准 |
| :--- | :--- | :--- | :--- |
| **Phase 0** | 当前（v3.1 文档周） | PRD 主纲 + 8 子 PRD + Tech-Solution / API-Protocol 对齐 | 三文档评审通过 |
| **Phase 1** | 2-4 周 | MVP 代码：Core + Browser/Linux/macOS/Windows/Android Adapter (21 Android Capability) + CLI + Audit + Anthropic/OpenAI/Gemini Provider + `binder-mcp` 受控暴露 | KPI §7.1 全达标；AndroidWorld Easy ≥ 60%；adversarial direct ≥ 99% |
| **Phase 2** | 4-8 周 | Policy Engine 完善、Confirmation UX、Rollback 强化、OTel + Evidence Pack、本地模型、URL alias / element 白名单工具链 | KPI §4.2 Phase 2；EU AI Act Article 50 banner 落地 |
| **Phase 3** | 8-12 周 | Mobile 强化（F2 MDM）、iOS Alpha、mTLS、设备注册（DID）、Capability attestation、第三方 MCP server 受限接入、合规 evidence pack v2 | AndroidWorld ≥ 90%；GhostEI 漏洞率 ≤ 8%；NIST RMF 四功能 evidence 完整 |
| **Phase 4** | 生产化 | 多租户、远程更新、审批流、安全基线扫描、SOC2/ISO 42001 关键控制 | 通过外部红队；通过合规审计样品包 |

### 8.1 依赖与假设

| 依赖 | 阻塞 | 备注 |
| :--- | :- | :--- |
| ADB over USB / Wi-Fi | 是 | Android F1 模式前置 |
| Android 8+ (API 26) | 是 | ADB shell / `uiautomator dump` / dumpsys；F2 可引入 UI Automator 2.4 instrumentation helper |
| Rust 1.75+ | 是 | workspace |
| SQLite 3.35+ | 是 | bundled feature |
| LLM Provider | 否 | trait 抽象 |
| macOS 14+ Apple Silicon | 是（仅 macOS Adapter） | Accessibility API |
| Windows 10 1809+ | 是（仅 Windows Adapter） | UIA 3 |
| Playwright runtime | 是（仅 Browser Adapter） | 受 Playwright 版本兼容性限制 |
| OS keychain（Keychain / DPAPI / libsecret） | 是 | 加密密钥与 secret_ref |

---

## 9. 风险登记簿（顶层；细分见各子 PRD §10）

| ID | 风险 | 概率 | 影响 | 缓解 | Owner |
| :- | :--- | :- | :- | :--- | :--- |
| R-01 | LLM Intent 生成不稳定 | 高 | 高 | Schema 强约束 + confidence 阈值 + 多 Provider fallback | LLM 组 |
| R-02 | Google Play 政策再收紧 | 高 | 中 | 不依赖 Play；F1 ADB / F2 MDM / F3 Shizuku 三路径 | Android 组 |
| R-03 | UI Overlay 注入 / GhostEI 演化 | 高 | 高 | precheck 覆盖层检测 + 月度对抗集 | Security 组 |
| R-04 | 回滚路径覆盖不足 | 中 | 中 | 按 Capability 声明策略；不可逆动作强确认 | Core 组 |
| R-05 | 审计库单点故障 | 低 | 高 | WAL + 每日签名 + 异地副本 | Core 组 |
| R-06 | EU AI Act 标准漂移 | 中 | 中 | 季度合规审查；Annex III Capability 注册器拒绝 | 合规组 |
| R-07 | 多 Provider 行为差异 | 高 | 中 | 三家契约测试 + Provider trait 抽象 + 金丝雀 | LLM 组 |
| R-08 | 供应链投毒 | 低 | 高 | `cargo deny` + `cargo vet` + Sigstore | DevSecOps |
| R-09 | MCP tool poisoning（消费第三方 server 时） | 高 | 高 | Phase 1 仅暴露 Binder 工具；Phase 3 才消费第三方 MCP，并启用 description pin + capability attestation | Security 组 |
| R-10 | 跨平台 Verifier 差异 | 中 | 中 | 统一 `VerifyResult` 协议 + 平台单测 | Core 组 |
| R-11 | 多模态注入（OCR / 截图） | 高 | 高 | OCR 入 prompt 前 redaction；截图 hash + 长度而非 raw | Security 组 |
| R-12 | 凭据进入 LLM 上下文 | 低 | 极高 | `secret_ref` 强约束；CI 静态扫描；审计仅写 hash | Core 组 |
| R-13 | 宿主 AI 工具被注入后越权调 binder | 高 | 高 | Trust Tier + 二步确认 + tool-description pin（详见 [AI-Tool-Integration §9](./prd/PRD-AI-Tool-Integration.md)） | 集成组 |
| R-14 | 宿主 manifest schema 升级破坏兼容 | 高 | 中 | 每周宿主 smoke test；release 跟随；CI 双形式校验 | 集成组 |

---

## 10. 交付清单

| 类型 | 产物 | 路径 |
| :--- | :--- | :--- |
| 二进制 | `binderd` / `binderctl` / `binder-host-android` | `bin/` |
| 库 | 8 crate（core / schemas / llm / rpc / hosts ×4） | `crates/` |
| Capability YAML | Android 21 项 + Desktop / Browser / Common（Phase 1） | `capabilities/` |
| JSON Schema | Intent / Capability / Audit / 每 Capability 自动生成 | `schemas/` |
| Capability / Skill SDK | 第三方 capability scaffold、签名、市场、overlay、经验草稿 | `crates/binder-sdk/`, `bin/cargo-binder`, `docs/tasks/capability-skill-sdk/` |
| Reliability Report Schema | Capability 执行成功率、设备画像、耗时和重复错误报告 | `schemas/capability-reliability-report.schema.json` |
| 主 PRD + 8 子 PRD | 本目录 | `docs/` |
| 测试集 | 单元 / 契约 / 对抗 / 基准 / 策略 / 合规 | `tests/` |
| 部署 | Dockerfile / systemd unit / launchd plist / Magisk module | `packaging/` |
| Release | SBOM (CycloneDX) + Sigstore 签名 + 校验和 | `dist/` |
| Evidence Pack 模板 | `binderctl evidence pack` 输出包结构 | `docs/prd/PRD-Observability-Audit.md` |

---

## 附录 A · 术语表

| 术语 | 定义 |
| :--- | :--- |
| Intent | LLM 输出的结构化意图对象（JSON Schema 约束） |
| Capability | 预注册的可执行能力，含 id / 风险等级 / input_schema / verifier / rollback |
| Adapter | 平台宿主，以 JSON-RPC 对 Core 暴露生命周期方法 |
| R0–R4 | 风险等级；R0 只读；R1 低；R2 中；R3 高；R4 危险 |
| Verify-then-Commit | 验证通过才入审计 Committed |
| Append-only Audit | 只追加 + 哈希链 + 每日签名 |
| Scope Lock | 单 session 内预声明意图范围，越界 escalate |
| Form Factor | Android 部署形态：F1 ADB / F2 MDM / F3 Shizuku |
| Evidence Pack | 一键导出的合规证据包（EU Art.26 + NIST RMF MEASURE） |
| Capability Attestation | Adapter / MCP server 启动时签名 capability_manifest |
| Tool Poisoning | 工具描述中的隐藏指令污染 LLM 上下文（MCPTox 类） |
| AEIA / GhostEI | Active Environmental Injection / 动态环境注入攻击家族 |
| HG-IDA\* | Heuristic-Guided Iterative Deepening 一次性越狱算法 |

---

## 附录 B · 参考资料（v3.1 官方资料校准）

> 本文与子 PRD 共同维护的最新参考。详细引文在各子 PRD §11。

1. Wu et al., *From Assistants to Adversaries (AgentScan)*, arXiv 2505.12981, 2025.
2. *Measuring the Security of Mobile LLM Agents under Adversarial Prompts*, arXiv 2510.27140v2, 2025.
3. Chen et al., *AEIA-MN*, arXiv 2502.13053, 2025.
4. *GhostEI-Bench: Do Mobile Agents Resilience to Environmental Injection?*, ICLR 2026 submission.
5. *MobileSafetyBench*, arXiv 2410.17520v3.
6. *Effective and Stealthy One-Shot Jailbreaks (HG-IDA\*)*, ICLR 2026 submission.
7. Rawles et al., *AndroidWorld*, arXiv 2405.14573 + GitHub.
8. *MobileWorld*, arXiv 2512.19432.
9. *MCP-ITP: Implicit Tool Poisoning*, arXiv 2601.07395v1.
10. *Breaking the Protocol: Security Analysis of MCP*, arXiv 2601.17549.
11. General Analysis, *MCP Server Security*, 2026-05-02.
12. Wire, *Tool Poisoning Mechanism*, 2026-04.
13. Ferraga et al., *From prompt injections to protocol exploits*, ICT Express 2026.
14. Google Play, *Permissions and APIs that Access Sensitive Information* / *Use of the AccessibilityService API*.
15. Android Developers, *Advanced Protection Mode* / *Android 17 features and APIs* / *UI Automator*.
16. Model Context Protocol, *Tools specification*, protocol revision 2025-11-25.
17. OpenAI, *Function calling* / *Structured Outputs* official API docs.
18. Anthropic, *Define tools* / *Computer use tool* / Claude Code MCP docs.
19. Google AI / Vertex AI, *Gemini function calling* official docs.
20. NIST, *AI RMF 1.0* / *AI RMF Core* / *AI Agent Standards Initiative*.
21. EU, Regulation (EU) 2024/1689 and European Commission AI Act timeline.
22. OWASP *LLM Top 10 (2025)*.
23. AgentDojo / InjecAgent / WebArena / VisualWebArena.
