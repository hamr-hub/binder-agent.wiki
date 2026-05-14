# AI Intent Binder - 技术方案文档

## 1. 总体架构

### 1.1 分层架构

```mermaid
graph TD
    User["用户 (自然语言)"] --> LLM["AI Intent Agent<br/>- 意图识别<br/>- 参数抽取"]
    LLM --> Core["Binder Core (binderd)<br/>- 策略引擎<br/>- 状态机<br/>- 审计日志"]
    Core --> RPC["JSON-RPC (Http/UDS)"]
    RPC --> Android["Android Host Adapter<br/>ADB Engine"]
    RPC --> Linux["Linux Host Adapter<br/>systemd/D-Bus"]
    RPC --> macOS["macOS Host Adapter<br/>Accessibility API"]
    RPC --> Browser["Browser Adapter<br/>Playwright/CDP"]
    
    Android --> ADevice["Android Phone"]
    Linux --> LDevice["Linux Server"]
    macOS --> MDevice["Mac M-Series"]
    Browser --> BTab["Web Pages"]
```

### 1.2 核心原则

- **执行权隔离**：LLM 仅负责生成结构化 Intent，无权直接执行命令。
- **能力注册制**：所有动作必须预注册为 Capability，且符合 JSON Schema 约束。
- **平台透明性**：Binder Core 通过统一的 RPC 接口与各平台 Host Adapter 通信。
- **可审计性**：每一个动作（从意图到执行结果）都记录在 append-only 的哈希链审计日志中。

## 2. 模块详细设计

### 2.1 Binder Core (`binder-core`)
- **Capability Registry**：管理所有 `.yaml` 定义的能力。
- **Policy Engine**：基于风险等级（R0-R4）和用户角色进行动态决策。
- **Execution State Machine**：驱动指令从“接收”到“审计完成”的 15 个状态转换。

### 2.2 Android Host Adapter (`binder-host-android`)
- **ADB 引擎**：封装 `adb` 命令，提供对物理设备或模拟器的控制。
- **UI 解析器**：基于 `uiautomator dump` 提供 XML 布局解析，实现基于文字的定位。
- **手势模拟**：封装 `input swipe` 和 `input draganddrop` 实现复杂手势。
- **Mock 模式**：内置 Mock 响应，支持脱离物理设备的自动化测试。

## 3. 技术栈选型

| 维度 | 技术选型 | 理由 |
| :--- | :--- | :--- |
| **语言** | Rust | 高性能、类型安全、零成本抽象，适合系统级 Agent |
| **异步框架** | Tokio | Rust 事实上的异步运行标准 |
| **通信协议** | JSON-RPC 2.0 (`jsonrpsee`) | 轻量、跨语言支持好，适合进程间通信 |
| **序列化** | Serde | 极速、功能强大的序列化框架 |
| **数据库** | SQLite (`rusqlite`) | 无需安装，适合嵌入式审计日志 |
| **校验** | `jsonschema` | 严格校验 LLM 输出，防止指令注入 |

## 4. 安全设计

- **指令白名单**：Adapter 仅接受 Capability Registry 中存在的指令。
- **参数脱敏**：审计日志记录前会自动根据规则脱敏敏感参数。
- **防重放**：每个 Intent 带有唯一的 UUID，Core 记录已执行的 ID。
- **沙箱化建议**：Phase 2 将引入进程级沙箱，限制 Adapter 的文件访问范围。
