# Android App 知识库系统 PRD（Knowledge Builder）

## 1. 文档目标与当前状态

本 PRD 确定 `binder-agent` Android 应用知识库能力的交付边界、执行流程、验收标准与审计要求，目标是把现有应用画像能力扩展为可复用、课程化、可审计的“应用知识沉淀”能力。

- 版本：v1.1
- 状态：执行中
- 覆盖范围：Android App 证据采集、结构化产物、CLI + Skill 执行链、真机验收
- 先行目标：先落地可验证、可回放的一次性知识建库能力；再逐步引入更高级的结构化课程/流程映射。

## 2. 背景与问题定义

现有能力已支持单步应用操作与文档化，但还缺少统一的知识库入口与可复现的产物标准：

- `android.app.launch`、`android.screen.ui_dump`、`android.screen.pull_screenshot`、`android.app.signature_digest` 等能力已有；
- 但产物散落、命名不一致，缺乏统一目录约定和机器可读索引；
- LLM/Skill 与 CLI 之间缺少一个低风险、可自动化的默认入口；
- 真机验收缺少 `package_name + 可追溯 plan + audit 回放` 的完整闭环。

## 3. 外部知识借鉴：`codebase-to-course`

本功能参考 `zarazhangrui/codebase-to-course` 的教学化实践方法，借鉴以下可落地原则：

- **先从行为到机制再到结构（Show → Map）**：从真实可见行为（启动、首屏、回执）导向代码路径和模块关系映射。
- **课程化结构（4~6 模块）**：以“先验行为”组织知识片段，优先让产物能被阅读者快速理解并用于下一步指令决策，而非堆叠文本。
- **“一屏一意”与高可视占比**：每个页面尽量使用 3-6 个条目，文本 ≤3 句，至少 50% 为结构化证据（流程、截图、表格、状态图）。
- **交互化理解闭环**：内置检查点（疑问/验证点）、术语提示位、问题清单，使知识不是静态说明，而是可用于后续任务复盘。
- **不做复杂堆叠**：先做高价值、可验证的精简知识树（身份 + 屏幕快照 + 主流程），减少无效冗余。

## 4. 需求边界

### 4.1 In Scope

1. `knowledge build` CLI 命令：按包名构建一次性知识库。
2. 统一输出目录：`reports/knowledge-base/<package>/<run_id>/` 与 `docs/app-knowledge/<package>/`。
3. 机器可读运行清单：`knowledge-plan.json`，含 run_id、步骤、成功状态、输出路径、告警。
4. 基础文档输出：`index.md`（摘要）与 `identity.md`（身份摘要）。
5. 真机验收闭环：`binderd`、`adapter`、`audit verify` 验证链。

### 4.2 Out of Scope（暂不做）

- 自动化高风险动作（文本输入、连贯点击流程、跨 app 导航、设置变更）；
- 自动代码级语义映射到源文件（当前阶段仅输出“证据+证据元数据”）。

## 5. 功能性需求（Functional Requirements）

#### FR-01

新增 `binderctl knowledge build` 命令，支持参数：
- `--package-name <package>`：必填，目标 Android 包名；
- `--confirm`：显式确认参数。对策略可能要求确认的步骤自动注入 `user_confirmation`；
- `--output-dir <path>`：可选；
- `--include-signature`：可选；
- `--include-screenshot`：可选；
- `--json`：可选，返回 JSON 计划。

#### FR-02

能力执行顺序固定为：`android.app.launch` → （可选）`android.app.signature_digest` → `android.screen.ui_dump` → （可选）`android.screen.pull_screenshot`。

#### FR-03

每次构建创建 `run_id`，输出包含至少：
- `reports/knowledge-base/<package>/<run_id>/knowledge-plan.json`
- `reports/knowledge-base/<package>/<run_id>/index.md`
- `reports/knowledge-base/<package>/<run_id>/01-identity/identity.md`
- `reports/knowledge-base/<package>/<run_id>/02-screens/ui_dump.json`
- `docs/app-knowledge/<package>/index.md`

#### FR-04

`knowledge-plan.json` 字段包含：
- `run_id`, `package_name`, `status`, `steps`
- `signature` 步骤 `ok/skipped/path/output`
- `ui_dump` 步骤 `ok/path/duration_ms`
- `screenshot` 步骤 `ok/skipped/path`
- `warning`（可选）
- `output_dir`

#### FR-05

支持与 skill 协同：`binder-android-app-profiler` 在知识沉淀模式下优先触发同一知识建库链。

#### FR-06

支持经验到 Skill 草稿的离线复用：`binderctl experience compile-skill --since 7d --top-success 5` 从 `experience.db` 或 JSONL fallback 聚合成功样本，输出 `skill-draft/v1` 待审核草稿、证据引用、风险标记与二次脱敏结果。

### 5.2 非功能需求

- 安全：所有动作仅走 binder Capability，不允许直接 adb / shell / JS / raw 脚本；
- 可追溯：每次 `run` 有结构化 plan、文件引用、可见状态；
- 可脱敏：原始敏感内容不直接写入主文档；docs 侧聚焦索引与描述；
- 可重复：同包名可重复构建，不覆盖已有历史，依赖 `run_id` 区分。
- 可审查：经验复用只能生成 `pending_review` 草稿，不允许自动发布、自动安装或绕过 Capability/Policy。

## 6. 架构与数据流

```text
binderctl knowledge build
  ↓
BinderCore（Schema / Policy / Verifier / Audit）
  ↓
Android Host Capability 链：
  launch -> signature_digest -> ui_dump -> pull_screenshot
  ↓
Artifact Builder（JSON + Markdown）
  ↓
reports/knowledge-base + docs/app-knowledge
```

关键约束：若任何步骤失败，不终止前置 evidence 的保存能力；但 `status` 应置为 `partial` 并返回告警。

## 7. 课程化输出准则（映射自 codebase-to-course）

在 `knowledge-plan` 与 `index.md` 中预留以下课程化要素：

1. **模块边界**
   - 模块 01：App 身份与版本基线（identity）
   - 模块 02：首屏/关键屏证据（screens）
2. **学习链路**
   - 行为目标 → 页面状态 → 风险提示 → 下一步动作
3. **复用门槛**
- 产物必须支持：
  - 非技术用户快速读懂（少术语、首屏摘要）
  - 技术用户可复用（路径、时间戳、步骤日志）

## 8. 约束与对抗边界（与项目核心约束一致）

- 仅调用以下 Capability：`android.app.launch`、`android.app.signature_digest`、`android.screen.ui_dump`、`android.screen.pull_screenshot`；
- 中低风险动作仍需通过 Policy 决策，需确认时必须通过 `--confirm`；
- 审计链路可回放；
- 输出目录遵循仓储规则：证据在 `reports/`，人读索引在 `docs/app-knowledge/`。

## 9. 接口与文件清单

### 9.1 CLI

```bash
cargo run -p binderctl -- knowledge build \
  --package-name <package_name> \
  --output-dir reports/knowledge-base/<package>/<run_id> \
  --include-signature \
  --include-screenshot \
  --confirm \
  --json
```

### 9.2 Skill

`binder-android-app-profiler` 新增知识沉淀分支继续复用 `android.app.launch`、`android.screen.ui_dump`、`android.screen.pull_screenshot`，并将最终输出落到 `knowledge build` 标准产物目录。

### 9.3 产物（V1）

- `index.md`：运行摘要、步骤表、告警
- `knowledge-plan.json`：机器可读的结构化 run 结果
- `01-identity/identity.md`：包名/签名/版本（存在则记录）
- `01-identity/identity.json`：签名能力原始返回
- `02-screens/ui_dump.json`：UI 结构化证据
- `02-screens/home.png`（可选）：截图

## 10. 风险、重试与恢复

| 风险 | 处理 |
| --- | --- |
| 策略触发 `confirmation_required` | 按失败信息返回 `warning`，建议使用 `--confirm` 重试 |
| ui_dump 失败 | 标记 `status=partial`，保留已生成步骤并返回 `warning` |
| 截图失败 | 与 ui_dump 分离；不阻断 identity 与 plan 产出 |
| 包名错误 | 快速失败并提示需先确认 `list_installed` 范围 |

## 11. 验收标准

### 11.1 开发阶段

- [ ] `cargo run -p binderctl -- knowledge build --package-name ... --json` 可执行；
- [ ] 未通过 policy 时失败原因明确（capability/risk/id）；
- [ ] 通过 `--confirm` 时可覆盖明确策略 gate（仅在明确确认范围内）；
- [ ] `knowledge-plan.json` 可直接用于下一步 audit 与经验回放；
- [ ] `index.md` 包含 run_id / step / duration / warning 三类字段；
- [ ] `docs/app-knowledge/<package>/index.md` 可读。

### 11.2 真机验收（SuaNovela）

1. 设备与服务准备（按 AGENTS 规范）：

```bash
adb devices
BINDER_ADB_PATH=/path/to/adb BINDER_ANDROID_DEVICE_ID=<serial> RUST_LOG=binder_host_android=info cargo run -p binder-host-android
```

另起终端：

```bash
BINDER_ADB_PATH=/path/to/adb BINDER_ANDROID_DEVICE_ID=<serial> \
  BINDER_BIND_ADDR=127.0.0.1:5010 cargo run -p binderd
```

2. 基线检查：

```bash
cargo run -p binderctl -- health
cargo run -p binderctl -- adapter status
cargo run -p binderctl -- capabilities list | rg "android.app.launch|android.app.signature_digest|android.screen.ui_dump|android.screen.pull_screenshot"
```

3. 定位应用包名：

```bash
cargo run -p binderctl -- intent '{"intent_id":"list-installed","intent_type":"android.app.list_installed","target":{"platform":"android","device_id":"local"},"parameters":{"scope":"third_party","include_package_names":true,"include_uids":false},"risk_hint":"read_only","confidence":1}'
```

4. 构建知识库（必须带确认）：

```bash
cargo run -p binderctl -- knowledge build \
  --package-name <SuaNovela 真实包名> \
  --include-signature \
  --include-screenshot \
  --confirm \
  --output-dir reports/knowledge-base/<package>/$(date +%s) \
  --json
```

5. 验收检查项：

- `knowledge-plan.json` 解析成功，`status` 为 `completed` 或 `partial`；
- `02-screens/ui_dump.json` 存在且非空；
- `02-screens/home.png` 存在（若 `--include-screenshot`）；
- `docs/app-knowledge/<package>/index.md` 已写入且可读；
- `audit verify` 不出现新异常（无未闭合校验错误）。

## 12. 任务清单（v1）

| ID | 任务 | 完成标准 | 状态 |
| --- | --- | --- | --- |
| KB-01 | PRD 完善：增加外部知识借鉴、课程化输出准则与真机 runbook | 文档支持直接执行 | 已完成 |
| KB-02 | binderctl 入口与 `--confirm` 流程稳定可用 | 命令可执行 | 已完成（含 host screenshot 路径修复与真实运行验证） |
| KB-03 | Skill `binder-android-app-profiler` 对齐知识沉淀模式 | 能调用知识链并遵循确认策略 | 已完成 |
| KB-04 | SuaNovela 真机验收（产物 + audit） | 完成并生成验收记录 | 已完成（基于当前设备发现包名） |

注：本轮真机验收使用 `package_name = com.phoenix.read`（按当前设备安装清单与应用识别结果）；如需严格绑定原始 `SuaNovela` 官方包名，请补充对应设备/版本再执行一次 `knowledge build` 以形成最终一致记录。

## 13. 参考与外部知识来源

- `https://github.com/zarazhangrui/codebase-to-course`
- `docs/Skills.md`
- `skills/binder-android-app-profiler/`
- `docs/prd/PRD-Security.md`、`docs/PRD.md`
