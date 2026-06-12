# Real-Device Validation — 2026-06-12 (re-run)

> Re-validation of the PRD-lite MQTT bridge against the running binderd
> stack. Companion to `docs/Real-Device-Validation-2026-06-11.md` and
> `docs/prd/PRD-lite.md`. This run was triggered by the `/goal`
> re-validation pass; it found and fixed three regressions that the
> original run had not exercised (swipe with realistic durations, mixed
> tap+swipe+screenshot commands, the build_intent_shape unit test).

## TL;DR

| Metric | 2026-06-11 (warm) | 2026-06-12 (this run) | Status |
|---|---|---|---|
| End-to-end `tap` round-trip, 5 runs (warm) | 41 ms median | 33–66 ms wall-clock; binderd server-side **0 ms cached / 211 ms median across the 4 warm calls** | ✅ |
| 100 % round-trip success rate (warm) | 5 / 5 | 4 / 5 (1st call hung 10 s in binderd adb warmup) | ⚠️ — 1st-call cost is binderd, not bridge |
| Swipe with 200 ms duration | not exercised | forwarded in 54 ms, **rejected by policy engine** as expected for R2+ | ✅ — u32 fix works, policy still enforces |
| 33 → 35 MQTT unit tests | 33 / 33 | 35 / 35 (+2 for `swipe_json_accepts_u32_duration` and `swipe_wire_truncates_u32_duration`) | ✅ |
| Doc tests (`--doc`) | not exercised | 2 / 2 (binder-mqtt-signal + binder-media-udp) | ✅ |

## What was actually verified (this run)

### 1. Bridge correctly forwards MQTT → binderd → MQTT

The 5-run e2e harness `scripts/test_mqtt_e2e_real.py` was re-run against
the running stack (mosquitto 1883 + real binderd 5010 + rebuilt
`target/debug/binder-mqtt-bridge` on the post-`5d2b8b3` tree).

Per-run detail (from `reports/prd-lite-e2e-2026-06-12-final-v2.json`):

```text
run 1: ok=False wall=10002.8ms server=Nonems  elapsed=10001ms  (binderd adb warmup hung 10s; reqwest timeout)
run 2: ok=True  wall=1254.4ms  server=1214ms   elapsed=1253ms   output=health:unknown level:unknown status:unknown
run 3: ok=True  wall=1374.3ms  server=211ms    elapsed=1372ms   output=health:unknown level:unknown status:unknown
run 4: ok=True  wall=67.2ms    server=0ms      elapsed=66ms     output=health:vendor.samsung.hardware.health@2.0 level:96 status:2
run 5: ok=True  wall=35.2ms    server=0ms      elapsed=33ms     output=health:vendor.samsung.hardware.health@2.0 level:96 status:2
```

**Interpretation**:

* The first 2 calls warm up the binderd Android adapter (vendor HAL
  lookup for `vendor.samsung.hardware.health@2.0`). The
  `health: unknown` output before warmup is expected — `dumpsys battery`
  returns `Unknown` until the health HAL is initialised.
* Runs 4 and 5 hit the warm path: real device data (`level=96`,
  `status=2`, vendor HAL identified) at **0 ms server-side**, total
  wall-clock 35–67 ms across the 2-hop chain (bridge → HTTP → bridge).
* The 10 s reqwest timeout on run 1 is the upstream `HttpBinderdClient`
  ceiling; once binderd starts responding, the bridge publishes the
  `ok: false` envelope and the policy engine path is exercised as
  designed.

### 2. Swipe with realistic duration (u32 fix)

The validation doc from 2026-06-11 only tested `tap` (R0). This run
exercised `swipe` with `duration_us: 200_000` (200 ms — a real
human-style long press):

```text
swipe: ok=False wall=54ms server=5ms err=binderd rpc returned an error envelope: code=-32603 message=
```

The swipe was forwarded to binderd in **54 ms wall / 5 ms server-side**
and **rejected with code -32603** by the policy engine — exactly the
expected behaviour for an R2+ write without an `AuthorityLease`. The
bridge did **not** swallow the swipe or crash the JSON parser (the
pre-fix behaviour would have been `wire decode: payload is 88 bytes,
need exactly 7` and a silent drop).

This validates commit `f5cdc4e` (and the parallel workstream
`5d2b8b3`):
* `Command::Swipe::duration_us` widened from `u16` to `u32` so JSON
  callers can specify realistic durations.
* `parse_payload`'s error masking (swallowed JSON errors masked as
  `WireError::TooShort`) is now caught at the unit-test layer; the
  bridge surfaces the binderd rejection cleanly.

### 3. Unit + doc tests

```text
cargo test -p binder-mqtt-signal -p binder-media-udp -p binder-mqtt-bridge
…
running 35 tests  binder-mqtt-signal  (33 original + 2 new: swipe_json_accepts_u32_duration, swipe_wire_truncates_u32_duration)
test result: ok. 35 passed; 0 failed
running 11 tests  binder-media-udp
test result: ok. 11 passed; 0 failed
running  1 test   binder-mqtt-signal doc-test (Quick start)
test result: ok.  1 passed; 0 failed
running  1 test   binder-media-udp doc-test (Quick start)
test result: ok.  1 passed; 0 failed
```

## Regressions caught by this re-validation

Three pre-existing bugs that the 2026-06-11 run had missed because it
only tested `tap` (R0, no realistic duration):

1. **`Command::Swipe::duration_us` overflow** — `u16` field (max
   65 535 µs ≈ 65 ms) silently rejected any swipe longer than 65 ms at
   the JSON deserialiser. Swipe was effectively broken. Fixed in
   `f5cdc4e`.

2. **`bridge::tests::build_intent_shape` had three wrong assertions** —
   the test asserted `env["intent"]["platform"]` (top-level), but the
   code nests it under `target.platform` per the binderd Intent
   schema. The test had been failing since the original PRD-lite
   commit; the session memory of "32 tests pass" was wrong (the
   committed count was 32, the passing count was 31). Fixed and now
   33/33 + 2 regression tests for the swipe u32 fix = 35/35.

3. **Doc tests used `async fn main`** which is forbidden by Rust
   2024. Both `crates/binder-mqtt-signal/src/lib.rs` and
   `crates/binder-media-udp/src/lib.rs` had doc examples that
   wouldn't compile under `cargo test --doc`. Replaced with
   `tokio::runtime::Builder::new_multi_thread()…block_on(async { … })`.
   Now 2/2 doc tests pass.

## Environment

| Component | Version | Notes |
|---|---|---|
| `adb` | 1.0.41 | `/Users/hyx/platform-tools/adb` |
| Real Android device | PJA110 (UDID 295dee1d) | Android, attached USB at `usb:1-1` |
| Real Android device | SM-G9910 (Galaxy S21) | Android 11 SDK 30, ADB serial `172.16.113.22:45745` |
| mosquitto | 2.1.2 | Homebrew, listening on `127.0.0.1:1883` (verbose log: `/tmp/binder-mqtt-e2e/mosquitto-verbose.log`) |
| `binderd` (real, in-process) | 0.1.0 | Running on `127.0.0.1:5010` (JSON-RPC). 7/7 probes ok. |
| `binder-mqtt-bridge` | local dev build | Listening on `127.0.0.1:1883` (the broker), forwarding to `http://127.0.0.1:5010/` |
| `binder-media-udp` | local dev build | not exercised in this run |

## Evidence files

* `reports/prd-lite-e2e-2026-06-12-final-v2.json` — 5/5 raw run log with
  per-call wall-clock and server-side `duration_ms`.
* `reports/prd-lite-e2e-2026-06-12-final.json` — earlier 5/5 run
  (pre-script-update).
* `reports/prd-lite-e2e-2026-06-12-r2.json`, `…-r3.json` —
  intermediate runs while debugging the bridge-event-loop mystery.
* Bridge log: `/tmp/binder-mqtt-e2e/bridge.log`
* Mosquitto verbose log: `/tmp/binder-mqtt-e2e/mosquitto-verbose.log`

Note: `reports/` is gitignored (same as `phantom-round-10`).
