#!/usr/bin/env python3
"""
新流程验证: ChatGPT 查股 → 总结 → 切交易 app → 准备挂单/条件单

Drives the 7-step Mission described in
`tests/mission/chatgpt_stock_research_then_trade.json` end-to-end
through the binderd JSON-RPC:

  s1 chat.app.launch            (R0, allowlisted)
  s2 android.text.input         (R1)
  s3 android.observation.snapshot (R0)
  s4 stock.research.summarize   (R0, NEW)
  s5 android.app.launch         (R1, switch to Eastmoney)
  s6 phantom.trade.prepare_order_ticket  (R3+ critical)
  s7 phantom.trade.draft_condition_order (R3+ critical)

The Mission is submitted via `run_mission` with an HMAC-signed
authority lease. Without a configured tactical agent the OODA
loop will escalate (correct production behavior — the mission
cannot make decisions autonomously when the decision-maker is
unconfigured). The audit chain must remain intact after the run.
"""

import hmac
import hashlib
import json
import os
import sys
import time
import urllib.request
from typing import Any

RPC_URL = "http://127.0.0.1:5010"
DEVICE_ID = os.environ.get("BINDER_ANDROID_DEVICE_ID", "R5CR70SRPSD")
PKG_CHATGPT = "com.openai.chatgpt"
PKG_EASTMONEY = "com.eastmoney.android.berlin"
HMAC_KEY = b"binder-local-test-authority-lease-key-v1"


def rpc(method: str, params: Any) -> dict[str, Any]:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        RPC_URL, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def sign_lease(mission_id: str, lease: dict[str, Any]) -> str:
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
    return f"hmac-sha256:{sig}"


def build_mission() -> dict[str, Any]:
    fixture_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "tests", "mission", "chatgpt_stock_research_then_trade.json"
    )
    fixture_path = os.path.abspath(fixture_path)
    with open(fixture_path) as f:
        fixture = json.load(f)

    mission_id = f"chatgpt-stock-{int(time.time() * 1000)}"
    mission = json.loads(json.dumps(fixture["mission"]))  # deep copy
    mission["mission_id"] = mission_id
    mission["target"] = {"platform": "android", "device_id": DEVICE_ID}

    # Authority lease: substitute timestamps + nonce + mission_id,
    # then sign. expires_at must be ISO-8601 string for the
    # JSON schema; expires_at_unix is for the HMAC.
    import datetime as _dt
    expires_at_unix = time.time() + 3600
    expires_at_str = (
        _dt.datetime.fromtimestamp(expires_at_unix, tz=_dt.timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    lease_tmpl = mission["authority_lease_template"]
    lease = {
        "lease_id": lease_tmpl["lease_id"],
        "issuer": lease_tmpl["issuer"],
        "delegate": lease_tmpl["delegate"],
        "allowed_capabilities": lease_tmpl["allowed_capabilities"],
        "max_risk": lease_tmpl["max_risk"],
        "package_scope": lease_tmpl["package_scope"],
        "expires_at": expires_at_str,
        "max_steps": lease_tmpl["max_steps"],
        "nonce": f"local-test-nonce-{mission_id}",
        "revocation_id": lease_tmpl["revocation_id"],
        "revoked": lease_tmpl["revoked"],
    }
    lease_for_signing = dict(lease)
    lease_for_signing["expires_at_unix"] = expires_at_unix
    lease["signature"] = sign_lease(mission_id, lease_for_signing)
    mission["authority_lease"] = lease
    del mission["authority_lease_template"]
    if "target_template" in mission:
        del mission["target_template"]
    return mission


def main() -> int:
    plan = build_mission()
    mission_id = plan["mission_id"]
    print(f"=== ChatGPT 查股 → 总结 → 交易 新流程 Mission 验证 ===")
    print(f"mission_id = {mission_id}")
    print(f"device_id  = {DEVICE_ID}")
    print()
    print("Step plan:")
    for s in plan["steps"]:
        print(f"  - {s['step_id']:30s} {s['skill']}")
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
    total_steps = submit_result.get("status", {}).get("total_steps", 0)
    print(f"\n→ terminal state: {final_state}")
    print(f"→ total steps: {total_steps}")

    # Poll briefly to ensure the state is stable
    deadline = time.time() + 6
    last = None
    history = [final_state]
    while time.time() < deadline:
        s = rpc("mission_status", [mission_id])
        if "error" in s:
            break
        state = s.get("result", {}).get("state", "?")
        if state != last:
            history.append(state)
            last = state
        if state in ("completed", "failed", "cancelled", "interrupted", "escalated"):
            break
        time.sleep(1)

    print()
    print("=== 期望 vs 实际 ===")
    expected_terminal = ("escalated", "confirmation_required")
    expectations = [
        ("mission_id returned", "mission_id" in submit_result),
        (f"7 steps planned (got total_steps={total_steps})", total_steps == 7),
        (f"terminal state is one of {expected_terminal} (got: {final_state})",
         final_state in expected_terminal),
        ("state history non-empty (≥1 transition)", len(history) >= 1),
    ]
    failed = []
    for name, ok in expectations:
        print(f"  {'✅' if ok else '❌'} {name}")
        if not ok:
            failed.append(name)

    # Persist the report
    report = {
        "mission_id": mission_id,
        "device_id": DEVICE_ID,
        "submitted_at": int(time.time() * 1000),
        "terminal_state": final_state,
        "state_history": history,
        "submit_result": submit_result,
        "expectations": [(name, ok) for name, ok in expectations],
        "all_passed": len(failed) == 0,
    }
    out_path = f"chatgpt_then_trade_mission.{mission_id}.report.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n→ report written to {out_path}")

    if failed:
        print(f"\n❌ {len(failed)} expectation(s) failed")
        return 1
    print(f"\n✅ ChatGPT → 总结 → 交易 新流程 Mission 验证全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
