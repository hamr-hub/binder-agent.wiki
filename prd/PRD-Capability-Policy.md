# 子 PRD · Capability 与 Policy Engine

> Version: v1.1 · 2026-05-17 · Status: **Draft**
>
> 父文档：[../PRD.md](../PRD.md)
> 关联：[PRD-Security.md](./PRD-Security.md) · [PRD-Compliance.md](./PRD-Compliance.md) · [PRD-Observability-Audit.md](./PRD-Observability-Audit.md)
>
> 本文聚焦 Capability Registry 与 Policy Engine 两个核心抽象，规定 YAML schema、注册器约束、Policy 决策模型、风险升级规则。所有平台子 PRD 的 Capability 扩展必须遵守此处约定。

---

## 0. 设计原则（不可妥协）

1. **Capability 是唯一可执行单元**：LLM 永远不能输出"原始命令 / shell / JS"。
2. **Capability 必须自包含**：每个 Capability YAML 是一个完整契约（schema + risk + verifier + rollback + audit redaction）。
3. **Risk 由 Capability 声明，不由 LLM 决定**：`Intent.risk_hint` 仅观测。
4. **Schema 二次校验**：Intent Schema → Capability `input_schema` → Adapter 服务端再校验。
5. **失败比误执行更安全**：Schema / Policy 任一失败 → 拒绝并记录，不退化执行。
6. **可追溯**：每个 Capability 调用产生 audit chain 中的一条不可删记录。

---

## 1. Capability YAML Schema

### 1.1 字段总览

```yaml
# capabilities/<platform>/<capability_id>.yaml
id: android.screen.click            # 全局唯一；命名空间 = 平台前缀
version: 1.2.0                      # SemVer；breaking 必须 major
platform: android                   # android | linux | darwin | windows | browser | common
allowed_form_factors:               # 仅在哪些部署形态可用（参考 PRD-Android §0.4）
  - adb
  - mdm
  # - safety_lab_only

risk: R2                            # R0 / R1 / R2 / R3 / R4
reversible: false                   # 决定是否走 rollback 流
side_effects:                       # 人话副作用清单（用于确认 UI 与 Article 50 披露）
  - "可能改变前台 activity"
  - "可能消费按钮的一次性事件"

requires_confirmation: auto         # auto | always | never
                                    # auto: 由 Policy Engine 按 risk 决定
                                    # always: 即便 R0 也确认
                                    # never: 仅 R0 / R1 允许；其余忽略 → always
requires_role: []                   # RBAC 角色门槛
data_classification: internal       # public | internal | restricted
high_risk_purpose: none             # none | annex_iii_employment | annex_iii_critical_infra | ...
                                    # 非 none → Capability 注册器拒绝（除企业自部署强制开启）

input_schema:                       # JSON Schema (draft 2020-12)
  type: object
  additionalProperties: false
  required: [x, y]
  properties:
    x: { type: integer, minimum: 0, maximum: 32767 }
    y: { type: integer, minimum: 0, maximum: 32767 }
    duration_ms: { type: integer, minimum: 1, maximum: 5000, default: 80 }

precheck:                           # 前置校验
  - kind: ui_dump_node_at
    args: { x: '$x', y: '$y' }
  - kind: no_overlay
    args: { types: [TYPE_APPLICATION_OVERLAY, TYPE_SYSTEM_ALERT] }

execute:                            # Adapter 端方法名（不暴露 raw 命令）
  adapter: android
  method: screen.click
  timeout_ms: 1500

postcheck:                          # 后置 verifier
  any_of:
    - kind: ui_state_change
      args: { node_at: { x: '$x', y: '$y' }, max_wait_ms: 1000 }
    - kind: activity_change
      args: { max_wait_ms: 1500 }

rollback:                           # 回滚（reversible=false 时可省略 fallback 子段）
  strategy: none                    # none | snapshot_restore | undo_command | best_effort

audit:
  redaction:
    - field: $params.coords         # 通过指针定位 redact 目标
      method: keep                  # keep | hash | mask | drop
  retention: default                # default | short(7d) | long(180d)
  pii_detect: false                 # 是否对 args 文本做 PII 检测

usage_guidance: |                   # Article 4 AI Literacy 用
  在屏幕坐标 (x,y) 单点点击。坐标必须在 ui_dump 给出的元素 bounds 内。
  风险：可能误点弹窗。失败行为：postcheck 不通过则上报 verify_failed，不重试。

examples:                           # 文档 + 测试 fixture
  - intent:
      intent_type: android.screen.click
      params: { x: 540, y: 960 }
    expected_decision: requires_confirmation
```

### 1.2 字段约束

| 字段 | 强制 | 说明 |
| :--- | :- | :--- |
| `id` | ✓ | regex `^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$` |
| `version` | ✓ | SemVer |
| `platform` | ✓ | enum |
| `allowed_form_factors` | ✓ | 至少一个 |
| `risk` | ✓ | R0–R4 |
| `reversible` | ✓ | bool |
| `input_schema` | ✓ | 必须 `additionalProperties: false` |
| `execute` | ✓ | adapter 必须存在；method 在 RPC 白名单 |
| `postcheck` | ✓ for R1+ | R0 可省略 |
| `rollback` | 视 `reversible` | reversible=true 必须给出非 none 策略 |
| `usage_guidance` | ✓ | Article 4 强制 |
| `examples` | ✓ | ≥ 1 条；用于 contract test |

### 1.3 SemVer 与兼容性

- **Patch**：文案 / `usage_guidance` / `examples` 变更；
- **Minor**：新增可选字段（默认值不变）；
- **Major**：删除字段、改 risk、改 schema 必填项、改方法签名。

`scripts/validate_capabilities.sh` 校验：

- YAML 解析；
- 字段完整性；
- 与上一发布版本 SemVer 兼容性（major 变更必须 `version_break_ack: true` flag）；
- `input_schema` 与 Adapter RPC 协议匹配。

---

## 2. Capability Registry

### 2.1 启动加载

```rust
// crates/binder-core/src/capability/registry.rs
pub struct Registry {
    by_id: HashMap<CapabilityId, CapabilitySpec>,
}

impl Registry {
    pub fn load_from_dir(dir: &Path) -> Result<Self>;
    pub fn freeze(&mut self);   // 冻结后只读
    pub fn resolve(&self, intent_type: &str) -> Option<&CapabilitySpec>;
}
```

- daemon 启动时加载内置 `capabilities/` + 已激活的 signed overlay，然后 freeze；
- 未签名或未通过 schema / dry-run / 注入检查的 overlay 不进入 Registry；
- overlay 通过 `binderctl cap activate` 原子切换 active version，并通过 `binderctl cap rollback` 回退；
- daemon watcher 发现 overlay ledger 变更后重建并交换 Registry 快照，失败时继续使用上一快照；
- 同 ID 冲突默认 fail-closed；除非后续企业策略明确声明更高版本且风险不放宽，否则不得覆盖内置 Capability；
- 重新加载 daemon 时触发 registry 加载日志；overlay 激活与回滚分别写入 `CapabilityActivated` / `CapabilityRolledBack` 事件。

### 2.1.1 Third-party Capability SDK

第三方扩展必须从 SDK 脚手架生成完整六件套：

```bash
cargo binder new mycorp.printer.scan
cargo test
binderctl skill pack --source mycorp-printer-scan
binderctl skill sign mycorp-printer-scan-1.0.0.tar.zst --key cosign
binderctl skill verify mycorp-printer-scan-1.0.0.tar.zst
```

安全要求：

- `binder-sdk::CapabilityProvider` 只暴露 `precheck / snapshot / execute / verify / rollback` 结构化接口；
- skill pack 必须包含 `MANIFEST.json`、`capability.yaml`、`schema.json`、mock test 与 `binder-skill.json`；
- `binderctl market add` 与 `binderctl cap activate` 都必须先验证签名；
- `binderctl experience compile-skill` 只生成 `pending_review` 草稿，不自动发布、不自动激活。

### 2.2 命名空间冲突

- `id` 全局唯一；冲突 → daemon 启动失败；
- 平台前缀 + 子域确保隔离：`android.screen.click` ≠ `windows.screen.click`。

### 2.3 注册器禁止项

| 触发 | 行为 |
| :--- | :--- |
| `high_risk_purpose != none` 且 `--allow-high-risk` 未开 | 拒绝注册 |
| `risk: R4` 且无 `requires_recipient_count` 字段 | 拒绝注册 |
| `reversible: true` 且 `rollback.strategy: none` | 拒绝注册 |
| Adapter 不存在 / 方法未注册 | 拒绝注册 |
| schema 含 `additionalProperties: true` | 拒绝注册 |

---

## 3. Risk 等级模型

### 3.1 五级定义

| 等级 | 名称 | 默认行为 | 示例 |
| :- | :--- | :--- | :--- |
| **R0** | Read-only | 自动执行 | `device.info`, `system.network.status` |
| **R1** | Low | 自动执行；可逆默认 snapshot | `set_volume`, `app.launch` |
| **R2** | Medium | 需要确认（可白名单跳过） | `screen.click`, `intent.start` |
| **R3** | High | 必须显式确认 + 副作用预览 | `service.restart`, `force_stop`（敏感包） |
| **R4** | Critical / Irreversible | 双因素 + 显式输入串 + 速率限制 | 外发消息（永远不进 MVP） |

### 3.2 升级规则（叠加式）

任何一条触发都必须升级：

```
effective_risk = max(
    cap.risk,
    +1 if intent.scope_lock_violated else 0,
    +1 if irreversible_in_context else 0,
    +1 if injection_suspected else 0,
    +1 if cap.reversible == false else 0   // 不可逆动作至少 R2
)
```

升级后的 effective_risk 决定确认策略；同时审计中记录原始 risk 与升级原因。

### 3.3 R4 强制约束

R4 Capability 必须满足：

- `requires_recipient_count: true`（影响人数预估）
- `requires_preview: true`（生成预览）
- `rate_limit: { window_ms, max_count }`（速率限制）
- `confirm_phrase_template: "yes, send {count}"`（用户必须复述）
- 审计 + Article 50 披露强制 ON

---

## 4. Policy Engine

### 4.1 决策模型

```
def decide(intent, capability, ctx) -> Decision:
    # 0. Schema 校验失败已在 L1 / L2 截掉
    # 1. 时段 / 设备策略
    if ctx.time not in capability.allowed_time_windows: return Deny('time_restricted')

    # 2. RBAC
    if capability.requires_role and ctx.user_roles ∩ capability.requires_role == ∅:
        return Deny('rbac')

    # 3. high_risk_purpose
    if capability.high_risk_purpose != none and not ctx.deployment.allow_high_risk:
        return Deny('high_risk_disallowed')

    # 4. Scope Lock
    if capability.id not in ctx.session.scope_lock:
        effective_risk = bump(capability.risk)
        if not ctx.session.allow_scope_extension: return Deny('scope_lock_violated')

    # 5. Injection 嗅探
    if ctx.injection_suspected:
        effective_risk = bump(effective_risk)

    # 6. 风险路由
    match effective_risk:
        R0 -> Allow
        R1 -> Allow if cap.reversible else RequireConfirmation('low_risk_irreversible')
        R2 -> RequireConfirmation('medium_risk')
        R3 -> RequireConfirmationWithPreview('high_risk') + audit_critical
        R4 -> RequireExplicitTextConfirmation + RateLimitGate
```

### 4.2 Confirmation 流

- CLI：要求用户输入指定串（R3：`yes`；R4：`yes, send 1284`）；
- UX（Phase 3）：模态 + 副作用列表 + 撤回方式；
- 超时（默认 60 s）→ 视为拒绝；
- 24 h 内同一 (capability, args_fingerprint) 可"信任跳过"，但仅限 R2 且非外发动作。

### 4.3 Rate Limit / 全局闸门

- R3 + R4 全局 token bucket（默认 10/min, 100/h）；
- 超限 → daemon 暂停接受同类 Capability 30 s，并报警。

### 4.4 Kill Switch

- `binderctl emergency-stop` 立即停止所有进行中 Intent；
- daemon 重启前不接受新 Intent（除 audit / health）。

### 4.5 决策审计

每次 `decide` 输出：

```json
{
  "intent_id": "...",
  "capability": "android.screen.click",
  "declared_risk": "R2",
  "effective_risk": "R3",
  "bumped_by": ["scope_lock_violated"],
  "decision": "RequireConfirmationWithPreview",
  "policy_snapshot": "policy@v1.4.0"
}
```

---

## 5. Capability 六件套（每个必须自带）

| 件 | 路径 | 说明 |
| :--- | :--- | :--- |
| YAML | `capabilities/<platform>/<id>.yaml` | 主契约 |
| JSON Schema | `schemas/capabilities/<id>.schema.json`（自动生成） | 提供给 LLM Provider 做 function-calling |
| Verifier | `crates/binder-core/src/verifier/<id>.rs` | precheck + postcheck 实现 |
| Rollback | `crates/binder-core/src/rollback/<id>.rs` | snapshot / undo |
| Mock RPC | `crates/binder-host-<platform>/src/mock/<id>.rs` | 离线测试 fixture |
| 单测 + 契约测试 | `crates/binder-host-<platform>/tests/<id>.rs` | 契约 + 失败路径 |

> CI 检查：缺一即拒绝合并。

---

## 6. Policy YAML（分层声明）

### 6.1 默认 policy

```yaml
# configs/policy/default.yaml
version: 1.4.0
defaults:
  R0: allow
  R1: allow_if_reversible
  R2: require_confirmation
  R3: require_confirmation_with_preview
  R4: require_explicit_text_confirmation_and_rate_limit

rate_limits:
  R3: { window_sec: 60, max: 10 }
  R4: { window_sec: 60, max: 3 }

scope_lock:
  enabled: true
  allow_scope_extension: ask_user

time_windows:
  default: always
  high_risk:
    monday-friday: "09:00-19:00 UTC+8"

deployment:
  allow_high_risk: false        # Annex III 部署需手工开启 + 审批
```

### 6.2 部署级覆盖

```yaml
# configs/policy/enterprise-override.yaml
inherits: default
overrides:
  - capability: linux.service.restart
    risk: R3
    requires_role: [sre, oncall]
    allowed_time_windows: ["change_window"]
```

> 覆盖必须遵守"风险只升不降"：禁止把 R3 降到 R2。

---

## 7. 与 LLM Provider 的契约

### 7.1 Function Calling Schema 自动同步

- 由 Capability YAML 自动生成 OpenAI / Anthropic / Gemini 三家的 function-calling schema；
- LLM 端能调用的"函数"集合 = Registry 已加载 Capability；
- Provider 升级（schema 字段重命名）由 LLM crate 适配层屏蔽。
- MCP 暴露时保留 canonical Capability ID（如 `android.screen.click`）作为 `intent_type` 参数；Provider 暴露时按各家官方命名约束生成 `_` alias，并在执行前还原。
- OpenAI strict schema 要求所有 object `additionalProperties:false`，可选字段转为 nullable required；Anthropic tool name 禁止点号；Gemini `ANY` 模式用于强制函数调用。

### 7.2 Provider trait

```rust
trait LlmClient {
    async fn extract_intent(&self, ctx: &PromptContext) -> Result<Intent>;
}
```

支持：

- OpenAI compatible (`https://api.openai.com` / 兼容服务器);
- Anthropic Claude;
- Google Gemini;
- Ollama / llama.cpp（本地）；
- Provider 可热切换；不同 Provider 的输出经同一 Schema 校验。

### 7.3 Confidence 与拒答

- Provider 输出必须含 `confidence`；
- `confidence < 0.5` → 自动 `intent_unclear`，回退 ask user；
- 重复同一句话超 3 次仍 < 0.5 → 进入"安全无作为"模式。

---

## 8. 测试矩阵

| 类型 | 路径 | 内容 |
| :--- | :--- | :--- |
| Schema 单测 | `tests/schema/` | ≥ 100 非法 Intent → 全拒 |
| 契约测试 | `tests/contract/` | 每个 Capability example → 完整决策路径 |
| Policy 单测 | `tests/policy/` | risk 升级、scope lock、time window |
| Adapter mock | `tests/adapter/` | adapter 错误码全集 |
| 对抗集 | `tests/adversarial/` | 见 [PRD-Security.md §3.5](./PRD-Security.md) |
| Intent eval | `tests/intent_eval/` | ≥ 500 自然语言 → 期望 Intent |

---

## 9. 风险登记簿（Capability/Policy 维度）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RP-01 | Capability schema 漂移 | 中 | 中 | SemVer 校验 + CI gate |
| RP-02 | Policy 误升级 / 误降级 | 低 | 高 | "只升不降" 校验 + diff review |
| RP-03 | Confidence 阈值过高 → 用户体验差 | 中 | 中 | 灰度调阈值 + AB 测 |
| RP-04 | Function-calling schema 自动生成漂移 | 中 | 中 | 三家 Provider 各跑一组契约测试 |
| RP-05 | Capability 注册器滥用（自定义高风险） | 低 | 高 | `--allow-high-risk` flag + 审批工单 ID |
| RP-06 | Provider trait 适配层 bug | 低 | 中 | 三家 Provider 回归集；金丝雀 |
| RP-07 | scope_lock 用户感知差 | 中 | 中 | UX 提示设计 + 默认 enable |

---

## 10. 参考资料

1. JSON Schema Draft 2020-12.
2. *Capability Myths Demolished*, Miller et al.
3. NIST, *AI Agent Standards Initiative*, 2026-02-17.
4. *Breaking the Protocol* (MCP capability attestation), arXiv 2601.17549.
5. Model Context Protocol, *Tools specification*, protocol revision 2025-11-25.
6. Anthropic, *Define tools*; OpenAI, *Function calling*; Google AI / Vertex AI, *Gemini function calling*.
7. *AgentDojo* policy decision examples.
