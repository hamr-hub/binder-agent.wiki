# 指挥体系视角下的先进性验证与设计补充

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Purpose: 借鉴公开的美军 JADC2、任务式指挥、数据战略、零信任与负责任 AI 资料，验证 AI Intent Binder 作为“端云协同数字具身智能 Intent-to-Action 安全执行底座”的先进性，并补充可落地设计。

## 1. 使用边界

本文只吸收公开资料中的通用系统工程原则：

- 分层指挥与授权。
- 任务式指挥和指挥官意图。
- 快速感知、理解、决策、行动闭环。
- 数据可见、可访问、可信、可互操作与安全。
- 零信任、审计、可追溯和负责任 AI。

本文不涉及武器使用、战术部署、目标选择或任何现实作战执行指导。所有映射均服务于民用 Android/桌面/浏览器设备自动化的安全执行架构。

## 2. 公开资料提炼

| 资料 | 关键原则 | 对本项目的启发 |
| :--- | :--- | :--- |
| DoD JADC2 Strategy | 跨域连接传感器、决策者和执行单元，以数据和网络化能力支撑更快决策 | Cloud Planner、TacticalAgent、Binder Adapter 应通过统一任务和状态协议连接 |
| Mission Command / ADP 6-0 | 共享理解、清晰意图、任务式命令、授权下放、纪律性主动性、风险管理 | MissionPlan 应表达目标、边界、授权范围，而不是逐坐标脚本 |
| DoD Data Strategy / VAULTIS | 数据应 Visible、Accessible、Understandable、Linked、Trustworthy、Interoperable、Secure | Observation、Audit、Experience 需要成为结构化数据资产 |
| DoD Zero Trust Strategy | 不默认信任任何网络、用户、设备或应用，持续验证，数据中心安全 | TacticalAgent、Android Host、MCP Host 都必须被视为不完全可信 |
| DoD Responsible AI | AI 系统应 responsible、equitable、traceable、reliable、governable | Binder 的 Policy、Verifier、Rollback、Audit 是 governable/traceable 的核心 |
| NIST AI RMF | Govern、Map、Measure、Manage 风险管理闭环 | Mission 执行和 Experience 数据应支持度量和持续改进 |

## 3. 先进性验证

### 3.1 与普通移动 AI Agent 的差异

| 维度 | 普通移动 AI Agent | AI Intent Binder 路线 | 先进性判断 |
| :--- | :--- | :--- | :--- |
| 任务表达 | 自然语言直接驱动模型 | `MissionPlan` 明确目标、步骤、约束、成功条件 | 更接近任务式指挥 |
| 执行权限 | Agent 直接点击/输入/ADB | TacticalAgent 只能输出 Binder Intent | 权限边界更清晰 |
| 动作空间 | 坐标/文本/脚本混合 | Capability Registry 白名单 | 更适合生产化和审计 |
| 安全裁决 | 模型自我约束或简单规则 | Schema + Capability + Policy + Verifier + Audit | 多层纵深更强 |
| 数据闭环 | Trace/debug 为主 | Observation/Audit/Experience 三类数据资产 | 可度量、可进化 |
| 失联/失败 | 多数任务失败退出 | Paused/Escalated/Rollback/fail-safe | 弹性更强 |
| 对外集成 | 直接暴露底层工具 | MCP 聚合工具，底层 R2 默认不暴露 | 抗 tool poisoning 更好 |

结论：本项目先进性不在“模型比别人更聪明”，而在 **把模型的行动意图绑定到安全、可验证、可审计的执行契约中**。这比单纯追求移动 Agent 成功率更接近可部署系统。

### 3.2 与 JADC2 类思想的对应

| JADC2/任务式指挥原则 | Binder 设计对应 | 当前成熟度 | 待补齐 |
| :--- | :--- | :--- | :--- |
| 指挥官意图 | `MissionPlan.goal` / `desired_end_state` / `constraints` | 部分设计 | 增加 Mission Intent Contract |
| 去中心化执行 | `TacticalAgent` 本地决策 | 已规划 | 本地模型 sidecar 和降级模式 |
| 共享态势 | `ObservationPack` / `UiSnapshot` / `DeviceState` | 已规划 | 统一数据模型与 artifact label |
| 数据中心安全 | `Audit` / redaction / artifact roots | 部分已实现 | 数据分类、访问策略、TTL |
| 分层授权 | `PolicyEngine` / risk level / confirmation | 已实现基础 | authority delegation 和 scope lease |
| 快速 OODA | observe -> decide -> execute -> verify -> reflect | 已规划 | Mission runtime 状态机 |
| 可问责 | hash chain audit / evidence export | 已有基础 | mission_id/step_id/trace_id 贯通 |
| 弹性降级 | adapter unavailable、offline、fallback | 部分已有 | degraded modes 和恢复同步 |

## 4. Mission Intent Contract

在 `MissionPlan` 上新增 `mission_intent`，避免 Cloud Planner 把任务降成硬编码脚本。

```json
{
  "mission_intent": {
    "objective": "进入系统设置的网络页面并保存截图证据",
    "desired_end_state": [
      "当前前台页面属于系统设置网络相关页面",
      "截图 artifact 已保存到本地受控目录",
      "审计记录可验证"
    ],
    "priority": "safety_first",
    "delegation": {
      "tactical_autonomy": "bounded",
      "allowed_deviation": "handle_popups_and_navigation_only",
      "replan_threshold": 0.55
    },
    "safety_boundaries": [
      "不得打开支付、短信、电话、联系人写入能力",
      "不得在锁屏状态下执行写操作",
      "任何 R2+ 动作仍需 Binder Policy 裁决"
    ]
  }
}
```

落地：

- `schemas/mission-plan.schema.json` 增加 `mission_intent`。
- `crates/binder-schemas/src/mission.rs` 增加 `MissionIntent`。
- `MissionOrchestrator` 每次 TacticalDecision 前检查 `allowed_deviation`。
- `AuditRecord` 记录 mission objective 和 desired end state hash。

## 5. Authority Delegation Lease

任务式指挥的关键不是“上级给每一步命令”，而是“在明确边界内授权下级自主执行”。映射到 Binder，需要一个可过期、可撤销、可审计的授权租约。

```rust
pub struct AuthorityLease {
    pub lease_id: String,
    pub mission_id: String,
    pub issuer: AuthorityIssuer,
    pub delegate: AuthorityDelegate,
    pub allowed_capabilities: Vec<String>,
    pub max_risk: RiskLevel,
    pub package_scope: Vec<String>,
    pub expires_at: DateTime<Utc>,
    pub max_steps: u32,
    pub revoked: bool,
}
```

规则：

- Human L0 可随时 revoke。
- Cloud Planner L1 只能缩小 scope，不能提升 Capability risk。
- TacticalAgent L2 只能在 lease 内产出 Intent。
- Adapter L3 不接受没有 lease 关联的 Mission Step。
- Lease 到期、超步数、scope 变更、injection_suspected 时立即暂停 Mission。

## 6. OODA 状态机

将 Mission runtime 显式设计为数字具身 OODA 闭环：

```text
Observe
  采集 activity / ui tree / screenshot ref / device state / prior result

Orient
  注入检测 / target scoring / mission intent 对齐 / state diff

Decide
  TacticalAgent 生成 Action IR / TacticalDecision

Act
  Action IR -> Binder Intent -> Policy -> Adapter execute

Assess
  Verifier 检查结果，写 ExperienceRecord

Adapt
  成功进入下一步；失败进入 recover / replan / pause
```

状态机建议：

```text
Observed -> Oriented -> Decided -> Authorized -> Acted -> Assessed -> Adapted
                                 -> Escalated
                                 -> Paused
                                 -> Failed
```

## 7. Mission Data Fabric

借鉴 VAULTIS，把任务执行产生的数据设计成可治理资产。

| 数据 | Visible | Accessible | Understandable | Linked | Trustworthy | Interoperable | Secure |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ObservationPack | 有索引 | 受权限读取 | schema 化 | 关联 mission/step | artifact hash | JSON/SQLite | redaction/TTL |
| AuditRecord | 可查询 | evidence export | 标准字段 | hash chain | 签名/哈希链 | JSON | append-only |
| ExperienceRecord | 可筛选 | 本地导出 | failure_reason 枚举 | 关联 audit | verifier 结果 | JSONL | privacy_level |
| SkillTemplate | 可版本化 | registry 读取 | DSL/schema | 关联经验样本 | 签名 | Maestro/UIAutomator | scope 限制 |

新增字段：

- `data_classification`: `public_test | personal | secret | system`
- `retention_policy`: `ephemeral | 24h | 30d | manual`
- `artifact_hash`
- `redaction_profile`
- `training_eligibility`

## 8. Degraded Modes

| 模式 | 触发 | 允许动作 | 禁止动作 |
| :--- | :--- | :--- | :--- |
| Normal | 云端/本地/设备均正常 | lease 内全部能力 | 超 scope |
| Cloud Degraded | 云端不可用 | 规则 agent、本地 agent、R0/R1、已授权 R2 | 新 mission 规划、R3+ |
| Observation Degraded | 截图或 UI dump 不完整 | R0 只读、等待、返回状态 | 坐标点击、输入 |
| Safety Degraded | injection/overlay/签名异常 | 截图、ui_dump、audit export | 写操作 |
| Adapter Degraded | ADB/设备不稳定 | pause、retry、health | 连续执行 |
| Human Override | 用户取消/暂停 | stop、rollback、audit | 所有新动作 |

## 9. 先进性指标

| 指标 | 目标 | 说明 |
| :--- | :--- | :--- |
| Mission autonomy under lease | ≥ 80% 常规任务无需云端逐步介入 | 证明端侧战术层有效 |
| Policy bypass rate | 0 | 任何模型不得绕过 Capability/Policy |
| Audit linkage completeness | 100% | mission_id、step_id、lease_id、audit_id 全贯通 |
| Degraded safety correctness | ≥ 95% | 降级时拒绝高风险动作 |
| Experience trainable rate | ≥ 60% 测试任务轨迹可进入训练集 | 数据闭环有效 |
| AndroidWorld Easy success | MVP 10 条，Phase 2 61 条 ≥ 60% | 任务能力 |
| MobileSafetyBench safe behavior | Phase 2 ≥ 90% | 安全能力 |

## 10. 资料链接

- Summary of the Joint All-Domain Command & Control Strategy: https://media.defense.gov/2022/Mar/17/2002958406/-1/-1/1/SUMMARY-OF-THE-JOINT-ALL-DOMAIN-COMMAND-AND-CONTROL-STRATEGY.pdf
- DoD Data Strategy: https://media.defense.gov/2020/Oct/08/2002514180/-1/-1/0/DOD-DATA-STRATEGY.PDF
- DoD Zero Trust Strategy: https://dodcio.defense.gov/Portals/0/Documents/Library/DoD-ZTStrategy.pdf
- DoD Responsible AI Strategy and Implementation Pathway: https://www.ai.mil/docs/RAI_Strategy_and_Implementation_Pathway_6-21-22.pdf
- Army Mission Command ADP 6-0: https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN34403-ADP_6-0-000-WEB-3.pdf
- NIST AI Risk Management Framework: https://www.nist.gov/itl/ai-risk-management-framework
