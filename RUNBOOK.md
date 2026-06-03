# Operations Runbook

> Production on-call playbook for `binderd` (AI Intent Binder daemon). Aligned
> with `docs/Observability.md` (SLOs) and `docs/CI-CD.md` (release flow).

This runbook is intentionally short. Each section tells the on-call engineer
**what to look at first**, **how to recover**, and **when to escalate**.

## 0. First minute — what is the symptom?

| Symptom | Jump to |
|---|---|
| Daemon won't start / OOMs / crashes in the first 30s | [§1 Startup](#1-startup-failures) |
| `binderctl health` returns `not ok` | [§2 Health](#2-health-check-failures) |
| Latency P95 > 1500ms (alert fired) | [§3 Latency](#3-latency-degradation) |
| `binder_audit_commit_total` failing | [§4 Audit](#4-audit-write-failures) |
| Android Host Adapter disconnected | [§5 Adapter](#5-adapter-disconnect) |
| SQLite errors / `database is locked` | [§6 Storage](#6-sqlite-issues) |
| Security alert (Ed25519 mismatch, replay attempt) | [§7 Security](#7-security-events) |

## 1. Startup failures

**Symptom:** systemd / docker reports `Exited (1)` within 10s of starting.

```bash
journalctl -u binderd -n 200 --no-pager
docker logs --tail 200 binderd
```

Common causes (in order of frequency):

1. **Port already in use.** `ss -ltnp | grep 5010` → kill or change `BINDER_BIND_ADDR`.
2. **Permission denied on `BINDER_AUDIT_DB`.** Default `/var/lib/binder/audit.db` is
   owned by `binder:binder`. Verify with `ls -la /var/lib/binder/`.
3. **Migration mismatch.** `database has newer schema` → a newer binderd wrote the
   DB. Roll the daemon to the matching release, or restore from backup.
4. **OpenAI key missing.** `OPENAI_API_KEY not set` is a warning, not fatal. Only
   blocks `chat` calls.

## 2. Health check failures

```bash
binderctl health
curl -fsS http://127.0.0.1:5010 -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","method":"health","id":1}'
```

The `health` RPC returns `{status, ready, version, uptime_secs, report}`.
For audit integrity and SQLite page health, run `binderctl diagnose`; it adds
`audit_db_quick_check`, paged `audit_chain_full_verify`, and
`audit_checkpoint_verify`.

## 3. Latency degradation

Check the OTel/Jaeger trace for the slow span first.

- `intent.execute` slow → look at adapter host (Android ADB congestion).
- `adapter.precheck` slow → device UI dump taking too long; check device liveness.
- `policy.decide` slow → policy compilation regression; bisect with `git bisect`.

## 4. Audit write failures

The hash-chain is a hard guarantee: if the chain breaks, every
`verify_audit_logs` call after the break returns false. **Never edit
`audit.db` by hand.**

- **Disk full.** `df -h /var/lib/binder` → extend volume; rotate WAL files
  (`sqlite3 audit.db 'PRAGMA wal_checkpoint(TRUNCATE)'`).
- **Hash chain or checkpoint broken.** Run `binderctl audit verify`. The
  response separates `hash_chain_ok` and `checkpoint_ok`; either false means
  the audit evidence is not production-trustworthy. Export with
  `binderctl audit export` for the security team. Re-initializing the chain is
  irreversible.

## 5. Adapter disconnect

The Android host adapter talks to binderd over `http://127.0.0.1:5011`. If
the device is unplugged, every RPC through it stalls. Phase 3 adds a circuit
breaker (closed→open after 5 consecutive failures); until then:

```bash
# Confirm
binderctl list_adapters
# Expect: [{ "name": "android", "status": "unreachable" }]
adb -s <serial> reverse tcp:5011 tcp:5011
```

## 6. SQLite issues

Phase 2b turned on `journal_mode=WAL`, `synchronous=NORMAL`, and
`busy_timeout=5000` for every database. If you still see `database is
locked`:

```bash
sqlite3 /var/lib/binder/audit.db 'PRAGMA wal_checkpoint(TRUNCATE);'
```

If WAL files (`audit.db-wal`, `audit.db-shm`) are left behind, the daemon
was killed mid-write; SQLite will replay on next open.

## 7. Security events

Alerts to expect (Phase 1 wires the on-disk signals; the alerts themselves
land in `docs/CI-CD.md` once OTel is in place):

- **Audit chain mismatch.** Treat as a potential compromise. Page the
  security team; do not restart the daemon until the chain is exported.
- **Replay attempt detected** (`seen_intent_nonce` table). The intent is
  rejected; the audit row still records `policy_decision=deny`. Expected
  during development; a sudden spike is suspicious.
- **Auth failure** (Unix socket peer not in `BINDER_RPC_ALLOWED_UIDS`).
  Logs `auth.peer_denied`; check the caller's identity.

## 8. Routine operations

- **Reload capabilities.** Capabilities are picked up on restart. To hot-
  reload, send `SIGTERM` and let the new config land before the next start.
  Phase 1 will add an SIGHUP-triggered hot reload.
- **Rotate audit key.** Bump `BINDER_AUDIT_SIGNING_KEY` for new checkpoints
  and retain the old public key with the incident record. Existing checkpoint
  signatures remain tied to the key that produced them.
- **Database backup.** `sqlite3 audit.db ".backup /var/backups/audit-$(date +%F).db"`.
  The `.backup` command respects WAL and is safe to run while binderd is
  serving traffic.

## 9. Escalation

- **PagerDuty:** NOC rotation, paged on `binder_adapter_up == 0` for 30s
  or any audit commit failure.
- **Slack:** `#binder-oncall` for chat, `#binder-incidents` for declared
  incidents.
- **Wiki:** `https://github.com/hamr-hub/binder-agent/wiki/RUNBOOK` (mirror).
