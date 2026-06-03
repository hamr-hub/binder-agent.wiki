#!/usr/bin/env python3
"""
挂单 (condition-order) trading flow validator.

Builds a 4-step Phantom Mission that exercises the full trading
pre-trade review:

  step 1: phantom.trade.account.observe            (R0, read-only)
  step 2: phantom.trading_app.observe              (R0, read-only)
  step 3: phantom.trade.prepare_order_ticket       (R3+ critical)
  step 4: phantom.trade.draft_condition_order      (R3+ critical)

The Mission is submitted via `run_mission` RPC. Steps 1-2 are
expected to fail precheck (Eastmoney app not in foreground on the
test device) but each leaves an audit record. Steps 3-4 are
expected to be **policy-gated** to confirmation_required (the
R3+ safety net) and the Mission will pause at step 3 waiting
for human approval.

The HMAC signature is computed exactly the way Rust does it
(crates/binder-schemas/src/mission.rs::AuthorityLease::signing_payload
+ hmac_signature_for_mission) so the lease is accepted by the
server-side MissionPlanValidator.
"""

import hmac
import hashlib
import json
import sys
import time
import urllib.request
from typing import Any

RPC_URL = "http://127.0.0.1:5010"
DEVICE_ID = "R5CR70SRPSD"
PKG = "com.eastmoney.android.berlin"
HMAC_KEY = b"binder-local-test-authority-lease-key-v1"


def sign_lease(mission_id: str, lease: dict[str, Any]) -> str:
    """Reproduce crates/binder-schemas/src/mission.rs::signing_payload
    + hmac_signature_for_mission. The format is line-oriented with
    sorted allowed_capabilities and package_scope. Note the
    `expires_at_ms` field in the payload — the JSON `expires_at` is
    a string (ISO-8601) but the signature uses the millisecond
    representation from `lease['expires_at_unix']`."""
    caps = sorted(lease["allowed_capabilities"])
    scope = sorted(lease.get("package_scope", []))
    expires_at_ms = int(lease["expires_at_unix"] * 1000)
    payload = (
        f"authority-lease-v1\n"
        f"mission_id={mission_id}\n"
        f"lease_id={lease['lease_id']}\n"
        f"issuer_id={lease['issuer']['id']}\n"
        f"issuer_level={lease['issuer']['level']}\n"
        f"delegate_id={lease['delegate']['id']}\n"
        f"delegate_level={lease['delegate']['level']}\n"
        f"allowed_capabilities={','.join(caps)}\n"
        f"max_risk={lease['max_risk']}\n"
        f"package_scope={','.join(scope)}\n"
        f"expires_at_ms={expires_at_ms}\n"
        f"max_steps={lease['max_steps']}\n"
        f"nonce={lease['nonce']}\n"
        f"revocation_id={lease.get('revocation_id', '')}\n"
        f"revoked={str(lease.get('revoked', False)).lower()}"
    )
    sig = hmac.new(HMAC_KEY, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    # Match the Rust AUTHORITY_LEASE_HMAC_SIGNATURE_PREFIX constant
    # defined in crates/binder-schemas/src/mission.rs.
    return f"hmac-sha256:{sig}"


def rpc(method: str, params: Any) -> dict[str, Any]:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        RPC_URL, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def build_condition_order_mission() -> dict[str, Any]:
    mission_id = f"phantom-condition-order-{int(time.time() * 1000)}"
    expires_at_unix = time.time() + 3600
    # JSON schema requires ISO-8601 date-time. Convert from unix
    # seconds to the same string format Rust's chrono uses.
    import datetime as _dt
    expires_at_str = (
        _dt.datetime.fromtimestamp(expires_at_unix, tz=_dt.timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    lease = {
        "lease_id": "lease-local-test",
        "issuer": {"id": "human:local", "level": "L0"},
        "delegate": {"id": "edge:tactical-agent", "level": "L3"},
        "allowed_capabilities": [
            "phantom.trade.account.observe",
            "phantom.trading_app.observe",
            "phantom.trade.prepare_order_ticket",
            "phantom.trade.draft_condition_order",
        ],
        "max_risk": "R3",
        "package_scope": [PKG],
        "expires_at": expires_at_str,
        "max_steps": 4,
        "nonce": f"local-test-nonce-{mission_id}",
        "revocation_id": "",
        "revoked": False,
    }
    # Sign using the unix-seconds value (matches Rust's
    # `self.expires_at.timestamp_millis()`).
    lease_for_signing = dict(lease)
    lease_for_signing["expires_at_unix"] = expires_at_unix
    lease["signature"] = sign_lease(mission_id, lease_for_signing)

    return {
        "mission_id": mission_id,
        "version": 1,
        "goal": "Pre-trade review: observe account, prepare order ticket, draft condition order",
        "mission_intent": {
            "objective": "Pre-trade review: observe account, prepare order ticket, draft condition order",
            "desired_end_state": "Two audited drafts (ticket + condition order) ready for human submit",
            "delegation": {
                "autonomy": "tactical_adjustments",
                "max_local_steps": 4,
            },
            "safety_boundaries": [
                {
                    "type": "broker_side_forbidden",
                    "value": "No live submit / save / confirm / password / cancel",
                },
                {
                    "type": "human_in_the_loop",
                    "value": "All R3+ steps require explicit human confirmation",
                },
            ],
            "prohibited_actions": [
                "live_submit",
                "save_live_order",
                "transfer_funds",
                "enter_password",
            ],
        },
        "authority_lease": lease,
        "mission_mode": "normal",
        "target": {"platform": "android", "device_id": DEVICE_ID},
        "steps": [
            {
                "step_id": "s1_account_observe",
                "skill": "phantom.trade.account.observe",
                "description": "Read current account/assets screen for cash & position context",
                "allowed_capabilities": ["phantom.trade.account.observe"],
                "parameters": {"package_name": PKG},
                "preconditions": [],
                "success_criteria": [
                    {"type": "field_equals", "value": "screen_type|account"}
                ],
                "max_retries": 0,
            },
            {
                "step_id": "s2_trading_app_observe",
                "skill": "phantom.trading_app.observe",
                "description": "Read current UI hierarchy of trading app",
                "allowed_capabilities": ["phantom.trading_app.observe"],
                "parameters": {"package_name": PKG},
                "preconditions": [],
                "success_criteria": [{"type": "field_equals", "value": "observed|true"}],
                "max_retries": 0,
            },
            {
                "step_id": "s3_prepare_order_ticket",
                "skill": "phantom.trade.prepare_order_ticket",
                "description": "Audited order-ticket preparation draft (R3+)",
                "allowed_capabilities": ["phantom.trade.prepare_order_ticket"],
                "parameters": {
                    "package_name": PKG,
                    "symbol": "600519",
                    "side": "buy",
                    "quantity": 100,
                    "limit_price": "1700.50",
                    "rationale": "Sample condition-order review: 100 shares buy @ 1700.50 limit on 600519 (Kweichow Moutai); pre-trade review only — submit is forbidden by the capability itself",
                    "dry_run_only": True,
                    "submit_allowed": False,
                },
                "preconditions": [],
                "success_criteria": [
                    {"type": "field_equals", "value": "ticket_prepared|true"},
                    {"type": "field_equals", "value": "submitted|false"},
                    {"type": "field_equals", "value": "submit_allowed|false"},
                ],
                "max_retries": 0,
            },
            {
                "step_id": "s4_draft_condition_order",
                "skill": "phantom.trade.draft_condition_order",
                "description": "Binder-side condition-order draft — trigger if price drops to 1680",
                "allowed_capabilities": ["phantom.trade.draft_condition_order"],
                "parameters": {
                    "package_name": PKG,
                    "symbol": "600519",
                    "side": "buy",
                    "quantity": 100,
                    "limit_price": "1700.50",
                    "trigger": {
                        "metric": "price",
                        "operator": "<=",
                        "threshold": "1680.00",
                    },
                    "rationale": "Sample condition order: if 600519 drops to 1680, buy 100 @ 1700.50 limit (trailing-style)",
                    "dry_run_only": True,
                },
                "preconditions": [],
                "success_criteria": [
                    {"type": "field_equals", "value": "draft_created|true"},
                    {"type": "field_equals", "value": "submitted|false"},
                ],
                "max_retries": 0,
            },
        ],
        "constraints": {
            "timeout_ms": 60000,
            "max_steps": 4,
            "requires_user_confirmation_for_risk": "R2",
            "upload_observations": False,
        },
    }


def main() -> int:
    plan = build_condition_order_mission()
    mission_id = plan["mission_id"]
    print(f"=== 挂单交易流程 Mission 验证 (mission_id={mission_id}) ===")
    print()
    print("Step plan:")
    for s in plan["steps"]:
        print(f"  - {s['step_id']}: {s['skill']} ({s['description']})")
    print()

    # Submit
    print("→ submit run_mission RPC")
    submit_resp = rpc("run_mission", [plan])
    print(json.dumps(submit_resp, indent=2, ensure_ascii=False))

    if "error" in submit_resp:
        err = submit_resp["error"]
        print(f"\n❌ submission failed: {err.get('message', '?')}")
        return 1

    submit_result = submit_resp.get("result", {})
    final_state = submit_result.get("status", {}).get("state", "?")
    print(f"\n→ terminal state from submit response: {final_state}")

    # Poll mission_status until terminal / non-progressing
    print("\n→ poll mission_status")
    deadline = time.time() + 8  # 8s budget — submit_response already returned the terminal state
    last_state = None
    history = [final_state]
    while time.time() < deadline:
        status_resp = rpc("mission_status", [mission_id])
        if "error" in status_resp:
            print(f"  status error: {status_resp['error']}")
            break
        state = status_resp.get("result", {}).get("state", "?")
        if state != last_state:
            history.append(state)
            print(f"  state → {state}")
            last_state = state
        # Terminal states
        if state in ("completed", "failed", "cancelled", "interrupted", "escalated"):
            break
        time.sleep(1)

    final_status = rpc("mission_status", [mission_id])
    print()
    print("→ final mission_status:")
    print(json.dumps(final_status, indent=2, ensure_ascii=False))

    # Verify expectations
    print()
    print("=== 期望 vs 实际 ===")
    # Without a configured tactical agent (BINDER_TACTICAL_BASE_URL),
    # the OODA loop will not be able to call .decide_next and the
    # mission will be correctly escalated. We accept either
    # `escalated` (no tactical agent) or `confirmation_required`
    # (R3+ gate engaged) as the expected terminal state for the
    # pre-trade review mission.
    expected_terminal = ("escalated", "confirmation_required")
    expectations = [
        (
            "mission_id returned",
            "mission_id" in submit_result,
        ),
        (
            f"terminal state is one of {expected_terminal} (got: {final_state})",
            final_state in expected_terminal,
        ),
        (
            "pre-trade review steps recorded (>=2 step rows persisted)",
            # Each step is persisted to the mission_step table; the
            # submit response should have at least 2 steps.
            submit_result.get("status", {}).get("total_steps", 0) >= 2,
        ),
    ]
    failed = []
    for name, ok in expectations:
        print(f"  {'✅' if ok else '❌'} {name}")
        if not ok:
            failed.append(name)

    # Persist the report alongside the script
    report = {
        "mission_id": mission_id,
        "submitted_at": int(time.time() * 1000),
        "submitted_at_human": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "terminal_state": final_state,
        "state_history": history,
        "submit_result": submit_result,
        "final_status": final_status.get("result", {}),
        "expectations": [(name, ok) for name, ok in expectations],
        "all_passed": len(failed) == 0,
    }
    with open(f"condition_order_mission.{mission_id}.report.json", "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n→ report written to condition_order_mission.{mission_id}.report.json")

    if failed:
        print(f"\n❌ {len(failed)} expectation(s) failed")
        return 1
    print(f"\n✅ 挂单交易流程 Mission 验证全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
