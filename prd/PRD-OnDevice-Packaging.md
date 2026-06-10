# PRD-ODP — On-Device Packaging for binderd

Status: **DRAFT (R0, iter#0 spec)**
Owner: binderd / deployment
Boundary: **document only — no actual cross-compile in this iter**.
The user preference (memory, critical, 2026-06-09) forbids
triggering real device control; this PRD documents the path
that swaps `MockDeviceAdapter` for a real adapter and packages
`binderd` as an on-device service, but does not perform the
swap or the cross-compile.

## 1. Motivation

`/goal` (2026-06-09) states the project will eventually be
deployed on the device side as a translator between LLM
intents and device operations. Iter#1-6 of the MAAP work
delivered the *architecture* (DAG scheduler, AppSession
registry, atomic transaction, in-house device simulator) and
exercised it end-to-end through the `run_intent_plan` JSON-RPC
method. The remaining gap is the **production swap** of
`MockDeviceAdapter` for a real on-device adapter and the
**packaging** of `binderd` as a service that runs on the
device.

This PRD documents the gap so the swap path is auditable. It
does not authorise the swap; that requires a separate user
opt-in.

## 2. The swap

In `bin/binderd/src/main.rs::run_intent_plan` (around line
2885), the simulation client is constructed as:

```rust
let simulator = Arc::new(MockDeviceAdapter::new(built.device_id.clone()));
let client = Arc::new(OnDevicePlanClient::new(simulator.clone()));
```

To go on-device, replace the `MockDeviceAdapter` line with an
adapter that implements the `binder-core` `DeviceAdapter`
trait and forwards calls to `binder-host-android`. The
adapter is constructed by wrapping an existing
`RpcAdapterClient` (or a direct ADB transport if the device
runs binderd in-process). The full method set is:

| `DeviceAdapter` method | Maps to `android.*` capability | Real backing call |
|------------------------|---------------------------------|---------------------|
| `launch_app` | `android.app.launch` | `am start -n <pkg>/<activity>` |
| `click` | `android.ui.click` / `android.screen.click` | `adb shell input tap x y` |
| `swipe` | `android.screen.swipe` | `adb shell input swipe x1 y1 x2 y2` |
| `input_text` | `android.input.text` | `adb shell input text <text>` |
| `get_brightness` | `android.device.info` (read) | `adb shell settings get system screen_brightness` |
| `set_brightness` | `android.device.set_brightness` | `adb shell settings put system screen_brightness <level>` |
| `ui_dump` | `android.screen.ui_dump` | `uiautomator dump` or `cmd uimode` |

The dispatcher in `on_device_client.rs` does not change. The
executor does not change. The RPC handler does not change.
Every existing test continues to pass against the new adapter.

## 3. Packaging

### 3.1 Compile target

| Component | Target | Notes |
|-----------|--------|-------|
| `binderd` (binary) | `aarch64-linux-android` | Cross-compile via `cargo ndk` or the Android NDK toolchain |
| `binder-core`, `binder-rpc`, `binder-llm`, `binder-schemas` | `aarch64-linux-android` | All pure Rust; no `#[cfg(target_os = "android")]` gates needed in iter#0 |
| `binder-host-android` | **NOT** compiled on-device | This is the sidecar; on-device, the `binder-host-android` surface is absorbed into the in-process adapter |

### 3.2 Service manifest

`binderd` runs as an Android foreground service or a
system-level init script. The JSON-RPC surface is bound to
`127.0.0.1:7913` (the current default) and the adapter talks
to ADB over `adb shell` calls through `tokio::process::Command`.
No outbound network; no listening on external interfaces.

### 3.3 Configuration

A single env var gates the simulation/production swap:

```
BINDER_DEVICE_ADAPTER=mock   # default — current iter
BINDER_DEVICE_ADAPTER=adb     # opt-in on-device path (legacy alias: real)
```

When `adb` is set (or `real` as an alias), `run_intent_plan` constructs a
`RealDeviceAdapter` that wraps an in-process
`AdbHostCaller` (no JSON-RPC — the daemon and the
adapter live in the same process on-device). The rest of the
stack is identical.

### 3.4 Authority & capability

On-device deployment does not change the authority-lease
contract. The LLM-issued lease is still validated by
`MissionExecution::new` against the
`BINDER_AUTHORITY_LEASE_HMAC_KEY` env var, exactly as in the
server deployment. The on-device key is provisioned out of
band (not over the network).

## 4. Acceptance criteria (future iter)

| # | Criterion |
|---|-----------|
| F1 | `cargo build --target aarch64-linux-android` succeeds for the binary + library crates listed in §3.1. |
| F2 | `run_intent_plan` against a real Android device returns a `PlanResult` with `device_foreground` matching the real device's `dumpsys window` foreground app. |
| F3 | `bind mount` / `init.d` service manifest exists for `binderd` and starts on boot. |
| F4 | `BINDER_DEVICE_ADAPTER=adb` (or `real`) is the only flag needed to switch out of simulation. No code change. |
| F5 | All existing binder-core + binderd tests still pass (no regressions). |

## 5. Out of scope (this iter)

- The actual cross-compile (covered by F1, deferred until the
  user opt-in is given).
- A real `RealDeviceAdapter` implementation (covered by F2,
  deferred). The trait + dispatcher are the production shape.
- A packaged APK / `.deb` / system service manifest. The PRD
  §3.2 describes the shape; the file is not written.
- iOS / iPadOS on-device packaging. The `binder-host-ios`
  adapter path is parallel but separate; covered by
  `docs/prd/PRD-iOS.md` follow-ups.

## 6. Why this is documentation, not code

The user preference recorded on 2026-06-09 is explicit
(critical, ICM memory): **不操控设备, 只能在一个 app 内操作**.
The MAAP work exercises the end-to-end architecture against
an in-house simulator; swapping in a real adapter and
packaging on-device is a separate opt-in the user has not
given. This PRD documents the swap path so that, when the
opt-in lands, the code change is one config flag and the
packaging change is a follow-up commit.
