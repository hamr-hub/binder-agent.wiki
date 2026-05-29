# Edge Closed-Loop Evidence — Design Spec

> Version: v1.0 · Date: 2026-05-29 · Status: Draft for User Review
> Owner: AI Intent Binder
> Sub-project: A (of 5-track master plan)
> Related: `docs/prd/PRD-OPT.md`, `docs/prd/PRD-Observability-Audit.md`, `docs/Roadmap.md` Phase 2

---

## 0. 文档目的与五子项目语境

用户希望本仓库朝以下五个方向同时演进：

| 子项目 | 一句话 | 状态 |
| --- | --- | --- |
| **A** Edge Closed-Loop Evidence | 端侧 Mission/Session 闭环 + benchmark + Evidence Pack | **本 spec** |
| B Cross-Platform Adapter MVP | Linux/macOS/Windows/Browser/iOS 各 5 caps 真正落地 | 待 spec |
| C AI Tool Host Integration | MCP / 宿主 manifest / MCP-ITP 防御 | 待 spec |
| D Capability/Skill SDK | 外部开发者贡献 + 签名 + 评审 + 回滚 | 待 spec |
| E Phantom Vertical Deepening | 同花顺/富途/东方财富三端 + 风控看板 | 待 spec |

五者顺序为 `A → (B || C) → D → E`，A 是其他四个的基础。本 spec 仅覆盖 A，且 A 完成后不破坏其他子项目的接入点。

## 1. 范围与出口

### 1.1 一句话定位

把现有"已能跑通"的端侧 Mission/Session 执行链，升级为
**断点可恢复 · 实时可观测 · 外部可基准 · 合规可证明**
的端侧闭环证据系统。

### 1.2 出口产物（4 个出口必须同时达成）

| 出口 | 关键交付 | 落点 |
| --- | --- | --- |
| **O1 持久化** | `mission.db` / `cloud_edge.db`(扩) / `experience.db` / `audit.db`(扩) 四库；binderd 重启后状态从 SQLite 恢复；retention 后台 GC | `crates/binder-core/src/{execution/mission,cloud_edge,experience}/storage.rs` 等 |
| **O2 仪表盘** | `binderctl session report --live` + `mission report --json`；Web Console 新增 3 个 panel：latency / fallback / degraded | `bin/binderctl/src/main.rs`, `web/src/views/` |
| **O3 AndroidWorld bench** | `binderctl bench android-world --subset easy30` 一键跑，输出 success/fail/latency/categorized error | `tools/benchmark/android_world/` + Rust harness |
| **O4 Evidence Pack v2** | `binderctl evidence pack --out <dir>`，含 Article 50 banner、RMF MAP/MEASURE/MANAGE、audit verify、reliability、bench、签名 | `crates/binder-core/src/compliance/evidence.rs` |

### 1.3 不在范围（明确拒绝）

- ❌ 不动 Capability 命名、Policy Engine 决策逻辑、Verifier 算法。
- ❌ 不引入新平台 adapter（B 子项目处理）。
- ❌ 不引入分布式存储 / 多租户（Phase 4）。
- ❌ 不修改端侧模型训练流程（D 子项目）。
- ❌ 不做 Phantom 业务能力（E 子项目）。
- ❌ 不上传任何数据到云（Evidence Pack 默认本地落盘）。

### 1.4 与现有文档关系

- 直接继承 `docs/prd/PRD-OPT.md` Phase 2 §6.2 全部 4 项。
- 直接继承 `docs/prd/PRD-Observability-Audit.md` Evidence Pack 模板。
- 直接对齐 `docs/Roadmap.md` Phase 2 出口。

---

## 2. 用户故事与 KPI

### 2.1 用户故事

| ID | Persona | 用户故事 | 验收视角 |
| --- | --- | --- | --- |
| A-US1 | Android QA | 我跑了一个 50 步 Mission，第 30 步 binderd 崩溃；我希望重启后从第 30 步恢复 | `mission resume <id>` 从 RolledBack 之后的 next-step；前 29 步不重复；audit chain 保持 |
| A-US2 | SRE / 运维 | 我希望在 Grafana 或 Web Console 实时看到 active mission 的 latency 分位、fallback 率、degraded mode、cache hit | Web Console `/missions/live` 与 Grafana 均订阅 `session report --live --json`；刷新延迟 ≤ 2s |
| A-US3 | 端侧模型研究者 | 我希望按"成功率最低的 3 个 capability"导出 Experience 用于训练 | `experience export --top-failing 3 --since 7d` 输出脱敏 JSONL + fallback reason + retention class |
| A-US4 | Agent 平台开发者 | 我跑了一个 24h 才超时的 Mission，需要完整 OODA trace | `mission timeline <id> --format mermaid` 渲染 OODA；trace 与 audit chain 互引；retention 期内可重放 |
| A-US5 | 合规官 | 我要证明"过去 30 天没有未授权动作 / 所有 R2+ 都有人工确认 / Article 50 banner 已展示" | `evidence pack --period 30d` 含 Article 50 log、policy denial、confirmation token 链、签名校验 |
| A-US6 | 学术评估者 | 我希望跑 AndroidWorld Easy30，比较与公开 baseline 的差异 | `binderctl bench android-world --subset easy30 --device <serial>` 输出每 task success/fail/timeout/policy_denied + P50/P95 |
| A-US7 | 安全研究员 | 我希望在 Mission 跑过程中注入 prompt-injection / overlay 攻击，验证降级是否生效 | bench harness 支持 `--inject ghostei|aeia|hgida`；report 含拦截率；audit 含 `injection_detected` |
| A-US8 | 端侧用户（隐私优先） | 我希望知道 binderd 留存的本地数据有多少、能否选择性删除某 mission 的所有痕迹 | `binderctl data inventory` 列每库行数 + 字节数；`data delete --mission <id>` 物理删除 + audit `data_deletion` |

### 2.2 与主 PRD §4 对齐

| 主 PRD §4 验收项 | 本子项目对应 |
| --- | --- |
| 每个 Intent 落审计 100% | A-US1（断点恢复时不破坏链）+ A-US5 |
| 回滚成功率 ≥ 95% | A-US1（恢复语义是 RolledBack→resume） |
| Capability 可靠性画像 | A-US3 |
| Article 50 banner | A-US5 |
| Audit retention ≥ 6 月可配 | A-US3 + A-US8 |

### 2.3 KPI（A 出口标准）

| KPI | 目标 |
| --- | --- |
| Mission resume 正确率 | ≥ 99%（断电/崩溃/SIGKILL 三场景各 100 次） |
| `session report --live` 端到端延迟 | ≤ 2s（tty 与 Web Console 一致） |
| AndroidWorld Easy30 成功率 | ≥ 60% 真机；mock ≥ 80% |
| `evidence pack` 体积 | ≤ 50MB / 30 天；签名校验 100% 通过 |
| 持久化引入的 P95 延迟退化 | ≤ 5% |
| `data inventory` / `data delete` 完成时间 | ≤ 5s / mission |

---

## 3. 总体架构

### 3.1 架构图

```
                    ┌─────────────────────────────────────────────────┐
                    │   binderctl (CLI)                                │
                    │   ├─ session report --live   [新]                 │
                    │   ├─ mission resume <id>     [新]                 │
                    │   ├─ data inventory|delete   [新]                 │
                    │   ├─ bench android-world     [新]                 │
                    │   └─ evidence pack v2        [扩]                 │
                    └─────────────┬───────────────────────────────────┘
                                  │ JSON-RPC + SSE
                    ┌─────────────▼───────────────────────────────────┐
                    │   binderd  (Binder Core)                         │
                    │                                                  │
                    │   ┌────────────────┐  ┌──────────────────────┐  │
                    │   │ Execution FSM  │──│ PersistenceManager   │  │  ← 新 trait
                    │   │ (existing)     │  │  (write-through)     │  │
                    │   └────────┬───────┘  └─┬─────┬────┬─────┬──┘  │
                    │            │           MisDB SesDB ExpDB AudDB  │
                    │   ┌────────▼──────┐    (rusqlite + WAL)         │
                    │   │ Mission        │                            │
                    │   │ ResumeEngine   │  [新]                       │
                    │   └────────────────┘                            │
                    │                                                  │
                    │   ┌──────────────────────────────────────────┐  │
                    │   │ TelemetryHub  [新]                        │  │
                    │   │   in-mem ring(60s) + SQLite(7d) + SSE     │  │
                    │   └──────────────────────────────────────────┘  │
                    │                                                  │
                    │   ┌──────────────────────────────────────────┐  │
                    │   │ ComplianceCollector  [新]                 │  │
                    │   │  Article50 / RMF MAP-MEASURE / signing    │  │
                    │   └──────────────────────────────────────────┘  │
                    └──────────────────────────────────────────────────┘

                          ┌─────────────────────────────────┐
                          │ tools/benchmark/android_world/  │  ← 新
                          │  Python runner + Rust harness    │
                          └─────────────────────────────────┘

                          ┌─────────────────────────────────┐
                          │ web/ Observability Console       │  ← 扩
                          │  + LiveMissions / Latency /      │
                          │    DegradedMode / RiskFlags      │
                          └─────────────────────────────────┘
```

### 3.2 关键设计决策

| ID | 决策 | 选择 | 理由 |
| --- | --- | --- | --- |
| D1 | SQLite 几个分库 | 4 个：`audit.db`(已) / `mission.db` / `cloud_edge.db`(已) / `experience.db` | 隔离 IO 抖动；retention/备份策略不同 |
| D2 | telemetry 实时分发协议 | SSE（HTTP `/v1/stream/{topic}`） | 单向长连；浏览器/Grafana/CLI 通用；不需要 WS 双向开销 |
| D3 | 持久化时机 | mission/audit **write-through**；experience/telemetry **batch flush**（每 100 条或 500ms） | 主路径强一致；非主路径低开销 |
| D4 | resume 语义 | 从 last RolledBack/Failed/Paused 之后 next step 重启；不重做已 Committed | 与 verify-then-commit + hash chain 兼容 |
| D5 | AndroidWorld 接入 | 官方 Python harness 调 `binderctl`；Rust 只提供 task list/run/result 三 RPC | 解耦官方版本；evidence 含 fixture 哈希 |
| D6 | Evidence Pack 格式 | `evidence-<period>.tar.zst` + 顶层 `manifest.json` + Ed25519 签名 | 与现有审计风格一致；机读可读 |
| D7 | 持久化降级 | SQLite 不可写 → in-memory + 警告 + audit `degraded_persistence` | 不让磁盘问题挂掉 daemon；降级也留痕 |

### 3.3 数据流（断点恢复场景）

```
T0  Mission "买入 600000 草稿" 启动
T1  Step1 launch app           → Committed → mission.db UPDATE
T2  Step2 observe              → Committed → mission.db UPDATE
T3  Step3 click 买入            → Executing → mission.db UPDATE
T4  binderd 进程 SIGKILL
─── 重启 ───
T5  binderd 启动
T6  ResumeEngine 扫描 mission.db: WHERE status IN (executing, prechecked, snapshotted, ...)
T7  对每个 inflight step:
    if has snapshot → rollback → mark RolledBack
    else            → mark Failed
T8  audit.db 写 'binder_recovery' 事件（含 prev_hash 引用）
T9  返回 client: mission_status="rolled_back", resumable=true, next_step=3
T10 client `mission resume <id>` → 从 step3 重新开始
```

### 3.4 与现有代码的对接点

| 已有模块 | 改造方式 |
| --- | --- |
| `audit/logger.rs`（rusqlite） | 已持久化，**仅扩展** 事件类型 |
| `cloud_edge.rs`（rusqlite） | 已持久化，**扩展** retention GC + `step_telemetry` 表 |
| `execution/mission.rs`（内存 HashMap） | **新增** `MissionStore` trait + `SqliteMissionStore` |
| `experience.rs`（内存 + JSONL） | **新增** `SqliteExperienceStore`，保留 JSONL 作为 view |
| `reliability.rs`（JSONL） | 不变；evidence pack 时只读拷贝 |
| `bin/binderd/src/main.rs` | 启动序：open 4 db → 注入 stores → FSM 启动 → ResumeEngine 扫描 → SSE server |

---

## 4. 数据模型与 Schema

### 4.1 `mission.db`（新建）

```sql
CREATE TABLE mission (
    mission_id        TEXT PRIMARY KEY,
    plan_id           TEXT NOT NULL,
    user_id           TEXT NOT NULL,
    mode              TEXT NOT NULL,
    status            TEXT NOT NULL,
    authority_lease   TEXT NOT NULL,
    created_at        INTEGER NOT NULL,
    updated_at        INTEGER NOT NULL,
    finished_at       INTEGER,
    resumable         INTEGER NOT NULL DEFAULT 0,
    last_audit_seq    INTEGER,
    plan_json         TEXT NOT NULL
);
CREATE INDEX idx_mission_status ON mission(status, updated_at);

CREATE TABLE mission_step (
    mission_id        TEXT NOT NULL,
    step_index        INTEGER NOT NULL,
    capability_id     TEXT NOT NULL,
    status            TEXT NOT NULL,
    snapshot_id       TEXT,
    intent_id         TEXT,
    audit_seq         INTEGER,
    decision_route    TEXT,
    started_at        INTEGER,
    finished_at       INTEGER,
    error_code        TEXT,
    PRIMARY KEY (mission_id, step_index),
    FOREIGN KEY (mission_id) REFERENCES mission(mission_id)
);

CREATE TABLE mission_ooda (
    mission_id   TEXT NOT NULL,
    step_index   INTEGER NOT NULL,
    phase        TEXT NOT NULL,
    timestamp    INTEGER NOT NULL,
    duration_ms  INTEGER,
    payload_ref  TEXT
);
CREATE INDEX idx_ooda_mission ON mission_ooda(mission_id, step_index, timestamp);
```

### 4.2 `experience.db`（新建）

```sql
CREATE TABLE experience (
    record_id         TEXT PRIMARY KEY,
    mission_id        TEXT,
    step_index        INTEGER,
    capability_id     TEXT NOT NULL,
    platform          TEXT NOT NULL,
    device_class      TEXT NOT NULL,
    result            TEXT NOT NULL,
    fallback_reason   TEXT,
    classification    TEXT NOT NULL,
    retention_days    INTEGER NOT NULL,
    training_eligible INTEGER NOT NULL DEFAULT 0,
    cache_status      TEXT,
    latency_ms_json   TEXT,
    artifact_hash     TEXT,
    created_at        INTEGER NOT NULL,
    expires_at        INTEGER NOT NULL,
    redacted_payload  TEXT
);
CREATE INDEX idx_exp_cap_result ON experience(capability_id, result, created_at);
CREATE INDEX idx_exp_expiry ON experience(expires_at);
```

### 4.3 `audit.db`（扩展）

新增 `result` 枚举值，全部写已有 `audit_entry` 表的 `extra_json`：

| 值 | 触发点 |
| --- | --- |
| `BinderRecovery` | ResumeEngine |
| `DataDeletion` | `data delete` |
| `DegradedPersistence` | 启动时 SQLite 不可写 |
| `Article50Banner` | CLI/MCP 首次会话 |
| `EvidencePackExport` | `evidence pack` |
| `BenchmarkRun` | `bench android-world` |

若 `extra_json` 列不存在 → `ALTER TABLE ADD COLUMN extra_json TEXT`。

### 4.4 `cloud_edge.db`（扩展）

```sql
CREATE TABLE IF NOT EXISTS step_telemetry (
    telemetry_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     TEXT NOT NULL,
    mission_id     TEXT,
    step_index     INTEGER,
    capability_id  TEXT,
    decision_route TEXT,
    fallback_reason TEXT,
    observe_ms     INTEGER, decide_ms INTEGER, policy_ms INTEGER,
    adapter_ms     INTEGER, verify_ms INTEGER, total_ms INTEGER,
    cache_status   TEXT,
    risk_flags     TEXT,
    degraded_mode  TEXT,
    created_at     INTEGER NOT NULL
);
CREATE INDEX idx_telemetry_session ON step_telemetry(session_id, created_at);
CREATE INDEX idx_telemetry_cap ON step_telemetry(capability_id, created_at);
```

### 4.5 SSE 协议

`GET /v1/stream/sessions` 返回 SSE 流：

```
event: session.step
data: {"session_id":"...","mission_id":"...","step":3,"capability":"android.ui.click_text",
       "decision_route":"rule_fast","total_ms":287,"cache_status":"hit"}

event: session.degraded
data: {"session_id":"...","mode":"observation_only","reason":"low_battery"}

event: session.injection
data: {"session_id":"...","detector":"ghostei","action":"escalated"}
```

订阅参数：`?session=<id>` `?mission=<id>` `?since=<unix_ms>` `?topic=step,degraded,injection`

新增 RPC：

- `session.subscribe` → SSE URL
- `mission.resume(mission_id)` → `{resumed, next_step, reason}`
- `data.inventory()` → 每库 `{rows, bytes}`
- `data.delete({mission_id | session_id | older_than})` → `{deleted_rows, audit_seq}`

### 4.6 Evidence Pack v2 目录约定

```
evidence-2026-05-01-to-2026-05-31.tar.zst
├── manifest.json                          # 总索引 + 哈希 + 签名引用
├── article50/
│   ├── banner-log.jsonl
│   └── disclosure-statement.md
├── rmf/
│   ├── map.json
│   ├── measure.json
│   └── manage.json
├── audit/
│   ├── chain-export.jsonl
│   ├── chain-verify.txt
│   └── daily-signatures/
├── reliability/
│   └── capability-reliability.json
├── benchmark/
│   ├── android-world-easy30.json
│   └── adversarial-summary.json
├── data-rights/
│   ├── deletion-log.jsonl
│   └── inventory-snapshot.json
└── signatures/
    └── manifest.json.sig
```

### 4.7 新增 JSON Schema

| Schema | 路径 |
| --- | --- |
| Step telemetry envelope | `schemas/step-telemetry.schema.json` |
| SSE event envelope | `schemas/sse-event.schema.json` |
| Evidence pack manifest | `schemas/evidence-pack-manifest.schema.json` |
| Mission resume response | `schemas/mission-resume.schema.json` |
| Data inventory response | `schemas/data-inventory.schema.json` |

所有 schema 通过 `binder-schemas` crate 暴露 Rust 类型。

---

## 5. 状态机、并发、错误处理

### 5.1 Mission 级状态机（A 新增于 15 态 FSM 之外）

```
Pending → Running ⇄ Paused
                  ↘ Resumable    → (mission.resume) → Running
                  ↘ NotResumable
       → Committed / RolledBack / Failed  (终态 → evidence pack / data delete 可见)
```

### 5.2 启动恢复算法

```rust
fn on_startup_recover(mission_db, audit_db) {
    let inflight = mission_db.query(
        "SELECT mission_id, step_index FROM mission_step
         WHERE status IN ('locked','prechecked','snapshotted','executing',
                          'executed','verifying','rolling_back')"
    );
    for (mid, sidx) in inflight {
        let step = mission_db.get_step(mid, sidx);
        let action = match (step.status, step.snapshot_id.is_some()) {
            (_, true)            => rollback_via_adapter(step),
            (Verified, false)    => commit_only(step),
            _                    => mark_failed(step, "recovery_no_snapshot"),
        };
        audit_db.append(Event::BinderRecovery {
            mission_id: mid, step_index: sidx,
            action, prev_audit_seq: step.audit_seq,
        });
    }
}
```

### 5.3 Resume 边界规则

| 情况 | 允许 resume? | 原因 |
| --- | --- | --- |
| 普通 R0/R1 mission RolledBack | ✅ | 安全副作用已清 |
| R2 mission，confirmation token 已消费 | ⚠️ 需新 token | 旧 token 不能复用 |
| R3+ mission | ❌ | 必须人工重新提交（防幽灵执行） |
| AuthorityLease 已过期 | ❌ | 返回 `lease_expired` |
| 跨 binderd 版本（schema 升级） | ❌ | 返回 `schema_drift` |

### 5.4 并发与锁

| 资源 | 锁策略 |
| --- | --- |
| `mission.db` 写 | rusqlite WAL + 单写者 Mutex |
| `experience.db` 批写 | 后台 task 100 条/500ms flush；`BEGIN IMMEDIATE` |
| `cloud_edge.db` step_telemetry | 同 experience |
| `audit.db` | 串行 append（保 hash chain）；resume 期间独占 |
| TelemetryHub 内存 ring | `parking_lot::RwLock` |
| SSE 订阅者 | tokio broadcast 64 槽；满则丢老 + 标 `lagged` |

关键约束：
- ResumeEngine 必须在 RPC server 开始接客户端请求**之前**完成。
- evidence pack 期间对 4 库 `BEGIN IMMEDIATE`，保读快照一致。
- `data delete` 是大事务，单独串行化。

### 5.5 性能预算

| 操作 | 预算 | 验证 |
| --- | --- | --- |
| FSM 状态变更 → mission.db 写 | P95 ≤ 5ms | criterion bench + WAL fsync 计时 |
| SSE 事件 produce→deliver | P95 ≤ 100ms 本机, ≤ 500ms 远端 | mock 订阅者集成测试 |
| Mission resume scan | ≤ 200ms (100 inflight) | startup 计时 |
| `evidence pack` (30 天) | ≤ 60s | 合成数据集成测试 |
| AndroidWorld Easy30 单 task | ≤ 90s | bench 自带 timeout |
| 持久化引入主路径 P95 退化 | ≤ 5% | 与内存版 baseline 对比 |

### 5.6 错误降级

| 故障 | 降级行为 | 用户可见 |
| --- | --- | --- |
| `mission.db` 启动不可写 | 切 in-memory + audit `degraded_persistence` | `binderctl health` 显示 `persistence: degraded` |
| `experience.db` 写失败 | 丢当前 batch + `experience_dropped_total` | evidence pack 标注 |
| `step_telemetry` 落后 > 5000 条 | 丢老 + 标 `telemetry_lagged` | Web Console banner |
| Resume 时 adapter 不可用 | 等 60s heartbeat；超时标 Failed | `mission.resume` 返回 `adapter_unavailable` |
| Evidence pack 签名 key 缺失 | 拒绝生成 | 不出未签名包 |
| AndroidWorld harness 超时 | 杀 subprocess + task `harness_timeout` | bench 报告计数 |
| SSE 客户端断连 | broadcast 通道丢弃 | 重连用 `?since=` 补 |

### 5.7 兼容性 & 迁移

| 项 | 方案 |
| --- | --- |
| 老 binderd 数据 | `ALTER TABLE ADD COLUMN` 默认值 |
| 老版本运行的 mission | 不可 resume；返回 `schema_drift`；evidence 仍可导出 |
| Schema 版本 | 每库 `PRAGMA user_version`；不兼容退出 |
| 备份 | `binderctl data backup --out <dir>` 用 `VACUUM INTO` |

### 5.8 测试金字塔

| 层 | 用例 |
| --- | --- |
| 单元 | `MissionStore` trait in-mem/sqlite 切换；ResumeEngine 算法表驱动 |
| 集成 | `tests/recovery/`：`kill -9 binderd` × 100，resume 正确率 ≥ 99% |
| 契约 | `step-telemetry.schema.json` ↔ Rust round-trip |
| 性能 | criterion bench：持久化前后主路径 P95 |
| 对抗 | bench harness 注入 ghostei/aeia/hgida；audit 必出现对应事件 |
| 真机 | AndroidWorld Easy30 至少 1 轮；evidence pack 签名校验通过 |

---

## 6. 实施分阶段、风险、DoD

### 6.1 4 周分期

#### A1 持久化地基（Week 1，约 5 PR）

| 任务 | 关键产出 | 验收 |
| --- | --- | --- |
| `MissionStore` trait + `SqliteMissionStore` | `crates/binder-core/src/execution/mission/storage.rs` | in-mem/sqlite 切换单测 100% |
| `mission.db` schema + migrations | `crates/binder-core/src/persistence/migrations/mission/*.sql` | `PRAGMA user_version` 校验 |
| FSM 状态变更注入 store.commit | 改 `execution/state_machine.rs` | criterion P95 退化 ≤ 5% |
| `ExperienceStore` trait + `SqliteExperienceStore` + batch flush | `crates/binder-core/src/experience/storage.rs` | 1k 条/秒不阻塞主路径 |
| `step_telemetry` 表扩展 `cloud_edge.db` | 改 `cloud_edge.rs` | round-trip 测试 |

#### A2 Resume + Data Rights（Week 2，约 4 PR）

| 任务 | 关键产出 | 验收 |
| --- | --- | --- |
| `MissionResumeEngine` + 启动扫描 | `crates/binder-core/src/execution/mission/recovery.rs` | SIGKILL × 100 次 ≥ 99% 正确 |
| `mission.resume` RPC + binderctl 子命令 | 改 `bin/binderctl/src/main.rs` | R0/R1 可 resume；R3+ 拒绝 |
| `data inventory` / `data delete` RPC + CLI | 同上 | GDPR 删除事件落地 |
| `degraded_persistence` 降级路径 | startup 检测 | 模拟 readonly FS 测试 |

#### A3 实时可观测（Week 3，约 4 PR）

| 任务 | 关键产出 | 验收 |
| --- | --- | --- |
| `TelemetryHub` + tokio broadcast | `crates/binder-core/src/observability/telemetry_hub.rs` | 1000 SSE 订阅者负载 |
| SSE server `/v1/stream/*` | `bin/binderd/src/sse.rs` | 浏览器 + CLI 双客户端验证 |
| `binderctl session report --live` rolling tty | 改 binderctl | 与 SSE 数据一致 |
| Web Console 3 panel | `web/src/views/Live*.tsx` | UI 截图通过 review |

#### A4 Bench + Evidence Pack v2（Week 4，约 4 PR）

| 任务 | 关键产出 | 验收 |
| --- | --- | --- |
| AndroidWorld harness | `tools/benchmark/android_world/runner.py` + Rust 3 RPC | Easy30 真机跑通 |
| `ComplianceCollector` + RMF MAP/MEASURE/MANAGE | `crates/binder-core/src/compliance/` | schema 校验通过 |
| Article 50 banner 接入 CLI/MCP 首次会话 | `bin/binderctl/`, `bin/binder-mcp/` | banner 落 audit |
| `binderctl evidence pack` v2 | 改现有 evidence 命令 | tarball 结构 + 签名校验 |

### 6.2 文件影响估算

| 类型 | 数量 |
| --- | --- |
| 新建 Rust 文件 | ~14 |
| 新建 SQL migration | 6 |
| 新建 JSON Schema | 5 |
| 新建 Python 文件 | 3 |
| 修改 Rust 文件 | ~12 |
| 新建 Web 组件 | 4 |
| 新建测试文件 | ~10 |
| 新建 docs | 2 |

### 6.3 风险登记簿

| ID | 风险 | P | I | 缓解 |
| --- | --- | - | - | --- |
| A-R1 | 持久化引入主路径 P95 退化 > 5% | 中 | 高 | criterion gate；不达标不合并；可降为 `synchronous=NORMAL` |
| A-R2 | Resume 在并发下 audit hash 链分叉 | 低 | 极高 | resume 期间 audit append 独占；recovery 事件强制最前 |
| A-R3 | AndroidWorld harness 与官方漂移 | 高 | 中 | 锁版本；fixture 哈希进 evidence；每月回归 |
| A-R4 | SSE 在反向代理被截断 | 中 | 中 | 30s heartbeat；`?poll=1` 降级 long-poll |
| A-R5 | `data delete` 误删 | 中 | 高 | 强制 `--confirm` + 5s dry-run 预览 + 不可撤销 audit |
| A-R6 | Evidence Pack 超 50MB | 中 | 低 | zstd level 19；分片；超限 fail-fast |
| A-R7 | R3+ 禁止 resume 引 QA 不便 | 高 | 低 | 文档明示；CLI 给"重新提交"拷贝命令 |
| A-R8 | SQLite WAL 在 Android 不稳定 | 低 | 中 | 4 库都在 binderd 主机，不在设备 |
| A-R9 | binderd 升级后 schema 不兼容 | 中 | 高 | `user_version` 检查；`evidence pack --legacy` 导出后清理 |
| A-R10 | 真机不可得阻塞 KPI 验证 | 高 | 中 | A4 同时提供 mock device profile；mock ≥ 80%，真机 ≥ 60% |

### 6.4 Definition of Done

1. 4 个 SQLite 库就位；`PRAGMA user_version` 已设；migrations 幂等。
2. `cargo fmt --all -- --check` / `cargo clippy --workspace -- -D warnings` / `cargo test --workspace --locked` 全绿。
3. 持久化前后 criterion bench P95 退化 ≤ 5%。
4. `tests/recovery/` SIGKILL × 100 次正确率 ≥ 99%。
5. `binderctl session report --live` 与 Web Console 数据一致（同 SSE 源）。
6. AndroidWorld Easy30 mock ≥ 80%；真机 ≥ 60%（如真机可得）。
7. `binderctl evidence pack` 输出可被 `cosign verify` 通过；体积 ≤ 50MB / 30 天。
8. Article 50 banner 在 CLI/MCP 首会话出现且写入 audit。
9. GDPR `data inventory` / `data delete` 完整，删除写 audit `DataDeletion`。
10. `docs/prd/PRD-OPT.md` Phase 2 §6.2 全部 4 项标 done；新增 `docs/tasks/edge-closed-loop/ACCEPTANCE-REPORT.md`。
11. Release Note 列出：新增能力、向后不兼容、合规变更、KPI 数据。

### 6.5 下一步

A 完成后可同时启动：

- B（跨平台 adapter）共享 telemetry/audit/SSE 基础。
- C（MCP 宿主集成）共享 confirmation/audit 基础。
- D（Skill SDK）共享 experience.db 训练出口。
- E（Phantom 垂直）共享上述全部。

---

## 7. 用户回答原稿（决策来源）

| 决策点 | 用户回答 |
| --- | --- |
| 五子项目 vs 单选 | "1-5 全部实现" |
| 第一个子项目 | "先走 A (推荐)" |
| A 出口 4 选 | "持久化与断点恢复, 可观测仪表盘, AndroidWorld benchmark, 合规 Evidence Pack v2" |
| Section 1-6 | 全部 ✅ 确认 |
