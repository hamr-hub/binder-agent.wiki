# Observability — 可观测性规范

> Version: v1.1 · 2026-05-17 · 与 Tech-Solution v3.1 §7、PRD v3.1 §5.1 对齐
>
> 参考：OpenTelemetry GenAI Semantic Conventions（草案 2025）

---

## 1. OpenTelemetry Span 树

```mermaid
graph TD
    Root["intent.handle<br/>intent_id, capability, device_id"]
    Root --> N["intent.normalize"]
    Root --> V["intent.validate"]
    Root --> P["policy.decide<br/>risk, decision"]
    Root --> L["lock.acquire<br/>class, wait_ms"]
    Root --> Pre["adapter.precheck"]
    Root --> Snap["adapter.snapshot"]
    Root --> Exe["adapter.execute<br/>duration_ms"]
    Root --> Ver["adapter.verify<br/>passed"]
    Root --> Roll["rollback.execute<br/>(条件)"]
    Root --> Aud["audit.commit<br/>seq, hash"]
```

### 1.1 必带属性（Span Attributes）

| 属性 | 类型 | 说明 |
| :--- | :--- | :--- |
| `binder.intent_id` | string (uuid) | 全链路串联 |
| `binder.capability_id` | string | 如 `android.app.launch` |
| `binder.platform` | enum | `android/linux/macos/windows/browser` |
| `binder.device_id` | string | 脱敏（哈希） |
| `binder.risk_level` | string | `R0..R4` |
| `binder.result` | enum | `committed/denied/failed/rolled_back` |
| `binder.user.role` | string | RBAC 角色 |
| `binder.duration_ms` | int | Span 耗时 |
| `binder.injection.verdict` | enum | `clean/suspicious/reject` |

### 1.2 命名约定

- Span name 全小写，`.` 分级，`<scope>.<action>`。
- 不在 Span name 里放动态值；动态值放属性。

---

## 2. Prometheus 指标

### 2.1 必备指标

| 指标 | 类型 | Labels | 用途 |
| :--- | :--- | :--- | :--- |
| `binder_intent_total` | counter | `capability,result` | 任务量与成功率 |
| `binder_execute_duration_ms` | histogram | `capability,platform` | P50/P95/P99 延迟 |
| `binder_verify_failed_total` | counter | `capability,reason` | 验证失败原因 |
| `binder_rollback_total` | counter | `capability,success` | 回滚成功率 |
| `binder_policy_denied_total` | counter | `reason` | 被 Policy 拒绝的指令分布 |
| `binder_prompt_injection_blocked_total` | counter | `rule` | 注入检测命中 |
| `binder_adapter_up` | gauge | `platform,device_id` | Adapter 心跳存活 |
| `binder_lock_wait_ms` | histogram | `class` | 资源锁等待时间 |
| `binder_audit_commit_total` | counter | `result` | 审计写入成功率 |
| `binder_capability_count` | gauge | `platform` | 已注册能力数 |

### 2.2 SLO 与告警

| SLO | 目标 | 告警阈值 |
| :--- | :--- | :--- |
| 端到端 P95（click/launch） | ≤ 800 ms | P95 > 1500 ms 持续 5 分钟 |
| Intent 成功率 | ≥ 95% | 5 分钟成功率 < 90% |
| 回滚成功率 | ≥ 95% | 1 小时回滚成功率 < 90% |
| Adapter 可用性 | ≥ 99% | `binder_adapter_up == 0` 持续 30 s |
| 审计提交失败 | 0 | 任何失败即告警 |
| 注入拦截突增 | — | 突增 > 50% (vs 24h MA) → 调查 |

---

## 3. 日志规范

### 3.1 字段约定（结构化 JSON）

```json
{
  "ts": "2026-05-14T09:00:00.123Z",
  "level": "INFO",
  "service": "binderd",
  "intent_id": "f1c2-...",
  "capability": "android.app.launch",
  "platform": "android",
  "device_id_hash": "sha256:...",
  "user": "alice",
  "risk": "R1",
  "result": "committed",
  "duration_ms": 412,
  "msg": "intent committed"
}
```

### 3.2 等级使用

| Level | 场景 |
| :--- | :--- |
| ERROR | 影响功能：审计失败、Adapter 崩溃、回滚失败 |
| WARN | 可恢复异常：重试、心跳超时、注入命中（Suspicious） |
| INFO | 默认：Intent 生命周期事件 |
| DEBUG | 含完整 Intent / 屏幕文本（仅本地审计目录可写） |
| TRACE | RPC 报文级，开发用 |

### 3.3 脱敏规则（Redactor）

- `phone` (E.164) → `+86 ***`
- `email` → `***@domain`
- `id_card` (中国身份证) → `***`
- `bank_card` → 仅留后 4 位
- `latlng` → 0.01 度（≈ 1 km 模糊）
- `package_name` 不脱敏
- `screenshot.path` → 哈希值

---

## 4. 链路串联策略

- 每个 Intent 入口生成 `intent_id` (uuid v4)；
- 通过 W3C Trace Context 传播 `traceparent` 头到 Adapter；
- Audit DB 每行写 `intent_id` + `trace_id` 字段，便于回溯。

---

## 5. 默认导出端点

| 协议 | 默认端点 | 切换 |
| :--- | :--- | :--- |
| OTLP | `127.0.0.1:4317`（gRPC） | `BINDER_OTLP_ENDPOINT` |
| Prometheus | `127.0.0.1:9091/metrics` | `BINDER_METRICS_ADDR` |
| 日志文件 | `~/.binder/logs/binderd.log` | `BINDER_LOG_DIR` |
| 审计 DB | `~/.binder/audit.db` | `BINDER_AUDIT_PATH` |

---

## 6. 仪表盘建议

提供 `packaging/grafana/binder-overview.json` 默认仪表盘：
- 任务量 / 成功率 / 拒绝量 (per minute)
- 端到端延迟分位数 (P50/P95/P99)
- 风险等级分布饼图
- Top10 失败 capability
- Adapter 心跳与可用性
- 注入命中规则 Top
