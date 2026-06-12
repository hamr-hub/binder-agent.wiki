# AI Intent Binder - 接口协议文档

> Version: v1.1 · 2026-05-17 · 与 `schemas/intent.schema.json` 和 `capabilities/android/` 21 项 Android Capability 对齐。

## 1. Intent Schema

### 1.1 Intent JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://ai-intent-binder/schemas/intent.schema.json",
  "title": "Intent",
  "description": "AI Intent Binder 的 LLM 意图输出结构。LLM 只能输出此结构，不能输出可执行命令。",
  "type": "object",
  "required": [
    "intent_id",
    "intent_type",
    "target",
    "parameters",
    "risk_hint",
    "confidence"
  ],
  "additionalProperties": false,
  "properties": {
    "intent_id": {
      "type": "string",
      "description": "意图唯一标识，UUID v4"
    },
    "intent_type": {
      "type": "string",
      "description": "意图类型，必须是预注册的 Capability ID",
      "enum": [
        "binder.capability.list",
        "binder.health.check",
        "system.info.get",
        "system.network.status",
        "system.service.status",
        "system.process.list",
        "app.open",
        "app.close",
        "darwin.app.open",
        "darwin.app.close",
        "darwin.permission.check",
        "darwin.window.list",
        "darwin.system.battery",
        "darwin.notification.show",
        "windows.app.open",
        "windows.app.close",
        "windows.ui.inspect",
        "windows.ui.click",
        "ui.inspect",
        "accessibility.permission.check",
        "file.read_confined",
        "android.device.info",
        "android.device.sensors",
        "android.device.battery",
        "android.device.network",
        "android.app.launch",
        "android.camera.status",
        "android.app.signature_digest",
        "android.app.list_installed",
        "android.app.force_stop",
        "android.screen.click",
        "android.screen.swipe",
        "android.screen.screenshot",
        "android.screen.pull_screenshot",
        "android.screen.pull_screenshot",
        "android.screen.record",
        "android.screen.ui_dump",
        "android.ui.click_text",
        "android.screen.drag_and_drop",
        "android.intent.start",
        "android.input.text",
        "android.text.input",
        "android.key.event",
        "android.device.battery",
        "android.device.network",
        "android.device.set_brightness",
        "android.device.set_volume",
        "android.device.wake",
        "android.device.sleep",
        "android.device.unlock"
      ]
    },
    "target": {
      "type": "object",
      "required": ["platform", "device_id"],
      "additionalProperties": false,
      "properties": {
        "platform": {
          "type": "string",
          "enum": ["android", "ios", "linux", "windows", "darwin", "browser"]
        },
        "device_id": {
          "type": "string",
          "description": "设备标识，本地设备为 'local' 或具体序列号"
        }
      }
    },
    "parameters": {
      "type": "object",
      "description": "意图参数，由对应 Capability 的 input_schema 二次校验"
    },
    "risk_hint": {
      "type": "string",
      "description": "LLM 对风险的初步判断，仅供参考，不决定最终授权",
      "enum": ["read_only", "low", "medium", "high", "critical"]
    },
    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "description": "LLM 置信度，仅供调试参考"
    },
    "needs_clarification": {
      "type": "boolean",
      "description": "是否需要向用户追问澄清参数"
    },
    "clarification_question": {
      "type": "string",
      "description": "澄清问题文本"
    },
    "natural_language_reason": {
      "type": "string",
      "description": "自然语言解释为什么选择此意图"
    }
  }
}
```

## 2. Host Adapter RPC 协议 (JSON-RPC 2.0)

所有 Host Adapter 必须通过 `jsonrpsee` 实现以下方法。

### 2.1 基础方法

#### `describe_host`
获取 Host 环境信息。
- **参数**: `[]`
- **返回**: `HostInfo`

#### `list_capabilities`
列出本 Adapter 支持的所有 Capability ID。
- **参数**: `[]`
- **返回**: `Vec<String>`

### 2.2 执行生命周期方法

#### `precheck`
判断当前环境是否具备执行条件。
- **参数**: `(capability_id: String, params: Value)`
- **返回**: `PrecheckResult`

#### `snapshot`
保存执行前快照（用于回滚）。
- **参数**: `(capability_id: String, params: Value)`
- **返回**: `Snapshot`

#### `dry_run`
干运行（不产生实际效果）。
- **参数**: `(capability_id: String, params: Value)`
- **返回**: `DryRunResult`

#### `execute`
执行 Capability 对应的实际操作。
- **参数**: `(capability_id: String, params: Value)`
- **返回**: `ExecuteResult`

#### `verify`
验证执行结果是否符合预期。
- **参数**: `(capability_id: String, params: Value, result: ExecuteResult)`
- **返回**: `VerifyResult`

#### `rollback`
回滚操作：恢复到执行前状态。
- **参数**: `(capability_id: String, snapshot: Snapshot)`
- **返回**: `RollbackResult`

## 3. 数据类型定义 (Rust / JSON)

### 3.1 HostInfo
```json
{
  "hostname": "android-Pixel-6",
  "os": "android",
  "arch": "arm64-v8a",
  "os_version": "14",
  "adapter_version": "0.1.0"
}
```

### 3.2 ExecuteResult
```json
{
  "ok": true,
  "message": "Clicked at (500, 500)",
  "output": { "clicked": true, "x": 500, "y": 500 },
  "duration_ms": 120
}
```

### 3.3 Snapshot
```json
{
  "timestamp": "2026-05-13T12:00:00Z",
  "capability_id": "android.app.launch",
  "state": { "was_running": false, "package_name": "com.android.settings" }
}
```

## 4. 错误处理

错误响应使用 JSON-RPC 标准格式，`code` 为 `-32000` 偏移量。

| 错误名 | 含义 |
| :--- | :--- |
| `CapabilityNotFound` | Adapter 不支持该指令 |
| `PreconditionFailed` | 环境检查失败（如设备离线） |
| `ExecutionFailed` | 指令执行出错 |
| `VerificationFailed` | 执行后验证未通过 |
| `PermissionDenied` | 权限不足 |
| `Internal` | 内部服务错误 |

---

## 5. gRPC Surface (WS-2.1)

> Version: v1 · 2026-06-11 · 与 `crates/binder-grpc/proto/binder/v1/core.proto` 对齐。

### 5.1 概述

`binder-grpc` 是 binder-core 的 gRPC 适配层。它把 `bin/binderd` 在
`127.0.0.1:5010` 上暴露的 **37 个 JSON-RPC 方法**（`BinderCoreRpc`
trait）一对一映射为 gRPC 单向 RPC。复杂 / 开放结构（`serde_json::Value`）
在 gRPC 一侧渲染为 `google.protobuf.Struct`，与 JSON-RPC 的 wire
字段名 100% 兼容 —— 现有 JSON-RPC 客户端不受影响。少数强类型
返回（`ExecuteResult`、`ListCapabilitiesResponse`、
`ListAdaptersResponse`、`ListAuditLogsResponse`、`StringValue`）
使用 typed proto message；其余方法均 `Struct` 透传。

包名：`binder.v1`（版本化预留 v2 升级空间）。

> **v1 设计取舍**：早期草案（plan §WS-2.1）打算把
> `CloudEdgeSession` / `LiveDeviceState` / `TacticalDecision` /
> `StepTelemetry` / `CloudDirective` 等强类型 envelope 也做成
> 独立 proto message（通过 `From` 互转）。实际落地时发现
> `prost-types` 0.14 不提供 serde derive，`prost-build` 也
> 没有简便的 "让所有 message 派生 serde" 路径，要正确转换
> 嵌套的 chrono / enum / oneof 字段需要手写几十个 `From`
> impl。**v1 走保守路线**：把 envelope 全部以 `Struct` 透传，
> 让 `binder_schemas::cloud_edge::*` 仍是 source of truth。
> v2 可以再把 envelope 升级为 typed message（用
> `proto-build` 的 `type_attribute` 钩子或手写 fds）。

### 5.2 部署形态

```text
┌──────────────────┐    gRPC     ┌────────────────┐    JSON-RPC    ┌──────────────┐
│  Python / Go /   │ ──────────► │ bin/binder-grpc│ ─────────────► │ bin/binderd  │
│  TypeScript SDK  │  :5014      │  (this crate)  │  :5010         │  (core)      │
└──────────────────┘             └────────────────┘                └──────────────┘
```

`bin/binder-grpc` 是**独立进程**，与 `bin/binderd` 共享同一套
JSON-RPC 入口路径。WS-1.5 已经把 `host_agent` 注入统一到所有
`execute_intent` / `run_mission` / `data.delete` 入口 —— gRPC
适配器复用这些路径，自动继承 TrustTier 决策、Audit 写入、
AuthorityLease 校验、Policy Engine 决策顺序。

### 5.3 启动

```bash
# 1) 启动 binderd
BINDER_BIND_ADDR=127.0.0.1:5010 cargo run -p binderd

# 2) 启动 gRPC 适配器（独立进程）
BINDER_GRPC_BIND_ADDR=127.0.0.1:5014 \
BINDER_BIND_ADDR=http://127.0.0.1:5010 \
  cargo run -p binder-grpc-bin --bin binder-grpc
```

环境变量：

| 变量 | 默认 | 用途 |
| :--- | :--- | :--- |
| `BINDER_GRPC_BIND_ADDR` | `127.0.0.1:5014` | gRPC 监听地址 |
| `BINDER_BIND_ADDR` | `http://127.0.0.1:5010` | 上游 `bin/binderd` JSON-RPC 地址 |
| `BINDER_GRPC_TLS_CERT` | unset | rustls 证书路径（v1 尚未启用，预留） |
| `BINDER_GRPC_TLS_KEY` | unset | rustls 私钥路径（v1 尚未启用，预留） |
| `RUST_LOG` | `binder_grpc=info` | 标准 tracing-subscriber env filter |

### 5.4 方法清单（37 个）

每个 `#[method(name = "X")]` 在 proto 里都有一个对应 RPC。v1
设计原则：**复杂 / 开放结构（serde_json::Value）一律用
`google.protobuf.Struct` 透传** —— 不发明新的 proto message
类型。少数字段明确的端点（`ExecuteResult` 的 4 字段、
`ListCapabilitiesResponse` 的 id 列表等）用 typed message；
`string` 返回类型用 `StringValue` envelope（proto3 不允许
裸 `string` 作为顶层返回）。

| gRPC method | JSON-RPC method | 返回类型 |
| :--- | :--- | :--- |
| `Chat` | `chat` | `ExecuteResult` |
| `ExecuteIntent` | `execute_intent` | `ExecuteResult` |
| `PreviewIntent` | `preview_intent` | `Struct` |
| `RunMission` | `run_mission` | `Struct` |
| `RunIntentPlan` | `run_intent_plan` | `Struct` |
| `MissionStatus` | `mission_status` | `Struct` |
| `MissionResume` | `mission_resume` | `Struct` |
| `CancelMission` | `cancel_mission` | `Struct` |
| `ListMissions` | `list_missions` | `Struct` |
| `MissionArchive` | `mission_archive` | `Struct` |
| `DataInventory` | `data.inventory` | `Struct` |
| `DataDelete` | `data.delete` | `Struct` |
| `ExportExperience` | `export_experience` | `StringValue` |
| `EvolutionPrepareAdapter` | `evolution.prepare_adapter` | `Struct` |
| `SessionOpen` | `session.open` | `Struct` |
| `SessionStreamState` | `session.stream_state` | `Struct` |
| `SessionObserve` | `session.observe` | `Struct` |
| `SessionUpdateState` | `session.update_state` | `Struct` |
| `SessionSendDirective` | `session.send_directive` | `Struct` |
| `MissionStepDecide` | `mission.step_decide` | `Struct` |
| `MissionStepExecute` | `mission.step_execute` | `Struct` |
| `SessionPause` | `session.pause` | `Struct` |
| `SessionResume` | `session.resume` | `Struct` |
| `SessionCancel` | `session.cancel` | `Struct` |
| `MemoryQuery` | `memory.query` | `Struct` |
| `SessionPerformanceReportMsg` | `session.performance_report` | `Struct` |
| `ExperienceExport` | `experience.export` | `StringValue` |
| `Health` | `health` | `Struct` |
| `Diagnose` | `diagnose` | `Struct` |
| `ListAuditLogs` | `list_audit_logs` | `ListAuditLogsResponse` |
| `VerifyAuditLogs` | `verify_audit_logs` | `Struct` |
| `ExportAuditLogs` | `export_audit_logs` | `Struct` |
| `ListCapabilities` | `list_capabilities` | `ListCapabilitiesResponse` |
| `GetCapability` | `get_capability` | `Struct` |
| `ReliabilityReport` | `reliability.report` | `Struct` |
| `ListAdapters` | `list_adapters` | `ListAdaptersResponse` |

> 注：实际方法数为 37（包含 `experience.export` 等），不是
> 早期估算的 26。最新清单见
> `crates/binder-rpc/src/lib.rs:234-435`。

### 5.5 认证 / 鉴权

WS-2.1 阶段 gRPC 适配器**不引入新的鉴权层**。所有 37 个方法
统一走 JSON-RPC 入口，由 `bin/binderd` 内部的 TrustTier 决策
（WS-1.5）执行：

* `host_agent` 字段从 JSON-RPC `params[0]` 中由调用方携带
  （与现有 MCP / JSON-RPC 客户端完全一致）；gRPC 适配器
  **不重新注入** host_agent，避免双计指纹。
* `audit_log` 表的 `host_agent.fingerprint` 字段
  100% 非空（Phase-1 验证项 #5 已通过）。
* T0 客户端即使走 gRPC 发 raw capability 工具，仍会被
  `PolicyEngine::decide` 拒绝 —— 通道与 TrustTier 解耦。

后续若需要 mTLS / API Key 鉴权层，按以下顺序添加（不在 WS-2.1
范围内）：

1. tonic `ServerTlsConfig` 启用 rustls 双向 TLS（环境变量
   `BINDER_GRPC_TLS_*`）。
2. tonic `Request<...>` 拦截器读 `authorization` metadata
   注入 `PolicyContext.caller.trust_tier`。
3. 不破坏现有 JSON-RPC wire / 不修改 `BinderCoreRpc` trait。

### 5.6 错误映射

| 上游 `bin/binderd` 行为 | gRPC `Status` |
| :--- | :--- |
| JSON-RPC `error` envelope | `Status::internal("upstream error: ...")` |
| `bin/binderd` 不可达 / TCP 失败 | `Status::internal("upstream send: ...")` |
| 响应 JSON 解析失败 | `Status::internal("upstream decode: ...")` |
| 响应 `result` 字段缺失 | `Status::internal("upstream returned no result")` |
| proto / Rust type decode 失败 | `Status::internal("decode {Type}: ...")` |

gRPC 错误码细节（`Code::Internal` vs `Code::Unauthenticated` 等）
的细粒度区分是 WS-2.1 后续工作 —— 当前的 `Internal` 是
**最保守选择**，与 JSON-RPC 错误码的 `-32000` 偏移量语义一致。

### 5.7 Python 客户端示例（WS-2.3 占位）

```python
# 待 WS-2.3 自动生成 sdks/python 后替换。
# 当前手写示例（仅供联调参考）：
import grpc
from binder.v1 import core_pb2, core_pb2_grpc

ch = grpc.insecure_channel("127.0.0.1:5014")
stub = core_pb2_grpc.BinderCoreStub(ch)
resp = stub.Chat(core_pb2.ChatRequest(input="open calculator"))
print(resp.ok, resp.message, resp.duration_ms)
```

### 5.8 验证

| 阶段 | 验证项 | 状态 |
| :--- | :--- | :--- |
| Unit | `cargo test -p binder-grpc` 14+ 测试通过 | 通过（`tests/e2e.rs` 11 个 + `tests/in_process_smoke.rs` 3 个） |
| Build | `cargo build -p binder-grpc` 0 警告 | 通过 |
| Build | `cargo build -p binder-grpc-bin` 0 警告 | 通过 |
| Build | `cargo build -p binderd` 0 警告（不破坏现有） | 通过 |
| Smoke | gRPC 启动 + 8 个核心方法端到端 | 通过（chat / execute_intent / health / list_capabilities / get_capability / list_adapters / mission_status / run_mission） |
| Wire | gRPC 通道与 JSON-RPC 通道返回 `host_agent.fingerprint` 一致 | 透传不重算（与 Phase-1 #5 一致） |
| CI 依赖 | `protoc` 缺失时 `BINDER_GRPC_SKIP_PROTOC=1` 走预生成 fds | 已支持（`build.rs` 自动探测） |

---

## 6. REST + SSE Surface (WS-2.2)

### 6.1 概述

`crates/binder-rest/` 提供 axum 0.7 的 HTTP / SSE 入口，一对一镜像 `BinderCoreRpc`
的 26 个 JSON-RPC 方法（路径与字段名 wire 兼容），并附带两个额外的元数据端点：

| 端点 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/openapi.yaml` | GET | OpenAPI 3.1 spec（无认证，方便 SDK 生成器爬取） |
| `/openapi.json` | GET | 同上，JSON 形式 |

REST 是一个**纯薄适配器** —— 26 个 handler 的 body 都是三步式：
1. 解析 path / query / body
2. 反向调 binderd JSON-RPC（`call_json_rpc(method, params)`）
3. 包成 `{ ok: true, result: ... }` envelope 返回

REST 不发明新字段、不重写 policy / audit 逻辑；这些都在 binderd 的
JSON-RPC 层统一执行。

### 6.2 部署形态

独立 binary `bin/binder-rest`，默认 `127.0.0.1:5015`，反向代理
`127.0.0.1:5010` 上的 binderd。当 SSE 路径（`/v1/device/watch`）需要
实时事件时，推荐在 `bin/binderd` 进程内通过
`binder_rest::BinderRestAdapter::with_fleet(core_url, Arc<FleetRegistry>)`
直接持有 fleet handle —— 独立 binary 模式下 SSE 路径会返回 501，提示
调用方改用 JSON-RPC `device.watch` 方法或 polling。

```bash
# 独立 binary（无 SSE 实时事件）
BINDER_BIND_ADDR=http://127.0.0.1:5010 \
BINDER_REST_BIND_ADDR=127.0.0.1:5015 \
cargo run -p binder-rest --bin binder-rest

# 同进程嵌入（带 SSE 实时事件）—— 在 bin/binderd 的启动序列里：
let fleet = Arc::new(FleetRegistry::open(&path)?);
let rest = BinderRestAdapter::with_fleet(
    "http://127.0.0.1:5010".into(),
    fleet.clone(),
);
let router = Arc::new(rest).router();
tokio::spawn(async move { axum::serve(listener, router).await });
```

### 6.3 认证 / 鉴权

`Authorization: Bearer <host-fingerprint>` 携带与 MCP `host_agent` 块同
语义的指纹（短 token 通常指代本地受信任进程，长 token 通常是远程 mTLS-DID
派生的 fingerprint）。Middleware 把 token 翻译成 `HostAgentInfo` 并注入
request extensions；handler 可通过 `Extension<HostAgentInfo>` 读取 trust
tier 等字段用于审计标注。

```http
GET /v1/health HTTP/1.1
Host: 127.0.0.1:5015
Authorization: Bearer abc123fingerprint
X-Trust-Tier: T1
```

| 状态码 | 含义 |
| :--- | :--- |
| 401 | 缺 / 错 `Authorization` header（`/openapi.yaml` 例外） |
| 502 | binderd JSON-RPC 上游错误 |
| 501 | `/v1/device/watch` 在独立 binary 模式下的优雅降级 |
| 400 | 请求体反序列化失败（axum 自动） |

`X-Trust-Tier` 可选，用于单次请求覆盖默认 trust tier（默认 `T1`，与
"远程 mTLS-authenticated host" 等价）。

### 6.4 端点清单（26 + 2）

REST 端点按域分组（与 OpenAPI tag 对齐）：

| 域 | 端点 |
| :--- | :--- |
| capability | `POST /v1/intent/execute`, `POST /v1/intent/preview`, `GET /v1/capability/list`, `GET /v1/capability/{id}`, `GET /v1/capability/reliability` |
| mission | `POST /v1/mission/run`, `GET /v1/mission/list`, `GET /v1/mission/{id}/status`, `POST /v1/mission/{id}/resume`, `POST /v1/mission/{id}/cancel`, `POST /v1/mission/{id}/archive`, `GET /v1/mission/{id}/experience` |
| session | `POST /v1/session/open`, `GET /v1/session/{id}/state`, `GET /v1/session/{id}/observe`, `POST /v1/session/{id}/update`, `POST /v1/session/{id}/directive`, `POST /v1/session/{id}/decision`, `POST /v1/session/{id}/execute`, `POST /v1/session/{id}/pause`, `POST /v1/session/{id}/resume`, `POST /v1/session/{id}/cancel`, `GET /v1/session/{id}/memory`, `GET /v1/session/{id}/report`, `GET /v1/session/{id}/experience` |
| audit / observability / fleet / data / experience | `GET /v1/audit/recent`, `GET /v1/audit/verify`, `GET /v1/audit/export`, `GET /v1/health`, `GET /v1/diagnose`, `GET /v1/adapter/list`, `GET /v1/device/list`, `GET /v1/device/{driver_id}/{device_id}`, `GET /v1/device/watch` (SSE), `GET /v1/data/inventory`, `POST /v1/data/delete`, `POST /v1/evolution/prepare` |

### 6.5 SSE 流

`GET /v1/device/watch` 推送 `DeviceEvent` 流（同 `device.watch` JSON-RPC
方法的事件 wire shape）：

```text
event: device_event
data: {"kind":"added","key":{"driver_id":"android","device_id":"emu-001"},"desc":{...}}

event: device_event
data: {"kind":"health_changed","key":{...},"old":0.95,"new":0.88}

event: device_event
data: {"kind":"quarantined","key":{...},"reason":"..."}
```

- `Content-Type: text/event-stream`
- 15s keepalive comment
- Lagged 客户端收到 `: lagged:N` comment 提示追帧数
- 仅同进程 `with_fleet(...)` 模式可用；独立 binary 返回 501 + 引导使用 JSON-RPC `device.watch`

### 6.6 OpenAPI 3.1 spec

通过 `utoipa::OpenApi` 在 build time 拼装。每个 handler 都带
`#[utoipa::path]` 注解（`summary`、`request_body`、`responses`、`security`、
`tag`），spec 在启动时通过 `export_spec_to_yaml` 写到
`BINDER_REST_OPENAPI_PATH`（默认 `./openapi.yaml`），可直接喂给：

```bash
npx openapi-generator-cli generate \
    -i ./openapi.yaml \
    -g typescript-axios \
    -o sdks/typescript-rest/
```

### 6.7 Wire 兼容性

REST 与 JSON-RPC / gRPC 共用同一份 `binder_core::policy::TrustTier` /
`HostAgentInfo` 字段（`id` / `fingerprint` / `trust_tier`）。调用方在
三个通道之间切换时**不必改业务代码**；fingerprint 是稳定标识符。

### 6.8 验证

| 阶段 | 验证项 | 状态 |
| :--- | :--- | :--- |
| Unit | `cargo test -p binder-rest --lib` 7 测试通过 | 通过（`server::tests::*`） |
| E2E | `cargo test -p binder-rest --test e2e` 13 测试通过 | 通过（auth、8 个核心端点、SSE 501 fallback、trust_tier override、OpenAPI YAML） |
| SSE | `cargo test -p binder-rest --test sse_smoke` 1 测试通过 | 通过（FleetRegistry → broadcast → axum Sse 端到端） |
| OpenAPI | `cargo test -p binder-rest --test openapi_smoke` 3 测试通过 | 通过（YAML 往返、`openapi: 3.1.x`、≥26 paths、bearer_auth security scheme、tag 集合稳定） |
| Build | `cargo build -p binder-rest` 0 警告 | 通过 |
| Build | `cargo build -p binderd` 0 警告（不破坏现有） | 通过 |
