# Security Model

> Threat model summary, hardening posture, and disclosure policy for the
> `android-binder-agent` project. Long form: `docs/Threat-Model.md`.

## Trust boundaries

```
   ┌──────────────────────────────────────────────────────────────┐
   │                   Untrusted Input Boundary                    │
   │                                                                │
   │  LLM (Cloud) ──Intent──┐                                      │
   │  Cloud Planner ────────┤                                      │
   │  End user (chat) ──────┼──>  binderd  ──>  Host Adapter        │
   │                        │      │                                │
   │  Web/SDK clients ──────┘      │                                │
   │                               │                                │
   │                       +-------+--------+                       │
   │                       │   Local DBs    │                       │
   │                       │  audit.db etc  │                       │
   │                       +----------------+                       │
   └──────────────────────────────────────────────────────────────┘
```

Every entity **above the line** is untrusted. The binderd process is the
trust boundary: it receives intents, validates them, applies the policy,
executes via a host adapter, and writes the result to a tamper-evident
audit log.

## Hardening posture (after Phase 1-3 of the production upgrade)

| Layer | Control | Status |
|---|---|---|
| RPC transport | `127.0.0.1:5010` TCP by default; `unix:///run/binderd.sock` with SO_PEERCRED allowlist is opt-in via `BINDER_RPC_TRANSPORT=unix` | Phase 1b (P0) |
| RPC payload | jsonrpsee `set_request_timeout=30s`, `set_max_request_body_size=4 MiB` | Phase 3b (Done) |
| LLM HTTP | reqwest `timeout=30s`, `connect_timeout=10s`, no auto-redirect | Phase 3b (Done) |
| Intent validation | `jsonschema::validator_for` against capability input schema | Done |
| Policy | `PolicyEngine` allowlist + risk levels R0..R4, prompt-injection detection | Existing |
| Replay protection | `seen_intent_nonce` table with TTL (5 min default) | Done |
| Audit chain | SHA-256 hash chain, paged full-chain verification, Ed25519 checkpoint signatures | Done |
| Audit storage | SQLite WAL + NORMAL sync, busy_timeout 5s | Phase 2b (Done) |
| Audit append-only | SQLite append path, hash-chain verification, checkpoint signatures, evidence-pack manifest signing | Done |
| Release artifacts | cosign keyless signing (OIDC), CycloneDX SBOM, GitHub Release | Phase 4 (Done) |
| Dependency vetting | `cargo-deny` (licenses + bans), `cargo-audit` (RUSTSEC), Dependabot | Phase 4 (Done) |
| Code scanning | GitHub CodeQL (security-and-quality queries) | Phase 4 (Done) |
| Container hardening | Multi-stage, distroless-style, non-root UID 10001, `tini`, `HEALTHCHECK`, `.dockerignore` | Phase 6 (Done) |
| systemd hardening | `NoNewPrivileges`, `ProtectSystem=strict`, `PrivateTmp`, `MemoryDenyWriteExecute`, `CapabilityBoundingSet=` | Phase 6 (Done) |
| Binary hardening | `panic=abort`, `strip=symbols`, `debug-assertions=false`, `overflow-checks=false` | Phase 1f (Done) |
| Secrets | `OPENAI_API_KEY`, `BINDER_*` from process env, never logged | Existing |
| Redaction | Key list + E.164 phone, Chinese ID, bank card (last 4), lat/lng fuzz, screenshot.path hash | Phase 2d (Done) |

## Threat model summary

| Threat | Mitigation |
|---|---|
| Prompt injection causing destructive intent | Schema validation, policy allowlist, prompt-injection detector in `PolicyEngine` |
| Replay of a previously authorized intent | `seen_intent_nonce` table, fresh-only, TTL'd |
| Local process calling binderd RPC as root | Unix socket SO_PEERCRED allowlist (`BINDER_RPC_ALLOWED_UIDS`) — opt-in |
| Tampering with `audit.db` | `binderctl audit verify` performs paged full-chain verification plus checkpoint signature verification; export via `export_audit_logs` |
| Compromise of OpenAI credentials | Process env, not in config files; rotate via `OPENAI_API_KEY` env |
| Compromise of an LLM-extracted intent | Schema + policy + capability allowlist; **LLM never gets a shell** |
| DoS via huge RPC payload | `set_max_request_body_size=4 MiB`, per-method timeout |
| DoS via hung LLM | `Client::builder().timeout(30s)` |
| RCE via malicious capability YAML | `capabilities/*.yaml` loaded from a controlled dir; capability schema validation on load |

## Secrets policy

- **Never** commit API keys, tokens, or private keys. Pre-commit hooks
  (Phase 4 follow-up) will block these via `gitleaks` or similar.
- Read keys from the process environment (`OPENAI_API_KEY`,
  `BINDER_TACTICAL_API_KEY`).
- For production, prefer a secret manager (HashiCorp Vault, AWS SM, GCP
  Secret Manager) and load the env at process start. The systemd unit
  in `packaging/systemd/binderd.service` documents the env contract.

## Disclosure

Email `security@hamr-hub.example` (PGP key in `SECURITY-PGP.asc` when
published). Expect acknowledgement within 2 business days. We follow
coordinated disclosure with a 90-day window.

## Compliance

- **GDPR / CCPA:** Redactor strips PII before it lands in the audit log.
  `device_id` is hashed at write time (planned for Phase 2 finalization).
  See `docs/Compliance-Privacy.md`.
- **SOC 2 (planned):** Audit chain integrity, change-management, and
  dependency-review controls map to CC7.2 / CC8.1.
