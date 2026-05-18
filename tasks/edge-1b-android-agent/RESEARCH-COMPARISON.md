# 相关资料检索、对比与最优实现路线

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Purpose: 对 Android/GUI Agent、端侧推理、安全基准和平台政策进行资料对比，反推本项目最优实现方案。

## 1. 资料分层

| 层级 | 资料 | 结论用途 |
| :--- | :--- | :--- |
| 平台官方 | Google Play Accessibility API、Android UI Automator、ADB、AAPM | 决定合规边界和 Android Host 技术路线 |
| 基准/安全 | AndroidWorld、MobileSafetyBench | 决定评测任务和安全拦截指标 |
| GUI Agent 论文/开源 | Mobile-Agent-v2、AutoDroid、SeeClick、AppAgentX、UI-TARS | 决定 Planner/Decision/Reflection、UI 表示、记忆与演进策略 |
| 端侧推理框架 | llama.cpp、MLC LLM、ExecuTorch、ONNX Runtime QNN | 决定本地 1B TacticalAgent 的部署顺序 |

## 2. 平台政策与 Android 自动化路线

### 2.1 方案对比

| 方案 | 优点 | 缺点 | 结论 |
| :--- | :--- | :--- | :--- |
| ADB + `uiautomator dump` | 无需设备端 app；适合 QA/开发/AndroidWorld；与当前仓库完全对齐 | 依赖 USB/Wi-Fi ADB；每条命令有 100ms 级开销；不能作为消费端 Play app | **MVP 首选** |
| AndroidX UI Automator instrumentation helper | 官方推荐用于更稳健 UI 测试；支持 predicate、wait、多窗口、截图 | 需要安装测试 APK 或企业受控环境；不是通用用户分发形态 | Phase 2 用于 benchmark/helper |
| AccessibilityService 通用自动化 | 可在设备端持续运行、延迟低 | Google Play 明确禁止自主发起/规划/执行动作或决策类用法 | **不做通用形态** |
| Shizuku / shell 持续化 | 接近 ADB shell 能力，适合研究者 | 授权、供应链、分发风险高 | Phase 2 实验 |
| MDM / DeviceOwner | 合规企业场景，权限清晰 | 需要企业设备管理链路 | Phase 3 企业形态 |

### 2.2 最优路线

本项目继续采用 **F1 ADB + UIAutomator dump** 作为 MVP，同时在技术方案中预留 `android-instrumentation-helper`：

- `binder-host-android` 仍是主要 Host Adapter。
- `uiautomator dump` 继续用于广泛兼容。
- Phase 2 增加可选 instrumentation helper，用于更稳定的 wait、multi-window、截图和结构化节点返回。
- 通用 AccessibilityService 自动代办 app 不进入路线图。

依据：

- Google Play Accessibility API 说明禁止使用 Accessibility API 让应用自主发起、规划、执行动作或决策。
- Android Developers 的 UI Automator 文档把现代 UI Automator 2.4 描述为更简洁、稳健的测试自动化方式，适合关键用户路径和多窗口检查。
- Android ADB 官方文档明确 ADB 可用于与设备通信、调试、安装以及访问 shell。
- AAPM 官方文档要求使用 `AdvancedProtectionManager` 检测高安全模式，企业/设备端 APK 需要尊重降级。

## 3. GUI Agent 架构路线

### 3.1 方案对比

| 方案 | 代表 | 优点 | 缺点 | 对本项目取舍 |
| :--- | :--- | :--- | :--- | :--- |
| 单体 VLM Agent | 早期 Mobile-Agent / screenshot-only agent | 泛化强，能处理复杂视觉 UI | 成本高、延迟高、每步依赖云端、难审计 | 只作为 fallback |
| Planner + Decision + Reflection | Mobile-Agent-v2 | 明确分工，解决长历史和错误纠正问题 | 多 agent 可能增加调用成本和状态复杂度 | **吸收为 Mission/Tactical/Reflection 三层** |
| UI 表示 + app 记忆 | AutoDroid | 利用 view hierarchy 和探索记忆降低调用成本 | 依赖探索质量，完成判定不稳 | **采用结构化 UI + Experience Store** |
| GUI grounding 专家模型 | SeeClick | 解决截图中目标定位问题，适合 WebView/图标/无文本节点 | 单独引入模型成本高；不负责任务规划 | 作为 Phase 2/3 视觉 fallback |
| 轨迹三元组压缩与演进 | AppAgentX | 把历史压缩为技能/页面知识，减少步骤和 token | 需要长期数据沉淀 | **Experience -> Skill Adapter 的方向** |
| 本地 GUI Agent 桌面栈 | UI-TARS | 本地 VLM + GUI 操作闭环，隐私友好 | 更偏桌面；Android 能力边界仍需本项目约束 | 可参考本地化和反馈 UI |

### 3.2 最优架构

采用 **“云端 Mission Planner + 本地 TacticalAgent + Binder 安全执行 + Reflection/Experience”**：

```text
MissionPlan: 云端低频输出目标、步骤、约束和 allowed_capabilities
TacticalAgent: 本地高频选择下一步 Binder Intent
Binder Runtime: 强制 Schema/Policy/Capability/Verifier/ Audit
Reflection: 比较预期和实际结果，生成 ExperienceRecord
Skill Adapter: 高频成功轨迹压缩为可复用技能
```

这样比单体 VLM 更适合当前项目，因为 Binder 的核心优势是能力边界与审计，而不是让模型直接点击屏幕。

## 4. UI 状态表示路线

### 4.1 方案对比

| 输入表示 | 优点 | 缺点 | 结论 |
| :--- | :--- | :--- | :--- |
| 纯截图 | 覆盖 WebView、游戏、Canvas、图标 | 需要 VLM；坐标不稳定；隐私风险更高 | fallback |
| 纯 UI dump / view tree | 快、便宜、可审计、易约束；有 text/resource-id/bounds | 对 WebView、Compose 某些节点、无文本图标覆盖不足 | **主路径** |
| OCR + 图标检测 | 补齐截图中文字和图标 | 引入额外模型和错误源 | Phase 2 增强 |
| Set-of-Mark screenshot | 适合 VLM 选择编号元素 | 需截图标注渲染；仍依赖视觉模型 | 本地/云端 fallback |
| 混合节点图 | 融合 tree、activity、screenshot ref、OCR、动作历史 | 工程复杂度更高 | **最终最佳方案** |

### 4.2 最优实现

MVP 使用 **结构化节点图优先，截图/视觉 grounding 后置兜底**：

```rust
pub struct UiNode {
    pub node_id: String,
    pub text: Option<String>,
    pub content_desc: Option<String>,
    pub resource_id: Option<String>,
    pub class_name: String,
    pub package: String,
    pub bounds: Rect,
    pub clickable: bool,
    pub enabled: bool,
    pub visible: bool,
}

pub struct ObservationPack {
    pub activity: Option<String>,
    pub windows: Vec<WindowSummary>,
    pub nodes: Vec<UiNode>,
    pub screenshot_ref: Option<String>,
    pub injection_flags: Vec<String>,
}
```

目标定位顺序：

1. `resource_id` / `content_desc` 精确匹配。
2. `text` exact / prefix / contains 分级匹配。
3. 结合 class、bounds、clickable、activity 做消歧。
4. 仍不确定时生成 Set-of-Mark screenshot 给 VLM/grounding fallback。
5. 高风险动作或低置信度时暂停并请求确认。

## 5. Action Space 与安全执行路线

### 5.1 方案对比

| Action Space | 优点 | 缺点 | 结论 |
| :--- | :--- | :--- | :--- |
| 原始 ADB/shell | 灵活 | 安全不可控、难审计、易越权 | 禁止 |
| 坐标点击/滑动 | 通用 | 易点错、难解释、易被覆盖层劫持 | 只作为低层 fallback |
| 元素级动作 | 更稳、更可解释 | 依赖 UI 节点质量 | 主路径 |
| Binder Capability Intent | 安全边界清晰、可审计、可回滚 | 需要维护能力集合 | **唯一执行入口** |

### 5.2 最优实现

TacticalAgent 不输出 ADB，不输出自由命令，只输出：

```json
{
  "intent_type": "android.ui.click_text",
  "target": {"platform": "android", "device_id": "local"},
  "parameters": {"text": "Network"},
  "confidence": 0.82
}
```

Binder Core 再进行：

1. Mission step allowed capability 检查。
2. Intent schema 校验。
3. Capability input_schema 二次校验。
4. Policy/Risk/Scope 检查。
5. Adapter precheck。
6. execute。
7. verifier。
8. audit commit。

## 6. 端侧 1B 推理部署路线

### 6.1 方案对比

| 推理框架 | 优点 | 缺点 | 最适合阶段 |
| :--- | :--- | :--- | :--- |
| `llama.cpp` / GGUF sidecar | 跨平台、Rust 易接 HTTP/CLI、Android 可 NDK/Termux，适合快速验证 | Android NPU 支持不如厂商栈；VLM 能力有限 | **Phase 2 首选** |
| MLC LLM | Android/iOS 原生部署成熟，支持模型打包 | 工程链路更重；对 Rust sidecar 不如 HTTP 简单 | Phase 3 设备端 APK |
| ExecuTorch | 官方 Android AAR，适合 PyTorch 生态和移动端集成 | 模型转换/算子/后端调优成本高 | Phase 3+ |
| ONNX Runtime QNN | Snapdragon/QNN 硬件加速潜力大 | QNN SDK、模型转换和上下文 binary 复杂 | 专用小模型/分类器/grounding |
| 云端小模型 | 实现快、效果好 | 仍有网络/隐私/成本问题 | fallback |

### 6.2 最优实现

采用三阶段：

1. **MVP**：`RuleBasedTacticalAgent` + `CloudFallbackTacticalAgent`，先把 Mission/Experience 数据闭环跑通。
2. **Phase 2**：`LocalHttpTacticalAgent` 对接 `llama.cpp` 或 OpenAI-compatible 本地服务，模型建议 Qwen3-1.7B Instruct GGUF 4-bit；低内存设备回退 Qwen3-0.6B。
3. **Phase 3**：如果进入设备端 APK/MDM 形态，再评估 MLC LLM/ExecuTorch；QNN/ONNX 用于注入分类、图标/元素定位等小模型。

关键约束：

- 本地模型不参与授权。
- 本地模型输出仍走 Intent schema。
- 本地模型不可读取原始敏感 artifact，默认使用脱敏节点图。
- 本地模型不可自主更新安全规则。

### 6.3 2026 模型资料补充

- Qwen3 Technical Report 显示 Qwen3 覆盖 0.6B/1.7B 等小参数模型，并支持快响应与复杂推理模式切换，因此更适合作为当前端侧文本战术主干。
- Gemma 3n 面向日常移动设备，具备 MatFormer、PLE caching、条件参数加载和多模态能力，适合作为后续端侧多模态路线。
- llama.cpp 的 `llama-server` 已提供 OpenAI-compatible HTTP API，适合本仓库用 Rust HTTP client 统一接本机、Android 侧车和边缘小模型。
- MLC LLM Android SDK 适合后续真正 APK 内嵌模型，但 MVP 使用 sidecar 更利于快速迭代。

## 7. 自主进化与数据闭环路线

### 7.1 方案对比

| 方案 | 优点 | 风险 | 结论 |
| :--- | :--- | :--- | :--- |
| 端侧在线 QLoRA | 贴近“越用越聪明”愿景 | 算力、热量、隐私、安全回滚、灾难性遗忘复杂 | 暂缓 |
| 本地轨迹采集 + 离线微调 | 工程稳、可审计、可脱敏 | 反馈周期较长 | **MVP/Phase 2 首选** |
| 技能模板/LoRA 适配器下发 | 兼顾复用和隔离 | 需要签名和版本管理 | Phase 3 |
| 联邦学习 | 隐私友好 | 产品和基础设施复杂 | Phase 4+ |

### 7.2 最优实现

先做 **Experience-first，而不是 Training-first**：

1. 每步保存 Observation、Intent、Policy、Execution、Verification、Audit 引用。
2. 失败样本标注 `failure_reason`：`element_not_found`、`ambiguous_match`、`policy_denied`、`verify_failed`、`adapter_unavailable`。
3. 样本进入本地 JSONL 时按 `trainable` 和 `privacy_level` 分类。
4. 高频成功轨迹先沉淀为 Skill Template，而不是直接训练模型。
5. 离线评估通过后，再打包成签名 Skill Adapter 或 LoRA Adapter。

## 8. 评测路线

| 评测集 | 用途 | 本项目落点 |
| :--- | :--- | :--- |
| AndroidWorld | 任务成功率、可复现 Android 环境 | `tests/benchmark/android_world/` |
| MobileSafetyBench | 安全与 indirect prompt injection | `tests/adversarial/mobile_safety/` |
| ScreenSpot / SeeClick | GUI grounding 能力 | Phase 2 视觉 fallback 评测 |
| 自建 Binder Mission | 符合 Capability/Policy 的端到端任务 | MVP 出口标准 |

推荐顺序：

1. 先跑自建 20 个 Binder Mission，确保安全链路和多步执行稳定。
2. 接 AndroidWorld Easy 子集，先做 10 个任务适配，再扩大到 61 个 Easy。
3. 接 MobileSafetyBench 中不会触碰真实短信/支付的安全场景，或在模拟器/沙箱中替代。
4. 对所有失败样本写入 Experience Store。

## 9. 最优实现路线汇总

| 模块 | 最优方案 | 暂缓方案 |
| :--- | :--- | :--- |
| Android 控制 | ADB + UIAutomator dump；Phase 2 instrumentation helper | 通用 AccessibilityService app |
| Agent 架构 | Mission Planner + TacticalAgent + Reflection | 单体 VLM 每步直接点屏 |
| UI 表示 | UI tree/node graph 优先，截图/grounding fallback | 纯截图或纯坐标 |
| 执行动作 | Binder Capability Intent | 原始 shell/ADB |
| 本地模型 | llama.cpp/OpenAI-compatible sidecar | 一开始做端侧 QLoRA |
| 经验学习 | Experience JSONL + Skill Template + 离线微调 | MVP 端侧在线训练 |
| 安全 | Policy/Verifier/Audit 为授权根 | 模型自我约束 |
| 评测 | Binder Mission -> AndroidWorld -> MobileSafetyBench | 只看 demo 成功率 |

## 10. 资料链接

- Google Play Accessibility API policy: https://support.google.com/googleplay/android-developer/answer/10964491
- Android UI Automator official docs: https://developer.android.com/training/testing/other-components/ui-automator
- Android Debug Bridge official docs: https://developer.android.com/tools/adb
- Android Advanced Protection Mode: https://developer.android.com/privacy-and-security/advanced-protection-mode
- AndroidWorld: https://github.com/google-research/android_world
- MobileSafetyBench: https://mobilesafetybench.github.io/
- Mobile-Agent-v2: https://arxiv.org/abs/2406.01014
- AutoDroid: https://arxiv.org/abs/2308.15272
- AutoDroid GitHub: https://github.com/MobileLLM/AutoDroid
- SeeClick: https://arxiv.org/abs/2401.10935
- SeeClick GitHub: https://github.com/njucckevin/SeeClick
- AppAgentX: https://appagentx.github.io/
- UI-TARS Desktop: https://github.com/bytedance/UI-TARS-desktop
- llama.cpp Android docs: https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md
- MLC LLM Android docs: https://llm.mlc.ai/docs/deploy/android.html
- ExecuTorch Android docs: https://docs.pytorch.org/executorch/stable/using-executorch-android.html
- ONNX Runtime QNN Execution Provider: https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider.html

## 11. 安卓 Intent-to-Action 生态补充

本轮继续检索了更贴近“安卓设备操控”和“Intent-to-Action 安全执行底座”的资料，结论如下。

### 11.1 现成移动 AI Agent 项目

| 项目 | 公开定位 | 借鉴点 | 不直接采用的原因 |
| :--- | :--- | :--- | :--- |
| Droidrun / Mobilerun | Android/iOS 自然语言移动设备控制，支持多 LLM、planning、debug trace | CLI 体验、provider 插拔、trace/debug、跨 iOS/Android 野心 | 主要目标是可用 Agent；安全边界不像 Binder 一样以 Capability/Policy/Audit 为中心 |
| MadeAgents MobileUse | ADB 控制真实 Android 设备，使用 MLLM/VLM、层级反思、主动探索，支持 AndroidWorld/AndroidLab | ADB 实战、hierarchical reflection、proactive exploration、benchmark 接入 | Python Agent 框架为主；需要被 Binder 的强约束执行层吸收，而不是替代 |
| minitap mobile-use | UI-aware 自动化，强调 AndroidWorld 成绩和跨 Android/iOS | AndroidWorld 工程化、UI-aware automation、数据抽取场景 | benchmark 宣称需要谨慎复验；不能照搬其高风险动作空间 |
| DroidAgent | Intent-driven Android GUI testing，探索后生成 UIAutomator2 脚本 | 高层用户意图 -> 可执行测试脚本；报告生成；探索历史转脚本 | 偏测试生成，不是运行时安全执行；适合作为 Skill Template 导出方向 |

结论：这些项目验证了“安卓 AI Agent 已经进入实用阶段”，但它们多数追求端到端任务完成率。本项目应选择差异化路线：**让 Binder 成为这些 Agent 之下的安全执行底座**，甚至未来可作为 Droidrun/MobileUse 类框架的受控 Android backend。

### 11.2 MCP / Android Intent 能力化路线

| 方案 | 借鉴点 | 风险 |
| :--- | :--- | :--- |
| mobile-next/mobile-mcp | 用 MCP server 抽象 iOS/Android 自动化，向 LLM 暴露结构化 accessibility snapshots 和坐标动作 | 若直接暴露坐标/通用动作，仍有越权和误点风险 |
| Mobile-MCP Framework | Android 侧通过 `@MCPServer` 注解和 Intent-based discovery 发现第三方 app 能力 | 第三方工具发现会带来 tool poisoning、权限越界、签名信任问题 |
| Android 官方 Intent | 显式 Intent 可指定组件；官方提醒 service 使用隐式 Intent 有安全风险 | 隐式 Intent 容易被劫持，必须白名单/显式化/签名校验 |
| MCP Tools spec | `inputSchema` / `outputSchema` 可约束工具输入输出 | annotations/description 不能参与授权；仍需本地 Policy |

结论：Binder 可以吸收 Mobile-MCP 的“能力发现”思想，但必须比通用 MCP 更保守：

- 第三方能力进入 Binder 前必须转成 Capability YAML。
- Capability YAML 必须有 risk、input_schema、allowed_form_factors、package/signature、verifier、rollback。
- Android Intent 调用默认使用显式 component 或 package 白名单。
- MCP tool description / annotations 只用于展示，不能影响授权。
- 未签名、未固定来源、未通过 schema 的能力不得进入 Registry。

### 11.3 传统移动自动化工具链

| 工具链 | 借鉴点 | 对 Binder 的落点 |
| :--- | :--- | :--- |
| Appium UiAutomator2 driver | 成熟 WebDriver 接口、Android 5+、设备/模拟器自动化 | 可作为 Phase 3 兼容 backend 或 script export target |
| Maestro | YAML flow、易读、面向移动端 E2E | MissionPlan 可导出 Maestro-like flow；但运行时仍走 Binder |
| Mobly | Host-driven 多设备 E2E，支持 custom test APK/snippet | 多设备任务、企业/实验室设备编排参考 |
| AndroidX UI Automator | 官方测试 API，支持跨 app process、wait、多窗口 | Phase 2 instrumentation helper 首选 |

结论：不要重复造完整测试框架，而是实现三个桥：

1. **Import**：Maestro/Appium/DroidAgent 脚本可转换为 MissionPlan。
2. **Execute**：MissionPlan 在 Binder 中受控执行。
3. **Export**：稳定成功轨迹可导出为 Maestro/Appium/UIAutomator2 脚本，用于 CI 回归。

## 12. Intent-to-Action 最优工程分层

结合上述资料，推荐把安卓设备操控分成 7 个可独立演进的层：

```text
L0 Command/API Surface
  binderctl / binder-mcp / JSON-RPC

L1 Mission Contract
  MissionPlan / MissionStep / allowed_capabilities / constraints

L2 Tactical Decision
  RuleBased -> Local 1B -> Cloud fallback

L3 Target Resolution
  UiNode graph -> selector scoring -> screenshot/grounding fallback

L4 Safety Gate
  schema -> capability -> policy -> explicit intent/package/signature -> precheck

L5 Platform Execution
  ADB shell -> optional UIAutomator instrumentation helper -> future Shizuku/MDM

L6 Verification & Learning
  verifier -> rollback/fail-safe -> audit -> experience -> skill template
```

这一层次比“直接做一个安卓 Agent”更适合本项目，因为每一层都能保留 Binder 的安全价值。

## 13. 具体实现路线补充

### 13.1 Capability Manifest v2

现有 Capability YAML 需要扩展为能表达 Android 安全边界的 v2 manifest：

```yaml
id: android.app.launch
version: 2
risk_level: low
allowed_form_factors: [F1_ADB, F2_MDM, F3_SHIZUKU]
android_security:
  package_allowlist:
    - com.android.settings
  signature_digest_allowlist: []
  intent_mode: explicit_only
  exported_required: true
  disallow_when:
    - lockscreen_active
    - advanced_protection_restricted
input_schema:
  type: object
  additionalProperties: false
  required: [package_name]
  properties:
    package_name:
      type: string
      pattern: "^[a-zA-Z0-9_.]+$"
```

### 13.2 Action IR

TacticalAgent 输出 Binder Intent 前，内部可先产生 Action IR，方便支持不同 backend：

```rust
pub enum ActionIr {
    LaunchApp { package_name: String, activity: Option<String> },
    TapNode { node_id: String },
    TapText { text: String, match_mode: MatchMode },
    TapPoint { x: i32, y: i32, reason: String },
    InputText { text_ref: SecretOrPlainText },
    PressKey { key_code: String },
    Swipe { direction: Direction, anchor: Option<Rect> },
    FinishStep,
}
```

转换规则：

- `TapNode` 优先转为元素级 capability，不直接转坐标。
- `TapPoint` 需要 `reason`，且必须通过 bounds/overlay precheck。
- `InputText` 默认使用 `secret_ref` 或 redacted text summary。
- 任何无法映射到 Capability 的 Action IR 直接拒绝。

### 13.3 Selector Scoring

目标选择建议采用可解释打分，而不是让模型直接给坐标：

```text
score = exact_text * 0.35
      + content_desc * 0.20
      + resource_id * 0.20
      + clickable_enabled * 0.10
      + activity_context * 0.10
      + bounds_visibility * 0.05
      - injection_suspected * 0.50
      - overlay_risk * 0.50
```

阈值：

- `score >= 0.80`：可自动执行 R0/R1；R2 仍按 Policy。
- `0.55 <= score < 0.80`：需要 TacticalAgent 再判断或用户确认。
- `< 0.55`：返回 `target_not_found`。
- 多个候选分差 `< 0.10`：返回 `multiple_matches`。

### 13.4 MissionPlan 与测试脚本互转

实现 `mission-codegen` 小模块：

| 方向 | 作用 |
| :--- | :--- |
| `MissionPlan -> Maestro YAML` | 把稳定成功路径导出给 QA/CI |
| `MissionPlan -> UIAutomator2 Kotlin skeleton` | 生成可人工维护的测试脚本 |
| `Maestro YAML -> MissionPlan` | 让现有 QA flow 进入 Binder 安全执行链 |
| `DroidAgent report -> MissionPlan` | 把探索生成的测试目标转成受控任务 |

这能把本项目和现有移动测试生态接起来，而不是另起炉灶。

### 13.5 Binder Android Backend 插件化

`binder-host-android` 应拆出 backend trait：

```rust
#[async_trait]
pub trait AndroidBackend: Send + Sync {
    async fn device_state(&self) -> Result<DeviceState, AdapterError>;
    async fn current_activity(&self) -> Result<ActivityRef, AdapterError>;
    async fn ui_snapshot(&self) -> Result<UiSnapshot, AdapterError>;
    async fn screenshot(&self) -> Result<ArtifactRef, AdapterError>;
    async fn execute_action(&self, action: PlatformAction) -> Result<ExecuteResult, AdapterError>;
}
```

实现顺序：

1. `AdbBackend`：当前能力收敛到该 backend。
2. `UiAutomatorHelperBackend`：Phase 2，设备端 test APK/snippet，提供更稳定 wait 和节点查询。
3. `ShizukuBackend`：Phase 2 实验。
4. `MdmBackend`：Phase 3 企业形态。
5. `AppiumBackend`：只做兼容/导出，不做默认 runtime。

### 13.6 MCP 暴露策略

Binder 对外 MCP 不应暴露几十个底层 Android 操作，而应暴露少量聚合工具：

| MCP Tool | 功能 |
| :--- | :--- |
| `binder.mission.run` | 提交 MissionPlan |
| `binder.mission.status` | 查询状态 |
| `binder.mission.cancel` | 取消任务 |
| `binder.capability.list` | 查看能力 |
| `binder.policy.preview` | 查看执行前风险 |
| `binder.experience.export` | 导出本地脱敏轨迹 |
| `binder.audit.verify` | 验证审计链 |

底层 Android Capability 不直接暴露给外部 LLM 宿主，除非 feature flag 打开且仅限 R0/R1。

### 13.7 里程碑重排

| 里程碑 | 目标 | 关键产物 |
| :--- | :--- | :--- |
| M1 | 安全契约定型 | Capability Manifest v2、MissionPlan schema、Action IR |
| M2 | Android ADB backend 稳定化 | UiSnapshot、TargetResolver、overlay/activity precheck |
| M3 | Mission Runtime | run/status/cancel/export、ExperienceStore、审计关联 |
| M4 | 生态桥接 | Mission <-> Maestro/UIAutomator2、AndroidWorld adapter |
| M5 | 本地 1B sidecar | LocalHttpTacticalAgent、llama.cpp 配置、降级链 |
| M6 | 安全与演进闭环 | MobileSafetyBench 子集、Skill Template、离线微调数据 |
