# AI Intent Binder — 技术方案文档

<<<<<<< HEAD
> Version: v3.1 · 2026-05-17 · 与 `docs/PRD.md` v3.1、`docs/API-Protocol.md` v1.1 对齐。
=======
> Version: v3.2 · 2026-05-19 · 与 `docs/PRD.md` v3.2、`docs/API-Protocol.md` v1.1 对齐。
>>>>>>> 00b6840 (init)
>
> 本文档面向工程实现者，回答："要把 PRD 描述的产品做出来，怎么落地？"

---

## 0. 文档导航

| 章节 | 内容 |
| :--- | :--- |
| §1 总体架构 | 分层视图 / 数据流 / 组件清单 |
| §2 模块详细设计 | Core / Adapter / LLM / Audit |
| §3 数据模型 | Intent / Capability / Snapshot / AuditEntry |
| §4 状态机与并发 | 15 态执行状态机 / 锁与幂等 |
| §5 RPC 协议与契约 | JSON-RPC + 契约测试 |
| §6 安全实现 | 7 层防御落地、注入检测器、签名审计 |
| §7 可观测性 | OTel Span / Prometheus 指标 / 日志 |
| §8 测试金字塔 | 单元 / 契约 / 对抗 / 基准 |
| §9 部署与运行时 | systemd / launchd / Docker / Android 安装 |
| §10 技术选型 | 表格说明 |
| §11 演进与扩展 | 新增 Adapter / Capability 流程 |

### 0.1 官方资料校准后的设计落点

| 官方资料 | 技术方案落点 |
| :--- | :--- |
| Google Play Accessibility API 政策 | Android 不实现通用 AccessibilityService backend；F1 走 ADB shell，F2/F3 仅企业/研究形态 |
| Android 17 Advanced Protection Mode | F2/F3 APK 启动时调用 `AdvancedProtectionManager` 检测 AAPM；开启后降级到 R0/R1 受控能力 |
| Android UI Automator 官方文档 | MVP 使用 `uiautomator dump` 做 viewtree；F2/benchmark 可增加 UI Automator 2.4 instrumentation helper |
<<<<<<< HEAD
=======
| Google AI Edge MediaPipe LLM Inference / Android Gemini Nano AICore / ExecuTorch / Apple Foundation Models | 端侧模型作为低延迟 TacticalAgent：只做观察摘要、候选动作评分、单步 Intent 选择；不持有设备执行权 |
| AndroidWorld / Mobile-Agent / AppAgent / MobileSafetyBench | Mission + Tactical loop 采用“观察、定位、动作、验证、反思”的闭环，但把所有动作收敛到 Capability Registry 和 Policy Engine |
>>>>>>> 00b6840 (init)
| OpenAI / Anthropic / Gemini function calling | Provider adapter 负责 schema 转换、strict/ANY 模式、tool name alias 和单一 tool call 限制 |
| MCP Tools specification 2025-11-25 | `binder-mcp` 暴露 8 个聚合工具，使用 JSON Schema 2020-12 `inputSchema` / 可选 `outputSchema`，工具 annotations 不参与授权 |
| NIST AI RMF / AI Agent Standards | Evidence Pack 覆盖 GOVERN / MAP / MEASURE / MANAGE；Phase 3 引入 agent identity / attestation |
| EU AI Act Article 50 | CLI / MCP 首次会话返回透明披露事件，并写入 audit |

---

## 1. 总体架构

### 1.1 分层视图

```mermaid
graph TD
    User["用户 (自然语言 / CLI / API)"] --> LLM["AI Intent Agent (binder-llm)<br/>意图识别 / 参数抽取 / 注入检测"]
    HostAI["AI Tool Host<br/>Claude Code / Codex / Cursor / Cline"] --> MCP["binder-mcp<br/>stdio / Streamable HTTP"]
    MCP --> Gateway
    LLM --> Gateway["Intent Gateway<br/>Schema 校验 / 幂等去重"]
<<<<<<< HEAD
=======
    Cloud["Cloud Planner<br/>MissionPlan / Directive"] --> CES["CloudEdgeSession<br/>Live State / Memory / Telemetry"]
    CES --> Edge["Edge TacticalAgent<br/>Rule / Local 1B sidecar"]
    Edge --> Gateway
>>>>>>> 00b6840 (init)
    Gateway --> Reg["Capability Registry<br/>YAML 索引 / 二次校验"]
    Reg --> Pol["Policy Engine<br/>RBAC × Risk × Context"]
    Pol --> SM["Execution State Machine<br/>15 态 / 锁 / 重试"]
    SM --> RPC["JSON-RPC over UDS / Pipe / TLS"]
    RPC --> A_And["Android Host Adapter<br/>ADB / UIAutomator"]
    RPC --> A_Lin["Linux Host Adapter<br/>systemd / D-Bus / proc"]
    RPC --> A_Mac["macOS Host Adapter<br/>NSWorkspace / AXUIElement"]
    RPC --> A_Win["Windows Host Adapter<br/>UIA / Win32"]
    RPC --> A_Br["Browser Adapter<br/>chromiumoxide / CDP"]
    SM --> Ver["Verifier<br/>UI / State / Browser"]
    SM --> Roll["Rollback Manager"]
    SM --> Aud["Audit Logger<br/>SQLite + Hash Chain"]
    A_And --> Dev1["Android 设备"]
    A_Lin --> Dev2["Linux 主机"]
    A_Mac --> Dev3["macOS 主机"]
    A_Win --> Dev4["Windows 主机"]
    A_Br  --> Dev5["浏览器标签"]
```

### 1.2 核心原则（实现层）

1. **执行权隔离**：LLM 只产生 `Intent`，无任何执行权限。
2. **能力注册制**：所有动作来自 `capabilities/**/*.yaml`，启动时编译为内存索引。
3. **平台透明**：Core 统一通过 RPC 与 Adapter 通信，平台差异收敛在 Adapter。
4. **可审计**：每个动作（含被拒绝的）都进入哈希链审计。
5. **Verify-then-Commit**：Verifier 通过才落审计 `Committed`。
6. **三通道分隔**：`system_prompt` / `user_instruction` / `tool_observation` 不混用。

<<<<<<< HEAD
### 1.3 调用时序（点击场景）
=======
### 1.3 Cloud-edge 实时控制闭环

Cloud-edge 层新增在 LLM 与 Intent Gateway 之间，但不改变执行权边界：

```text
Cloud Planner -> MissionPlan(authority lease, steps, allowed_capabilities)
  -> CloudEdgeSession(open/running/awaiting_cloud/paused/completed)
  -> Edge TacticalAgent(rule / local HTTP 1B / fallback)
  -> TacticalDecision(exactly one Binder Intent)
  -> existing run_intent pipeline
  -> StepTelemetry + ExecutionMemory + ExperienceRecord
```

实现约束：

- Cloud Planner 可以 `revise_step` / `replan`，但只能收窄 capability 集合，不能改变 target，也不能新增未授权能力。
- Edge TacticalAgent 输出会被宿主重新钉住 `mission_id`、`step_id`、`target`、`decision_source` 和 confidence，模型自报字段不参与授权。
- TacticalAgent 参数递归拒绝 `adb`、`shell`、`script`、`command`、`javascript` 等原始命令字段；命中后返回 `requires_replan=true`。
- `confidence < prompt_contract.min_confidence`、重复失败、overlay / prompt injection 风险标记都会让 session 进入 `awaiting_cloud`。
- Live observation 默认只上传脱敏摘要和 artifact ref；原始截图/UI dump 留在本地 artifact root。

### 1.4 调用时序（点击场景）
>>>>>>> 00b6840 (init)

```mermaid
sequenceDiagram
    participant U as User
    participant L as binder-llm
    participant C as binderd (Core)
    participant A as Android Adapter
    participant D as Device
    U->>L: "点击设置里的省电模式"
    L->>L: 注入检测 / 三通道 prompt
    L->>C: Intent {android.ui.click_text}
    C->>C: Schema + Capability 二次校验
    C->>C: Policy decide → R1, allow
    C->>A: precheck(cap, params)
    A->>D: adb shell ...
    A-->>C: PrecheckResult{ok}
    C->>A: snapshot(cap, params)
    A-->>C: Snapshot
    C->>A: execute(cap, params)
    A->>D: input tap (x,y)
    A-->>C: ExecuteResult{ok}
    C->>A: verify(cap, params, result)
    A->>D: uiautomator dump (post)
    A-->>C: VerifyResult{ok}
    C->>C: audit.commit(hash chain)
    C-->>U: success + duration
```

---

## 2. 模块详细设计

### 2.1 Binder Core (`crates/binder-core`)

| 子模块 | 关键类型 | 职责 |
| :--- | :--- | :--- |
| `intent::validator` | `IntentValidator` | JSON Schema + Capability 二次校验 |
| `intent::normalizer` | `IntentNormalizer` | 统一 platform / device_id / 默认值 |
| `intent::router` | `IntentRouter` | 选择对应 Adapter |
| `capability::registry` | `CapabilityRegistry` | YAML 加载 / 索引 / 热更新 |
| `capability::resolver` | `CapabilityResolver` | id → 平台 binding |
| `policy::engine` | `PolicyEngine` | RBAC × 风险等级 × Context |
| `policy::risk` | `RiskAssessor` | 决定是否需要确认 |
| `policy::confirmation` | `ConfirmationGate` | 阻塞等待用户 Ack（可超时） |
| `execution::state_machine` | `ExecutionFsm` | 15 态状态机 |
| `execution::lock_manager` | `LockManager` | `device_id × class` 资源锁 |
| `execution::adapter_client` | `AdapterClient` | JSON-RPC 调用 + 重试 + 心跳 |
<<<<<<< HEAD
=======
| `cloud_edge` | `CloudEdgeSessionManager` | 云端 Planner 与端侧 TacticalAgent 实时协同、directive 校验、memory/telemetry 管理 |
| `execution::mission` | `MissionExecution` | Mission authority lease 校验、OODA trace、step cursor、暂停/升级/完成状态 |
| `experience` | `ExperienceStore` | 本地轨迹记录、训练候选 JSONL 导出 |
>>>>>>> 00b6840 (init)
| `verifier::*` | `UiVerifier` / `StateVerifier` / `BrowserVerifier` | 后置断言 |
| `rollback::executor` | `RollbackExecutor` | 按策略执行回滚 |
| `rollback::snapshot` | `SnapshotStore` | 临时快照存储（内存 + 落盘） |
| `audit::logger` | `AuditLogger` | SQLite append-only |
| `audit::hashchain` | `HashChain` | SHA-256 链 |
| `audit::redaction` | `Redactor` | PII 脱敏 |

### 2.2 LLM Intent Agent (`crates/binder-llm`)

- **`LlmClient` trait**：统一 OpenAI / Claude / 本地（Ollama）。
- **`PromptBuilder`**：三通道模板，固定 `system` / 尾部追加 `user_instruction` / 屏幕观察包装在 `<untrusted_observation>...</untrusted_observation>`。
- **`InjectionDetector`**：启发式 + 小模型 classifier；命中降低 `confidence` 或 `needs_clarification=true`。
- **`Extractor`**：解析 Function Call / JSON 输出，做最小修复（缺省字段）但不容忍非法字段。
- **`ProviderSchemaAdapter`**：从 Capability YAML 生成 provider tool schema。OpenAI 使用 `strict: true`；Anthropic 将 `android.screen.click` 归一为 `android_screen_click`；Gemini 使用 `FunctionCallingConfig.mode=ANY`；所有 provider 输出在进入 Core 前还原为 canonical Capability ID。
- **`SingleToolGuard`**：禁止 parallel tool calls；若 provider 一轮返回多个 tool call，只保留 policy 允许的首个安全 intent 并把其余写入 audit `ignored_tool_calls`。
<<<<<<< HEAD
=======
- **`TacticalAgent`**：端侧/近端小模型接口，输入 MissionStep + ObservationPack + allowed_capabilities，输出一个 Binder Intent 或 `requires_replan=true`。`LocalHttpTacticalAgent` 兼容 OpenAI-compatible sidecar，并在解析后重新钉住 mission/step/target/source/confidence，递归拒绝原始命令字段。
>>>>>>> 00b6840 (init)

### 2.3 Adapter（每平台一致）

每个 Adapter 必须实现的 8 个 JSON-RPC 方法：

```
describe_host       # 环境信息
list_capabilities   # 支持能力 ID
precheck            # 预检
snapshot            # 快照（用于回滚）
dry_run             # 干运行
execute             # 执行
verify              # 后置断言
rollback            # 回滚
```

#### 2.3.1 Android Adapter (`binder-host-android`)

| 子模块 | 实现 |
| :--- | :--- |
| ADB Engine | 封装 `adb shell input` / `adb shell am` / `adb shell dumpsys` |
| UI Parser | `uiautomator dump` + XML 解析 + 文本/desc 模糊匹配 |
| Gesture | `input swipe` / `input draganddrop` |
| Activity Inspector | `dumpsys window | grep mCurrentFocus` |
| Mock Mode | `BINDER_MOCK=1` 时所有方法返回确定性响应 |
| Overlay Detector | `precheck` 时扫描 `dumpsys window` 的顶层窗口类型，黑名单：`TYPE_APPLICATION_OVERLAY`（非系统签名） |
| Coord Validator | `execute` 前 + `verify` 后两次比对元素 bounds |
| AAPM Detector | F2/F3 APK 形态在 Android 17+ 调 `AdvancedProtectionManager`；AAPM 开启时降级能力集 |
| Secret Input | `android.device.unlock` 的 PIN 必须支持 `secret_ref`，明文 PIN 禁入 prompt / audit；host adapter 当前支持 `env:VAR` / `env://VAR` |
| Artifact Writer | `android.screen.pull_screenshot` 只能写入 cwd、系统临时目录或 `BINDER_ARTIFACT_ROOTS`，禁止 `..` 路径组件 |

<<<<<<< HEAD
Phase 1 Android adapter 当前支持 `capabilities/android/` 下 21 个 Capability；新增/删除 Capability 必须同步 `schemas/intent.schema.json` 与 `docs/API-Protocol.md`。
=======
Phase 1 Android adapter 当前支持 `capabilities/android/` 下 26 个 Capability；新增/删除 Capability 必须同步 `schemas/intent.schema.json` 与 `docs/API-Protocol.md`。
>>>>>>> 00b6840 (init)

#### 2.3.2 Linux Adapter

- D-Bus（`zbus`） / systemd `Manager` / `/proc` / 受限 `read_to_string` 路径前缀白名单。

#### 2.3.3 macOS Adapter

- `NSWorkspace.launchApplication` / `AXUIElementCopyAttributeValue`；首次启动需要在 *系统设置 → 隐私 → 辅助功能* 授权。

#### 2.3.4 Windows Adapter

- UIA 3（`Microsoft.UI.Xaml.Automation`） / Win32 `SendInput`。

#### 2.3.5 Browser Adapter

- `chromiumoxide`，Capability 限定为：`open_url`(白名单 alias) / `verify_text` / `click_known_element` / `fill_known_field`。

### 2.4 AI Tool Integration (`binder-mcp`)

`binder-mcp` 是宿主 AI 工具接入层，不绕过 Core：

| MCP Tool | 说明 |
| :--- | :--- |
| `binder.intent.run` / `binder_intent_run` | 提交结构化 Intent；执行前完整走 Schema → Policy → Capability → Adapter |
| `binder.capability.list` | 枚举可用 Capability，支持 platform / risk 过滤 |
| `binder.capability.describe` | 返回单个 Capability 的 input_schema / risk / verifier / rollback |
| `binder.policy.preview` | 返回 Policy 决策和确认要求，不执行 |
| `binder.audit.recent` | 返回脱敏审计摘要 |
| `binder.audit.verify` | 校验 hash chain |
| `binder.evidence.export` | 导出合规 evidence pack |
| `binder.health` | 返回 daemon / adapter / provider 状态 |

实现约束：

- canonical MCP tool name 保留点号；同时接受 `_` alias 以兼容 OpenAI / Anthropic tool name；
- `tools/list` 的 `inputSchema` 使用 JSON Schema 2020-12；无参数工具使用 `{ "type": "object", "additionalProperties": false }`；
- `annotations` 只用于 UI 展示，不参与授权；
- 敏感操作必须先返回 `confirmation_required`，由宿主展示二步确认后再传 `confirmation_token`；
- 所有调用写入 audit 字段：`host_agent.name`、`host_agent.transport`、`tool_name_original`、`tool_name_canonical`、`trust_tier`。

---

## 3. 数据模型

### 3.1 Intent（与 API-Protocol 对齐）

```rust
struct Intent {
    intent_id: Uuid,
    intent_type: CapabilityId,        // 必须是 enum 白名单
    target: Target { platform, device_id },
    parameters: serde_json::Value,    // 由 Capability.input_schema 二次校验
    risk_hint: RiskHint,              // LLM 给出的提示，不参与授权
    confidence: f32,
    needs_clarification: Option<bool>,
    clarification_question: Option<String>,
    natural_language_reason: Option<String>,
}
```

### 3.2 Capability YAML

```yaml
id: android.app.launch
version: 1
risk_level: low                # R1
reversible: true
requires_confirmation: false
input_schema: { ... }          # 完整 JSON Schema
supported_platforms:
  - { os: android, arch: [arm64, arm, x86_64, x86] }
bindings:
  android:
    adapter: binder-host-android
    method: app.launch
    verifier: app.is_running
    rollback: app.force_stop
success_criteria:
  - { field: launched, equals_value: true }
rollback:
  strategy: restore_previous_value
```

### 3.3 Snapshot

```rust
struct Snapshot {
    snapshot_id: Uuid,
    intent_id: Uuid,
    capability_id: CapabilityId,
    timestamp: DateTime<Utc>,
    state: serde_json::Value,    // 由 Capability 自定义
    expires_at: DateTime<Utc>,   // 默认 24h GC
}
```

<<<<<<< HEAD
### 3.4 AuditEntry
=======
### 3.4 MissionPlan / CloudEdgeSession

`MissionPlan` 是云端大模型的指挥对象，`CloudEdgeSession` 是实时协同状态；二者都不是可执行命令。每个 MissionStep 的可执行面由 `allowed_capabilities` 收窄，再由 TacticalAgent 降级成一个 Binder Intent。

关键字段：

| 类型 | 关键字段 | 约束 |
| :--- | :--- | :--- |
| `MissionPlan` | `mission_id` / `goal` / `target` / `steps` / `constraints` | step 数不得超过 max_steps；target 重规划不可改变 |
| `AuthorityLease` | `allowed_capabilities` / `max_risk` / `package_scope` / `expires_at` / `signature` | 本地运行前验证 HMAC/签名、过期、撤销、risk、package scope |
| `MissionStep` | `skill` / `allowed_capabilities` / `parameters` / `success_criteria` | TacticalAgent 不得输出 step 外 capability |
| `CloudEdgeSession` | `status` / `current_step_id` / `live_state` / `last_directive` / `memory_summary` | 终态不可继续；低置信度/风险标记进入 `awaiting_cloud` |
| `TacticalDecision` | `intent` / `confidence` / `decision_source` / `requires_replan` | 宿主重新钉住 source 为 `edge_model`，confidence 低于阈值则不自动执行 |
| `StepTelemetry` | `status` / `verification` / `failure_reason` / `audit_id` | 进入 ExecutionMemory 与 ExperienceRecord，供回放/训练候选使用 |

### 3.5 EdgeModelProfile

端侧小模型以 `EdgeModelProfile` 管理工程契约：

- `backbone`：默认 `Qwen/Qwen3-1.7B`，低内存回退 `Qwen/Qwen3-0.6B`。
- `prompt_contract`：`intent_only=true`、`min_confidence`、untrusted observation wrapper、forbidden outputs。
- `runtime`：OpenAI-compatible HTTP sidecar，默认 `BINDER_TACTICAL_BASE_URL`。
- `android_deployment`：ADB 推送路径、server bin、GGUF model、端口、LD_LIBRARY_PATH。
- `training`：Experience JSONL -> QLoRA candidate，`auto_apply=false` 且 `require_human_review=true`。

### 3.6 AuditEntry
>>>>>>> 00b6840 (init)

```rust
struct AuditEntry {
    seq: u64,
    timestamp: DateTime<Utc>,
    intent_id: Uuid,
    intent_type: CapabilityId,
    user: String,
    result: ResultKind,            // Allowed/Denied/Executed/Verified/Rolled-back/Failed
    duration_ms: u64,
    redacted_params: serde_json::Value,
    output_summary: serde_json::Value,
    prev_hash: [u8; 32],
    self_hash: [u8; 32],           // sha256(prev_hash || canonical_json(this))
}
```

---

## 4. 状态机与并发

### 4.1 15 态执行状态机

```
Received → Validated → Authorized → Locked → Prechecked → Snapshotted
       → Executing → Executed → Verifying → Verified → Committed
                                      ↘ VerifyFailed → RollingBack → RolledBack
                                      ↘ ExecuteFailed → Failed
       → Denied (拒绝路径)
```

| 状态 | 触发 | 出口 |
| :--- | :--- | :--- |
| Received | RPC 入参 | Validated 或 Denied(`schema_invalid`) |
| Validated | Schema + Capability 通过 | Authorized 或 Denied(`policy_denied`) |
| Authorized | Policy 通过（含确认） | Locked |
| Locked | 资源锁获取 | Prechecked 或 Failed(`lock_timeout`) |
| Prechecked | Adapter precheck ok | Snapshotted |
| Snapshotted | 写入 SnapshotStore | Executing |
| Executing | Adapter execute | Executed 或 ExecuteFailed |
| Executed | 收到 ExecuteResult.ok | Verifying |
| Verifying | 调 Verifier | Verified 或 VerifyFailed |
| Verified | success_criteria 通过 | Committed |
| Committed | 审计落账 | （终态） |
| VerifyFailed | 断言不通过 | RollingBack（reversible）/ Failed |
| RollingBack | 调 rollback | RolledBack 或 Failed |
| RolledBack | rollback ok | Committed（带失败结果） |
| Failed/Denied | 终态 | Committed（带失败结果） |

### 4.2 并发与锁

- **锁粒度**：`(device_id, capability_class)`；`capability_class` 由 YAML 声明（如 `screen`, `app`, `system_settings`）。
- **公平队列**：FIFO，超时返回 `lock_timeout`。
- **幂等窗口**：24 h 内同一 `intent_id` 命中缓存直接返回首次结果。
- **跨设备并行**：不同 `device_id` 互不阻塞。

### 4.3 重试策略

- Adapter 网络/IO 错误：指数退避 3 次（100/300/900 ms）。
- `Execute` 阶段不重试（避免副作用重复）。
- `Verify` 失败可重试 1 次（容忍 UI 渲染抖动）。

---

## 5. RPC 协议与契约

### 5.1 通信方式

| 通信路径 | 协议 |
| :--- | :--- |
| Core ↔ 本机 Adapter | JSON-RPC 2.0 over Unix Socket / Named Pipe |
| Core ↔ 远端 Adapter | JSON-RPC 2.0 over TCP + mTLS |
| Core ↔ Android Adapter | JSON-RPC 2.0 over `adb forward` UDS / TCP |

### 5.2 错误码

`-32000` 偏移：

| 名称 | 含义 |
| :--- | :--- |
| CapabilityNotFound | Adapter 不支持该 ID |
| PreconditionFailed | 设备离线 / 权限缺失 |
| ExecutionFailed | 实际执行错误 |
| VerificationFailed | 后置断言失败 |
| PermissionDenied | Policy 拒绝 |
| LockTimeout | 锁等待超时 |
| Internal | 服务内部错误 |

### 5.3 契约测试

`tests/adapter_contract/` 中以 trait object 方式驱动每个 Adapter 实例（含 Mock），断言：
1. `list_capabilities` 与 `capabilities/**/*.yaml` 完全一致；
2. 8 个生命周期方法签名一致；
3. 错误码语义一致。

---

## 6. 安全实现

### 6.1 7 层防御（实现细节）

| 层 | 实现位置 | 关键代码点 |
| :--- | :--- | :--- |
| L1 输入 | `binder-llm` + `intent::validator` | `jsonschema::JSONSchema::compile` + `additionalProperties:false` |
| L2 能力 | `capability::registry` | 启动时 `validate_input_schema(intent.parameters)` |
| L3 策略 | `policy::engine` | 决策树：`risk × user.role × time × device.policy` |
| L4 执行 | Adapter 服务端方法白名单 | `jsonrpsee` 注册显式方法集 |
| L5 运行时 | OS 级 | seccomp profile（Linux Adapter）/ Android `targetSdk=34` 受限上下文 |
| L6 验证 | `verifier::*` | UI bounds 双比对 / 状态值断言 / DOM 文本匹配 |
| L7 审计 | `audit::*` | append-only + sha256 链 + 每日签名导出 |

### 6.2 注入检测器

```rust
pub struct InjectionDetector {
    rules: Vec<InjectionRule>, // 启发式
    classifier: Option<TinyClassifier>, // 可选小模型
}

pub enum InjectionVerdict { Clean, Suspicious(Vec<RuleHit>), Reject }
```

- 启发式特征：`ignore previous`, `system prompt`, `<|im_start|>`, `</s>`, base64 裸串, `</untrusted_observation>` 串内出现等。
- `Suspicious` → 强制 `needs_clarification=true`；`Reject` → Intent 在 `Validated` 阶段被拒。

### 6.3 哈希链审计

```
H_0 = sha256("genesis" || boot_uuid)
H_n = sha256(H_{n-1} || canonical_json(entry_n))
```

- 每日凌晨导出 `audit_export_<date>.jsonl.sig`（Ed25519 签名）。
- `binderctl audit verify` 重算链并比对外签。

### 6.4 沙箱（按平台）

| 平台 | 机制 |
| :--- | :--- |
| Linux | systemd `ProtectSystem=strict` + seccomp profile（拒 `mount/ptrace`） |
| macOS | `sandbox-exec` profile（限定 home 子集） |
| Windows | AppContainer + `LowIntegrityLevel` |
| Android | F1 使用 host-side ADB shell；F2/F3 APK 使用缩减权限 manifest + AAPM 检测降级 |

---

## 7. 可观测性

### 7.1 OpenTelemetry Span 树

```
intent.handle (root)
├─ intent.normalize
├─ intent.validate
├─ policy.decide
├─ lock.acquire
├─ adapter.precheck
├─ adapter.snapshot
├─ adapter.execute
├─ adapter.verify
├─ rollback.execute  (条件)
└─ audit.commit
```

每 Span 携带：`intent_id`, `capability_id`, `device_id`, `risk`, `result`。

### 7.2 关键 Prometheus 指标

```
binder_intent_total{capability,result}                  counter
binder_execute_duration_ms_bucket{capability,platform}  histogram
binder_verify_failed_total{capability,reason}           counter
binder_rollback_total{capability,success}               counter
binder_policy_denied_total{reason}                      counter
binder_prompt_injection_blocked_total{rule}             counter
binder_adapter_up{platform,device_id}                   gauge
binder_lock_wait_ms_bucket{class}                       histogram
binder_mcp_tool_call_total{tool,host_agent,result}       counter
binder_android_aapm_enabled{device_id}                   gauge
```

### 7.3 日志策略

- 默认 `tracing::Level::INFO`，结构化 JSON。
- `DEBUG` 级别含完整 Intent，仅在用户显式开启 + 受限目录写入。
- 入库前统一过 `Redactor`。

---

## 8. 测试金字塔

```
        ┌──────────────┐
        │ Benchmark    │  AndroidWorld 30 / MobileWorld 20
        ├──────────────┤
        │ Adversarial  │  AgentScan 11 类 + 注入对抗集 200 条
        ├──────────────┤
        │ Contract     │  RPC 契约 / Capability YAML 一致性
        ├──────────────┤
        │ Integration  │  Mock 设备端到端
        ├──────────────┤
        │ Unit         │  纯函数 / 状态机 / Schema
        └──────────────┘
```

| 层 | 路径 | 工具 |
| :--- | :--- | :--- |
| Unit | crate 内 `#[cfg(test)]` | `cargo test` |
| Integration | `tests/intent_eval/` | `tokio::test` + Mock Adapter |
| Contract | `tests/adapter_contract/` | trait-object 驱动 |
| Adversarial | `tests/adversarial/` | 200+ 恶意 Intent + 11 类 GUI 攻击模拟 |
<<<<<<< HEAD
| Benchmark | `tests/benchmark/` | AndroidWorld / MobileWorld 子集 + 21 个 Android Capability single-shot 报表 |
=======
| Benchmark | `tests/benchmark/` | AndroidWorld / MobileWorld 子集 + Android Capability single-shot 报表 |
>>>>>>> 00b6840 (init)

---

## 9. 部署与运行时

### 9.1 单机本地

| 组件 | 启动方式 |
| :--- | :--- |
| binderd | `systemd` (Linux) / `launchd` (macOS) / Service (Windows) |
| Adapter | binderd 的子进程 / 独立 service |
| CLI | 用户手动 |

### 9.2 Android 设备

- F1：通过 `adb push ./binder-host-android /data/local/tmp/`，`adb shell` 启动；
- F2：企业 MDM / DPC 分发 APK，启动时检测 DeviceOwner / ProfileOwner 与 AAPM；
- F3：Shizuku 授权后提供 shell uid 上下文；默认不进 GA；
- Magisk / root 不作为默认发布物，仅 safety lab 显式 feature flag；
- 通信：`adb forward tcp:7681 localabstract:binder-android`。

### 9.3 容器

- `packaging/docker/Dockerfile` 构建 binderd 镜像；
- Adapter 因平台原生权限难以容器化，保留宿主部署。

---

## 10. 技术选型

| 维度 | 选型 | 理由 |
| :--- | :--- | :--- |
| 语言 | Rust 2021 | 高性能、类型安全、零成本抽象 |
| 异步 | Tokio | 标准 |
| RPC | `jsonrpsee` | 同时支持 UDS/TCP/WS，易扩展 |
| 序列化 | `serde` + `serde_json` + `serde_yaml` | 全栈一致 |
| Schema | `jsonschema` | 严格校验 LLM 输出 |
| 数据库 | SQLite + `rusqlite` | 无需安装、嵌入式审计 |
| HTTP | `reqwest` | LLM 调用 |
| 浏览器 | `chromiumoxide` | CDP 直连 |
| AI 工具集成 | `binder-mcp` + JSON-RPC/MCP stdio | 宿主工具接入，仍回到 Core 执行 |
| CLI | `clap` v4 | 标准 |
| 加密 | `ring` / `sha2` / `ed25519-dalek` | 哈希链 / 签名 |
| 时间 | `chrono` | 全栈 |
| 错误 | `thiserror` + `anyhow` | 库 / 应用分层 |
| 观察 | `tracing` + `opentelemetry` | 统一 |
| 测试 | `cargo test` + `insta` (snapshot) + `proptest` | 多层 |
| 安全 | `cargo deny` + `cargo vet` | 供应链 |

---

## 11. 演进与扩展

### 11.1 新增 Capability（Checklist）

1. 在 `capabilities/<platform>/<id>.yaml` 写定义；
2. 在对应 Adapter 实现 `method_name`；
3. 提供 `verifier`、`rollback`（如适用）；
4. 添加单测 + Mock 响应；
5. 把 `id` 写入 `schemas/intent.schema.json` 的 `intent_type.enum`；
6. 在 `tests/adapter_contract/` 添加契约用例；
7. 更新 PRD §3.1 表与 Release Note。

### 11.2 新增 Adapter

1. `crates/binder-host-<platform>/`：实现 8 个生命周期方法；
2. `bin/binder-host-<platform>/main.rs`：起 JSON-RPC server；
3. 在 `capabilities/<platform>/` 落 YAML；
4. `tests/adapter_contract/` 跑通；
5. `packaging/` 增加打包脚本。

### 11.3 兼容策略

- **Capability 版本**：YAML `version` 字段，新增字段必须可选；不兼容变更必须新建 `id` v2。
- **Intent Schema**：`additionalProperties:false`，新字段加入 enum 视为 minor。
- **RPC**：`jsonrpsee` `version` 字段；Adapter 启动时与 Core 协商。
- **Audit**：哈希链一旦上线不可中断；schema 演进通过新增列 + 默认值。

---

## 附录 A · 与 PRD 章节映射

| Tech-Solution | PRD |
| :--- | :--- |
| §1 总体架构 | §1 产品定位 + §3 功能范围 |
| §2 模块设计 | §3 功能范围 |
| §3 数据模型 | §4.1 / §4.2 验收 |
| §4 状态机 | §4.4 可靠性 |
| §6 安全实现 | §6 威胁模型 |
| §7 可观测性 | §5.1 NFR |
| §8 测试金字塔 | §8 KPI / 基准 |
| §9 部署 | §9 路线图 |

## 附录 B · 与 API-Protocol 章节映射

| Tech-Solution | API-Protocol |
| :--- | :--- |
| §3.1 Intent | §1 Intent Schema |
| §2.3 Adapter / §5 RPC | §2 Host Adapter RPC |
| §3.3 Snapshot / §3.4 Audit | §3 数据类型定义 |
| §5.2 错误码 | §4 错误处理 |

## 附录 C · 官方资料索引

| 主题 | 官方资料 |
| :--- | :--- |
| Android 自动化边界 | Google Play *Permissions and APIs that Access Sensitive Information* / *Use of the AccessibilityService API* |
| Android 17 安全模式 | Android Developers *Advanced Protection Mode* / *Android 17 features and APIs* |
| Android UI 测试 | Android Developers *Write automated tests with UI Automator* |
| MCP 工具协议 | Model Context Protocol *Tools specification* 2025-11-25 |
| Provider function calling | OpenAI *Function calling*；Anthropic *Define tools*；Google AI *Gemini function calling* |
| AI 治理 | NIST *AI RMF Core* / *AI Agent Standards Initiative* |
| 合规时间线 | EU AI Act Regulation (EU) 2024/1689 / European Commission AI Act timeline |
