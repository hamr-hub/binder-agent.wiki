# Acceptance Report: Capability / Skill SDK

> Task ID: `capability-skill-sdk`  
> Date: 2026-05-29  
> Source Spec: `docs/superpowers/specs/2026-05-29-capability-skill-sdk-design.md`

## 1. Result

Pass. The implementation covers SDK scaffolding, pack/sign/verify, local marketplace, experience-to-skill drafts, overlay activation, rollback, and runtime loading by `binderd`.

## 2. Evidence

| Check | Result |
| --- | --- |
| `cargo test -p binder-sdk --locked` | Pass: 3 tests |
| `cargo test -p binder-core skill --locked` | Pass: 5 selected tests |
| `cargo test -p binder-core marketplace --locked` | Pass: marketplace round trip |
| `cargo test -p binder-core capability_overlay --locked` | Pass: activate + rollback |
| `cargo test -p binder-core --lib --locked` | Pass: 97 tests |
| JSON schema parse with `jq empty` | Pass: all 5 schemas |
| `cargo check -p binder-sdk -p binder-core -p cargo-binder -p binderctl -p binderd --locked` | Pass |
| `cargo binder new demo.echo` | Pass: generated six-piece set + CI |
| Generated `demo.echo` crate `cargo test` | Pass: mock provider round trip |
| `binderctl skill sign/verify` cosign-style offline | Pass |
| `binderctl skill sign/verify` ed25519 | Pass |
| `binderctl market add/mirror` | Pass |
| `binderctl cap activate` v1/v2 and rollback | Pass: rollback 4 ms |
| Runtime `binderd` with overlay | Pass: health showed 78 capabilities and `demo.echo` listed |
| Runtime hot reload watcher | Pass: daemon started first, then `demo.late` activated and appeared without restart |
| `experience compile-skill` mock JSONL | Pass: 3 pending-review drafts, PII scrubbed |

## 3. Evidence Paths

- `.runtime/capability-skill-sdk/demo-echo/`
- `.runtime/capability-skill-sdk/demo-echo-1.0.0.tar.zst`
- `.runtime/capability-skill-sdk/demo-echo-2.0.0.tar.zst`
- `.runtime/capability-skill-sdk/marketplace/index.json`
- `.runtime/capability-skill-sdk/marketplace/mirror-state.json`
- `.runtime/capability-skill-sdk/overlay/ledger.json`
- `.runtime/capability-skill-sdk/drafts/pending-review-list.json`

## 4. Notes

- The environment does not have a real `cosign` binary or OIDC session, so `--key cosign` uses the implemented offline Sigstore snapshot verifier. ed25519 provides the offline cryptographic fallback.
- `binderd` now loads active overlay capabilities at startup and hot-reloads on overlay ledger changes by rebuilding and swapping the registry snapshot.
