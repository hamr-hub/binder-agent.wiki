# AI Intent Binder · Production Operations Runbook

> Audience: on-call SRE, security & compliance reviewer, deploy operator.
> Date of last refresh: 2026-06-03.
> Companion docs: `PRD.md`, `prd/PRD-Compliance.md`, `prd/PRD-Security.md`,
> `prd/PRD-Observability-Audit.md`, `prd/RESEARCH-INSIGHTS-2026.md`.

This runbook is the **single document** a 2026-08-02 deployment
operator needs on day one. It cross-references the PRD for design
intent and focuses on the **commands, signals, and remediations** a
human uses during a real incident or compliance review.

---

## 0. TL;DR for a brand-new operator

| Question | Answer |
| :--- | :--- |
| What is the daemon? | `binderd`, a JSON-RPC server on `127.0.0.1:5010` that exposes the Binder Runtime (Intent → Capability → Adapter → Audit) |
| How do I check health? | `binderctl health --verbose` or `binderctl diagnose` (returns non-zero on degraded — suitable for k8s readinessProbe) |
| Where is the audit log? | `BINDER_AUDIT_DB` env var, default `audit.db` in cwd. Hash-linked, Ed25519-signed checkpoints. |
| What is the EU AI Act deadline? | **2 August 2026** for Art. 50 (transparency) and Art. 26 (deployer obligations). Binder is ready. |
| What do I do on a stale-connection error? | Nothing. The reactive reconnect in `call_with_reconnect` handles it; the proactive keep-alive probe in R5 prevents it. |
| What do I do on a Mission stuck in `executing`? | Restart binderd. The startup `recover_orphaned_missions` transitions it to `Interrupted` automatically. |

---

## 1. EU AI Act 2026-08-02 compliance posture

The official EU AI Act 2024/1689 timeline confirms **2 August 2026**
as the date the remainder of the Act applies (Art. 50, Art. 26,
Art. 12, etc.), except Art. 6(1). Binder's posture is:

| Article | Requirement | Binder posture | Verification |
| :--- | :--- | :--- | :--- |
| **Art. 50(1)** | Disclose AI identity to natural persons at first interaction | `binderctl` prints an EU AI Act banner to **stderr** before every interactive command | `binderctl chat "hi"` — banner appears first |
| **Art. 50(5)** | Disclosure at "the latest at the time of the first interaction" | Banner precedes all other output | `binderctl --no-transparency` opt-out emits `cli_article50_suppressed=1` audit trail |
| **Art. 26(5)** | Deployers monitor the operation; on risk, suspend use | Mission drain on SIGTERM; circuit breaker per adapter; health/diagnose RPCs report degraded | `binderctl diagnose` |
| **Art. 26(6)** | Logs kept "at least six months" | Append-only hash chain, never deleted. `binderctl audit retention-check` enforces the floor (default 180 days) | `binderctl audit retention-check` |
| **Art. 12** | Automatic logging of events over the lifecycle | `audit_log` table with full record + hash chain + Ed25519 checkpoints every N records (default 100) | `binderctl audit verify` |
| **Art. 26(11)** | Inform natural persons when AI "makes decisions" | Same Art. 50 banner path | (same as Art. 50) |
| **Art. 4** | AI Literacy (effective 2025-02-02) | `skills/` directory + `docs/PRD.md` and this runbook | `docs/` |

The CI gate `.github/workflows/main.yml::diagnose-gate` enforces
the health/diagnose signal on every push to `main`.

---

## 2. Health & diagnostics

### 2.1 `binderctl health` — cheap probe (livenessProbe)

Use this in `livenessProbe` (kubelet, systemd watchdog, Nagios, Datadog).
Runs O(1) against the audit DB; never walks the hash chain.

```bash
$ binderctl health
✅ binderd is ok (77 capabilities, 2 adapters, uptime 42s)
```

```bash
$ binderctl health --verbose
✅ Health Status:
{
  "adapters": ["android", "browser"],
  "adapter_probes": {
    "android": {
      "last_check_age_secs": 4,
      "last_error": null,
      "last_ok": true,
      "probe_failure_count": 0,
      "probe_rebuild_count": 0,
      "probe_success_count": 13
    }
  },
  "capabilities": 77,
  "started_at": "2026-06-02T...",
  "status": "ok",
  "uptime_secs": 42,
  "version": "0.1.0"
}
```

| Field | Meaning | When to escalate |
| :--- | :--- | :--- |
| `status: "degraded"` | Audit DB / chain / probe problem | Run `binderctl diagnose` |
| `adapter_probes.<name>.last_ok: false` | Last probe failed | See §4 |
| `adapter_probes.<name>.probe_rebuild_count > 0` | Client was rebuilt; healthy but the metric is observable | Informational |

### 2.2 `binderctl diagnose` — deep probe (readinessProbe)

Use this in `readinessProbe`. Exits **non-zero on degraded** (CI
gate enforces this in `main.yml`). Adds:

- `audit_db_quick_check` — `PRAGMA quick_check` on the audit DB
- `audit_summary` — O(1) audit DB metadata: `latest_id`,
  `latest_hash`, `latest_timestamp`, `checkpoint_count`,
  `latest_checkpoint`, and rehash marker state
- `audit_chain_full_verify` — paged full `HashChain::verify_chain`
  walk; this is not capped to the recent tail
- `audit_checkpoint_verify` — checkpoint coverage and Ed25519 signature
  verification; `not_due` is acceptable before the first checkpoint interval
- `diagnosed_at` — wall-clock timestamp

```bash
$ binderctl diagnose
🩺 Running binderd diagnose (sqlite quick_check + full chain verify)...
✅ Diagnose Result:
{
  "status": "ok",
  "audit_db_quick_check": { "ok": true, "message": "ok" },
  "audit_summary": {
    "db_ok": true,
    "chain_ok": true,
    "chain_verify_scope": "full",
    "record_count": 142,
    "latest_id": 142,
    "checkpoint_count": 1,
    "latest_checkpoint": {
      "up_to_id": 100,
      "signed": true,
      "signed_at": "2026-06-03T..."
    }
  },
  "audit_chain_full_verify": {
    "ok": true,
    "record_count": 142,
    "latest_id": 142,
    "page_size": 1000
  },
  "audit_checkpoint_verify": {
    "ok": true,
    "status": "verified",
    "checkpoint_count": 1,
    "signed_count": 1,
    "unsigned_count": 0,
    "latest_up_to_id": 100,
    "checkpoint_every": 100,
    "signing_key_configured": true
  },
  ...
}
```

### 2.3 k8s probe example

```yaml
livenessProbe:
  exec:
    command: ["binderctl", "health"]
  initialDelaySeconds: 5
  periodSeconds: 10
readinessProbe:
  exec:
    command: ["binderctl", "diagnose"]
  initialDelaySeconds: 10
  periodSeconds: 30
  failureThreshold: 3
```

---

## 3. Mission lifecycle and recovery

### 3.1 Mission states

| State | Meaning | resumable |
| :--- | :--- | :--- |
| `received`, `planned`, `policy_checked`, `observing`, `deciding` | Initial planning phases | true |
| `step_executing`, `step_verifying`, `reflecting` | Active step in flight | true |
| `completed` | Success | false |
| `failed` | Step / capability errored | false |
| `cancelled` | Operator cancelled | false |
| `paused` | Operator paused | true |
| **`interrupted`** | **Auto-set on binderd restart or shutdown; was in-flight when binderd was killed** | **false** |
| `escalated` | Routed to a human | true |
| **`archived`** | **Operator-archived; data preserved (EU AI Act Art. 12) but hidden from `mission list` by default** | **false** |

### 3.2 Recovery on startup

Every `binderd` startup runs `recover_orphaned_missions`:

```text
warn: recovered orphaned Missions on startup —
      run `binderctl mission list` to inspect
      missions_interrupted=1 steps_failed=3
```

To inspect:

```bash
$ binderctl mission list
# Look for missions with status = "interrupted"
```

To resume an interrupted mission, the operator must:

1. Read the mission's `error_code` (the reason it was interrupted)
2. Decide whether to retry (`mission_resume`) or archive
3. `mission_resume <id>` is a no-op on `interrupted` missions
   (it expects `resumable = true`); the operator should either
   re-issue the plan or mark the mission as a known loss

### 3.3 Drain on shutdown

When binderd receives `SIGTERM` (or `SIGINT` for Ctrl-C), the
graceful shutdown path:

1. Stops accepting new RPC requests (`handle.stop()`)
2. Calls `drain_missions_for_shutdown` — transitions in-flight
   missions to `interrupted` with reason
   `"binderd graceful shutdown"`
3. Waits up to 30s for in-flight requests to complete
4. Exits

The drain is non-destructive: mission rows and steps are preserved
in the SQLite DB.

### 3.4 Operator cancel and paged list

`binderctl mission cancel <id>` persists `status=cancelled` in the
mission store and fails any in-flight steps with a cancellation
reason. This is stronger than the old in-memory status update:
after binderd restart, recovery sees a terminal row and will not
misclassify the mission as `interrupted`.

The `list_missions` RPC is bounded for long-running production DBs:
default `limit=200`, hard cap `1000`, with `offset` pagination and
`has_more` in the response. The CLI uses the default page for the
operator-facing list view.

---

## 4. Stale jsonrpsee connection recovery (R2 + R5)

**Symptom**: `Adapter error: Internal error: client error (Connect)`
or `Empty reply from server` on calls to `:5011` even though
`netstat` confirms the host adapter is listening.

**Cause**: A `HttpClient` constructed at binderd startup may hold a
TCP connection that the host adapter, kernel, or upstream firewall
silently closes after long idle periods. The next call reuses the
dead socket.

**Recovery (built-in, two layers)**:

1. **Reactive** (R2): `RpcAdapterClient::call_with_reconnect`
   automatically rebuilds the client and retries the call once on
   any transport-level error. The user sees no failure if the
   rebuild succeeds.
2. **Proactive** (R5): `RpcAdapterClient::spawn_keep_alive_probe`
   pings the adapter every `BINDER_ADAPTER_PROBE_INTERVAL_MS`
   (default 30s). On a transport error, the probe silently rebuilds
   the client so the next user call hits a healthy connection.

**Operator action**: nothing. Monitor `adapter_probes.<name>.probe_rebuild_count`
in `health --verbose`; non-zero means the system healed itself.

**Knobs** (override only if you have evidence the default is wrong):

| Env var | Default | Meaning |
| :--- | :--- | :--- |
| `BINDER_ADAPTER_PROBE_INTERVAL_MS` | `30000` (min 1000) | Probe interval |
| `BINDER_ADAPTER_PROBE_ENABLED` | `true` | Set `0` / `false` to disable |
| `BINDER_ADAPTER_RECONNECT_MAX` | `1` (min 1) | Reactive retries per call |
| `BINDER_ADAPTER_BREAKER_THRESHOLD` | `5` | Consecutive failures to open circuit |
| `BINDER_ADAPTER_BREAKER_OPEN_MS` | `30000` | Circuit open duration |

---

## 5. Audit hash chain and retention

### 5.1 Verifying the chain

```bash
$ binderctl audit verify
🛡️ Verifying audit hash chain and checkpoints...
✅ Audit integrity is INTACT. Checked 142 records.
```

If verify fails: **do not delete the DB**. The chain drift is
usually a schema-migration issue (R3 — pre-v3 records after the
`trace_id` / `span_id` / `parent_span_id` migration). On the next
startup, the `recover_orphaned_missions`-equivalent for audit
(`rehash_audit_chain_if_needed` in `binder_core::audit::rehash`)
walks every record, recomputes the canonical JSON hash, and
rewrites the row. The chain links stay intact.

If `checkpoint_ok=false` but `hash_chain_ok=true`, treat it as an
evidence anchoring failure: confirm `BINDER_AUDIT_SIGNING_KEY` is set,
check whether the failure is an unsigned checkpoint in strict mode, and
export the DB before rotating keys.

### 5.2 Retention check (EU AI Act Art. 26(6))

```bash
$ binderctl audit retention-check
🗄️  Checking audit retention (floor: 180 days = Art. 26(6))...
✅ Retention OK: oldest record is 412 days old (2025-04-16T...);
   floor 180 days satisfied.
```

Non-zero exit if the floor is not met. Suitable for a daily CI
job. The chain is append-only by design (Ed25519 checkpoints every
N records), so the retention window always grows.

### 5.3 Evidence pack export

```bash
$ binderctl audit export --output reports/evidence-pack-2026-06-03.json
📦 Exporting Evidence Pack...
✅ Exported to reports/evidence-pack-2026-06-03.json
```

The exported JSON includes a `fingerprint` (the last record's
`hash`) and every record. Suitable for EU AI Act Art. 26 evidence
submission.

**Paged export (round 9)**: the `export_audit_logs` RPC walks the
chain forward in 1,000-row pages (via `AuditLogger::list_all_paged`)
until it reaches the head. The previous `list_recent(10000)` cap
silently truncated the chain on a 30-day-uptime box with
non-trivial traffic, so the manifest's signature attested to a
partial chain — exactly the integrity claim EU AI Act Art. 12
requires us NOT to make. The new path is unbounded (only the
`audit_log` row count bounds it) and emits
`{record_count, pages_walked, page_size, truncated: false}` so a
`truncated: true` field in the response is now a loud signal
that the export did not reach the head (currently only possible
on a real `LIMIT` failure; we never set it).

---

## 6. Common failure modes and remediations

| Symptom | Likely cause | First action |
| :--- | :--- | :--- |
| `binderctl health` returns `status: "degraded"` with `audit.chain_ok: false` | Hash drift (rare; usually post-migration) | Restart binderd to trigger `rehash_audit_chain_if_needed`; re-check |
| `diagnose` shows `audit_db_quick_check` failing | SQLite corruption | Stop binderd, restore from backup, restart |
| `adapter_probes.android.last_ok: false` for >5 min | Android host adapter is wedged or `:5011` blocked | `systemctl restart binder-host-android` (or equivalent) |
| `adapter_probes.android.probe_rebuild_count` growing rapidly | Adapter restart loop | Check host adapter logs; this is the system healing itself |
| `binderctl mission list` shows `interrupted` missions | binderd restart or shutdown | See §3.2 — operator decision required |
| EU AI Act banner not visible | CI / scripted context used `--no-transparency` | Audit trail `cli_article50_suppressed=1` is logged instead |
| `OpenSSL / rustls` errors in logs | Old system openssl | `rustls` is bundled; check the system clock (TLS chain validation) |

### Diagnostic command quick-reference

| Goal | Command |
| :--- | :--- |
| Liveness | `binderctl health` |
| Readiness | `binderctl diagnose` |
| Audit chain | `binderctl audit verify` |
| Retention | `binderctl audit retention-check` |
| Recent audit | `binderctl audit list --limit 50` |
| Mission list (active) | `binderctl mission list` |
| Mission list (paged) | `binderctl mission list --limit 50 --offset 100` |
| Mission list (include archived) | `binderctl mission list --include-archived` |
| Mission cancel (persisted) | `binderctl mission cancel <id>` |
| Mission archive | `binderctl mission archive <id>` |
| Adapter status | `binderctl adapter status` |
| EU AI Act banner on | `binderctl chat "..."` (default) |
| Banner off (CI) | `binderctl --no-transparency chat "..."` |

---

## 7. KPIs and SLIs (suggested)

`binderd` can now export runtime traces through OTLP/gRPC when an
operator sets `BINDER_OTLP_ENDPOINT` (or the official
`OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` / `OTEL_EXPORTER_OTLP_ENDPOINT`).
It can also expose a default-off local Prometheus text endpoint when
`BINDER_METRICS_ADDR` is set. Keep Evidence Pack snapshots in production
runbooks because they remain the audit-grade evidence source.

| SLI | Source | Target |
| :--- | :--- | :--- |
| `audit_chain_verified_ok` | `binderctl audit verify` | = 1 |
| `audit_retention_days` | `binderctl audit retention-check` | ≥ 180 |
| `adapter_probe_last_ok` | `/metrics` `binder_adapter_probe_last_ok` or `binderctl health --verbose` | = 1 for every adapter |
| `adapter_probe_rebuild_rate` | `/metrics` `rate(binder_adapter_probe_rebuild_total[1h])` | < 1 / hour |
| `mission_interrupted_count` | `/metrics` `binder_mission_status_total{status="interrupted"}` or `binderctl mission list` | = 0 (or operator-acknowledged) |
| `daemon_uptime` | `/metrics` `binder_uptime_seconds` or `health --verbose` `uptime_secs` | any |

### 7.1 OTLP trace export

Default: off. Enable only when the collector endpoint and data
boundary are approved.

```bash
BINDER_OTLP_ENDPOINT=http://127.0.0.1:4317 \
BINDER_OTLP_TIMEOUT_MS=5000 \
BINDER_DEPLOYMENT_ENV=prod \
cargo run -p binderd
```

Operator checks:

1. Startup logs contain `OTLP trace exporter initialized`.
2. Collector receives spans with `service.name=binderd`.
3. Evidence Pack export still works without a collector:
   `binderctl evidence pack --include audit,traces,metrics --output .runtime/evidence.tar.zst`.

Privacy boundary:

- Do not set `BINDER_OTLP_ENDPOINT` to a cloud collector unless the
  deployment has an approved DPA / mTLS or private-network route.
- DEBUG spans may include richer local context; keep `RUST_LOG` at
  `binderd=info,binder_core=info` for production.

### 7.2 Prometheus metrics endpoint

Default: off. Enable on a loopback or private monitoring interface only.

```bash
BINDER_METRICS_ADDR=127.0.0.1:9091 \
cargo run -p binderd
```

Operator checks:

1. Startup logs contain `Prometheus metrics endpoint listening`.
2. `curl -fsS http://127.0.0.1:9091/metrics` includes `binder_info`,
   `binder_capability_count`, `binder_audit_latest_sequence`, and
   `binder_mission_status_total`.
3. Metric labels remain low-cardinality: `adapter`, `status`, and
   `version` only. Do not add user, device serial, path, screenshot,
   Intent ID, or Mission ID labels.

---

## 8. Environment variables reference

| Var | Default | Purpose |
| :--- | :--- | :--- |
| `BINDER_AUDIT_DB` | `audit.db` in cwd | Path to the audit SQLite DB |
| `BINDER_RPC_URL` | `http://127.0.0.1:5010` | `binderctl`'s JSON-RPC endpoint |
| `BINDER_RPC_MAX_BODY_BYTES` | `10485760` | JSON-RPC request body cap |
| `BINDER_ADAPTER_BREAKER_THRESHOLD` | `5` | Circuit breaker threshold |
| `BINDER_ADAPTER_BREAKER_OPEN_MS` | `30000` | Circuit breaker open duration |
| `BINDER_ADAPTER_RECONNECT_MAX` | `1` | Reactive retries per call |
| `BINDER_ADAPTER_PROBE_INTERVAL_MS` | `30000` | Proactive probe interval |
| `BINDER_ADAPTER_PROBE_ENABLED` | `true` | Probe master switch |
| `BINDER_AUDIT_CHECKPOINT_EVERY` | `1000` | Ed25519 checkpoint frequency |
| `BINDER_AUDIT_SIGNING_KEY` | (unset) | 64-hex-char Ed25519 secret |
| `BINDER_OTLP_ENDPOINT` | (unset) | Enables OTLP/gRPC trace export when set |
| `BINDER_OTLP_TIMEOUT_MS` | `5000` | Per-export timeout for OTLP trace batches |
| `BINDER_DEPLOYMENT_ENV` / `BINDER_ENV` | `local` | OTel resource `deployment.environment.name` |
| `OTEL_BSP_MAX_QUEUE_SIZE` | `8192` (binderd-tuned) | OTLP BatchSpanProcessor queue cap; raise only if the collector is sustained-unreachable |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | `512` | OTLP BatchSpanProcessor batch size |
| `OTEL_BSP_SCHEDULE_DELAY` | `2000` (ms) | OTLP BatchSpanProcessor flush interval; lower for faster incident timeline |
| `BINDER_METRICS_ADDR` | (unset) | Enables local Prometheus `/metrics` listener when set, e.g. `127.0.0.1:9091` |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | (unset) | Official OTel fallback endpoint |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | (unset) | Official generic OTel fallback endpoint |
| `BINDER_LLM_BASE_URL` | `https://api.openai.com/v1` | LLM provider base |
| `BINDER_LLM_MODEL` | `gpt-4o` | LLM model id |
| `OPENAI_API_KEY` | (unset) | LLM provider key |
| `RUST_LOG` | `info` (subscriber default) | `tracing-subscriber` filter |

---

## 9. Where to find more

- **Design intent**: `docs/PRD.md` (main), `docs/prd/PRD-*.md` (sub-PRDs)
- **Research 2026 sources**: `docs/prd/RESEARCH-INSIGHTS-2026.md`
- **Compliance specifics**: `docs/prd/PRD-Compliance.md`
- **Security model**: `docs/prd/PRD-Security.md`
- **Observability details**: `docs/prd/PRD-Observability-Audit.md`
- **Threat model**: `docs/Threat-Model.md`
- **CI/CD pipelines**: `.github/workflows/{pr,main,security,release}.yml`
- **Release notes**: `CHANGELOG.md`
- **Audit chain migration (R3)**: `crates/binder-core/src/audit/rehash.rs`
- **Mission recovery (R6)**: `crates/binder-core/src/execution/mission/recovery.rs`
- **Adapter probe (R5)**: `crates/binder-core/src/execution/adapter_client.rs`

---

## 10. On-call escalation

| Severity | Trigger | Page |
| :--- | :--- | :--- |
| **SEV-1** | `diagnose` returns `status: "degraded"` for >15 min on the production binderd instance, OR `audit_db_quick_check.ok: false` | On-call SRE, security review |
| **SEV-2** | `adapter_probes.*.last_ok: false` for >15 min, OR `probe_rebuild_count` growing by >10/min | On-call SRE |
| **SEV-3** | `mission_interrupted_count > 0` (operator action required) | Mission owner team |
| **SEV-4** | `audit_retention_days < 180` | Compliance review |

Binder itself never pages. All SEV definitions above are
**operator-driven**; the production system surfaces the signal
(`health --verbose`, `diagnose`, `mission list`) and the operator
decides the page.
