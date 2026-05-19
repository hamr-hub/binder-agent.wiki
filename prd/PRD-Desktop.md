# 子 PRD · Desktop Agent (Linux / macOS / Windows)

> Version: v1.0 · 2026-05-14 · Status: **Draft**
>
> 父文档：[../PRD.md](../PRD.md) ·  关联：[PRD-Browser.md](./PRD-Browser.md)
>
> 本文界定 Linux / macOS / Windows 三个桌面平台上 AI Intent Binder 的形态、Capability 范围、性能/安全验收。Browser 子 PRD 单独维护，但桌面 Adapter 与 Browser Adapter 在同一 host 进程内可共存。

---

## 0. 范围与产品定位

### 0.1 与移动端的核心差异

| 维度 | Desktop | Mobile / Android |
| :--- | :--- | :--- |
| 用户主要诉求 | 跨平台运维、自动化办公、研发助手 | 个人助理、QA 自动化 |
| 自然权限模型 | OS user uid + ACL + 守护进程 | App sandbox + a11y / ADB |
| 政策风险 | 低（无 Play 政策约束） | **高**（Google Play 2026-01-28 限制） |
| 主要威胁 | 屏幕 OCR 注入、远端 RPA 提权、`sudo` 滥用 | UI overlay / 通知注入 |
| Verifier 难度 | 中（窗口树相对稳定） | 高（多 ROM / 多分辨率） |

### 0.2 三平台分级

| 平台 | Phase 1 状态 | 主要价值 |
| :--- | :--- | :--- |
| **Linux** (x86_64 / ARM64) | MVP 内 | 服务器 / 边缘设备运维、CI / 开发机 |
| **macOS** (Apple Silicon) | MVP 内 | 开发者日常 / Apple 生态自动化 |
| **Windows** (x86_64) | MVP 内 | 企业办公主力 / RPA 替代 |

> 不在范围：Linux GUI（X11/Wayland 通用 RPA）— 推迟到 Phase 4，仅在受控 Wayland compositor 中给少量 Capability。

---

## 1. Persona 与场景

### 1.1 P-D1 · 个人开发者

- 设备：MacBook / Windows 笔记本 / 双系统 Linux。
- 诉求：用一句话拉镜像、跑测试、查日志、整理桌面文件。
- 典型 Intent：
  - `system.process.list(filter=node)`
  - `linux.service.status(service=docker)`
  - `windows.app.open(name=Outlook) + windows.app.close`
- 不接受：每次都要确认；同一意图重复后应可"信任"。

### 1.2 P-D2 · 企业 SRE

- 设备：100 + Linux 边缘节点 / 办公 Mac & Windows 混合。
- 诉求：批量诊断；变更前出干跑（dry-run）。
- 典型 Intent：
  - `system.network.status` × N
  - `linux.service.restart(service=collector, dry_run=true)`
  - `audit export --since 7d --signed`
- 关键约束：`dry_run` 必须默认开启；显式 `--apply` 才落地；变更必须含审批 ID。

### 1.3 P-D3 · 个人办公 / 知识工作者

- 设备：单台 Mac / Windows。
- 诉求：自然语言驱动 Office / 邮件 / 文件操作。
- 典型 Intent：
  - `darwin.app.open(name=Numbers)`、`windows.ui.click(locator=...)`
  - `file.read_confined(path=~/Documents/draft.md)`
- 关键约束：永远在 user uid；不接触 `/Users/<other>` / `C:\Users\<other>`。

---

## 2. 部署形态

```
┌─────────────────────────────────────────────────┐
│                Desktop Host                     │
│                                                 │
│  ┌──────────┐  Unix Socket / Named Pipe         │
│  │ binderd  │ <───────────────────────────────┐ │
│  │ (Core)   │                                 │ │
│  └────┬─────┘                                 │ │
│       │ JSON-RPC                              │ │
│       ▼                                       │ │
│  ┌──────────────────────────────────┐         │ │
│  │ binder-host-{linux/darwin/windows}│        │ │
│  │   ├─ FS adapter (limited paths)  │         │ │
│  │   ├─ Process / Service adapter   │         │ │
│  │   ├─ UI Automation adapter       │         │ │
│  │   └─ Network info adapter (RO)   │         │ │
│  └──────────────────────────────────┘         │ │
│                                                 │
│  binderctl (CLI)  ─────────────────────────────┘│
└─────────────────────────────────────────────────┘
```

- **守护**：`systemd --user`（Linux）/ `launchd --plist`（macOS）/ Windows Service（Windows）。
- **权限**：默认绑定到 user uid；`sudo` / Admin 提权动作必须经独立 sudo helper（不在 daemon 内常驻）。
- **多用户**：每个 user 一份 daemon；不复用。

---

## 3. Capability 集合

> 通用 Capability 见 `capabilities/common/`；平台特定见 `capabilities/{linux,darwin,windows}/`。

### 3.1 通用（跨平台）

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
| `system.info` | R0 | OS、CPU、内存、uptime |
| `system.network.status` | R0 | interface、IP、route、DNS |
| `system.process.list` | R0 | 支持 filter；脱敏 user / cmdline 中的 token |
| `file.read_confined` | R0 | 路径白名单（HOME / `/var/log` 子集），大小上限 1 MB |
| `file.glob_confined` | R0 | 同上路径白名单 |
| `health.check` | R0 | binderd / adapter 自身健康 |
| `audit.export` | R0 | 全量 / 增量 / 时间窗 + 签名 |

### 3.2 Linux

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
| `linux.service.status` | R0 | systemctl is-active / is-enabled |
| `linux.service.restart` | R3 | systemctl restart；要求 `dry_run` 默认 true |
| `linux.firewall.list_rules` | R0 | iptables / nftables / ufw |
| `linux.package.list_installed` | R0 | dpkg / rpm / pacman 适配 |
| `linux.kernel.dmesg_tail` | R1 | 仅 root 可读时才尝试 |
| `linux.cgroup.summary` | R0 | systemd-cgls 摘要 |
| `linux.disk.usage` | R0 | df -h 等价 |

### 3.3 macOS（Darwin）

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
| `darwin.app.open` | R1 | `open -a` |
| `darwin.app.close` | R2 | osascript / AppleEvent |
| `darwin.permission.check` | R0 | TCC（Accessibility / Automation）权限状态 |
| `darwin.system.battery` | R0 | pmset；电池信息 |
| `darwin.notification.show` | R1 | 仅自家通知；不读他人通知 |
| `darwin.window.list` | R0 | CGWindowListCopyWindowInfo（公开接口） |

### 3.4 Windows

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
| `windows.app.open` | R1 | Start menu / shell:Apps |
| `windows.app.close` | R2 | UIA AutomationCloseWindow |
| `windows.ui.inspect` | R0 | UIA tree dump |
| `windows.ui.click` | R2 | UIA InvokePattern；坐标必须落在 dump 元素 bounds 内 |
| `windows.system.info` | R0 | WMI 摘要 |
| `windows.service.status` | R0 | Get-Service |
| `windows.network.status` | R0 | Get-NetAdapter / Get-NetRoute |

### 3.5 暂缓 / 不计划

| 类型 | 原因 |
| :--- | :--- |
| Linux 任意 X11/Wayland UI 控制 | 生态碎片化 → Phase 4 |
| macOS sudo helper 集成 | 需要 SMJobBless 流程；Phase 3 |
| Windows PowerShell `Invoke-Expression` | LLM 不能输出可执行代码（架构禁止） |
| 任何平台的"打开浏览器并自动登录" | 用 [PRD-Browser.md](./PRD-Browser.md) 流程 |
| sudo / runas / pkexec 提权 | Phase 3 + 必须独立 helper + 显式 R3 流程 |

---

## 4. 验收标准（Desktop 专属补充）

### 4.1 性能（基线机型）

> 基线机型：Linux Ubuntu 24.04 (i7-12700) / macOS 14 (M2) / Windows 11 23H2 (i7-13700)。

| Capability | 目标 P95 |
| :--- | :--- |
| `system.info` | ≤ 100 ms |
| `system.process.list` | ≤ 200 ms |
| `linux.service.status` | ≤ 150 ms |
| `darwin.app.open` E2E | ≤ 1.5 s（含 launchd cold start） |
| `windows.ui.inspect`（中等窗口） | ≤ 600 ms |
| `windows.ui.click` E2E | ≤ 700 ms |
| `audit.export` 1 天数据 | ≤ 2 s |

<<<<<<< HEAD
=======
### 4.1.1 原生 Fast Path 策略

桌面能力优先走 OS 原生 API，只有在目标 API 不可用或权限不足时才回退到 shell / PowerShell / AppleScript。目标是减少进程启动、脚本解释、UIA 属性逐项跨进程读取带来的固定开销。

| 平台 | Capability | 优先实现 | 回退实现 | 性能收益来源 |
| :--- | :--- | :--- | :--- | :--- |
| macOS | `darwin.window.list` | `CGWindowListCopyWindowInfo` | `osascript` + System Events | 单次 CoreGraphics 调用返回窗口元数据；通常不需要 Accessibility TCC |
| macOS | `darwin.system.battery` | IOKit power source API | `pmset -g batt` | 避免启动 `pmset` 子进程并解析本地化文本 |
| macOS | `darwin.app.open` / `darwin.app.close` | LaunchServices / NSWorkspace / NSRunningApplication | `open` / AppleScript / `pkill` | 复用进程内 framework 调用，减少冷启动外部命令 |
| Windows | `windows.ui.inspect` | UI Automation COM + `CacheRequest` / `FindFirstBuildCache` | `powershell.exe` + .NET UIA | 预取 Name / AutomationId / ControlType / BoundingRectangle，避免每个节点重复 COM 往返 |
| Windows | `windows.ui.click` | UIA `InvokePattern` / `ExpandCollapsePattern` | PowerShell UIA script | 直接调用模式接口，避免脚本启动和坐标退化 |
| Windows | `system.network.status` | IP Helper `GetAdaptersAddresses` | `Get-NetAdapter` / `Get-NetRoute` | 本机 API 读取 adapter 链表，避免 PowerShell 模块加载 |
| Windows | `system.service.status` | SCM `QueryServiceStatusEx` | `Get-Service` | 直接查询 Service Control Manager，减少 PowerShell 启动开销 |

实现约束：

- Fast path 返回结果必须包含 `source` 字段，便于基准测试区分原生路径和回退路径。
- 回退路径保留相同语义，但允许返回 `degraded=true` / `requires_permission=true` 描述缺失能力。
- `windows.ui.inspect` 默认限制 `max_depth` / `max_nodes`，并优先扫描桌面子窗口而不是完整 descendants 树。

>>>>>>> 00b6840 (init)
### 4.2 兼容性

| 平台 | 支持版本 |
| :--- | :--- |
| Linux | Ubuntu 22.04 / 24.04、Debian 12、RHEL 9、Arch、Alpine 3.19+ |
| macOS | 14 (Sonoma) / 15 (Sequoia) / 26 (TBD) |
| Windows | 10 1809+ / 11 / Server 2022 |
| 架构 | x86_64、ARM64 |

### 4.3 离线 / 在线行为

- binderd 启动不应触发任何外网请求（除非 LLM 配置使用云模型）。
- `system.network.status` 仅本地查询；不发探测包。

### 4.4 基准

- **OSWorld 子集** (Phase 2)：跑 OSWorld 中能在我们 capability 集合内完成的子集 (~30%)；其余标记为 `OutOfScope`。
- **WindowsAgentArena** (Phase 3)：抽 30 task 跑 `windows.ui.*`。

---

## 5. 安全（Desktop 专属补充）

### 5.1 权限边界

| 平台 | 默认 uid | 提权方式 | 备注 |
| :--- | :--- | :--- | :--- |
| Linux | 当前 user | sudo helper（Phase 3） | daemon 永不 setuid root |
| macOS | 当前 user | osascript "with administrator privileges"（Phase 3） | 需 TCC 授权一次 |
| Windows | 当前 user | RunAs / UAC（Phase 3） | daemon 不带 SeDebug |

### 5.2 文件读取边界

`file.read_confined` 默认白名单：

```
$HOME/Documents/**
$HOME/Downloads/**
$HOME/Desktop/**
/var/log/**           # Linux 只读
/Library/Logs/**      # macOS 只读
%LOCALAPPDATA%\Temp\**  # Windows
```

显式黑名单（永不读）：

```
**/.ssh/**
**/.aws/**
**/.gnupg/**
**/.kube/**
**/credentials*
**/secret*
**/id_rsa*
%APPDATA%\Microsoft\Credentials\**
$HOME/Library/Keychains/**
```

### 5.3 屏幕 / 剪贴板 / 截图

| Capability | 默认 | 缓解 |
| :--- | :--- | :--- |
| 屏幕截图 | **不在 MVP**；Browser Adapter 才有截图 | 桌面截图涉及多窗口隐私 |
| 剪贴板读 | **不在 MVP** | 一旦启用必须显式 `clipboard.read.confirm=true` |
| 屏幕 OCR | **不在 MVP** | 推迟到 Phase 3，OCR 文本永远入 `<untrusted>` 段 |

### 5.4 sudo / Admin 提权（Phase 3）

- 独立 sudo helper 进程；Core 通过 short-lived ticket 调用，每条 Intent 一票，不可复用。
- ticket 写入审计；含 user、capability、approval id、ttl。

### 5.5 输入分通道

- LLM 输入与 Mobile 一致：`<system>` / `<user>` / `<observation>`。
- `system.process.list` 等返回值如 cmdline 含外部 URL，必须打 `<untrusted scope="cmdline">`。

---

## 6. 与 Browser 子 PRD 的关系

桌面 host 进程同时承载 `binder-host-browser`，两者通过同一个 binderd 暴露能力：

```
binderd (Core)
  ├─ binder-host-{platform}  → OS 级 capability
  └─ binder-host-browser     → 浏览器内 capability
```

Capability ID 通过命名空间区分（`darwin.*` / `windows.*` / `linux.*` / `browser.*`）。

> 注：跨进程 Capability 组合（例如"用桌面 launcher 打开浏览器并访问 URL"）由 Core 层做执行编排，不允许 LLM 输出"组合命令"。

---

## 7. 风险登记簿（Desktop 专属）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RD-01 | macOS TCC 弹窗阻塞 | 高 | 中 | 启动时检测 TCC 状态；缺权限直接 `permission_required` 拒绝 |
| RD-02 | Windows UIA tree 在某些 app 不完整 | 中 | 中 | 失败时返回 `ui_tree_partial`；不静默退化为坐标点击 |
| RD-03 | systemd 在容器内不可用 | 中 | 中 | 启动检测；不可用 → `linux.service.*` 全部 `unsupported_environment` |
| RD-04 | 防病毒软件拦截守护进程 | 中 | 高 | 二进制做 EV / Apple 公证签名；提供静默卸载脚本 |
| RD-05 | 屏幕 OCR 注入（Phase 3 才暴露） | 高 | 高 | OCR 文本永远 `<untrusted>` 段；R2+ 需显式确认 |
| RD-06 | 文件白名单绕过（symlink） | 中 | 高 | `realpath` 解析 + canonicalize；越界 → 拒绝 |
| RD-07 | sudo 提权被复用 | 低 | 高 | 一票一用 + ttl ≤ 60 s + 审计强签 |
| RD-08 | Windows Defender SmartScreen 误判 | 中 | 中 | EV 签名 + 提交白名单；有可观察的下载量曲线 |
<<<<<<< HEAD
=======
| RD-09 | 外部脚本路径性能波动 | 中 | 中 | 原生 API fast path 优先；外部命令仅作为兼容回退并在结果中标记 `source` |
>>>>>>> 00b6840 (init)

---

## 8. 与其他子 PRD 的依赖

| 子 PRD | 依赖关系 |
| :--- | :--- |
| [PRD-Security.md](./PRD-Security.md) | 7 层防御；OCR / 剪贴板专项 |
| [PRD-Capability-Policy.md](./PRD-Capability-Policy.md) | `file.read_confined` 白/黑名单 schema |
| [PRD-Compliance.md](./PRD-Compliance.md) | 企业部署；EU AI Act Article 26 deployer 义务 |
| [PRD-Browser.md](./PRD-Browser.md) | 通过同一 binderd 调度 |

## 9. 参考资料

1. *OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments*, NeurIPS 2024.
2. *OSWorld-Verified Benchmark*, BenchLM 2026-05.
3. Anthropic, *Computer Use System Card § 4.x* (Sonnet/Opus 4.x 系列).
<<<<<<< HEAD
4. Microsoft, *UIA 3 specification*.
5. Apple, *Accessibility & Automation TCC reference*.
6. systemd-tmpfiles / launchd / Windows SCM 官方文档。
=======
4. Microsoft, [UI Automation specification](https://learn.microsoft.com/en-us/windows/win32/winauto/ui-automation-specification).
5. Microsoft, [IUIAutomationElement::FindFirstBuildCache](https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nf-uiautomationclient-iuiautomationelement-findfirstbuildcache).
6. Microsoft, [GetAdaptersAddresses](https://learn.microsoft.com/en-us/windows/win32/api/iphlpapi/nf-iphlpapi-getadaptersaddresses).
7. Microsoft, [QueryServiceStatusEx](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-queryservicestatusex).
8. Apple, [CGWindowListCopyWindowInfo](https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo(_:_:)?language=objc).
9. Apple, [IOPSGetPowerSourceDescription](https://developer.apple.com/documentation/iokit/1523867-iopsgetpowersourcedescription?language=objc).
10. Apple, *Accessibility & Automation TCC reference*.
11. systemd-tmpfiles / launchd / Windows SCM 官方文档。
>>>>>>> 00b6840 (init)
