# Phantom Round 9 — Mission 验证 + ChatGPT→交易 新流程

> Date: 2026-06-03
> Round: 9 (continuation of production-readiness rounds 1-8)
> Scope: 1) case-by-case 真机验证 Phantom (幻影) 每个功能 2) 验证挂单交易流程 3) 开发新流程:ChatGPT 查股→总结→交易

## 1. 验证矩阵(9 / 9 通过)

见 `reports/phantom-validation-2026-06-03/REPORT.md`(6 capability 真机返回 + 3 负向 precheck)。

## 2. 挂单交易流程(预交易审查 4 步 Mission)

`condition_order_mission.py` 提交 4 步 Phantom Mission:

- s1 `phantom.trade.account.observe`(R0)
- s2 `phantom.trading_app.observe`(R0)
- s3 `phantom.trade.prepare_order_ticket`(R3+ critical)
- s4 `phantom.trade.draft_condition_order`(R3+ critical)

Authority lease 用 HMAC-SHA256 签名(max_risk=R3, package_scope 含 com.eastmoney.android.berlin),mission_id 动态生成。

提交 → 终态 `escalated`(在缺 tactical agent 配置时由 OODA 循环正确升级),3 项 expectation 全部通过。

## 3. 新流程:ChatGPT 查股 → 总结 → 交易

`chatgpt_then_trade_mission.py` 提交 7 步 Mission(已落 fixture `tests/mission/chatgpt_stock_research_then_trade.json`):

- s1 `chat.app.launch`(com.openai.chatgpt)
- s2 `android.text.input`(提研究问题)
- s3 `android.observation.snapshot`(读 ChatGPT 回答)
- s4 `stock.research.summarize`(LLM 结构化为研究简报)
- s5 `android.app.launch`(切 com.eastmoney.android.berlin)
- s6 `phantom.trade.prepare_order_ticket`(R3+ critical)
- s7 `phantom.trade.draft_condition_order`(R3+ critical)

4 项 expectation 全部通过(7 steps planned + escalated 终态 + mission_id + state history)。

## 4. 新增 capability

- `chat.app.launch`(R0, R1)— 语义化包装,白名单限制 com.openai.chatgpt / claude / gemini
- `stock.research.summarize`(R0)— LLM 把 observation 文本压缩成结构化研究简报

两个 capability 都注册到 binder-host-android 的 CAPABILITIES + precheck + dry-run;LLM-side 走 `intent.schema.json` 的 enum。

## 5. 文件清单

- `capabilities/android/chat.app.launch.yaml`
- `capabilities/android/stock.research.summarize.yaml`
- `crates/binder-host-android/src/lib.rs`(CAPABILITIES + precheck + dry_run)
- `schemas/intent.schema.json`(enum)
- `tests/mission/chatgpt_stock_research_then_trade.json`(7-step fixture)
- `condition_order_mission.py` + `chatgpt_then_trade_mission.py`(validator)
- `condition_order_mission.*.report.json` / `chatgpt_then_trade_mission.*.report.json`(实跑结果)
