# AI Intent Binder - 接口协议文档

<<<<<<< HEAD
> Version: v1.1 · 2026-05-17 · 与 `schemas/intent.schema.json` 和 `capabilities/android/` 21 项 Android Capability 对齐。
=======
> Version: v1.1 · 2026-05-17 · 与 `schemas/intent.schema.json` 和 `capabilities/android/` 26 项 Android Capability 对齐。
>>>>>>> 00b6840 (init)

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
<<<<<<< HEAD
        "android.device.info",
        "android.device.battery",
        "android.device.network",
        "android.app.launch",
=======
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
>>>>>>> 00b6840 (init)
        "android.app.force_stop",
        "android.screen.click",
        "android.screen.swipe",
        "android.screen.screenshot",
        "android.screen.pull_screenshot",
<<<<<<< HEAD
=======
        "android.screen.record",
>>>>>>> 00b6840 (init)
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
