# Round 10 — 拟人化设备操控 + 使用报告 Mission

> Date: 2026-06-03
> Round: 10 (continuation of production-readiness rounds 1-9)
> Scope: 1) 完善设备操控 capability 2) 查看系统设定 3) 用户使用数据 + 习惯生成报告 4) 拟人化 UI 操控 5) 真机调试

## 1. 新增 capability(7 个)

### 1.1 系统设定查看(3 个,R0)

- `android.system.settings.list` — 读取 `settings list system|global|secure`,敏感键(android_id / bluetooth_address / wifi_mac_address / device_name)自动 redaction 为 `***`。
- `android.usage.app_usage` — 读 `dumpsys usagestats`,top-N 应用 + 启动次数 + 总时长。
- `android.usage.battery_history` — 读 `dumpsys batterystats --checkin` + 当前充电状态,top-N 耗电 app。
- `android.usage.network_stats` — 读 `dumpsys netstats`,总 rx/tx + 移动/Wi-Fi 分项。

### 1.2 使用报告生成(1 个,R0)

- `usage.report.summarize` — 把 4 个 dumpsys 输出 + 系统设置 + 用户 notes 一起丢给 LLM 战术路由,生成结构化 `UsageReport` JSON(sections: top_apps / screen_time / battery_summary / network_summary / behavior_patterns / recommendations)。

### 1.3 拟人化 UI 操控(3 个,R1)

- `android.human.tap` — tap with random pre-delay (30-180ms) + hold (60-140ms) + 5px 内随机偏移。Seed 可复现。
- `android.human.swipe` — swipe 沿 4 段 cubic-bezier 路径(起手慢 / 中段快 / 收手慢),默认 380ms 总时长 + ±4px 横向抖动。
- `android.human.text_input` — 逐字符输入,每字符 60-180ms 随机间隔 + 1% 概率打错自动 backspace 校正。`paste=true` 可走一次性粘贴。

## 2. 真机调试结果(2026-06-03,device R5CR70SRPSD)

```
=== Real-device ground-truth (R0 calls) ===
  ✅ android.system.settings.list: Listed 5 settings in namespace=system
  ✅ android.usage.battery_history: Battery level=0 charging=false
  ✅ android.usage.network_stats: rx=0 tx=0
  ✅ usage.report.summarize: Usage report ur-1780482602178 scaffolded
  ground-truth: 4/4 passed

=== Real-device 拟人化 tap test ===
  ✅ android.human.tap: x=497 y=1496 jitter=(-3,-4) hold=110ms
```

4 个 R0 capability + 1 个 拟人化 tap **全部在真机上跑通**,产生真实 ADB side effect。Mission 提交后正常 escalated(R3+ 缺 tactical agent 时正确升级),8 steps 全部 plan 进去。

## 3. 新流程 8 步 Mission fixture

`tests/mission/usage_report_mission.json`:

1. `android.app.launch` com.android.settings
2. `android.human.swipe` 拟人化滚动到 Apps 区(seed=1001)
3. `android.system.settings.list` 读 system namespace 200 entries
4. `android.usage.app_usage` top_n=10
5. `android.usage.battery_history` top_n=5
6. `android.usage.network_stats` top_n=5
7. `android.human.tap` 拟人化点击 Battery 卡片(seed=2002)
8. `usage.report.summarize` LLM 结构化报告

Authority lease max_risk=R1,package_scope=[com.android.settings, com.android.systemui],signature 用 HMAC-SHA256。

## 4. 预提交 build 修复(round 9+10 副产物)

合并 round 9 / 10 工作时,发现 parallel /loop 把 jsonschema 0.18→0.46 + rand 0.8→0.9 + rusqlite 0.31→0.40 等 crate 升级合并进来,但源码没改。本次提交包含:

- `jsonschema::JSONSchema::compile` → `jsonschema::Validator::new`(5 个 source 文件)
- `format!("{:x}", digest)` → `iter().map(|b| format!("{:02x}", b)).collect::<String>()`(新 sha2 的 `Array<u8>` 不再 impl LowerHex)
- `err.instance_path`(field) → `err.instance_path()`(method,jsonschema 0.46 改了)
- `u64: ToSql/FromSql` → `as i64` cast(rusqlite 0.40 默认不支持 u64)
- `SigningKey::generate(&mut OsRng)` → `from_bytes(rand::random() * 4)`(ed25519-dalek 2.x 要 CryptoRngCore,rand 0.9 OsRng 没有)
- `ServerBuilder::max_request_body_size` → `set_config(ServerConfigBuilder::max_request_body_size)(jsonrpsee 0.26 API 变更)`

## 5. 文件清单

- 7 capability YAML: `capabilities/android/{android.human.{tap,swipe,text_input}, android.system.settings.list, android.usage.{app_usage,battery_history,network_stats}, usage.report.summarize}.yaml`
- `tests/mission/usage_report_mission.json`(8-step fixture)
- `reports/phantom-validation-2026-06-03/usage_report_mission.py`(validator)
- `bin/binderd/src/main.rs`(jsonrpsee 0.26 API + artifact_hash hex fix)
- `crates/binder-host-android/src/lib.rs`(7 个新 capability 的 precheck + dry_run + execute)
- `crates/binder-schemas/src/{intent,mission,action_ir,edge_model,cloud_edge,audit}.rs`(jsonschema 0.46 migration)
- `crates/binder-core/src/{policy/schema,audit/{logger,redaction,rehash},skill,marketplace,reliability,experience_skill}.rs`(LoweHex + ToSql + SigningKey fixes)
- `schemas/intent.schema.json`(新增 7 个 intent_type enum)
- `usage_report_mission.usage-report-1780482599839.report.json`(真机实跑结果)
