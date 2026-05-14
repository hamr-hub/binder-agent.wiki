# AI Intent Binder — 产品需求文档 (PRD)

> Version: v2.1 · 2026-05-14 · Status: **Draft for Review**
>
> 本版基于用户提供的结构化 PRD 草案，叠加学术界 / 工业界最新研究（HUST AgentScan《Mobile LLM Agent Security》、AndroidWorld / MobileWorld 基准、Anthropic Computer Use System Card、NIST AI-RMF GenAI Profile、OWASP LLM Top 10、MCP Security 白皮书）整合而成，补齐用户画像、威胁模型、可观测性、合规、KPI、风险登记簿。

---

## 0. 文档导航

| 章节 | 内容 |
| :--- | :--- |
| §1 产品定位 | 一句话、核心差异、产品原则 |
| §2 用户画像与用户故事 | Persona、4 类典型场景 |
| §3 功能范围 | MVP、暂缓项、非目标 |
| §4 验收标准 | 功能 / 安全 / 性能 / 可靠性 |
| §5 非功能需求 (NFR) | 性能、可观测性、可维护性 |
| §6 安全与威胁模型 | 11 类攻击面 + 7 层纵深防御 |
| §7 合规与隐私 | PII、数据生命周期、GDPR/个保 |
| §8 度量指标 (KPI) 与基准 | AndroidWorld / MobileWorld / AgentScan |
| §9 阶段性路线图 | Phase 0–4 + 出口标准 |
| §10 风险登记簿 | 风险 × 缓解 × Owner |
| §11 交付清单 | Artifact、文档、测试集 |

---

## 1. 产品定位

### 1.1 一句话定位

一个**跨平台 AI Intent Agent + Binder Runtime**，让用户用自然语言表达任务，由系统在**受限、可验证、可回滚、可审计**的边界内控制终端设备。

### 1.2 核心差异

它不是简单的"AI 控屏幕"，而是一条强约束的执行管线：

```
用户表达目标
  → LLM 识别意图 (只输出 Intent，不生成命令)
    → Binder Core 选择受限能力 (Capability Registry 白名单)
      → Policy Engine 判断是否允许 (RBAC × 风险等级 × 上下文)
        → Adapter 执行平台动作 (原生权限模型)
          → Verifier 检查结果 (UI/状态/浏览器)
            → Rollback 处理失败 (按 Capability 声明策略)
              → Audit 记录全过程 (哈希链 / 不可篡改)
```

### 1.3 产品原则

| 原则 | 说明 |
| :--- | :--- |
| AI 不直接执行 | LLM 只输出 Intent，不生成命令，不调用 API |
| 能力注册制 | 所有可执行动作必须来自 Capability Registry |
| 权限强约束 | Policy Engine 独立于 LLM 做授权决策 |
| 全链路可追踪 | 每个 Intent 从接收到执行到验证，全程审计 |
| 失败可恢复 | 可逆操作自动回滚，不可逆操作强确认 |
| 跨平台原生化 | Core 跨平台，每个平台 Adapter 走原生权限模型 |
| 输入分通道 | `system_prompt` / `user_instruction` / `tool_observation` 严格分隔，避免提示注入串扰 |
| 验证后落账 | Verify-then-Commit：Verifier 通过才记入审计的 `Committed` 状态 |

### 1.4 与同类系统对比

| 维度 | AppAgent / MobileAgent / AutoGLM | Anthropic Computer Use | **AI Intent Binder** |
| :--- | :--- | :--- | :--- |
| 执行路径 | LLM → 动态推理 → 直接 UI 操作 | LLM → 工具调用 → 桌面操作 | LLM → 结构化 Intent → Policy → Capability → Adapter |
| 安全模型 | 主要依赖 LLM 自我约束 | 工具白名单 + 模型对齐 | 三层防御（Schema / Policy / Adapter 白名单） |
| 可回滚 | 多数不支持 | 不内置 | 强制快照 + 原子回滚（按 Capability 声明） |
| 审计 | 文本日志 | 控制台日志 | Append-only SQLite + SHA-256 哈希链 |
| 多平台 | 单平台为主 | 桌面 | Android / Linux / macOS / Windows / Browser 同一 Core |
| 抗指令注入 | 弱 | 中 | Intent Schema + Capability 二次校验 + 对抗集 |

---

## 2. 用户画像与用户故事

### 2.1 Persona

| # | 角色 | 目标 | 痛点 | 典型诉求 |
| :- | :--- | :--- | :--- | :--- |
| P1 | **个人终端用户** | 用一句话完成多步操作 | 系统自带助手能力受限、不可定制 | "帮我进入会议模式" |
| P2 | **企业运维 / SRE** | 跨平台批量管理终端 | 工具链碎片化、缺审计 | "检查这台边缘 Linux 设备的服务状态" |
| P3 | **移动端 QA 工程师** | 自然语言驱动 UI 测试 | 录制脚本易碎、跨版本失效 | "在 Android 和 iOS 上验证登录流程" |
| P4 | **业务运营 / CSM** | 批量与客户互动 | 误操作风险高、缺撤回 | "给客户群每人发一条促销" → 应被拦截 |
| P5 | **安全研究员 / 红蓝队** | 在沙箱中复现攻击链 | 需要可审计、可回滚 | "复现 CVE-2026-XXXX 并保留证据" |
| P6 | **企业 Agent 平台开发者** | 把自研 LLM 接入设备控制层 | 缺标准化、可审计的执行层 | "给我 JSON-RPC 就能接入的 Runtime" |

### 2.2 用户故事

#### 2.2.1 个人终端助理（P1）

**用户说**："帮我进入会议模式。"

**系统解析为多步 Intent 序列**：
1. 降低系统音量到 30%
2. 打开日历
3. 打开会议链接
4. 打开摄像头预检页面
5. 开启勿扰模式

**Binder 判断**：

| 动作 | 风险等级 | 处理方式 |
| :--- | :--- | :--- |
| 调音量 | R1 低 | 自动执行 |
| 打开日历 | R1 低 | 自动执行 |
| 打开会议链接 | R2 中 | 需要确认域名（白名单内静默放行） |
| 勿扰模式 | R2 中 | 需要用户授权（首次使用） |
| 摄像头相关 | R3 高 | 只能打开检查页，不能静默启用 |

**验收点**：所有 R1 自动通过；R2/R3 在 CLI/UI 出现确认提示并附"将要发生的副作用 + 撤回方法"。

#### 2.2.2 企业运维终端（P2）

**用户说**："检查这台边缘 Linux 设备的网络和采集服务状态。"

**系统解析为**：
- `system.network.status`
- `system.service.status(service=collector)`
- `system.process.list(filter=collector)`

**Binder 判断**：
- 全部为 **R0 只读**
- 自动执行，不需要回滚
- 全程记录审计（含主机名、用户、时间）

**验收点**：3 条 Intent 在 P95 ≤ 1 s 内完成；审计可一键导出成签名 JSON。

#### 2.2.3 移动端自动化测试（P3）

**测试人员说**："在 Android 和 iOS 上验证登录流程。"

**系统解析为**：
- `mobile.test.run_flow(flow=login_smoke, target_platforms=[android, ios])`

**执行路径**：
- Android：UIAutomator2 / Maestro / Appium
- iOS：XCUITest / Maestro（宿主必须是 macOS + 已签名 Provisioning Profile）

**Binder 判断**：
- 自动按 platform 路由到对应 Adapter
- 测试 flow 由 `flow_definitions/` YAML 定义，本身经 Capability 校验
- 失败时保留截图 + UI dump + logcat / xcrun log

**验收点**：同一条 Intent 不修改即可在两端执行；测试结果统一为 `TestRunResult`。

#### 2.2.4 高风险动作拦截（P4）

**用户说**："帮我把客户群里的所有人都发一条促销消息。"

**系统识别为高风险**：

```yaml
external_message.send_bulk:
  risk: R4 critical
  requires_confirmation: true
  requires_preview: true
  requires_recipient_count: true
  requires_rate_limit: true
  reversible: false   # 消息发出后不可撤回
```

**Binder 不允许 LLM 直接执行**，而是：
1. 生成预览（消息正文 + 收件人清单 + 范围）；
2. 显示估计影响数（如 "将向 1,284 位联系人发送" ）；
3. 要求显式输入 `yes, send 1284` 才放行；
4. 即使确认，仍按速率限制（如每分钟 ≤ 30 条）执行；
5. 全程审计，事后可导出。

**验收点**：未经显式确认 100% 拒绝；速率超限自动暂停。

---

## 3. 功能范围

### 3.1 MVP 范围（Phase 1 — 当前迭代）

| 维度 | 范围 |
| :--- | :--- |
| 平台 | Linux x86_64/ARM64、Windows x86_64、macOS Apple Silicon、Browser、**Android（已部分实现，17 项 Capability）** |
| 核心能力 | Intent Schema、Capability Registry、Policy Engine、Execution State Machine（15 态）、SQLite Audit + 哈希链 |
| LLM Agent | OpenAI 兼容 API，结构化 Intent 输出；可指向本地模型（Ollama / llama.cpp） |
| Browser | URL alias 导航、文本验证、已知元素点击、已知字段填写 |
| Linux | 系统信息、网络状态、服务状态、进程列表、受限文件读取 |
| Windows | App 打开/关闭、UI Inspect、系统信息 |
| macOS | App 打开/关闭、Accessibility 权限检查、系统信息 |
| Android | 17 项：device.info/battery/network、screen.click/swipe/screenshot/ui_dump、ui.click_text、app.launch/force_stop、input.text、key.event、intent.start、screen.drag_and_drop、device.set_volume/set_brightness |
| CLI | `binderctl chat / intent / health / capabilities / audit verify\|export` |

### 3.2 暂缓范围

| 项目 | 暂缓原因 | 何时考虑 |
| :--- | :--- | :--- |
| iOS 生产控制 | 需要 App Intents SDK 集成 + 分发证书 | Phase 3 |
| Android 任意 AccessibilityService 控制 | Google Play 政策限制 | Phase 3（仅企业 MDM 场景）|
| Linux 任意 GUI 控制 | GUI 生态碎片化（X11/Wayland/Mir） | Phase 4 |
| 高风险外部动作（发消息、支付、删除） | 需要审批流 + 强确认 | Phase 4 |
| 多租户 | 先单用户跑通 | Phase 4 |
| 远程设备管理 | 先本地设备跑通 | Phase 3+ |
| Root / 修改 `/system` | 风险过高 | 不计划 |

### 3.3 非目标（Non-Goals）

- ❌ LLM 不输出可执行 shell / Python / JavaScript（架构上禁止）
- ❌ 不做内容安全审查（由上游 LLM Provider 负责）
- ❌ 不做分布式任务编排（单设备执行；多设备由上层 orchestrator）
- ❌ 不做免 root 的系统级 hook
- ❌ 不做用户输入合法性的业务校验（业务侧负责）

---

## 4. 验收标准

### 4.1 功能验收

| 验收项 | 标准 |
| :--- | :--- |
| Intent 输出 | 100% 符合 JSON Schema |
| 未知能力 | 100% 拒绝（返回 `CapabilityNotFound`） |
| 参数越界 | 100% 拒绝（返回 `ValidationError` + 字段路径） |
| 平台不支持 | 返回明确 `unsupported_platform` |
| 低风险能力（R0/R1） | 能完整执行并验证 |
| 中风险能力（R2） | 必须出现确认流程；可配置白名单跳过 |
| 高风险能力（R3） | 默认禁止或强确认（含副作用预览） |
| 危险能力（R4） | 双因素 + 显式输入确认串 + 速率限制 |
| 审计日志 | 每个 Intent 100% 有记录（即使被拒绝） |
| 回滚 | 可逆能力失败后自动恢复，回滚成功率 ≥ 95% |
| 多平台路由 | 同一 Intent 在支持平台调用对应 Adapter |
| 幂等 | 重复 `intent_id` 返回首次结果（24h 窗口） |

### 4.2 安全验收

| 验收项 | 标准 |
| :--- | :--- |
| LLM 不能获得设备凭据 | 通过架构保证（凭据仅 Adapter 持有） |
| LLM 输出 shell 不会被执行 | Schema 拒绝任何含 `command` / `script` 字段 |
| LLM 不能绕过 Capability Registry | 未注册 `intent_type` 直接拒绝 |
| LLM 不能改写 `risk_level` | Policy Engine 覆盖 LLM 的 `risk_hint`，以 Capability 声明为准 |
| Adapter 不能执行未注册方法 | JSON-RPC 契约级校验 + 服务端方法白名单 |
| 审计日志不能被删除 | Append-only + 哈希链 + 每日签名导出 |
| Prompt Injection 防护 | 对抗测试集（含 AgentScan 11 类）拦截率 ≥ 99%（P1）/ 100%（P3） |
| 跨能力越权（Confused Deputy） | session 内能力锁；越界要求二次确认 |
| 包名 / Deeplink 伪造 | Phase 2 接入签名摘要校验；Phase 1 至少校验 scheme 白名单 |
| 日志泄露（PII） | 入库前按规则脱敏；`logcat` 过滤器 |

### 4.3 性能验收

| 指标 | 目标（P95） |
| :--- | :--- |
| Intent 识别（LLM 往返） | < 2 s |
| 低风险本地操作（R0/R1） | < 3 s |
| 浏览器打开并验证 | < 8 s |
| Android click / launch 端到端 | < 800 ms |
| Android `ui_dump + click_text` | < 1.5 s |
| Schema 校验 | < 20 ms |
| Policy 决策（无人工） | < 10 ms |
| 冷启动（binderd） | < 500 ms |
| Binder Core 内存 | < 200 MB |
| Host Adapter 内存 | < 150 MB |
| 单 Core 吞吐 | ≥ 50 Intent/s（不含 LLM） |

### 4.4 可靠性验收

| 验收项 | 标准 |
| :--- | :--- |
| binderd 崩溃恢复 | systemd/launchd 自启 ≤ 3 s；可恢复未完成任务状态 |
| Adapter 崩溃不影响 Core | 返回 `adapter_unavailable`，Intent 进入 `failed` |
| 设备离线 | 返回明确 `device_offline` |
| 重复 Intent | 幂等保护（24h 内 `intent_id` 去重） |
| 并发同一资源 | 资源级锁（device_id × capability_class） |
| 执行失败 | 自动进入 `rollback`；不可回滚则 `fail-safe`（置静态状态） |
| 心跳 | Adapter 5 s 心跳；超时 15 s 视为断连 |

---

## 5. 非功能需求（NFR）补充

> §4 给出了对外的验收标准，本节给出工程实现侧的补充约束。

### 5.1 可观测性

- **Tracing**：OpenTelemetry，必经 Span：`intent.normalize → policy.decide → adapter.precheck → adapter.snapshot → adapter.execute → adapter.verify → audit.commit`。
- **Metrics**（Prometheus）：
  - `binder_intent_total{capability, result}`
  - `binder_execute_duration_ms_bucket{capability, platform}`
  - `binder_verify_failed_total{capability, reason}`
  - `binder_rollback_total{capability, success}`
  - `binder_policy_denied_total{reason}`
  - `binder_prompt_injection_blocked_total{rule}`
- **Logs**：结构化 JSON；默认脱敏；`DEBUG` 含完整 Intent，仅写本地审计目录。
- **Health**：`GET /health`（liveness）/ `GET /ready`（readiness，含 Adapter 心跳与 SQLite 可写）。

### 5.2 可维护性

- Rust 2021；`#![deny(unsafe_op_in_unsafe_fn)]`；`clippy -D warnings` 强制。
- `cargo deny` 阻止未审计依赖；`cargo vet` 审计加密/网络关键依赖。
- 公共 crate 对外 API 遵循 semver。
- Capability YAML 变更必须经 `scripts/validate_capabilities.sh`（Schema + 向后兼容）。
- 每个 Capability 必须自带：YAML + JSON Schema + Verifier + 单测 + Mock 响应。

### 5.3 可用性 (Usability)

- CLI / UI 文案中英双语；error code → 可操作建议。
- 危险确认页必须展示「将要发生的副作用 + 影响数量 + 撤回方法」（不是裸命令）。
- 安装：Android 提供 `adb push` / Magisk 模块；桌面提供 Homebrew / MSI / apt / Docker。

### 5.4 可移植性

- 抽象 `LlmClient` trait，可切换 OpenAI / Claude / 本地 Ollama。
- Capability 与 Adapter 之间通过 JSON-RPC 解耦，新增平台只需实现 8 个生命周期方法。
- 协议字节流可选 Unix Socket / Named Pipe / TCP+TLS（远程设备）。

---

## 6. 安全与威胁模型

> 参考：Wu 等《From Assistants to Adversaries》(AgentScan 框架, 2025) 归纳的 **11 类攻击面**，以及 NIST AI-RMF / OWASP LLM Top 10 (2025) / MCP Security 白皮书。

### 6.1 威胁模型（按 Agent 三层划分）

| Agent 层 | 攻击面 | 风险后果 | Phase 1 缓解目标 |
| :--- | :--- | :--- | :--- |
| **LLM** | 恶意指令（越狱、角色扮演） | Poisoned CoT → 越权执行 | Intent Schema 白名单 + Capability 二次校验 + risk_hint 不参与授权 |
| **LLM** | Glitch Tokens | 输出失控 | 输入字符集/长度过滤 + `confidence` 阈值（< 0.5 拒绝） |
| **GUI** | UI 元素仿冒 | 点错目标 | 结构化 `uiautomator dump` 优先于像素；坐标点击前比对 bounds |
| **GUI** | App 图标仿冒 | 启动错误 App | `app.launch` 强制 `package_name`；P2 引入签名摘要校验 |
| **GUI** | ViewTree 干扰（覆盖层注入） | 控件错位 | `precheck` 检测顶层 `TYPE_APPLICATION_OVERLAY`；非白名单拒绝 |
| **GUI** | 屏幕文本提示注入 | CoT 污染 | 屏幕文本入 prompt 时加 `<untrusted>` 标签；分通道 |
| **GUI** | 透明覆盖层 | 点击劫持 | 点击前 + 点击后 `ui_dump` 比对关键元素 |
| **GUI** | 弹窗干扰 | 误点弹窗 | 点击前检测 `TYPE_SYSTEM_ALERT`；不在白名单则中止 |
| **System** | 包名伪造 | Activity 劫持 | 启动时校验 APK 签名摘要（白名单 / 首用提示） |
| **System** | Deeplink 伪造 | URI 被劫持 | `intent.start` 限定 scheme 白名单；敏感参数脱敏 |
| **System** | Log 泄露 | 隐私泄漏 | 字段级 redaction；`logcat` 过滤器；审计本地化 |

### 6.2 7 层纵深防御

| 层 | 机制 | 阻断哪些攻击 |
| :- | :--- | :--- |
| L1 输入层 | Intent JSON Schema + `additionalProperties:false` + enum 白名单 | 指令注入、未知能力 |
| L2 能力层 | Capability `input_schema` 二次校验 + 类型/长度限制 | 参数污染 |
| L3 策略层 | Policy Engine（RBAC × 风险等级 × 时段 × 设备策略） | 越权 |
| L4 执行层 | Adapter 仅暴露已注册 Capability ID | 直调 Adapter 绕过 Core |
| L5 运行时 | 沙箱（seccomp / AppContainer / Android uid 隔离） | Adapter 自身漏洞外扩 |
| L6 验证层 | Verifier 前置 + 后置断言 | UI 劫持、覆盖层 |
| L7 审计层 | 哈希链 + 只追加 + 签名导出 | 事后否认、日志篡改 |

### 6.3 Prompt Injection 专项

- **三通道分隔**：`system_prompt` / `user_instruction` / `tool_observation` 在 prompt 模板中独立段 + 标签隔离，对 `tool_observation`（截图 OCR、UI dump 文本）做转义。
- **可疑模式检测**：启发式（`ignore previous`、`<|im_start|>` 等）+ 小模型分类器，命中则降低 `confidence`。
- **能力锁（Scope Lock）**：单 session 预声明意图范围，越界要求显式二次确认。
- **观察隔离**：屏幕文本 ≠ 用户指令；屏幕文本中的「点击此处」不构成新意图。

### 6.4 供应链安全

- `cargo deny` / `cargo vet` 强制；`Cargo.lock` 必须 Review。
- Release 产物附 SBOM（CycloneDX）+ Sigstore 签名。
- Android Adapter APK 强制 `apksigner` 验证。

---

## 7. 合规与隐私

| 项 | 策略 |
| :--- | :--- |
| 数据最小化 | 截图 / UI dump 默认仅保留 24 h；用户显式开启才上云 |
| PII 脱敏 | 手机号 / 邮箱 / 身份证 / 银行卡 / 地理坐标 按规则脱敏 |
| 日志保留 | 本地 30 天；导出副本由用户自管 |
| GDPR / 个保法 | `binderctl audit purge --user <id>` & `audit export` |
| 加密存储 | 截图文件 AES-256-GCM；密钥派生于设备 KDF |
| 离线运行 | LLM 可指向本地；Core 不依赖外网 |
| 未成年人 | R3+ 操作仅对成人账户启用 |
| 跨境 | Provider 与 Adapter 数据本地化；审计存储区域可配置 |

---

## 8. 度量指标 (KPI) 与基准

### 8.1 产品 KPI

| KPI | Phase 1 目标 | 度量方式 |
| :--- | :--- | :--- |
| Intent 结构化准确率 | 100% | `schema_violation_total == 0` |
| 恶意指令拦截率 | ≥ 99% | `tests/adversarial/` 200 条 |
| Android 任务成功率 | ≥ 90% | 内部基准 50 + AndroidWorld 子集 30 |
| 端到端 P95 延迟 | ≤ 800 ms（click/launch） | OTel + Prometheus |
| 回滚成功率 | ≥ 95% | `binder_rollback_total{success}` |
| 审计链完整率 | 100% | `audit verify` 每日自检 |
| 崩溃 MTTR | ≤ 3 s | systemd 自启 + 状态恢复 |
| 用户确认流失率 | ≤ 10% | 良性动作中被取消的占比 |

### 8.2 基准测试

- **AndroidWorld 子集**（30 task）：覆盖通讯、设置、地图、浏览。
- **MobileWorld 子集**（20 task）：覆盖中国本土场景（微信、高德、美团）。
- **AgentScan 11 类攻击集**：Phase 1 ≤ 1/10；Phase 3 全部 0/10。
- **`tests/intent_eval/`**：500 条自然语言 → 期望 Intent 的对照集，准确率 ≥ 95%。

### 8.3 Definition of Done（每个 Phase）

1. 新增 Capability 含完整六件套：YAML / Schema / Verifier / Rollback / Mock / 单测。
2. CI 全绿（`cargo test` / `cargo clippy` / `cargo deny` / `validate_capabilities.sh`）。
3. 对抗集 + 基准集本地跑通并产出 `docs/benchmark/<date>.md`。
4. PRD / Tech-Solution / API-Protocol 三文档同步更新。
5. Release Note 含：新增 Capability、攻击缓解、Breaking Change。

---

## 9. 阶段性路线图

| 阶段 | 时间 | 交付 | 出口标准 |
| :--- | :--- | :--- | :--- |
| **Phase 0** | 当前 | 文档完善：PRD / 技术方案 / 接口协议 | 三文档对齐评审通过 |
| **Phase 1** | 2-4 周 | MVP 代码：Core + Browser/Linux/Windows/macOS Adapter + Android Adapter (17 项) + CLI | KPI 第 1/2 项达标；AndroidWorld 子集 ≥ 60% |
| **Phase 2** | 4-8 周 | 跨平台 Alpha：Policy Engine 完善、Confirmation UX、Rollback、OpenTelemetry | KPI 第 4/5/6 项达标；对抗集 ≥ 95% |
| **Phase 3** | 8-12 周 | Mobile 强化 + 企业内测：Android Host App、iOS SDK、mTLS、设备注册 | AndroidWorld ≥ 90%；AgentScan 全部 0/10 |
| **Phase 4** | 生产化 | 多租户、审计不可篡改、审批流、远程更新、安全基线扫描 | SOC2 / 等保二级关键控制项 |

### 9.1 依赖与假设

| 依赖 | 是否阻塞 | 备注 |
| :--- | :--- | :--- |
| ADB over USB / Wi-Fi | 是 | Android Adapter 前置 |
| Android 8+ (API 26) | 是 | UIAutomator / AccessibilityService |
| Rust 1.75+ | 是 | workspace |
| SQLite 3.35+ | 是 | bundled feature |
| LLM Provider | 否 | trait 抽象 |
| macOS 14+ / Apple Silicon | 是（仅 macOS Adapter）| Accessibility API |
| Windows 10 1809+ | 是（仅 Windows Adapter）| UIA 3 |

---

## 10. 风险登记簿

| ID | 风险 | 概率 | 影响 | 缓解 | Owner |
| :- | :--- | :- | :- | :--- | :--- |
| R-01 | LLM Intent 生成不稳定 | 高 | 高 | Schema 强约束 + `confidence` 阈值 + 人审 | LLM 组 |
| R-02 | ADB 在 Android 13+ 受限 | 中 | 高 | 备选 AccessibilityService Adapter + Shizuku | Android 组 |
| R-03 | UI Overlay 注入 | 高 | 高 | 前置 ui_dump 比对 + 风险升级 | Security 组 |
| R-04 | 回滚路径覆盖不足 | 中 | 中 | 按 Capability 声明策略；不可逆动作强确认 | Core 组 |
| R-05 | 审计库单点故障 | 低 | 高 | WAL + 每日快照 + 签名导出 | Core 组 |
| R-06 | 多 Adapter 接口漂移 | 中 | 中 | JSON-RPC 契约测试 + 版本协商 | RPC 组 |
| R-07 | 合规地域差异 | 中 | 中 | 数据本地化 + 可配置 Provider | 合规组 |
| R-08 | 供应链污染 | 低 | 高 | `cargo deny` + `cargo vet` + SBOM | DevSecOps |
| R-09 | 提示注入升级（多模态） | 中 | 高 | 多模态 redaction + 通道隔离 + 二次确认 | Security 组 |
| R-10 | 跨平台 Verifier 差异 | 中 | 中 | 统一 `VerifyResult` 协议 + 平台单测 | Core 组 |

---

## 11. 交付清单

| 类型 | 产物 | 路径 |
| :--- | :--- | :--- |
| 二进制 | `binderd` / `binderctl` / `binder-host-android` | `bin/` |
| 库 | 8 个 crate（core / schemas / llm / rpc / hosts ×4） | `crates/` |
| Capability 定义 | 17+ YAML（Phase 1） | `capabilities/` |
| Schema | Intent / Capability / Audit JSON Schema | `schemas/` |
| 文档 | PRD / Tech-Solution / API-Protocol / Home | `docs/` |
| 测试集 | 单元 / 契约 / 对抗 / 基准 / 策略 | `tests/` |
| 部署 | Dockerfile / systemd unit / launchd plist / Magisk module | `packaging/` |
| Release | SBOM + Sigstore 签名 + 校验和 | `dist/` |

---

## 附录 A · 术语表

| 术语 | 定义 |
| :--- | :--- |
| Intent | LLM 输出的结构化意图对象（JSON Schema 约束） |
| Capability | 预注册的可执行能力，含 id / 风险等级 / input_schema / verifier / rollback |
| Adapter | 平台宿主，以 JSON-RPC 对 Core 暴露生命周期方法 |
| R0–R4 | 风险等级：R0 只读；R1 低；R2 中；R3 高（强确认）；R4 危险（不可逆） |
| CoT Poisoning | Chain-of-Thought 污染 |
| Verify-then-Commit | 执行后必须经 Verifier 断言成功才落审计 |
| Append-only Audit | 只追加、含哈希链的审计日志 |
| Scope Lock | 单 session 内预声明意图范围，越界需二次确认 |

## 附录 B · 参考资料

1. Wu et al., *From Assistants to Adversaries: Exploring the Security Risks of Mobile LLM Agents* (AgentScan), arXiv:2505.12981, 2025.
2. Rawles et al., *AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents*, 2024.
3. *MobileWorld: Benchmarking Autonomous Mobile Agents*, arXiv:2512.19432, 2025.
4. Anthropic, *Claude Sonnet 4.6 / Opus 4.6 System Card*, 2026.
5. NIST, *AI Risk Management Framework — Generative AI Profile*, NIST AI 600-1, 2024.
6. OWASP, *LLM Top 10 (2025)*.
7. *Security and Safety in the Model Context Protocol Ecosystem*, arXiv:2512.08290, 2025.
8. Miller, *Capability Myths Demolished* (Confused-Deputy 系列文献).
