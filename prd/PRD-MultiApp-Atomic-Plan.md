# PRD-MAAP — Multi-App Atomic Intent Plan Executor

Status: **DRAFT (R0, iter#0 spec)**
Owner: binder-core
Scope: `crates/binder-core/src/execution/`, opt-in `bin/binderd` JSON-RPC surface
Boundary: **in-house only — no real ADB / devicectl / sensor / device control**.

## 1. Motivation

The project is being evolved toward on-device deployment where the
daemon takes over an Android (and eventually iOS) device and acts as
a translator between LLM intents and device operations. Two
characteristics of that target environment drive this PRD:

1. **Atomicity** — a single user utterance can expand into several
   steps. From the device's point of view, those steps should be
   one unit: either all commit or the visible device state is
   rolled back to the pre-mission snapshot.
2. **Multi-app concurrency** — Android foreground is per-package.
   Two intents that target *different* packages can run in
   parallel; two intents that target the *same* package must be
   serialised; an intent that needs to leave package A and enter
   package B costs a context switch.

The existing `Mission` infrastructure already models multi-step
plans with OODA state tracking, authority lease validation, and
rollback. Its executor (`bin/binderd/src/main.rs::execute_mission_impl`)
is, however, strictly linear:

```rust
while let Some(step) = execution.current_step().cloned() { ... }
```

It does not honour the `MissionStepExecution { concurrency,
parallel_group, app_scope, resource_locks, atomic }` fields that
already exist on the schema. This PRD adds a **parallel-aware
executor** that does, without breaking the existing linear path.

## 2. Goals (in scope)

| # | Goal | Why |
|---|------|-----|
| G1 | Add a new executor that **schedules a `Vec<MissionStep>` as a
DAG of waves**, where a wave = steps whose `preconditions` and
`depends_on` references are all satisfied. | Lets multi-step plans
that are currently forced-serial become parallel. |
| G2 | The executor **honours `MissionStepExecution.concurrency`**:
`ExclusiveDevice` (default — current behaviour) serialises on the
`LockManager` screen lock; `ExclusiveApp` serialises per
`app_scope.package_name`; `ReadOnlyParallel` never takes a lock. |
| G3 | The executor **honours `app_scope`** by tracking per-device
foreground package state (the `AppSession` registry) and, when a
step needs a package that is not foreground, switching to it
**inside the test harness only** (see §6 boundary). |
| G4 | The executor **supports atomic transactions**: when the plan
is wrapped in a transaction, the first failure triggers
`rollback/executor.rs` in reverse order of the steps that actually
started. The mission's `MissionState` becomes `Failed` with
`message: "transaction_rolled_back"`. |
| G5 | Add a new binderd JSON-RPC method `run_intent_plan` that
accepts a `MultiAppPlan` JSON and returns a `MultiAppPlanResult`.
The existing `run_intent` and `run_mission` methods are
**untouched**. |
| G6 | All new behaviour is **covered by in-house simulator tests**
that use a `MockAdapter` returning synthetic results. No
`adb shell`, no `xcrun devicectl`, no real sensors. |

## 3. Non-goals (out of scope)

- **Modifying the existing `Mission` executor.** `run_mission`
  remains the linear path that production deployments use today.
- **End-to-end device testing.** Verification is in-process only.
- **Cross-device orchestration.** The executor addresses
  *per-device* multi-app concurrency, not fleet scheduling.
- **Modifying the authority-lease or policy surfaces.** This
  executor reuses them; it does not redefine them.
- **Persistent on-device cache.** Out of scope for this iter.

## 4. Design

### 4.1 Data model

`MissionPlan.steps: Vec<MissionStep>` is the existing schema. The
new executor consumes it as-is and adds a thin **plan-side**
overlay so we do not have to round-trip through the schema:

```rust
pub struct PlanNode {
    pub step_id: String,           // == MissionStep.step_id
    pub index: usize,              // 0-based source order in plan
    pub depends_on: Vec<String>,   // derived from
                                   // MissionStep.preconditions
                                   // (type == "step_completed")
    pub execution: MissionStepExecution, // verbatim
}

pub struct MultiAppPlan {
    pub plan_id: String,
    pub device_id: String,
    pub nodes: Vec<PlanNode>,
    pub mode: PlanMode,            // BestEffort | Atomic
    pub timeout_ms: u64,
}
```

`PlanNode` is built by `PlanBuilder::from_mission_plan(...)` from
an existing `MissionPlan`. It is a **view**, not a copy: the
original `MissionStep.parameters` / `allowed_capabilities` are
borrowed during scheduling.

### 4.2 AppSession registry

```rust
pub struct AppSessionRegistry {
    device_id: String,
    foreground: Mutex<Option<String>>, // package name
}

impl AppSessionRegistry {
    pub fn foreground(&self) -> Option<String>;
    pub fn switch_to(&self, package: &str);  // updates state, no I/O
    pub fn is_locked_by_other(
        &self, package: &str, owner: &str
    ) -> bool;
}
```

This is **state-only**. It is the type the new executor uses to
make scheduling decisions, but the actual `IntentExecutionClient`
still does the I/O. See §6 for the boundary.

### 4.3 Scheduling

Topological wave scheduler. Each iteration:

1. Compute `ready: Vec<&PlanNode>` = nodes whose
   `depends_on` is fully satisfied by `completed` and which are
   not yet `started` or `completed`.
2. Partition `ready` into `parallel_safe` and `serialised`:
   - `parallel_safe` = nodes whose
     `execution.concurrency != ExclusiveDevice` *and* whose
     `app_scope.package_name` does not collide with any other
     ready node.
   - Everything else is `serialised` and runs in source order
     within the wave.
3. Acquire locks via `LockManager` for the serialised bucket.
4. Spawn parallel tasks for `parallel_safe` (bounded by a
   `tokio::Semaphore` of `max_parallel`, default = CPU count).
5. Collect results. For the **atomic** mode, any failure aborts
   the wave and triggers rollback. For **best-effort**, failure
   marks the node as `Failed` and the executor continues with
   downstream nodes that do not depend on it.

### 4.4 Atomic transaction

`PlanMode::Atomic` wraps the wave loop with a `RollbackJournal`:

```rust
struct RollbackJournal {
    completed: Vec<PlanNode>, // in completion order
}

impl RollbackJournal {
    fn record_completion(&mut self, node: PlanNode);
    async fn rollback(
        &self,
        snapshots: &SnapshotStore,
        client: &IntentExecutionClient,
    ) -> Result<(), RollbackError>;
}
```

`rollback` iterates `completed` in **reverse order** and calls the
existing `rollback/executor.rs` plumbing per step. Steps that
themselves rolled back successfully are dropped from the journal;
steps that failed to roll back are recorded in the
`MultiAppPlanResult.rollback_failures` field and the mission's
`MissionState` becomes `Failed` with the `RollbackFailed` marker.

### 4.5 Wire-in

`bin/binderd/src/main.rs` gets a new `run_intent_plan` JSON-RPC
method. The handler is a thin shim that:

1. Parses the `MultiAppPlan` JSON.
2. Acquires the existing `LockManager` and `MissionStore` (same
   instances the linear path uses).
3. Calls `MultiAppExecutor::execute(plan, ...).await`.
4. Returns the `MultiAppPlanResult` JSON.

`run_intent` and `run_mission` are unchanged.

## 5. Acceptance criteria

| # | Criterion |
|---|-----------|
| A1 | `cargo test -p binder-core --lib multi_app` green. |
| A2 | `cargo clippy --workspace --tests -D warnings` clean. |
| A3 | New tests cover: (a) linear plan matches existing executor
behaviour; (b) `parallel_group` allows two `ExclusiveApp` steps
in different packages to run concurrently; (c) atomic transaction
rolls back on first failure; (d) cyclic `depends_on` is rejected
at plan-build time; (e) `AppSession` switch is recorded in the
plan result. |
| A4 | `run_intent` and `run_mission` JSON-RPC behaviour
unchanged: existing tests in `bin/binderd` still pass. |
| A5 | No new dependency on a real device control crate
(`ros-*`, `mavlink`, `canopen`, `modbus_tk`, `tokio-process`
spawning of `adb`/`devicectl`, etc.). |

## 6. Boundary — in-house simulator only

**This PRD does not extend the actual device control path.** The
`IntentExecutionClient` is the existing in-process trait that the
real adapter talks to. The new executor uses a `MockAdapter`
implementing the same trait with synthetic results:

- `MockAdapter::execute_step(step)` returns a canned
  `ExecuteResult` based on a hash of `step.step_id` so tests are
  deterministic.
- `MockAdapter::switch_app(package)` is a no-op in the mock;
  in production, the existing `binder-host-android` adapter would
  own the real `am start` / `xcrun devicectl` call.

**Why this matters:** the user has explicitly asked (memory,
critical) that device-control LNN / Android experiments stay
in-house. The new executor's *behaviour* is observable end-to-end
through the in-process mock without ever leaving the binary. The
production adapter stays where it is, talking to the same
`IntentExecutionClient` trait.

## 7. Roll-out

| Iter | What | Why |
|------|------|-----|
| **0 (this PRD)** | Spec only | Lock down scope before code |
| 1 | `multi_app_plan.rs` types + `PlanBuilder::from_mission_plan` | Lowest-risk unit; pure data |
| 2 | `AppSessionRegistry` + unit tests | State-only, no I/O |
| 3 | `MultiAppExecutor` with wave scheduler, no rollback | Validates G1 + G2 + G3 |
| 4 | Atomic transaction wrapper | Validates G4 |
| 5 | `bin/binderd` `run_intent_plan` JSON-RPC method | Validates G5 |
| 6 | MockAdapter-based regression suite | Locks A1-A5 |

Each iter is small, additive, and keeps the existing
`run_intent` / `run_mission` paths green.
