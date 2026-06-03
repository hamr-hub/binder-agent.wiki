# 子 PRD · 可观测性与审计

> Version: v1.4 · 2026-06-03 · Status: **Production Hardening**
>
> 父文档：[../PRD.md](../PRD.md)
> 关联：[PRD-Security.md](./PRD-Security.md) · [PRD-Compliance.md](./PRD-Compliance.md) · [PRD-Capability-Policy.md](./PRD-Capability-Policy.md)
>
> 本文规定 metric / log / trace / audit 四类信号的产生、字段、保留策略，以及 EU AI Act Article 26 / NIST AI RMF MEASURE 子功能的 evidence 落地。

---

## 0.1 2026-06-03 最新资料校准

本轮校准使用以下权威资料：

- OpenTelemetry Semantic Conventions 1.41.1：明确 semantic attributes 覆盖 traces、metrics、logs、resources、profiles，并包含 GenAI/RPC 等领域约定。
- OpenTelemetry Rust 官方文档：Rust traces/metrics/logs 仍标记为 Beta；`opentelemetry-otlp` 0.32 支持 OTLP/gRPC 与 HTTP exporter，并遵循 `OTEL_EXPORTER_OTLP_*` 环境变量。
- Prometheus 官方 exposition / naming guidance：文本端点使用 `text/plain; version=0.0.4`、`HELP`/`TYPE` 行和 UTF-8 line format；metric 命名应有应用前缀、基础单位/类型后缀，并避免高基数 label。
- EU AI Act Regulation 2024/1689 Article 12 / Article 26：high-risk AI system 必须技术上支持生命周期事件自动记录；deployer 需要监控运行，并保留其控制范围内自动生成的日志至少 6 个月。
- NIST SP 800-92 Rev.1 initial public draft：日志管理覆盖生成、传输、存储、访问和处置，并强调支撑监管要求、事件调查和保留期管理。
- OWASP GenAI Security Project：LLM/agentic AI 应持续验证 prompt injection、excessive agency、supply-chain、sensitive information disclosure 等风险。

PRD 结论：

1. Runtime telemetry 必须默认本地、显式 opt-in 外发；否则可能违反最小化采集和部署方控制边界。
2. `binderd` 先落地 OTLP trace exporter、默认关闭的 Prometheus `/metrics` 健康指标端点，以及本地 audit hash-chain 的分页全量验真；OTLP metrics/logs exporter 与 intent 级 histogram 作为后续生产增强，不阻塞 Evidence Pack 的离线验真。
3. 所有生产验收不得只看 collector 是否收到数据，还必须保留本地 Audit Hash Chain、checkpoint 签名验真摘要和 Evidence Pack 作为监管/内审证据。

---

## 0. 设计原则

1. **Verify-then-Commit**：审计落账发生在 verifier 通过之后；失败 / 拒绝同样落账（标 `outcome` 字段）。
2. **结构化优先**：所有信号用 JSON / OTel attribute；禁止 free-form `printf`-style 日志放敏感字段。
3. **本地默认**：默认所有信号写本地；上云需要显式 `cloud_consent=true`。
4. **不可篡改**：审计哈希链 + 每日签名导出；篡改即可被离线核对发现。
5. **隐私第一**：默认 redact PII / 凭据 / 路径；DEBUG 级仅写 `audit/<date>/debug/`，不进 OTel。

---

## 1. 信号四件套

```
                    ┌────────────────────────────────────────────┐
                    │ Audit Chain (SQLite + SHA-256 链 + 签名)    │  ← 长期 / 不可改
                    ├────────────────────────────────────────────┤
                    │ Tracing (OpenTelemetry)                    │  ← 中期 / 调试
                    ├────────────────────────────────────────────┤
                    │ Metrics (Prometheus / OTLP)                │  ← 长期 / 聚合
                    ├────────────────────────────────────────────┤
                    │ Logs (结构化 JSON)                          │  ← 中期 / 故障定位
                    └────────────────────────────────────────────┘
```

### 1.1 Audit（L7 防御层）

- 引擎：SQLite（WAL 模式，bundled feature）；
- 表：`audit_records`（append-only）+ `audit_seals`（每日封章）；
- 哈希链：`H_n = SHA256(H_{n-1} \|\| canonical(record_n))`；
- 签名：按 `BINDER_AUDIT_CHECKPOINT_EVERY` 写 Ed25519 checkpoint，Evidence Pack 另做 manifest 签名；
- 备份：可选异地 S3 / OSS / 本地外置盘；
- 命令：`binderctl audit verify` / `audit export` / `audit purge --user`。

运行期验真要求：

- `binderd` 启动时必须从 `BINDER_AUDIT_SIGNING_KEY` /
  `BINDER_AUDIT_CHECKPOINT_EVERY` 初始化 checkpoint signer；
  未设置 key 时仅允许开发模式 unsigned checkpoint，生产必须配置 signing key；
- `binderctl audit verify` 和 `binderctl diagnose` 必须分页遍历全量
  audit hash chain，不能只验证最近 N 条；
- `binderctl audit verify` 和 `binderctl diagnose` 必须返回
  `checkpoint_ok` / `audit_checkpoint_verify`；未达到 checkpoint 间隔的
  新日志可标记为 `not_due`，但已生成 checkpoint 后必须重算覆盖链头并
  验证 Ed25519 签名；
- `diagnose.audit_summary` 必须包含 `latest_id`、`latest_hash`、
  `latest_timestamp`、`checkpoint_count`、`latest_checkpoint`、
  `rehash_state` 和 `chain_verify_scope`，用于 incident triage 和
  Evidence Pack 对账；
- `audit_summary.chain_ok=true` 只有在 `chain_verify_scope=full` 时才能作为
  完整链验真结论；O(1) 健康摘要只能说明 chain head hash 存在。

### 1.2 Tracing（OpenTelemetry）

每条 Intent 必经 span：

```
intent.received                         (root)
  ├─ intent.normalize
  ├─ policy.decide
  │    └─ confirmation.prompt           (R2+)
  ├─ adapter.precheck
  ├─ adapter.snapshot                   (reversible 时)
  ├─ adapter.execute
  ├─ adapter.verify
  │    ├─ ui_dump.diff
  │    └─ state.diff
  ├─ rollback.exec                      (失败时)
  └─ audit.commit
```

每个 span 必备 attribute：

- `intent.id`
- `intent.type`
- `capability.id`
- `capability.version`
- `risk.declared`
- `risk.effective`
- `outcome`（success / verify_failed / rolled_back / denied / error）

#### 1.2.1 Runtime OTLP Trace Export

`binderd` 支持默认关闭的 OTLP/gRPC trace export：

| 配置 | 行为 |
| :--- | :--- |
| 未设置 OTLP endpoint | 不创建 exporter，不连接 collector |
| `BINDER_OTLP_ENDPOINT` | Binder 自有 opt-in，优先级最高 |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` / `OTEL_EXPORTER_OTLP_ENDPOINT` | 兼容 OpenTelemetry 官方环境变量 |
| `BINDER_OTLP_TIMEOUT_MS` | 每批 export timeout，默认 5000 ms |
| `BINDER_DEPLOYMENT_ENV` / `BINDER_ENV` | 写入 resource `deployment.environment.name` |

Resource attributes：

- `service.name=binderd`
- `service.version=<Cargo package version>`
- `deployment.environment.name=<env>`

验收：

```bash
cargo test -p binderd otlp_trace_config --locked
cargo check -p binderd --all-targets --locked
```

### 1.3 Metrics（Prometheus exposition / OTLP）

`binderd` 的在线 Prometheus endpoint 是本地 opt-in：

| 配置 | 行为 |
| :--- | :--- |
| 未设置 `BINDER_METRICS_ADDR` | 不监听 `/metrics`，不暴露额外端口 |
| `BINDER_METRICS_ADDR=127.0.0.1:9091` | 启动独立 HTTP listener，`GET /metrics` 返回 Prometheus text exposition |
| 非 loopback / 云端 scrape | 必须由部署层提供网络边界、TLS/mTLS 或私有网络 |

当前 production baseline 指标仅包含低基数运行健康：

| Metric | 类型 | 标签 | 用途 |
| :--- | :--- | :--- | :--- |
| `binder_info` | gauge | version | 构建版本 |
| `binder_uptime_seconds` | gauge | — | 进程存活 |
| `binder_capability_registry_ok` | gauge | — | Registry 是否可读 |
| `binder_capability_count` | gauge | — | 能力数量 |
| `binder_audit_query_ok` | gauge | — | Audit store 是否可查 |
| `binder_audit_latest_sequence` | gauge | — | 最新审计序号 |
| `binder_mission_store_query_ok` | gauge | — | Mission store 是否可查 |
| `binder_mission_status_total` | gauge | status | Mission 状态分布 |
| `binder_adapter_probe_last_ok` | gauge | adapter | 最近探活是否成功 |
| `binder_adapter_probe_last_check_age_seconds` | gauge | adapter | 最近探活距今秒数 |
| `binder_adapter_probe_success_total` | counter | adapter | 探活成功次数 |
| `binder_adapter_probe_failure_total` | counter | adapter | 探活失败次数 |
| `binder_adapter_probe_rebuild_total` | counter | adapter | 探活触发重建次数 |

不得把 user_id、device serial/UDID、Intent ID、Mission ID、文件路径、
screenshot/UI dump 引用等动态或敏感值放入 label。

完整仪表盘目标：

| Metric | 类型 | 标签 | 用途 |
| :--- | :--- | :--- | :--- |
| `binder_intent_total` | counter | capability, platform, outcome | 健康度 |
| `binder_execute_duration_ms` | histogram | capability, platform | 性能 SLO |
| `binder_verify_failed_total` | counter | capability, reason | UI 漂移 / 注入预警 |
| `binder_rollback_total` | counter | capability, success | 回滚成功率 KPI |
| `binder_policy_denied_total` | counter | reason | 越权统计 |
| `binder_confirmation_required_total` | counter | risk_level, accepted | 用户摩擦观测 |
| `binder_prompt_injection_blocked_total` | counter | rule, source | 防御实效 |
| `binder_capability_lock_violation_total` | counter | from_scope, to_scope | scope lock 监控 |
| `binder_llm_latency_ms` | histogram | provider, model | LLM 性能 |
| `binder_llm_confidence` | histogram | provider | 输出可信度分布 |
| `binder_audit_chain_lag` | gauge | — | 哈希链与 commit 延迟（应近 0） |
| `binder_adapter_heartbeat_age_sec` | gauge | platform | 心跳新鲜度 |
| `binder_active_sessions` | gauge | — | 并发 |
| `binder_adapter_lock_wait_ms` | histogram | resource_class | 资源锁竞争 |

### 1.3.1 Capability Reliability Report（执行可靠性画像）

除低基数 Prometheus 指标外，Binder 维护一条本地 `CapabilityExecutionRecord`
JSONL 流，用于回答“某条指令在什么设备、什么环境、什么性能场景下更可靠”。
这条流不替代 Audit Hash Chain：Audit 证明单次执行事实不可篡改，Reliability
Report 面向模型裁决和工程优化，记录脱敏后的环境画像、成功率、耗时分位和重复错误。

#### 方案对比

| 方案 | 优点 | 问题 | 结论 |
| :--- | :--- | :--- | :--- |
| 只从 Audit SQLite 离线聚合 | 不新增写入路径，天然有链路完整性 | Audit 需要长期保留，字段偏合规；离线聚合不适合实时给 LLM 做裁决 | 作为追溯来源，不作为在线画像主路径 |
| Prometheus/OTel 指标直接喂给 LLM | 延迟低，适合看板 | 标签必须低基数，不能记录设备级重复错误；不适合生成可审阅报告 | 继续服务 SLO 和告警 |
| 独立 Reliability JSONL + 聚合报告 | 本地优先、可脱敏、可按 capability/device/env 聚合，便于导出给 LLM | 需要新增写入和报告接口 | **采用**，并把 Audit ID/Intent ID 作为交叉引用 |

#### 记录字段

每条执行记录至少包含：

- `record_id`、`observed_at`、`intent_id`、`intent_type`、`capability_id`、`capability_version`；
- `platform`、`device_id_hash`、`host_hash`、`device_model_hint`、`device_class`、`performance_class`；
- `runtime_env`（如 `dev-local` / `ci` / `lab-real-device`）、`adapter_version`、`os_version`、`arch`；
- `scenario`（如 `android_app` / `android_screen` / `browser` / `phantom_trade`）；
- `outcome`、`ok`、`failure_stage`、`failure_reason`、`duration_ms`、`adapter_duration_ms`、`lock_wait_ms`。

隐私边界：

- 真实设备序列号、UDID、主机名只写 SHA-256 摘要；
- Android 型号、OS 版本、ABI 可以作为设备画像写入；
- 参数和截图/UI dump 不进入 Reliability JSONL；需要追溯时通过 Audit/Experience 的受控引用查看。

#### 聚合规则

- 每个已注册 Capability 初始有效成功率为 `100%`，`attempts=0` 时标记为 `baseline`。
- 有真实执行记录后，`success_rate = successes / attempts`；只要所有设备记录均成功，成功率仍为 `100%`。
- 聚合维度包括 capability、platform、device_class、performance_class、runtime_env 和 scenario。
- 同一 `device_id_hash + capability_id + failure_reason` 连续或累计出现 2 次以上，进入 `repeated_errors`，用于提示“某设备多次报错及原因”。
- 报告给出 `avg_duration_ms`、`p95_duration_ms`、最近成功/失败时间和推荐动作：
  - 高成功率低延迟：`prefer`;
  - 失败率升高或重复错误：`avoid_or_replan`;
  - 样本不足但无失败：`baseline_ok`。

#### 报告产物与使用方式

默认运行时记录：

```bash
BINDER_RELIABILITY_LOG=.runtime/capability-reliability.jsonl cargo run -p binderd
```

公共报告导出：

```bash
cargo run -p binderctl -- reliability report \
  --output reports/capability-reliability/latest.json \
  --markdown reports/capability-reliability/latest.md
```

LLM / Tactical Agent 使用方式：

1. `chat` / Intent Agent 的系统上下文追加一段可信本地摘要，只包含 capability
   成功率、样本数、P95 和重复错误，不包含用户隐私。
2. Mission Tactical 决策的 `ObservationPack.device_state.execution_reliability`
   写入同样的摘要，端侧模型只能在 `allowed_capabilities` 内选择更稳的方案。
3. 报告只影响“同等安全边界内的优选顺序”，不能扩大 Capability、跳过 Policy、
   降低 Risk，也不能把失败率当成执行授权。

### 1.4 Logs

- 格式：JSON Lines，UTF-8；
- 字段：`ts, level, intent_id, capability, msg, attrs`；
- 默认 level：INFO；
- DEBUG 含完整 Intent 与 observation，仅写 `audit/<date>/debug/`，不上云、不入 OTel；
- 禁用 `panic!()` 写敏感字段。

---

## 2. Audit Record Schema

```json
{
  "record_id": "01H...",
  "timestamp": "2026-05-14T10:23:45.123Z",
  "intent_id": "intent_01H...",
  "session_id": "sess_01H...",
  "user_id_hash": "sha256:...",
  "device_id_hash": "sha256:...",
  "capability": "android.screen.click",
  "capability_version": "1.2.0",
  "platform": "android",
  "risk_declared": "R2",
  "risk_effective": "R2",
  "decision": "allow",
  "decision_reason": ["medium_risk_confirmed"],
  "params_redacted": { "x": 540, "y": 960 },
  "outcome": "success",
  "verify_result": { "method": "ui_state_change", "ok": true, "took_ms": 312 },
  "rollback": null,
  "duration_ms": 612,
  "llm": {
    "provider": "anthropic",
    "model": "claude-opus-4-7",
    "confidence": 0.94,
    "injection_score": 0.02
  },
  "policy_snapshot": "policy@1.4.0",
  "evidence_refs": [
    "screenshot://2026/05/14/abc123.png",
    "ui_dump://2026/05/14/abc123.xml"
  ],
  "prev_hash": "sha256:...",
  "this_hash": "sha256:..."
}
```

### 2.1 Canonicalization

- 用 [JCS (RFC 8785)](https://tools.ietf.org/html/rfc8785) 规范化，再 SHA-256；
- 不允许浮点字段（统一整数毫秒 / 字符串）；
- `prev_hash` 始终指向上一条 commit；空值 → `genesis: <daemon_install_id>`。

### 2.2 Outcome 枚举

```
success          — 成功并验证通过
verify_failed    — 执行后验证失败（不一定未发生）
rolled_back      — 已回滚到 snapshot
denied           — 被 Policy 拒绝
error            — Adapter / 系统错误
timed_out        — 超 timeout 上限
cancelled        — 用户取消
fail_safe        — 不可逆动作的 fail-safe 静态化
```

### 2.3 Redaction 规则

每个 Capability YAML 声明 `audit.redaction`；通用规则：

| 字段类型 | 默认 | 说明 |
| :--- | :--- | :--- |
| 凭据（password / token / cookie） | drop | 永不入审计 |
| 手机号 / 邮箱 / 身份证 / 银行卡 | mask | 保留前 3 + 后 2 位 |
| 地理坐标 | drop（默认）/ city（user_consent=true） | 降精度 |
| 文件路径 | hash | SHA-256 前 12 位 + 后缀 |
| 屏幕坐标 | keep | 一般非 PII |
| URL query | mask query | 保留 host + path，query 仅长度 |

---

## 3. Evidence Pack（EU AI Act Article 26 + NIST RMF MEASURE）

> 部署者需向监管 / 内审证明"系统在按设计运行"。本节给出可一键导出的 evidence 包。

```bash
binderctl evidence pack \
  --since 2026-04-01 --until 2026-05-01 \
  --include audit,traces,metrics,benchmark,policy \
  --sign --output evidence-2026-04.tar.zst
```

包内容：

```
evidence-2026-04.tar.zst
├── manifest.json                # 索引 + 签名
├── audit/
│   ├── records.jsonl            # JCS 序列化
│   ├── seal-2026-04-{01..30}.sig
│   └── chain-summary.json
├── traces/
│   └── otlp-2026-04-*.proto     # 选择性导出（默认抽样）
├── metrics/
│   ├── prometheus-snapshot.txt
│   └── slo-report.md
├── benchmark/
│   ├── androidworld-2026-04.md
│   ├── adversarial-summary.md
│   └── policy-coverage.md
├── policy/
│   ├── policy@1.4.0.yaml
│   └── capability-registry@1.4.0.snapshot.json
└── README.md                    # Article 26 mapping 表
```

### 3.1 NIST RMF 映射

| RMF Function | Evidence Pack 子目录 |
| :--- | :--- |
| GOVERN | `policy/`, `manifest.json`（签名链） |
| MAP | `policy/capability-registry`（高风险标签） |
| MEASURE | `metrics/`, `benchmark/`, `audit/chain-summary.json` |
| MANAGE | `audit/records.jsonl`（含 rollback / kill switch 事件） |

### 3.2 EU AI Act Article 26

| 义务 | Evidence |
| :--- | :--- |
| 自动生成日志 ≥ 6 个月 | `audit/records.jsonl` + retention 配置 |
| 异常事件 15 天内报告 | `audit/incident-*.json`（按 outcome=error/verify_failed 抽取） |
| 人类监督员有效 | `audit/records.jsonl` 中 confirmation 记录占比 |
| 系统按 provider 指引使用 | `manifest.json` 含 daemon 版本 + policy 版本 + 部署模式 |

---

## 4. Health & Readiness

| 端点 | 说明 |
| :--- | :--- |
| JSON-RPC `health` / `diagnose` | liveness/readiness：Adapter 心跳 + SQLite 可读写 + Capability Registry 就绪 |
| Metrics listener `GET /healthz` | 显式设置 `BINDER_METRICS_ADDR` 后的轻量 liveness |
| Metrics listener `GET /metrics` | 显式设置 `BINDER_METRICS_ADDR` 后的 Prometheus exposition |
| `GET /version` | daemon + capability registry 版本 + git commit |

`ready` 失败原因列表（必须明示）：

- `adapter_unhealthy(<platform>)`
- `audit_db_locked`
- `policy_load_failed`
- `tamper_detected`

---

## 5. Tracing Privacy & Sampling

- 当前 runtime exporter 不在进程内做概率采样；它导出 `tracing-subscriber` 过滤后进入的 span。生产采样应先在本地 OpenTelemetry Collector 做 tail sampling。
- 强制保留：`outcome ∈ {error, denied, rolled_back, verify_failed}` 的 trace 不应在 collector 侧采样丢弃；
- DEBUG 级 span 含 raw observation；只在本地 OTel collector，不上云；
- OTel exporter 走 OTLP/gRPC；跨主机或云端 collector 必须由部署层提供 TLS/mTLS 或私有网络边界；
- Provider 端可关闭；未配置 endpoint 时 `binderd` 不外发 telemetry。

---

## 6. SLO

| SLO | 目标 | 测量窗口 |
| :--- | :--- | :--- |
| Intent E2E P95（R0/R1 本地） | ≤ 3 s | 7 天滚动 |
| Android click/launch P95 | ≤ 800 ms | 7 天 |
| Browser open-url P95（warm） | ≤ 1.5 s | 7 天 |
| Audit commit lag | ≤ 50 ms (P99) | 24 h |
| Adapter 心跳新鲜度 | ≤ 15 s | 实时 |
| Policy decision latency | ≤ 10 ms (P95) | 24 h |
| Capability schema validation | ≤ 20 ms (P95) | 24 h |
| 系统可用率 | ≥ 99.5%（dev） / ≥ 99.9%（企业） | 30 天 |

> SLO 突破 5 分钟 → 触发 alert（PagerDuty / OnCall webhook）。

---

## 7. Dashboard 模板

随 release 提供 Grafana / SigNoz JSON：

| Dashboard | 关键 panel |
| :--- | :--- |
| **Overview** | Intent 量、成功率、风险等级分布、活跃 session |
| **Performance** | E2E latency 分位、Adapter 各 step 时延 |
| **Security** | injection blocked、policy denied、tamper events |
| **Capability** | 每 capability 的 calls / verify_failed / rollback |
| **LLM** | confidence 分布、provider 延迟、injection score |
| **Compliance** | confirmation 接受率、audit chain 完整性、retention violations |

---

## 8. Tamper Detection 与响应

`binderctl audit verify` 离线核对：

```
$ binderctl audit verify --since 2026-04-01
✓ 142,318 records, hash chain intact
✓ 30 daily seals verified
✓ no gap in record_id sequence
```

任何不通过：

- daemon 进入 `tamper_detected` 状态；
- 拒绝新 Intent；
- 自动生成事件 → 报警 → 人工恢复（仅可在受控介质上 fork hash chain，标记 `audit_chain_forked`）。

---

## 9. 数据 retention 策略

| 数据 | 默认 retention | EU Art.26 最低 | 可配置范围 |
| :--- | :--- | :--- | :--- |
| Audit records | 永久（可归档） | ≥ 6 个月 | 6 个月 ~ 永久 |
| Audit seals (daily sig) | 永久 | ≥ 6 个月 | 6 个月 ~ 永久 |
| Screenshots / dumps | 24 h | n/a | 1 h ~ 7 天 |
| HAR / browser traces | 7 天 | n/a | 1 ~ 30 天 |
| OTel traces | 7 天 | n/a | 1 ~ 30 天 |
| Metrics | 30 天（local） | n/a | 7 ~ 90 天 |
| LLM raw prompt | 7 天 | n/a | 0 ~ 30 天 |
| Debug logs | 24 h | n/a | 1 ~ 7 天 |

---

## 10. 风险登记簿（可观测性维度）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RO-01 | 审计 SQLite 损坏 | 低 | 高 | WAL + 异地副本 + 启动 self-check |
| RO-02 | 哈希链断裂误报 | 低 | 中 | record_id sequence + 双重校验 |
| RO-03 | OTel 上云数据外泄 | 中 | 高 | 本地默认 + redaction in-process + Provider 端 mTLS |
| RO-04 | 大流量下 audit 写入瓶颈 | 中 | 中 | 异步 batch commit + WAL；commit lag SLO |
| RO-05 | Provider 私钥泄漏 | 低 | 极高 | 私钥仅 OS keychain；轮换 90 天；旧记录用旧钥验签 |
| RO-06 | 截图归档泄漏隐私 | 中 | 高 | AES-256-GCM + 24h TTL + 默认本地 |
| RO-07 | Tamper detection 阻塞业务 | 中 | 高 | 受控 fork 流程；事件优先告警 |
| RO-08 | Metrics 指标爆炸（high cardinality） | 中 | 中 | label 白名单；动态 user_id_hash 聚合 |

---

## 11. 参考资料

1. RFC 8785, *JSON Canonicalization Scheme (JCS)*.
2. OpenTelemetry Specification（traces / metrics / logs）.
3. Prometheus Exposition Formats / Metric and Label Naming.
4. NIST AI RMF 1.0 + GenAI Profile NIST AI 600-1.
5. EU AI Act Article 26（deployer 义务）.
6. Microsoft Agent Governance Toolkit · NIST AI RMF Alignment.
7. Anthropic Computer Use System Card §3.x （审计 / 行为可观察性）.
8. SigStore / Cosign 签名规范.
