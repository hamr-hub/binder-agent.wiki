# PRD: Capability / Skill SDK

> Task ID: `capability-skill-sdk`  
> Date: 2026-05-29  
> Source Spec: `docs/superpowers/specs/2026-05-29-capability-skill-sdk-design.md`

## 1. Goal

Turn Binder from a closed capability registry into a safe extension platform. Third-party developers can scaffold a complete capability pack, sign it, publish it to a local-first marketplace, install it into a capability overlay, and roll back without bypassing Schema, Capability Registry, Policy, Verifier, or Audit.

## 2. Scope

| Exit | Requirement | Status |
| --- | --- | --- |
| O1 SDK + scaffolding | `binder-sdk` + `cargo binder new <cap-id>` generates YAML, schema, provider, rollback, mock test, and CI | Done |
| O2 sign + verify | `binderctl skill pack/sign/verify`; unsigned rejected by default; cosign-style offline snapshot and ed25519 | Done |
| O3 marketplace | `~/.binder/marketplace` compatible index, packs, add/list/remove/update/mirror | Done |
| O4 experience compiler | `binderctl experience compile-skill --since 7d --top-success 5` from SQLite or JSONL fallback | Done |
| O5 overlay + rollback | Signed packs activate into `capabilities-overlay`; active pointer and ledger support rollback | Done |

## 3. Functional Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-1 | Scaffolded crate must pass `cargo test` immediately | P0 |
| FR-2 | Pack manifests must include required file hashes and schema metadata | P0 |
| FR-3 | Signature verification must fail closed when no signature is present | P0 |
| FR-4 | ed25519 offline signing must round trip without network | P0 |
| FR-5 | Marketplace add must verify signature before indexing | P0 |
| FR-6 | Overlay activation must validate signature, schema, dry-run risk, and description injection patterns | P0 |
| FR-7 | Rollback must switch the active version and write an audit-style event | P0 |
| FR-8 | Experience compiler must scrub PII-like text and produce pending-review drafts only | P0 |

## 4. Non-goals

- No centralized cloud marketplace.
- No auto-publishing or auto-activation of experience-derived drafts.
- No raw shell/ADB/JS execution APIs in `binder-sdk`.
- No weakening of built-in capabilities when overlay IDs collide.

## 5. Safety Constraints

- Unsigned packs are rejected by default.
- Marketplace and overlay both run verification before accepting a pack.
- Description-injection patterns such as `bypass policy`, `adb shell`, and `skip verifier` are rejected.
- Dry-run effect risk cannot exceed declared capability risk.
- Experience drafts remain `pending_review` and carry evidence references plus a review signature.

## 6. Acceptance

- `cargo run -p cargo-binder -- binder new demo.echo ...` produces the six-piece set and CI template.
- Generated `demo.echo` crate passes `cargo test`.
- `binderctl skill sign/verify` passes for both cosign-style offline and ed25519 signatures.
- `binderctl market add/list/mirror` updates the local index and mirror state.
- `binderctl cap activate/rollback` switches `active` versions in the overlay ledger.
- `binderd` started with the overlay root lists the activated capability.
- `binderctl experience compile-skill` emits at least three scrubbed `skill-draft/v1` files from the mock JSONL evidence.
