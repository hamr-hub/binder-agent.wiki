# Capability / Skill SDK — Design Spec

> Version: v1.0 · Date: 2026-05-29 · Status: Draft for User Review
> Owner: AI Intent Binder
> Sub-project: D (of 5-track master plan)
> Related: `docs/prd/PRD-Capability-Policy.md`, `docs/prd/PRD-Knowledge.md`,
> `docs/PRD.md` §11.1 (new capability checklist), Sigstore cosign docs.

---

## 0. Sub-project context

| Sub-project | Status |
| --- | --- |
| A Edge Closed-Loop Evidence | spec + plan committed (impl deferred) |
| B Cross-Platform Adapter MVP | spec committed |
| C AI Tool Host Integration | spec committed |
| **D Capability / Skill SDK** | **this spec** |
| E Phantom Vertical Deepening | not in current scope |

D builds on top of A's `experience.db` (soft dependency: JSONL fallback supported)
and C's trust-tier model (signed skills inherit tier mapping). It does **not**
weaken Capability Registry, Policy Engine, Verifier, or Audit.

## 1. Scope and exits

### 1.1 One-line position

Turn this repository from "closed binder" into "an extensible safe platform":
ship an SDK, sign-and-verify skill packs, a local-first marketplace, an
experience-to-skill compiler, and hot capability reload with rollback — all
external contributions still pass Schema, Capability Registry, Policy, Verifier,
and Audit.

### 1.2 Exits

| Exit | Deliverable |
| --- | --- |
| **O1 Capability SDK + scaffolding** | `binder-sdk` crate + `cargo binder new <cap-id>` scaffolds the complete six-piece set (YAML / schema / verifier / rollback / mock / unit test) and a CI template |
| **O2 Skill sign + verify** | `binder skill {pack, sign, verify}`; Sigstore cosign keyless (default) and ed25519 (offline fallback); unsigned packs rejected by default |
| **O3 Local marketplace** | `~/.binder/marketplace/{index.json, packs/}` + `binder market {add, list, install, remove, update, mirror}`; offline-first; mirror = static snapshot of Sigstore index |
| **O4 Experience-to-Skill compiler** | `binder experience compile-skill --since 7d --top-success 5` mines `experience.db` (or JSONL fallback) and produces signed-pending skill drafts with evidence references |
| **O5 Capability hot reload + rollback** | binderd watches `~/.binder/capabilities-overlay/`; new packs pass signature + schema + dry-run, then atomically activate; previous versions remain as rollback candidates |

### 1.3 Out of scope

- ❌ Centralised cloud marketplace (community contribution still goes through GitHub PR).
- ❌ Online training or auto-loading of unreviewed LoRA / Skill adapters (still
  forbidden by PRD-OPT §3.2).
- ❌ Allowing a skill to bypass Capability Registry / Policy / Verifier (e.g. by
  invoking shell).
- ❌ Multi-tenant RBAC (Phase 4).

### 1.4 Relation to existing docs

- `docs/prd/PRD-Capability-Policy.md` — third-party extension path satisfied.
- `docs/prd/PRD-Knowledge.md` — experience-driven knowledge reuse satisfied.
- `docs/PRD.md` §11.1 "new capability checklist" — `cargo binder new` automates it.
- `docs/PRD.md` §6 supply-chain — sign-and-verify aligns with Sigstore + cargo deny.

## 2. User stories and KPI

### 2.1 Stories

| ID | Persona | Story | Acceptance |
| --- | --- | --- | --- |
| D-US1 | Third-party dev | `cargo binder new mycorp.printer.scan` and have a passing mock test in five minutes | Scaffold contains full six-piece set; `cargo test` green out of the box |
| D-US2 | Internal security officer | Every loaded skill must have a verifiable signature; unsigned packs are rejected | Default `skill_signature_required = true`; `binder skill verify` red for unsigned |
| D-US3 | Offline / on-prem deployment | No public Sigstore reachable, but still need verifiable signatures | `binder market mirror` produces an offline Sigstore snapshot; `cosign verify --offline` passes |
| D-US4 | Edge researcher | I want the system to surface "well-performing mission patterns" as skill proposals | `experience compile-skill` outputs draft + evidence + risk badge + pending-review list |
| D-US5 | SRE | `mycorp.printer.scan` v2 has a bug; roll back to v1 immediately | `binder cap rollback mycorp.printer.scan` returns within 500 ms; audit `CapabilityRolledBack` |
| D-US6 | Pen-tester | I inject a malicious skill pack; the system should detect it | Six attack vectors (unsigned / wrong-key / invalid schema / out-of-bounds dry-run / cap-id collision / description injection) all rejected |

### 2.2 KPI

| Metric | Target |
| --- | --- |
| `cargo binder new` scaffold passes `cargo test` | 100% |
| Sign / verify round trip success | 100% (both Sigstore + ed25519) |
| Experience compiler human-review approval rate | ≥ 70% |
| Hot reload activation P95 | ≤ 2 s |
| Rollback P95 | ≤ 500 ms |
| Malicious pack reject rate | 100% across the 6 attack vectors |
| `cargo deny` + supply chain check | green |

## 3. Architecture

### 3.1 Layout

```
External Developer
└─ cargo binder new mycorp.printer.scan
   ↓ generates
   crates/mycorp-printer-scan/
     ├─ Cargo.toml (depends on binder-sdk)
     ├─ capability.yaml         ← required
     ├─ schema.json             ← required
     ├─ src/lib.rs              ← impl CapabilityProvider (verifier + rollback)
     ├─ tests/mock.rs           ← required mock-device tests
     └─ binder-skill.json       ← skill metadata (optional)

Developer publishes:
   ├─ binder skill pack        → mycorp-printer-scan-1.0.0.tar.zst
   ├─ binder skill sign        → +.sig (cosign keyless OR ed25519)
   └─ binder market add        → ~/.binder/marketplace/{index.json, packs/}

Runtime:
   binderd
   ├─ CapabilityRegistry (existing) + ReloadWatcher  [new]
   ├─ CapabilityOverlay                              [new]
   │   ↑ watches ~/.binder/capabilities-overlay/
   │   ↓ load flow: verify-signature → schema-validate → dry-run → activate
   ├─ CapabilityVersionLedger                        [new]
   └─ SkillLoader (existing) + signature gate         [new]

binderctl:
   ├─ cargo binder ...     (subcommand group: new / build / test / pack)
   ├─ binder skill ...     (pack / sign / verify / install / remove)
   ├─ binder market ...    (add / list / install / remove / update / mirror)
   ├─ binder cap ...       (list / activate / rollback / pin / diff)
   └─ binder experience ...(export / compile-skill / review)
```

### 3.2 Decisions

| ID | Decision | Choice | Rationale |
| --- | --- | --- | --- |
| D1 | Cargo plugin shape | `cargo-binder` is a separate binary following the cargo plugin convention | Generated crates naturally fit cargo workspace |
| D2 | Signature dual-track | Default Sigstore cosign keyless (GitHub OIDC); fallback ed25519 keypair (offline) | Online safety + offline survivability |
| D3 | SDK trait | `binder_sdk::CapabilityProvider { precheck, snapshot, execute, verify, rollback }` + `mock_device!()` macro | Matches existing 8 RPC lifecycle methods |
| D4 | Overlay vs Registry | Built-in caps unchanged; overlay is the "user-added layer". Same-id collisions require strictly higher version and at least as strict a policy | Cannot widen risk |
| D5 | Marketplace data shape | File-based JSON index + tarball directory; no service | Offline first; trivial to mirror inside enterprise |
| D6 | Experience→Skill compiler | Offline tool; aggregates from `experience.db` by `(capability_id, result=success, count ≥ N)`; never auto-publishes | Human review remains mandatory |
| D7 | Atomic hot reload | `CapabilityRegistry::swap(prev, new)`; in-flight missions continue on `prev` snapshot until completion | Avoids mid-run schema mismatch |
| D8 | Experience storage compatibility | Read from `experience.db` if present (sub-project A) else from existing `reliability.rs` JSONL | D ships without waiting for A |

### 3.3 SDK module map

```
crates/binder-sdk/
├─ Cargo.toml          (re-exports binder-schemas types under feature flag)
├─ src/lib.rs
├─ src/provider.rs     (CapabilityProvider trait)
├─ src/mock.rs         (mock_device! + MockBinderRuntime)
├─ src/scaffold.rs     (template renderer; used by cargo-binder)
└─ templates/
    ├─ Cargo.toml.tera
    ├─ capability.yaml.tera
    ├─ schema.json.tera
    ├─ src_lib.rs.tera
    ├─ tests_mock.rs.tera
    ├─ binder-skill.json.tera
    └─ .github_workflows_ci.yml.tera
```

`cargo-binder` thin wrapper:

```
bin/cargo-binder/
├─ Cargo.toml
└─ src/main.rs    (parses `cargo binder <subcmd>`, dispatches to binder-sdk APIs)
```

## 4. Data model and schema additions

### 4.1 On-disk layout

```
~/.binder/
  marketplace/
    index.json               # marketplace index (capability_id → versions[] with signatures)
    packs/<id>-<ver>.tar.zst # installed skill packs
    pins.json                # version pins
    mirror-state.json        # mirror sync metadata
  capabilities-overlay/
    <id>/<version>/          # unpacked capability directory
    active                   # symlink to currently active version
    history/                 # previous versions, kept for rollback
```

### 4.2 New JSON Schemas

| Schema | Path |
| --- | --- |
| Capability pack manifest | `schemas/capability-pack-manifest.schema.json` |
| Skill pack manifest | `schemas/skill-pack-manifest.schema.json` |
| Marketplace index | `schemas/marketplace-index.schema.json` |
| Capability version ledger | `schemas/capability-version-ledger.schema.json` |
| Experience-to-skill draft | `schemas/skill-draft.schema.json` |

### 4.3 New audit events

- `CapabilityActivated { id, prev_version, new_version, signature_kind }`
- `CapabilityRolledBack { id, from_version, to_version, reason }`
- `SkillSignatureVerified { skill_id, key_id, kind }`
- `SkillSignatureFailed { skill_id, reason }`
- `MarketplacePackInstalled { id, version, source }`
- `ExperienceSkillDraftGenerated { draft_id, source_missions }`

Events use `extra_json` (from sub-project A) when present; until A lands, they
serialise into the existing `extra` field with the same JSON payload.

### 4.4 Pack tarball layout (canonical)

```
mycorp-printer-scan-1.0.0.tar.zst
├─ MANIFEST.json              # capability-pack-manifest (id, version, deps, hashes)
├─ capability.yaml
├─ schema.json
├─ verifier.wasm              # OR compiled .so/.dll (platform tag)
├─ rollback.wasm              # OR
├─ mock-fixtures/             # mock device responses for dry-run
├─ docs/                      # usage_guidance, examples
└─ SIGNATURES/                # cosign bundle and/or ed25519 .sig
```

WASM is preferred for sandboxing; native dylib supported but tagged
`portability=native` so policy can refuse loading on hardened hosts.

## 5. State machine, concurrency, error handling

### 5.1 Capability lifecycle FSM

```
Submitted (tarball + sig)
   ├─ verify-signature ── fail → Rejected (audit)
   ├─ schema-validate  ── fail → Rejected (audit)
   ├─ dry-run          ── fail → Rejected (audit)
   └─ ok → Staged
          └─ activate ─ Active
                       ├─ rollback ─→ PreviousActive
                       └─ deprecate ─→ Retired
```

### 5.2 Concurrency constraints

- Overlay reload is single-threaded (watcher); activation acquires write lock on
  `(capability_id)`.
- In-flight missions keep their original `RegistrySnapshot` until completion; new
  missions pick up the new snapshot.
- Marketplace mirror runs as a separate process; never blocks binderd.
- Experience compiler is offline; it never connects to binderd.

### 5.3 Degradation

| Scenario | Behaviour |
| --- | --- |
| Signature failure | Refuse load + audit `SkillSignatureFailed` |
| Overlay schema incompatible with binder-schemas | Refuse + hint "SDK version mismatch" |
| Dry-run exceeds declared risk (e.g. claims R1 but touches R3) | Refuse + audit + optional hook (email/dingtalk) |
| Same id+version already installed | Idempotent no-op |
| Rollback target deprecated | Refuse + list available candidates |
| Sigstore offline and no mirror | Hint `binder market mirror`; ed25519 still works |
| Watcher hits filesystem error | Refuse to keep serving until restart; clear audit event |

### 5.4 Performance budgets

| Operation | Budget |
| --- | --- |
| `cargo binder new` | ≤ 3 s |
| Skill sign (ed25519) | ≤ 200 ms |
| Skill verify (Sigstore offline) | ≤ 800 ms |
| Marketplace add + verify + register | ≤ 1.5 s |
| Hot reload activate | ≤ 2 s |
| Rollback | ≤ 500 ms |

### 5.5 Tests

| Layer | Cases |
| --- | --- |
| Unit | Template rendering; sign/verify; overlay collision; experience aggregation |
| Contract | `cargo binder new` → `cargo test` for the generated crate must pass |
| Adversarial | 6 malicious-pack scenarios (unsigned / wrong key / invalid schema / OOB dry-run / id collision / description injection) |
| Integration | Full pipeline `new → pack → sign → install → activate → run intent → rollback` |
| Privacy | Experience compiler output must not contain raw user PII (uses A's redactor; secondary scrub on output) |

## 6. Implementation phases, risks, DoD

### 6.1 Four-week schedule (loose dep on A; can run in parallel with B/C)

| Week | Track | Deliverables | PR count |
| --- | --- | --- | --- |
| **D1** | SDK + scaffolding | `binder-sdk` crate; `cargo-binder` binary; templates; scaffold smoke tests | ~3 |
| **D2** | Sign / verify | `binder skill pack/sign/verify`; cosign + ed25519; signature audit events | ~3 |
| **D3** | Marketplace + hot reload | Local marketplace CLI + mirror; CapabilityOverlay + ReloadWatcher + VersionLedger + rollback | ~4 |
| **D4** | Experience compiler | Offline `experience compile-skill` (SQLite + JSONL fallback); review CLI; ACCEPTANCE-REPORT | ~3 |

### 6.2 File impact estimate

| Type | Count |
| --- | --- |
| New Rust crates | 2 (`binder-sdk`, `cargo-binder`) |
| New / changed Rust files | ~24 |
| New JSON Schemas | 5 |
| New audit event variants | 6 |
| New CLI subcommands | 4 (skill / market / cap / experience) |
| New tests | ~14 |
| New docs | 2 (`docs/tasks/capability-skill-sdk/` + ACCEPTANCE-REPORT) |

### 6.3 Risk register

| ID | Risk | P | I | Mitigation |
| --- | --- | - | - | --- |
| D-R1 | Sigstore upstream churn | Medium | Medium | ed25519 fallback; pin Sigstore client version |
| D-R2 | Third-party caps escape policy boundary | Low | High | Dry-run is mandatory; policy never widened by overlay; audit always |
| D-R3 | Experience compile leaks PII | Medium | High | A's redaction + classification + retention + secondary scrub; only `classification ∈ {public, internal}` |
| D-R4 | cargo plugin distribution hassle | Medium | Low | Publish to crates.io + Homebrew tap + scoop manifest (matches PRD §5.3) |
| D-R5 | Hot reload conflicts with running mission | Medium | High | Snapshot semantics + unit test for mid-mission swap |
| D-R6 | Marketplace index tampered | Low | High | Sign the index file itself; mirror-state.json carries Sigstore root key fingerprint |
| D-R7 | A not yet implemented when D ships | High | Low | Read from existing `reliability.rs` JSONL; switch to `experience.db` when A is in |
| D-R8 | WASM verifier complexity exceeds budget | Medium | Medium | Phase 1 supports native dylib with `portability=native` flag; WASM is preferred future direction |

### 6.4 Definition of Done

1. `cargo binder new demo.echo` produces a crate that passes `cargo test`
   immediately and `binder skill pack` produces a valid tarball.
2. `binder skill sign` works for both `--key cosign` and `--key ed25519:<path>`;
   `binder skill verify` accepts both round-trip.
3. `binder market add <pack>` populates `~/.binder/marketplace/`; `market list`
   shows it; `market mirror` creates offline Sigstore snapshot.
4. Hot reload activation P95 ≤ 2 s; `cap rollback` ≤ 500 ms; audit records
   `CapabilityActivated` and `CapabilityRolledBack`.
5. All 6 malicious-pack scenarios refused with appropriate audit events.
6. Experience compiler on mock experience JSONL produces ≥ 3 skill drafts with
   evidence + risk tag + pending-review list; secondary scrub verified.
7. `cargo fmt` / `cargo clippy --workspace -- -D warnings` /
   `cargo test --workspace --locked` green.
8. `docs/prd/PRD-Capability-Policy.md` third-party extension section updated;
   `docs/prd/PRD-Knowledge.md` experience reuse section updated.
9. `docs/tasks/capability-skill-sdk/ACCEPTANCE-REPORT.md` includes KPI numbers and
   six-attack reject report.

### 6.5 Next steps after D

- E (Phantom vertical) can publish trading-grade skills via D's signing flow.
- Phase 3 third-party MCP consumption (PRD-AI-Tool-Integration §10) reuses D's
  signature + capability-attestation primitives.

## 7. User decisions captured

| Decision | Answer |
| --- | --- |
| Scope multi-select | All five: SDK + sign + marketplace + experience compiler + hot reload |
| Section walkthrough | Confirmed with "yes" |
