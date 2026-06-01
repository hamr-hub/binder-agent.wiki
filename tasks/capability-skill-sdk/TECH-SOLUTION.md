# Tech Solution: Capability / Skill SDK

> Task ID: `capability-skill-sdk`  
> Source: `docs/superpowers/specs/2026-05-29-capability-skill-sdk-design.md`

## 1. Architecture

The implementation is split into five small surfaces:

| Layer | Files | Responsibility |
| --- | --- | --- |
| SDK | `crates/binder-sdk/` | Provider trait, mock runtime, scaffolding templates |
| Cargo plugin | `bin/cargo-binder/` | `cargo binder new/build/test/pack` entrypoint |
| Pack/sign/verify | `crates/binder-core/src/skill.rs` | Tar.zst pack, manifest hashes, cosign-style offline and ed25519 signatures |
| Marketplace/overlay | `marketplace.rs`, `capability_overlay.rs` | Local index, mirror snapshot, active overlay ledger, rollback |
| Experience compiler | `experience_skill.rs` | SQLite/JSONL mining, PII scrub, pending-review skill drafts |

## 2. Data Contracts

New schemas:

- `schemas/capability-pack-manifest.schema.json`
- `schemas/skill-pack-manifest.schema.json`
- `schemas/marketplace-index.schema.json`
- `schemas/capability-version-ledger.schema.json`
- `schemas/skill-draft.schema.json`

Pack layout follows the spec:

```text
MANIFEST.json
capability.yaml
schema.json
src/lib.rs
tests/mock.rs
binder-skill.json
docs/            optional
mock-fixtures/   optional
SIGNATURES/      optional
```

## 3. Runtime Flow

```text
cargo binder new
  -> generated crate cargo test
  -> binder skill pack
  -> binder skill sign
  -> binder skill verify
  -> binder market add/mirror
  -> binder cap activate
  -> binderd startup loads active overlay
  -> binder cap rollback if needed
```

`binderd` loads active overlay capabilities before freezing the first registry snapshot, then runs a lightweight ledger watcher. When `ledger.json` changes, it rebuilds the registry from built-in capabilities plus active overlays and swaps the snapshot. Reload failures are fail-closed: the daemon keeps serving the previous registry.

## 4. Signature Strategy

- `--key ed25519:<path>` loads or creates a local ed25519 seed and signs the pack SHA-256.
- `--key cosign` writes a local offline Sigstore-compatible snapshot signature because the validation environment has no `cosign` binary or OIDC session. Verification requires offline mode and root-fingerprint match.

## 5. Attack Rejection

The validation gate rejects:

- unsigned pack
- wrong key or mismatched pack hash
- invalid `schema.json`
- dry-run effect risk above declared capability risk
- reserved capability ID collision
- description injection patterns

## 6. Verification Commands

```bash
cargo test -p binder-sdk --locked
cargo test -p binder-core skill --locked
cargo test -p binder-core marketplace --locked
cargo test -p binder-core capability_overlay --locked
cargo check -p binder-sdk -p binder-core -p cargo-binder -p binderctl -p binderd --locked
```
