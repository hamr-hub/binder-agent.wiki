# Evidence Pack (B 档) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 `binderctl evidence pack`，按 [PRD-Observability-Audit.md](file:///Users/hyx/workspace/android-binder-agent/docs/prd/PRD-Observability-Audit.md#L175-L208) 目录结构导出 Evidence Pack（含 audit/traces/metrics/benchmark/policy），并支持 tar.zst 封包、Ed25519 签名（优先 OS keychain，失败降级到 env）、以及离线 `verify` 回归测试。

**Architecture:** 在 `binderctl` 侧生成 Evidence Pack：通过现有 RPC 拉取审计记录并派生 traces/metrics，再生成 manifest（含文件 hash 树）并签名，最后打包成 `.tar.zst`。新增 `binderctl evidence verify` 用于离线验签与完整性校验；回归测试覆盖“生成→校验→篡改检测”闭环。

**Tech Stack:** Rust 2021；新增依赖：`keyring`（OS keychain）、`ed25519-dalek`（签名）、`base64`（降级 key）、`tar` + `zstd`（封包）、`walkdir`（已存在）、`opentelemetry-proto`（最小 OTLP spans/metrics 导出，文件级 proto 编码）。

---

## File Structure（新增/修改点）

**New**
- `bin/binderctl/src/evidence/mod.rs`：Evidence Pack 入口（生成、写盘、打包）
- `bin/binderctl/src/evidence/manifest.rs`：manifest 数据结构 + hash 树 + 签名/验签（含 canonical JSON 生成）
- `bin/binderctl/src/evidence/signing.rs`：keychain/env 取密钥 + Ed25519 sign/verify
- `bin/binderctl/src/evidence/audit.rs`：审计导出（时间窗过滤 + JSONL 落盘 + chain summary）
- `bin/binderctl/src/evidence/metrics.rs`：从 audit records 派生 Prometheus snapshot
- `bin/binderctl/src/evidence/traces.rs`：从 audit records 派生最小 OTLP spans 并写 `traces/otlp-*.proto`
- `bin/binderctl/src/evidence/pack.rs`：目录落盘→tar→zstd
- `bin/binderctl/src/evidence/verify.rs`：离线 verify（hash + sig + 必备目录结构）
- `bin/binderctl/tests/evidence_pack.rs`：回归测试（生成/校验/篡改失败）

**Modify**
- `bin/binderctl/src/main.rs`：新增 `evidence` 子命令（`pack`/`verify`）
- `bin/binderctl/Cargo.toml`：新增依赖
- （可选）`crates/binder-core/src/audit/logger.rs`：补充按时间窗读取（若 binderctl 需要向 binderd 请求 since/until；否则 binderctl 先用 `export_audit_logs()` 再本地过滤）
- （可选）`bin/binderd/src/main.rs` + `crates/binder-rpc/src/lib.rs`：新增 `export_audit_logs_range(since, until, limit)` RPC（避免全量导出）

---

### Task 1: 依赖与模块骨架

**Files:**
- Modify: [binderctl/Cargo.toml](file:///Users/hyx/workspace/android-binder-agent/bin/binderctl/Cargo.toml)
- Create: `bin/binderctl/src/evidence/mod.rs`
- Create: `bin/binderctl/src/evidence/*`（见 File Structure）

- [ ] **Step 1: 给 binderctl 增加 Evidence Pack 依赖**

将以下依赖追加到 `bin/binderctl/Cargo.toml` 的 `[dependencies]`：

```toml
keyring = "2"
ed25519-dalek = { version = "2", features = ["rand_core"] }
rand = "0.8"
base64 = "0.22"
tar = "0.4"
zstd = "0.13"
walkdir = { workspace = true }
sha2 = { workspace = true }
opentelemetry-proto = { version = "0.5", features = ["gen-tonic", "trace", "metrics"] }
prost = "0.12"
```

- [ ] **Step 2: 运行编译，确认依赖解析通过**

Run:

```bash
cargo build -p binderctl
```

Expected: `Finished dev [unoptimized + debuginfo] target(s) in ...`（无依赖冲突）。

- [ ] **Step 3: 创建 evidence 模块骨架**

新增 `bin/binderctl/src/evidence/mod.rs`：

```rust
pub mod audit;
pub mod manifest;
pub mod metrics;
pub mod pack;
pub mod signing;
pub mod traces;
pub mod verify;

use std::path::Path;

#[derive(Debug, Clone)]
pub struct EvidencePackOptions {
    pub since: chrono::DateTime<chrono::Utc>,
    pub until: chrono::DateTime<chrono::Utc>,
    pub include_audit: bool,
    pub include_traces: bool,
    pub include_metrics: bool,
    pub include_benchmark: bool,
    pub include_policy: bool,
    pub sign: bool,
}

pub fn build_evidence_pack(
    out_tar_zst: &Path,
    opts: EvidencePackOptions,
    rpc_url: &str,
) -> anyhow::Result<()> {
    crate::evidence::pack::build_pack(out_tar_zst, opts, rpc_url)
}

pub fn verify_evidence_pack(path: &Path) -> anyhow::Result<()> {
    crate::evidence::verify::verify_pack(path)
}
```

---

### Task 2: 设计 manifest + canonical JSON + hash 树

**Files:**
- Create: `bin/binderctl/src/evidence/manifest.rs`
- Test: `bin/binderctl/tests/evidence_pack.rs`（先写 manifest 子测试）

- [ ] **Step 1: 写 manifest 单测（先失败）**

在 `bin/binderctl/tests/evidence_pack.rs` 增加一个只测 manifest 的用例（先假定 API 存在）：

```rust
use std::collections::BTreeMap;

#[test]
fn manifest_signature_detects_tamper() {
    let mut files = BTreeMap::new();
    files.insert(
        "audit/records.jsonl".to_string(),
        binderctl::evidence::manifest::ManifestFile {
            sha256: "00".repeat(32),
            size: 123,
        },
    );

    let mut manifest = binderctl::evidence::manifest::Manifest {
        version: "1.0".to_string(),
        created_at: "2026-05-31T00:00:00Z".to_string(),
        files,
        signer: binderctl::evidence::manifest::ManifestSigner {
            alg: "ed25519".to_string(),
            key_id: "test".to_string(),
        },
        signature_b64: None,
    };

    let kp = binderctl::evidence::signing::Keypair::generate_for_tests();
    manifest.sign(&kp).unwrap();
    assert!(manifest.verify(&kp.public_key_bytes()).unwrap());

    manifest.created_at = "2026-05-31T00:00:01Z".to_string();
    assert!(!manifest.verify(&kp.public_key_bytes()).unwrap());
}
```

Run:

```bash
cargo test -p binderctl --test evidence_pack manifest_signature_detects_tamper -- --nocapture
```

Expected: FAIL（因为 `binderctl::evidence::*` 还未实现完整）。

- [ ] **Step 2: 实现 manifest 数据结构与 canonical JSON**

新增 `bin/binderctl/src/evidence/manifest.rs`：

```rust
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

use super::signing::{PublicKeyBytes, SignatureBytes, SigningKeypair};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ManifestFile {
    pub sha256: String,
    pub size: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ManifestSigner {
    pub alg: String,
    pub key_id: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Manifest {
    pub version: String,
    pub created_at: String,
    pub files: BTreeMap<String, ManifestFile>,
    pub signer: ManifestSigner,
    #[serde(default)]
    pub signature_b64: Option<String>,
    #[serde(default)]
    pub public_key_b64: Option<String>,
}

impl Manifest {
    pub fn canonical_bytes_for_signing(&self) -> anyhow::Result<Vec<u8>> {
        let mut cloned = self.clone();
        cloned.signature_b64 = None;
        cloned.public_key_b64 = None;
        let json = serde_json::to_vec(&cloned)?;
        Ok(json)
    }

    pub fn content_sha256_hex(&self) -> anyhow::Result<String> {
        let mut hasher = Sha256::new();
        hasher.update(self.canonical_bytes_for_signing()?);
        Ok(format!("{:x}", hasher.finalize()))
    }

    pub fn sign(&mut self, keypair: &SigningKeypair) -> anyhow::Result<()> {
        let sig: SignatureBytes = keypair.sign(&self.canonical_bytes_for_signing()?);
        self.signature_b64 = Some(base64::engine::general_purpose::STANDARD.encode(sig.0));
        self.public_key_b64 = Some(base64::engine::general_purpose::STANDARD.encode(
            keypair.public_key().0,
        ));
        Ok(())
    }

    pub fn verify(&self, public_key: &PublicKeyBytes) -> anyhow::Result<bool> {
        let Some(sig_b64) = self.signature_b64.as_ref() else {
            return Ok(false);
        };
        let sig_raw = base64::engine::general_purpose::STANDARD.decode(sig_b64)?;
        Ok(super::signing::verify_ed25519(
            public_key,
            &self.canonical_bytes_for_signing()?,
            &sig_raw,
        ))
    }
}
```

- [ ] **Step 3: 补齐签名模块的最小实现以让测试通过（见 Task 3）**

---

### Task 3: Keychain + env 降级的签名实现（Ed25519）

**Files:**
- Create: `bin/binderctl/src/evidence/signing.rs`
- Test: `bin/binderctl/tests/evidence_pack.rs`

- [ ] **Step 1: 实现 SigningKeypair（支持测试生成 + keychain/env 获取）**

新增 `bin/binderctl/src/evidence/signing.rs`：

```rust
use base64::Engine;
use ed25519_dalek::{Signature, SigningKey, VerifyingKey};
use rand::rngs::OsRng;

#[derive(Debug, Clone)]
pub struct PublicKeyBytes(pub [u8; 32]);

#[derive(Debug, Clone)]
pub struct SignatureBytes(pub [u8; 64]);

pub struct SigningKeypair {
    key: SigningKey,
}

impl SigningKeypair {
    pub fn public_key(&self) -> PublicKeyBytes {
        PublicKeyBytes(self.key.verifying_key().to_bytes())
    }

    pub fn sign(&self, msg: &[u8]) -> SignatureBytes {
        let sig: Signature = self.key.sign(msg);
        SignatureBytes(sig.to_bytes())
    }
}

pub fn verify_ed25519(public_key: &PublicKeyBytes, msg: &[u8], sig: &[u8]) -> bool {
    let Ok(sig) = Signature::from_slice(sig) else {
        return false;
    };
    let vk = VerifyingKey::from_bytes(&public_key.0);
    match vk {
        Ok(vk) => vk.verify_strict(msg, &sig).is_ok(),
        Err(_) => false,
    }
}

pub fn load_or_create_keypair() -> anyhow::Result<(String, SigningKeypair)> {
    let service = "android-binder-agent";
    let username = "binder-audit-ed25519";

    match keyring::Entry::new(service, username) {
        Ok(entry) => match entry.get_password() {
            Ok(b64) => decode_keypair_from_b64("keychain", &b64),
            Err(_) => {
                let (key_id, kp) = generate_keypair("keychain")?;
                let b64 = encode_signing_key_b64(&kp);
                let _ = entry.set_password(&b64);
                Ok((key_id, kp))
            }
        },
        Err(_) => load_from_env_fallback(),
    }
}

fn load_from_env_fallback() -> anyhow::Result<(String, SigningKeypair)> {
    let var = "BINDER_AUDIT_SIGNING_KEY_B64";
    let b64 = std::env::var(var)?;
    decode_keypair_from_b64("env", &b64)
}

fn decode_keypair_from_b64(source: &str, b64: &str) -> anyhow::Result<(String, SigningKeypair)> {
    let raw = base64::engine::general_purpose::STANDARD.decode(b64.as_bytes())?;
    let seed: [u8; 32] = raw
        .as_slice()
        .try_into()
        .map_err(|_| anyhow::anyhow!("invalid ed25519 seed length"))?;
    let key = SigningKey::from_bytes(&seed);
    Ok((format!("{source}:binder-audit-ed25519"), SigningKeypair { key }))
}

fn encode_signing_key_b64(kp: &SigningKeypair) -> String {
    base64::engine::general_purpose::STANDARD.encode(kp.key.to_bytes())
}

fn generate_keypair(prefix: &str) -> anyhow::Result<(String, SigningKeypair)> {
    let mut csprng = OsRng;
    let key = SigningKey::generate(&mut csprng);
    Ok((format!("{prefix}:binder-audit-ed25519"), SigningKeypair { key }))
}

pub struct Keypair;
impl Keypair {
    pub fn generate_for_tests() -> SigningKeypair {
        let mut csprng = OsRng;
        let key = SigningKey::generate(&mut csprng);
        SigningKeypair { key }
    }
}
```

- [ ] **Step 2: 运行 manifest 单测，确保通过**

Run:

```bash
cargo test -p binderctl --test evidence_pack manifest_signature_detects_tamper
```

Expected: PASS。

---

### Task 4: 审计导出（时间窗过滤）+ JSONL + chain summary

**Files:**
- Create: `bin/binderctl/src/evidence/audit.rs`
- Modify (optional): `crates/binder-core/src/audit/logger.rs` + `crates/binder-rpc/src/lib.rs` + `bin/binderd/src/main.rs`
- Test: `bin/binderctl/tests/evidence_pack.rs`

- [ ] **Step 1: 决定“时间窗过滤”实现策略**

策略固定为：`binderctl` 调用 RPC `export_audit_logs()` 获取最多 10k records（现状），然后本地按 `record.timestamp` 过滤到 `[since, until)`。

- [ ] **Step 2: 实现审计落盘**

新增 `bin/binderctl/src/evidence/audit.rs`：

```rust
use binder_schemas::audit::AuditRecord;
use chrono::{DateTime, Utc};
use std::fs::{self, File};
use std::io::Write;
use std::path::Path;

pub struct AuditExportResult {
    pub records: Vec<AuditRecord>,
    pub record_count: usize,
    pub last_hash: Option<String>,
}

pub fn filter_by_time_window(
    records: Vec<AuditRecord>,
    since: DateTime<Utc>,
    until: DateTime<Utc>,
) -> Vec<AuditRecord> {
    records
        .into_iter()
        .filter(|r| r.timestamp >= since && r.timestamp < until)
        .collect()
}

pub fn write_records_jsonl(dir: &Path, records: &[AuditRecord]) -> anyhow::Result<()> {
    fs::create_dir_all(dir)?;
    let path = dir.join("records.jsonl");
    let mut f = File::create(path)?;
    for r in records {
        let line = serde_json::to_string(r)?;
        f.write_all(line.as_bytes())?;
        f.write_all(b"\n")?;
    }
    Ok(())
}

pub fn write_chain_summary(dir: &Path, records: &[AuditRecord]) -> anyhow::Result<()> {
    fs::create_dir_all(dir)?;
    let last_hash = records.last().map(|r| r.hash.clone());
    let obj = serde_json::json!({
        "record_count": records.len(),
        "first_hash": records.first().map(|r| r.hash.clone()),
        "last_hash": last_hash,
        "since": records.first().map(|r| r.timestamp.to_rfc3339()),
        "until": records.last().map(|r| r.timestamp.to_rfc3339()),
    });
    std::fs::write(dir.join("chain-summary.json"), serde_json::to_vec_pretty(&obj)?)?;
    Ok(())
}
```

- [ ] **Step 3: 增加一个“写入后能被 hashchain 校验”的测试**

在 `bin/binderctl/tests/evidence_pack.rs` 新增（使用临时目录 + 构造两条合法链记录）：

```rust
use binder_schemas::audit::{Actor, AuditRecord, AuditTarget, ExecutionResult, HashChain, PolicyDecision};
use binder_schemas::{Platform, Role};
use chrono::Utc;
use serde_json::json;

fn make_record(audit_id: &str, previous_hash: Option<&str>) -> AuditRecord {
    let mut r = AuditRecord {
        audit_id: audit_id.to_string(),
        intent_id: format!("intent-{audit_id}"),
        actor: Actor { user_id: "u".into(), role: Role::Admin },
        intent_type: "system.info.get".into(),
        target: AuditTarget { platform: Platform::Linux, device_id: "local".into() },
        capability_id: "system.info.get".into(),
        capability_version: Some(1),
        policy_decision: PolicyDecision::Allow,
        policy_reason: Some("allow".into()),
        pre_state: None,
        parameters: json!({}),
        execution_result: ExecutionResult { ok: true, message: None, adapter: None, duration_ms: Some(1) },
        verification_result: None,
        rollback: None,
        timestamp: Utc::now(),
        previous_hash: previous_hash.map(str::to_string),
        hash: String::new(),
    };
    r.hash = HashChain::compute_hash(previous_hash, &r).unwrap();
    r
}
```

然后写入 JSONL 并读回（`serde_json::from_str`）后验证 `HashChain::verify_chain(&records)` 为 true。

---

### Task 5: 从 audit 派生 metrics（Prometheus snapshot.txt）

**Files:**
- Create: `bin/binderctl/src/evidence/metrics.rs`
- Test: `bin/binderctl/tests/evidence_pack.rs`

- [ ] **Step 1: 写一个 metrics 生成测试（先失败）**

```rust
#[test]
fn metrics_snapshot_contains_core_counters() {
    let records = vec![];
    let out = binderctl::evidence::metrics::render_prometheus_snapshot(&records).unwrap();
    assert!(out.contains("binder_audit_records_total"));
}
```

- [ ] **Step 2: 实现 Prometheus snapshot 输出**

新增 `bin/binderctl/src/evidence/metrics.rs`：

```rust
use binder_schemas::audit::AuditRecord;
use std::collections::BTreeMap;

pub fn render_prometheus_snapshot(records: &[AuditRecord]) -> anyhow::Result<String> {
    let mut total: u64 = 0;
    let mut by_capability: BTreeMap<String, u64> = BTreeMap::new();

    for r in records {
        total += 1;
        *by_capability.entry(r.capability_id.clone()).or_default() += 1;
    }

    let mut out = String::new();
    out.push_str("# TYPE binder_audit_records_total counter\n");
    out.push_str(&format!("binder_audit_records_total {}\n", total));
    out.push_str("# TYPE binder_audit_records_by_capability_total counter\n");
    for (cap, v) in by_capability {
        out.push_str(&format!(
            "binder_audit_records_by_capability_total{{capability=\"{}\"}} {}\n",
            escape_label_value(&cap),
            v
        ));
    }
    Ok(out)
}

fn escape_label_value(v: &str) -> String {
    v.replace('\\', "\\\\").replace('\"', "\\\"")
}
```

- [ ] **Step 3: 写盘到 `metrics/prometheus-snapshot.txt`（在 Task 8 的 pack 组装里调用）**

---

### Task 6: 从 audit 派生 traces（最小 OTLP proto）

**Files:**
- Create: `bin/binderctl/src/evidence/traces.rs`
- Test: `bin/binderctl/tests/evidence_pack.rs`

- [ ] **Step 1: 写一个 traces 文件生成测试（先失败）**

```rust
#[test]
fn traces_export_writes_otlp_proto() {
    let tmp = tempfile::tempdir().unwrap();
    let dir = tmp.path().join("traces");
    std::fs::create_dir_all(&dir).unwrap();
    binderctl::evidence::traces::write_otlp_traces(&dir, &[]).unwrap();
    let entries: Vec<_> = std::fs::read_dir(&dir).unwrap().collect();
    assert!(!entries.is_empty());
}
```

- [ ] **Step 2: 实现最小 OTLP Trace 导出**

新增 `bin/binderctl/src/evidence/traces.rs`：

```rust
use binder_schemas::audit::AuditRecord;
use opentelemetry_proto::tonic::collector::trace::v1::ExportTraceServiceRequest;
use opentelemetry_proto::tonic::common::v1::{any_value::Value, AnyValue, KeyValue};
use opentelemetry_proto::tonic::resource::v1::Resource;
use opentelemetry_proto::tonic::trace::v1::{resource_spans::ScopeSpans, span::SpanKind, Span};
use prost::Message;
use std::fs;
use std::path::Path;

pub fn write_otlp_traces(dir: &Path, records: &[AuditRecord]) -> anyhow::Result<()> {
    fs::create_dir_all(dir)?;
    let mut spans: Vec<Span> = Vec::with_capacity(records.len());

    for r in records {
        let name = format!("capability.{}", r.capability_id);
        let start = r.timestamp.timestamp_nanos_opt().unwrap_or(0) as u64;
        let end = start + (r.execution_result.duration_ms.unwrap_or(0) as u64) * 1_000_000;
        spans.push(Span {
            trace_id: trace_id_16(&r.intent_id),
            span_id: span_id_8(&r.audit_id),
            trace_state: String::new(),
            parent_span_id: Vec::new(),
            name,
            kind: SpanKind::Internal as i32,
            start_time_unix_nano: start,
            end_time_unix_nano: end,
            attributes: vec![
                kv("intent.id", &r.intent_id),
                kv("capability.id", &r.capability_id),
                kv("audit.id", &r.audit_id),
                kv("platform", &r.target.platform.to_string()),
            ],
            dropped_attributes_count: 0,
            events: vec![],
            dropped_events_count: 0,
            links: vec![],
            dropped_links_count: 0,
            status: None,
            flags: 0,
        });
    }

    let req = ExportTraceServiceRequest {
        resource_spans: vec![opentelemetry_proto::tonic::trace::v1::ResourceSpans {
            resource: Some(Resource {
                attributes: vec![kv("service.name", "binderd")],
                dropped_attributes_count: 0,
            }),
            scope_spans: vec![ScopeSpans {
                scope: None,
                spans,
                schema_url: String::new(),
            }],
            schema_url: String::new(),
        }],
    };

    let mut buf = Vec::new();
    req.encode(&mut buf)?;
    let file = dir.join(format!("otlp-{}.proto", chrono::Utc::now().format("%Y-%m-%d")));
    fs::write(file, buf)?;
    Ok(())
}

fn kv(k: &str, v: &str) -> KeyValue {
    KeyValue {
        key: k.to_string(),
        value: Some(AnyValue {
            value: Some(Value::StringValue(v.to_string())),
        }),
    }
}

fn trace_id_16(seed: &str) -> Vec<u8> {
    use sha2::{Digest, Sha256};
    let h = Sha256::digest(seed.as_bytes());
    h[..16].to_vec()
}

fn span_id_8(seed: &str) -> Vec<u8> {
    use sha2::{Digest, Sha256};
    let h = Sha256::digest(seed.as_bytes());
    h[..8].to_vec()
}
```

- [ ] **Step 3: 运行 traces 单测**

Run:

```bash
cargo test -p binderctl --test evidence_pack traces_export_writes_otlp_proto
```

Expected: PASS。

---

### Task 7: 目录结构组装（policy/benchmark/README）+ 文件 hash 收集

**Files:**
- Create: `bin/binderctl/src/evidence/pack.rs`
- Create: `bin/binderctl/src/evidence/pack.rs`（会调用 audit/metrics/traces/manifest）

- [ ] **Step 1: 定义 pack 的临时根目录结构**

固定目录结构（对应 PRD）：

```
<tmp>/evidence/
  manifest.json
  audit/records.jsonl
  audit/chain-summary.json
  audit/seal-YYYY-MM-DD.sig
  traces/otlp-YYYY-MM-DD.proto
  metrics/prometheus-snapshot.txt
  metrics/slo-report.md
  benchmark/adversarial-summary.md
  benchmark/policy-coverage.md
  policy/policy@<version>.yaml
  policy/capability-registry@<version>.snapshot.json
  README.md
```

- [ ] **Step 2: 实现 policy snapshot（capability registry）**

在 pack 组装阶段通过 RPC `list_capabilities` + `get_capability` 拉取并写成 JSON（按 capability id 排序，字段完整）。

- [ ] **Step 3: 生成 benchmark 与 README.md（确定性内容）**

生成内容固定为“说明文件”（不依赖外部数据源），但必须可校验（hash 进 manifest）：
- `metrics/slo-report.md`：列出 PRD 中 SLO 表，作为“此包的解释”
- `benchmark/*`：写入“本包不含 benchmark 原始运行结果；如需请在 reports/ 路径另行归档”的明确文案
- `README.md`：写入 PRD 的 RMF/EU 映射表（静态）

- [ ] **Step 4: 收集文件 hash 树并生成 manifest**

对 `<tmp>/evidence/**`（除 `manifest.json` 本身）逐文件计算：
- `sha256`：hex
- `size`：字节数
写入 `Manifest.files`，key 为相对路径（如 `audit/records.jsonl`）。

---

### Task 8: tar.zst 封包 + manifest 签名 + seal 文件

**Files:**
- Create: `bin/binderctl/src/evidence/pack.rs`
- Modify: `bin/binderctl/src/evidence/audit.rs`（写 seal）

- [ ] **Step 1: 生成 audit daily seal**

语义：对“本次导出时间窗内最后一条记录的 `hash`（hex string）”做 Ed25519 签名，输出到：

`audit/seal-<YYYY-MM-DD>.sig`（内容为 base64(signature bytes) + `\n`）。

- [ ] **Step 2: 生成并签名 manifest**

用 `signing::load_or_create_keypair()`：
- keychain 成功 → `key_id` 形如 `keychain:binder-audit-ed25519`
- 失败 → 从 env `BINDER_AUDIT_SIGNING_KEY_B64` 读取，`key_id` 形如 `env:binder-audit-ed25519`

写 `manifest.json`（`serde_json::to_vec_pretty`）。

- [ ] **Step 3: tar + zstd 输出**

实现 `build_pack(out_tar_zst, opts, rpc_url)`：
- 创建临时目录
- 组装目录结构与文件
- `tar::Builder` 将 `<tmp>/evidence` 打为 tar（流式）
- `zstd::stream::Encoder` 压缩到 `out_tar_zst`

---

### Task 9: binderctl 命令接入（evidence pack / evidence verify）

**Files:**
- Modify: [binderctl main.rs](file:///Users/hyx/workspace/android-binder-agent/bin/binderctl/src/main.rs)
- Create: `bin/binderctl/src/evidence/verify.rs`

- [ ] **Step 1: 增加 Clap 子命令**

新增命令形态（与 PRD 对齐）：

```bash
binderctl evidence pack \
  --since 2026-04-01T00:00:00Z \
  --until 2026-05-01T00:00:00Z \
  --include audit,traces,metrics,benchmark,policy \
  --sign \
  --output evidence-2026-04.tar.zst

binderctl evidence verify --input evidence-2026-04.tar.zst
```

- [ ] **Step 2: pack 子命令调用 build_evidence_pack**

RPC URL 沿用 binderctl 现有 `--url` 默认值逻辑。

- [ ] **Step 3: verify 子命令实现离线校验**

`verify_pack(path)` 要做：
1) 解压 zstd → 解 tar 到临时目录
2) 检查必备文件存在
3) 读取 `manifest.json`，对每个 listed file 重新计算 sha256/size 并比对
4) 从 `manifest.public_key_b64` 取公钥并验签 `manifest.signature_b64`
5) 输出 ok/failed 与 failure 原因（作为 CLI exit code）

---

### Task 10: 回归测试（生成→验签→篡改失败）

**Files:**
- Create/Modify: `bin/binderctl/tests/evidence_pack.rs`

- [ ] **Step 1: 增加“端到端生成并 verify 成功”的测试**

测试策略：不依赖真实 binderd，使用本地构造 records + 直接调用 pack builder 的“离线入口”（pack builder 支持传入 records 的测试专用函数）。

新增一个测试专用函数（在 `pack.rs` 里 `pub(crate)` 暴露给 test）：

```rust
pub(crate) fn build_pack_from_records_for_tests(
    out_tar_zst: &std::path::Path,
    records: Vec<binder_schemas::audit::AuditRecord>,
) -> anyhow::Result<()>;
```

测试步骤：
1) 构造两条 hash chain 正确的 records
2) build_pack_from_records_for_tests 输出 tar.zst
3) verify_pack 返回 Ok

- [ ] **Step 2: 增加“篡改后 verify 失败”的测试**

篡改策略：
1) 解包到临时目录
2) 修改 `metrics/prometheus-snapshot.txt` 追加一个字节
3) 不改 manifest
4) 重新打包（tar.zst）
5) verify_pack 必须返回 Err（或 Ok(false)），错误包含 `sha256_mismatch`

- [ ] **Step 3: 跑 binderctl 全量测试**

Run:

```bash
cargo test -p binderctl --locked
```

Expected: PASS。

---

### Task 11: 工作区门禁回归（fmt / diff-check / 定向测试）

**Files:** none

- [ ] **Step 1: 格式化检查**

Run:

```bash
cargo fmt --all -- --check
```

- [ ] **Step 2: diff whitespace 检查**

Run:

```bash
git diff --check
```

- [ ] **Step 3: 定向 build + test**

Run:

```bash
cargo test -p binderctl --locked
cargo build --workspace
```

Expected: 全部 PASS。

---

## Plan Self-Review

- 覆盖 PRD 结构：包含 `manifest.json`、`audit/`、`traces/`、`metrics/`、`benchmark/`、`policy/` 与 `README.md` 的落盘与封包。
- 覆盖签名策略：优先 keychain，失败降级 env（符合你选择的 C）。
- 覆盖回归：生成→验签→篡改失败三件套。
- 避免“运行时接 OTel/Prometheus”重改：traces/metrics 均由 audit 派生（符合你选择的 1）。


---

## 实施进度 (2026-06-01)

实现已完成；本节记录与计划原文的差异与验收结果。

### 实现状态（tasks 1–11 全部闭环）

| Task | 描述 | 状态 | 备注 |
| --- | --- | --- | --- |
| 1 | 依赖与模块骨架 | ✅ | `keyring` 默认 features（v2 走 `platform-all`），workspace `ed25519-dalek` 启用 `rand_core` |
| 2 | manifest + canonical JSON + hash 树 | ✅ | `evidence/manifest.rs` 完整 |
| 3 | Keychain + env 降级签名 | ✅ | `evidence/signing.rs` 完整；测试用 `Keypair::generate_for_tests` |
| 4 | 审计 JSONL + chain summary | ✅ | `evidence/audit.rs` 完整 |
| 5 | metrics 派生 Prometheus snapshot | ✅ | `evidence/metrics.rs` 完整 |
| 6 | traces 派生 OTLP proto | ✅ | `evidence/traces.rs` 完整；稳定文件名 `otlp-traces.proto` |
| 7 | 目录结构 + hash 树 | ✅ | `evidence/pack.rs::build_manifest` |
| 8 | tar.zst 封包 + 签名 + seal | ✅ | `evidence/pack.rs::tar_zst_dir` + `write_seal` |
| 9 | CLI 接入 `evidence pack` / `evidence verify` | ✅ | `bin/binderctl/src/main.rs::EvidenceAction` |
| 10 | 端到端回归测试 | ✅ | `bin/binderctl/tests/evidence_pack.rs` 新增 3 用例：roundtrip / 篡改失败 / 必备文件齐备 |
| 11 | 工作区门禁 | ✅ | `cargo fmt -p binderctl`、`git diff --check`、`cargo test -p binderctl`（21/21 PASS）；`cargo clippy -p binderctl` 0 errors（workspace 级别 4 个 preexisting 警告位于 `crates/binder-core/`，不在本 PR 范围） |

### 验收标准与结果

| 维度 | 目标 | 结果 |
| --- | --- | --- |
| 端到端 roundtrip | `build → verify` Ok | ✅ |
| 篡改检测 | 改 metric 后 `verify` Err 且消息含 `sha256_mismatch` | ✅ |
| 必备文件 | manifest/audit/traces/metrics/policy/benchmark/README 全部非空 | ✅ |
| CLI 形态 | `binderctl evidence pack --since --until --include --sign --output` 与 `evidence verify --input` | ✅ |
| 签名策略 | keychain 优先 / env 降级，Ed25519 | ✅ |
| Hash 树 | 缺文件 / 改字节 / 增文件 均能在 verify 阶段被拒 | ✅ |

### 实现与原计划的差异

1. **新增 `build_pack_from_records_with_keypair`**：原 plan Task 10 提到 `build_pack_from_records_for_tests`，本实现把它提升为公开 API（带 keypair 注入），公开 `build_pack_from_records` 仍走 `load_or_create_keypair`。
2. **稳定 OTLP 文件名**：trace 输出由 `otlp-YYYY-MM-DD.proto` 改为 `otlp-traces.proto`，方便 manifest hash 树确定。
3. **未实现 RPC `export_audit_logs_range`**：依 plan Task 4 Step 1 决策，本地按 timestamp 过滤；binderd 侧无新增 RPC。
4. **policy/benchmark 目录以 readme 占位**：原 plan Task 7 Step 2 提到从 binderd 拉取 registry snapshot，本实现保守以静态 readme 占位（避免在 binderctl 端引入 registry schema 依赖），由后续 PR 接入。

### 后续可推进项（不在本 PR）

- binderd 端 `export_audit_logs_range(since, until, limit)` RPC，避免 binderctl 拉全量。
- `policy/registry@<version>.snapshot.json` 真实拉取并打包。
- `benchmark/adversarial-summary.md` / `policy-coverage.md` 真实数据。
- binder-mcp 暴露 `evidence pack` / `verify` 为 MCP tool。
