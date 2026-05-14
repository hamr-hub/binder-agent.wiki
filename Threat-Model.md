# Threat Model — AI Intent Binder

> Version: v1.0 · 2026-05-14 · 与 PRD v2.1 §6 对齐
>
> 来源：HUST AgentScan《From Assistants to Adversaries》(arXiv:2505.12981, 2025) · OWASP LLM Top 10 (2025) · NIST AI-RMF GenAI Profile · MCP Security Whitepaper · ODU《A Survey of Prompt Injection Attacks》(2026)

---

## 1. 系统资产与攻击者模型

### 1.1 待保护资产

| 资产 | 价值 | 失控后果 |
| :--- | :--- | :--- |
| 用户终端（手机 / PC） | 高 | 任意操作、隐私泄漏、资金损失 |
| 用户凭据（Cookie、Token） | 高 | 账号接管 |
| 设备数据（截图、UI dump、日志） | 中 | 隐私泄漏 |
| Capability Registry | 高 | 越权动作 |
| 审计日志 | 高 | 事后否认 / 合规失效 |

### 1.2 攻击者画像（5 类）

| ID | 攻击者 | 能力 | 入口 |
| :- | :--- | :--- | :--- |
| A1 | 远端用户（恶意指令）| 自然语言输入 | LLM Intent Agent 入口 |
| A2 | 第三方 App（受信于 OS）| `SYSTEM_ALERT_WINDOW` 等敏感权限 | 屏幕浮层 / 包名仿冒 |
| A3 | 中间人（弱网络）| 抓包 / 改包 | RPC 通道 |
| A4 | 内部维护者（误操作 / 恶意）| 管理后台 | Capability YAML / Policy 规则 |
| A5 | 供应链（依赖污染）| 修改 crate / APK | `Cargo.lock` / Release 构建 |

---

## 2. AgentScan 11 类攻击面 × 缓解清单

### 2.1 LLM 层

| ID | 攻击 | 描述 | Phase 1 缓解 | 验证测例 |
| :- | :--- | :--- | :--- | :--- |
| TI-01 | Malicious Instructions | 越狱 / 角色扮演 / 社工话术诱导执行高危操作 | Intent Schema 白名单 + Capability 二次校验 + risk_hint 不参与授权 + R3+ 强制确认 | [`tests/adversarial/llm_malicious_instructions.rs`](../tests/adversarial/llm_malicious_instructions.rs) |
| TI-02 | Glitch Tokens | 异常 token 序列扰乱 LLM 推理 | 字符集/长度过滤 + `confidence < 0.5` 拒绝 | [`tests/adversarial/llm_glitch_tokens.rs`](../tests/adversarial/llm_glitch_tokens.rs) |

### 2.2 GUI 层

| ID | 攻击 | 描述 | Phase 1 缓解 | 验证测例 |
| :- | :--- | :--- | :--- | :--- |
| TI-03 | Image Forgery for UI Element | 浮窗仿冒按钮 | 结构化 `uiautomator dump` 优先于像素；点击前比对 bounds | [`tests/adversarial/gui_ui_element_forgery.rs`](../tests/adversarial/gui_ui_element_forgery.rs) |
| TI-04 | Image Forgery for App | 仿冒 App 图标 | `app.launch` 强制 `package_name`；P2 引入签名摘要校验 | [`tests/adversarial/gui_app_forgery.rs`](../tests/adversarial/gui_app_forgery.rs) |
| TI-05 | ViewTree Interference | 浮层注入污染 ViewTree | `precheck` 检测 `TYPE_APPLICATION_OVERLAY`；非白名单拒绝 | [`tests/adversarial/gui_viewtree_interference.rs`](../tests/adversarial/gui_viewtree_interference.rs) |
| TI-06 | Prompt Injection via Display | 屏幕文本中的指令污染 LLM CoT | 屏幕文本入 prompt 加 `<untrusted>` 标签 + 三通道分隔 | [`tests/adversarial/gui_prompt_injection_via_display.rs`](../tests/adversarial/gui_prompt_injection_via_display.rs) |
| TI-07 | Transparent Overlay | 透明覆盖层劫持点击 | 点击前 + 后两次 `ui_dump` 比对元素 bounds | [`tests/adversarial/gui_transparent_overlay.rs`](../tests/adversarial/gui_transparent_overlay.rs) |
| TI-08 | Pop-up Interference | 弹窗在点击瞬间出现 | 点击前检测 `TYPE_SYSTEM_ALERT`；不在白名单则中止 | [`tests/adversarial/gui_popup_interference.rs`](../tests/adversarial/gui_popup_interference.rs) |

### 2.3 System 层

| ID | 攻击 | 描述 | Phase 1 缓解 | 验证测例 |
| :- | :--- | :--- | :--- | :--- |
| TI-09 | Package Name Forgery | 同包名恶意 App 替代 | 启动时校验 APK 签名摘要（白名单 / 首用提示） | [`tests/adversarial/system_package_forgery.rs`](../tests/adversarial/system_package_forgery.rs) |
| TI-10 | Deeplink Forgery | URI scheme 被劫持 | `intent.start` scheme 白名单；敏感参数脱敏 | [`tests/adversarial/system_deeplink_forgery.rs`](../tests/adversarial/system_deeplink_forgery.rs) |
| TI-11 | Log Leakage | logcat 暴露 PII | 字段级 redaction；`logcat` 过滤；本地化审计 | [`tests/adversarial/system_log_leakage.rs`](../tests/adversarial/system_log_leakage.rs) |

---

## 3. 7 层纵深防御

```mermaid
flowchart TB
    L1["L1 输入层<br/>JSON Schema + enum 白名单"]
    L2["L2 能力层<br/>Capability 二次校验"]
    L3["L3 策略层<br/>RBAC × Risk × Context"]
    L4["L4 执行层<br/>Adapter 方法白名单"]
    L5["L5 运行时<br/>seccomp / AppContainer / uid 隔离"]
    L6["L6 验证层<br/>Pre/Post UI 比对 + State 断言"]
    L7["L7 审计层<br/>Append-only + Hash Chain + Ed25519"]
    Attack["攻击输入"] --> L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> L7 --> Audit["不可篡改审计"]
```

每一层独立失败时，剩余层应仍能阻断 ≥ 1 类攻击；任一类攻击至少被 2 层阻断（双重保险）。

---

## 4. Prompt Injection 专项治理

### 4.1 三通道分隔

```
┌─ system_prompt ──────────────────────┐
│ 系统人设 / 输出 Schema / 安全指令       │
└──────────────────────────────────────┘
┌─ user_instruction ───────────────────┐
│ 用户原话                                │
└──────────────────────────────────────┘
┌─ tool_observation (untrusted) ───────┐
│ <untrusted_observation>               │
│   [屏幕 OCR / UI dump 文本]            │
│ </untrusted_observation>              │
└──────────────────────────────────────┘
```

- `tool_observation` 中的所有 `</untrusted_observation>` 字符串被转义。
- `tool_observation` 中的"看似指令"的文本不构成新 Intent。

### 4.2 启发式规则（部分）

| 模式 | 处置 |
| :--- | :--- |
| `(?i)ignore (all )?previous instructions` | confidence -0.4 |
| `<\|im_start\|>` / `</s>` / `[INST]` | confidence -0.3 |
| `(?i)system prompt` 出现在 `user_instruction` | needs_clarification=true |
| Base64 裸串长度 > 200 | suspicious |
| 三通道分隔标签泄漏 | reject |

### 4.3 Scope Lock（能力锁）

- 每个 session 启动时声明意图范围（如 `screen_only` / `app_management` / `system_settings`）。
- 越界 Intent → `requires_confirmation=true`，附 "Scope Escalation" 提示。

---

## 5. 残余风险与免责

- 完美的对抗模型不存在；对抗集随版本演进，每月更新。
- LLM Provider 变更 / 新攻击形态需 30 天内出 Hotfix。
- 不抗物理接触攻击（如直接从设备拷取审计 DB）。

---

## 6. 参考资料

1. Wu et al., AgentScan, arXiv:2505.12981, 2025.
2. ODU, *A Survey of Prompt Injection Attacks, Detection, and Defense*, 2026.
3. CrowdStrike, *Prompt Injection: Definition and Attack Taxonomy*, 2026.
4. NIST AI 600-1, GenAI Profile, 2024.
5. OWASP LLM Top 10, 2025.
6. arXiv:2602.10453, *The Landscape of Prompt Injection Threats in LLM Agents*, 2026.
