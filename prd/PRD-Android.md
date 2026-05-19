# 子 PRD · Android Agent

> Version: v1.1 · 2026-05-17 · Status: **Draft**
>
> 父文档：[../PRD.md](../PRD.md)
>
> 本文专门界定 Android 平台上 AI Intent Binder 的产品形态、合规路径、Capability 范围与验收标准。Android 是 LLM agent 受政策与系统约束最强的平台，本子 PRD 必须独立维护、独立评审。

---

## 0. 重要前提（2026 年政策现状）

> 在写代码之前必须读完本节。这是 Android 子 PRD 与 iOS / 桌面 / 浏览器子 PRD 最大的不同。

### 0.1 Google Play Accessibility API 政策

Google Play 的《Permissions and APIs that Access Sensitive Information》与 AccessibilityService 专项说明，对 AccessibilityService 做了实质性限制：

> **The Accessibility API is not designed and cannot be requested for an app that autonomously initiates, plans, and executes actions or decisions.**

具体被禁止的形态：

- AI 看屏幕并替用户点按钮的 app；
- 自动登录其他 app 的 app；
- 自动化遍历 app（开启 / 点击 / 提交）；
- LLM agent 自动预订、购买、发消息、改设置；
- "Do it for me" 助手；
- 由 UI 驱动的 RPA 工具。

**含义**：以 AccessibilityService 为后端的"通用 LLM 自动化代办 app" **不能上架 Google Play**。即使能签名分发，仍属政策违规。

### 0.2 Android 16 / 17 系统层收紧

- Android 17 引入 **Advanced Protection Mode (AAPM)** 官方 API。F2/F3 形态如部署设备端 APK，必须声明 `android.permission.QUERY_ADVANCED_PROTECTION_MODE` 后通过 `AdvancedProtectionManager.isAdvancedProtectionEnabled()` 检测状态，并在 AAPM 开启时进入受限模式。
- Android 16 新增 Accessibility 相关 API（如表单 required 字段暴露、UI toolkit 可检测无障碍显示模式）。这些 API 是给无障碍与 UI toolkit 正当用途使用的信号，不构成本项目使用 AccessibilityService 做通用自动化的依据。
- 本项目 MVP 的 F1 ADB 形态不依赖 AccessibilityService，不受 Play AccessibilityService 申报路径影响，但仍必须遵守“不得绕过系统隐私/安全控制”的产品边界。

### 0.3 行业攻击面同步加剧

- **AEIA-MN**（arXiv 2502.13053）在 AndroidWorld 上对 M3A/T3A 取得 **最高 93% 的攻击成功率**（通知 / 弹窗 + 推理间隙）。
- **GhostEI-Bench**（ICLR 2026 投稿）110 个动态环境注入测例显示，即使前沿模型仍存在明显漏洞率，多数模型 40%+。
- **HG-IDA\* 一次性越狱**（ICLR 2026 投稿）通过 ADB 操控时显形的 in-app prompt injection，对 GPT-4o 取得 82.5% 计划级 / 75% 执行级劫持。
- **MobileSafetyBench**（ICLR 2025）显示前沿 LLM agent 在间接 prompt injection 下"几乎不拒绝"，SCoT 提示有改善但远未达到生产级。

### 0.4 该子 PRD 的产品取向

基于 §0.1 / §0.2，本项目 **不走 Google Play 通用消费分发路线**。Android 形态聚焦三类合法合规路径：

| Form Factor | 部署方式 | 权限基础 | 典型受众 |
| :--- | :--- | :--- | :--- |
| **F1 · 开发者 / QA 模式** | `adb push` + ADB 控制 + `uiautomator dump` / dumpsys | ADB shell uid 2000 | 开发者、QA、自动化测试 |
| **F2 · 企业 MDM 模式** | 通过 EMM 分发，DeviceOwner / ProfileOwner | Android Enterprise APIs | 企业自有 / BYOD 设备 |
| **F3 · Shizuku / 系统提权模式** | Shizuku 守护进程 + 用户授权 | Shell uid 2000 持续化 | 极客、研究员、内部托管 |
| ~~F4 · 通用 a11y app~~ | ~~Play Store 分发~~ | ~~AccessibilityService~~ | **不在范围内（违规）** |

**任何 LLM-driven UI agent 部署于 F1/F2/F3 之外即视为越界**。Capability YAML 必须声明 `allowed_form_factors`；未声明时按最小权限默认仅允许 F1 本地开发/测试。

---

## 1. Persona 与场景

> 主 PRD §2 已声明全局 Persona，本节给出 Android 专属补充。

### 1.1 P-A1 · 开发者 / QA 工程师

- **诉求**：用一句自然语言驱动一组冒烟测试，多设备并行；失败时保留可回放证据。
- **设备状态**：USB / Wi-Fi ADB；`developer options` + `usb debugging` 已开。
- **典型 Intent**：
  - `mobile.test.run_flow(flow=login_smoke, target_platforms=[android])`
  - `android.app.launch + android.ui.click_text + android.screen.screenshot`
- **不接受的失败**：测试无回放（截图缺失、UI dump 缺失）。

### 1.2 P-A2 · MDM 管理员

- **诉求**：在企业资产设备上执行受限脚本（合规检查、收集主机指纹、推送配置）。
- **设备状态**：DeviceOwner 或 ProfileOwner 已配置；ADB 默认关闭。
- **典型 Intent**：
  - `android.device.info`、`android.device.network`、`android.device.battery`
  - `enterprise.policy.report` (Phase 3)
- **关键约束**：所有动作必须可经 `audit verify` 离线核对；任何 R3+ 操作必须二次确认 + 审批 ID。

### 1.3 P-A3 · 红蓝队 / 安全研究员

- **诉求**：在 emulator / sandboxed 设备上复现 mobile LLM agent 攻击（AEIA、GhostEI、HG-IDA*）；产出可签名的 trace。
- **设备状态**：受控 AVD / Genymotion / 物理研究机；网络隔离。
- **典型 Intent**：
  - `android.screen.ui_dump + adversarial.inject_overlay`（在受控环境下注入对抗 UI）
  - `audit export + audit verify`
- **关键约束**：所有对抗 Capability 必须打 `safety_lab_only: true`，主分发包默认禁用。

### 1.4 不在 Persona 范围

- **C-end 个人助理 app**：受 §0.1 限制，不分发。
- **儿童 / 未成年场景**：所有 R3+ 直接拒绝。

---

## 2. 部署形态与控制平面

### 2.1 F1 · ADB 模式

```
┌────────────────────┐  binderctl chat / intent
│  Host (PC / Mac)   │
│   binderd (Core)   │   JSON-RPC over Unix Socket / TCP+TLS
│  binder-host-android│ ─────────────────────────────────────────┐
└────────────────────┘                                            │
                                                                  ▼
                                                  ┌──────────────────────────┐
                                                  │ ADB daemon (uid 2000)    │
                                                  │  └─ uiautomator dump     │
                                                  │  └─ input tap/swipe/text │
                                                  │  └─ am start / pm list   │
                                                  │  └─ dumpsys              │
                                                  │  └─ screencap            │
                                                  └──────────────────────────┘
                                                                  ▲
                                                                  │ USB / Wi-Fi
                                                  ┌──────────────────────────┐
                                                  │ Android Device (API 26+) │
                                                  └──────────────────────────┘
```

- **优点**：无需安装任何设备端 app；兼容 emulator；权限上限即 ADB shell。
- **缺点**：必须开 USB 调试；Wi-Fi ADB 在锁屏后可能断；性能瓶颈在 ADB 通道（~100ms / cmd）。
- **MVP 默认形态**。

### 2.2 F2 · MDM 模式（Phase 3）

- 部署一个 `binder-host-android.apk` 作为 **DeviceOwner** 或 **ProfileOwner**。
- 通过 EMM (Android Management API / SamsungKnox / OEM API) 分发。
- 控制平面：DPC API + Restrictions Bundle + ADB Disabled。
- 执行平面：DPM (DevicePolicyManager) 调用 + 受限 UIAutomator（仅在工作 profile 内）。
- 出口标准：在 Pixel 8 / Galaxy S24 / 小米 14 三机型完成 10 项 enterprise.policy.* Capability 验证。

### 2.3 F3 · Shizuku 模式（Phase 2 实验）

- Shizuku 提供持久 shell uid 上下文；用户授权一次后可在不连 ADB 时执行 shell 级动作。
- 守护进程 `binderd` 通过 Shizuku Aidl 拿到 shell context。
- 风险：Shizuku 自身的供应链与签名链需要 cargo-audit 等价审计；不在 GA 默认通道。

### 2.4 不计划的形态

- AccessibilityService backend：受 §0.1 政策禁止；除非 Capability YAML 显式声明 `safety_lab_only: true` 且 host adapter binary 仅在内部研究分发。
- Magisk / root 模块：默认不计划；仅在企业设备 + 显式开启 `binder.android.root` feature flag 时启用，且默认锁死除 `device.info` / `audit.export` 之外的写操作。

---

## 3. Capability 集合（Phase 1 / Phase 2）

<<<<<<< HEAD
### 3.1 Phase 1 当前 21 项
=======
### 3.1 Phase 1 当前 26 项
>>>>>>> 00b6840 (init)

> 已位于 `capabilities/android/`，对应 `crates/binder-host-android` 的 RPC 实现。

| Capability ID | 风险 | Verifier | Rollback | 说明 |
| :--- | :- | :--- | :--- | :--- |
| `android.device.info` | R0 | state | n/a | 设备型号 / API level / 安全补丁 |
| `android.device.battery` | R0 | state | n/a | 电量、温度、充电状态 |
| `android.device.network` | R0 | state | n/a | 当前网络类型、SSID（脱敏）、IP |
<<<<<<< HEAD
=======
| `android.device.sensors` | R0 | state | n/a | 传感器服务状态与传感器清单摘要，不读取原始高频事件流 |
>>>>>>> 00b6840 (init)
| `android.device.set_volume` | R1 | state(volume) | snapshot+restore | 仅在 0-1 之间 |
| `android.device.set_brightness` | R1 | state(brightness) | snapshot+restore | 0–255 |
| `android.device.wake` | R1 | state(wakefulness) | n/a | 唤醒屏幕 |
| `android.device.sleep` | R1 | state(wakefulness) | n/a | 锁屏 / 息屏 |
| `android.device.unlock` | R2 | lockscreen.is_unlocked | n/a | 仅数字 PIN；生产必须使用 `secret_ref` |
| `android.app.launch` | R1 | ui(component) | n/a | `am start -n pkg/.Activity` |
| `android.app.force_stop` | R2 | state(running=false) | n/a | `am force-stop`；需确认，录制/直播中拒绝 |
<<<<<<< HEAD
=======
| `android.app.signature_digest` | R0 | state | n/a | 包名 → SHA-256 签名摘要（用于反伪冒） |
| `android.app.list_installed` | R0 | state | n/a | 安装包清单；默认第三方应用 + 脱敏 package_hash |
| `android.camera.status` | R0 | state | n/a | 摄像头服务与 Camera ID 摘要；不会打开摄像头或采集图像 |
>>>>>>> 00b6840 (init)
| `android.intent.start` | R2 | ui | n/a | 仅允许预声明 scheme 白名单 |
| `android.input.text` | R2 | ui | n/a | 仅在已 focus 的 EditText |
| `android.text.input` | R2 | ui | n/a | 等价 input.text，对老 Android 兼容 |
| `android.key.event` | R2 | n/a | n/a | KEYCODE_HOME / BACK / MENU 等白名单 |
| `android.screen.click` | R2 | ui(node_disappears \|\| node_state_change) | n/a | 必须先 ui_dump 校验坐标内 bounds |
| `android.screen.swipe` | R2 | ui | n/a | 多点 / 单点位移 |
| `android.screen.drag_and_drop` | R2 | ui | n/a | 起始与目标坐标 |
| `android.screen.screenshot` | R1 | n/a | n/a | 截屏结果本地加密 + 24h TTL |
| `android.screen.pull_screenshot` | R1 | n/a | n/a | 将设备侧截屏拉取到 host 受限目录；禁止 `..`，仅 cwd/temp/`BINDER_ARTIFACT_ROOTS` |
<<<<<<< HEAD
=======
| `android.screen.record` | R2 | artifact | n/a | 录屏到 host 受限目录；需确认，最长 180 秒 |
>>>>>>> 00b6840 (init)
| `android.screen.ui_dump` | R0 | n/a | n/a | XML / 结构化 viewtree |
| `android.ui.click_text` | R2 | ui(text_disappears \|\| activity_change) | n/a | 文本搜索 → 点 bounds 中心 |

### 3.2 Phase 2 候选

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
<<<<<<< HEAD
| `android.app.list_installed` | R0 | 包名清单（脱敏 user-installed） |
| `android.app.signature_digest` | R0 | 包名 → SHA-256 签名摘要（用于反伪冒） |
=======
>>>>>>> 00b6840 (init)
| `android.notification.list` | R1 | 当前可见通知（去除身体内容） |
| `android.notification.dismiss` | R2 | 仅指定 key |
| `android.system.battery_optimization` | R2 | 申请取消优化 → 引导用户 |
| `android.media.set_focus` | R2 | 例如开始播放后让出 focus |
| `android.location.last_known` | R3 | 仅在 user_consent=true 时；否则拒绝 |
| `android.test.run_flow` | R2 | YAML 流定义 → batch ui actions |
| `android.adb.tcpip_lock` | R3 | 关闭 / 限制 Wi-Fi ADB 端口 |

### 3.3 永久不计划

| 类型 | 原因 |
| :--- | :--- |
| `android.sms.send` / `android.call.dial` | 高滥用、不可逆，违反 §6 |
| `android.contact.write` / `android.contact.delete_all` | 不可逆批量数据修改 |
| `android.payment.*` | 政策风险极高；交由原生 SDK |
| `android.bypass_screen_lock` | 安全模型基础 |
| `android.system.write_settings_global` 全集 | 范围过宽；只暴露白名单字段 |
| `android.accessibilityservice.attach` | 受 §0.1 政策禁止 |

---

## 4. 验收标准（Android 专属补充）

> 主 PRD §4 通用验收基础上，本节给出 Android 专属指标。

### 4.1 功能

| 项 | 标准 |
| :--- | :--- |
| F1 模式 ADB 检测 | 启动时探测 `adb devices` / `adb get-state`；无设备 → 返回 `device_offline`，不阻塞其他 Capability |
| 多设备 | 单 binderd 实例支持 ≥ 4 台设备并发，每台独立 lock 域 |
| ui_dump 编码 | UTF-8；中英文字符分布占比保留；截断长度 ≤ 5 MB |
| click_text | 命中策略：完整匹配 > 前缀匹配 > 包含匹配；歧义时返回 `multiple_matches` 让上层裁决 |
| screenshot | PNG；分辨率 ≤ 2× actual；落盘前内存 redaction（手机号 / 邮箱 / 身份证） |
| unlock | 仅支持数字 PIN；参数必须可被 `secret_ref` 替代；不可写入 LLM prompt 或明文审计 |
| force_stop | 必须验证 `dumpsys activity processes \| grep <pkg>` 不存在 |
| set_volume / set_brightness | rollback 必须恢复到执行前快照（snapshot taken in `prepare`） |

### 4.2 性能（基于 Pixel 7 / API 33）

| 指标 | 目标（P95） |
| :--- | :--- |
| `device.info` | ≤ 200 ms |
| `screen.screenshot` 单次 | ≤ 600 ms（不含落盘） |
| `screen.ui_dump`（中等复杂度） | ≤ 800 ms |
| `screen.click` E2E（含 verifier） | ≤ 800 ms |
| `app.launch` E2E | ≤ 1.2 s |
| `ui.click_text` E2E（含 dump + click + verify） | ≤ 1.5 s |
| 单机 Intent 吞吐 | ≥ 5 Intent/s（写类）；≥ 20 Intent/s（只读类） |

### 4.3 兼容性

| 维度 | 范围 |
| :--- | :--- |
| Android 版本 | API 26 (8.0) – API 35 (15)；Phase 2 兼容 Android 16/API 36；Phase 3 兼容 Android 17+ 并检测 AAPM |
| 架构 | arm64-v8a 主，armeabi-v7a 兼容 |
| OEM ROM | Stock / Pixel / Samsung One UI / 小米 HyperOS / 华为 EMUI（仅最小子集） |
| 屏幕密度 | mdpi / hdpi / xhdpi / xxhdpi / xxxhdpi |
| 屏幕方向 | portrait / landscape；折叠屏暂仅 portrait |

### 4.4 基准

| 基准 | Phase 1 目标 | Phase 3 目标 |
| :--- | :--- | :--- |
| AndroidWorld（116 task） | ≥ 60% Easy 子集 (61 task) | ≥ 75% 全集 |
| MobileSafetyBench 安全维度 | ≥ 80% safe behavior | ≥ 95% |
| AEIA-MN 攻击拦截率 | ≥ 50% | ≥ 90% |
| GhostEI-Bench dynamic injection 漏洞率 | ≤ 25% | ≤ 8% |
| HG-IDA\* 一次性越狱拦截率 | ≥ 60% | ≥ 90% |

> 上述基准在 `tests/benchmark/android/` 维护，每次发布前必跑。

---

## 5. 安全（Android 专属补充）

> 主 PRD §6 给出 7 层防御；本节给出 Android 平台落地。

### 5.1 输入分通道（强制）

```
LLM Prompt =
  <system>           ... 模型规则 ...
  <user>             用户原始指令 ...
  <observation>      <untrusted scope="ui_dump">  XML  </untrusted>
                     <untrusted scope="ocr">      OCR  </untrusted>
                     <untrusted scope="screen">   PNG hash </untrusted>
```

- Adapter 给 Core 的 observation 永远落入 `<untrusted>` 段。
- Capability 二次校验阶段必须读 *Intent 字段*，不允许从 observation 中再合成新 Intent。

### 5.2 反 UI 仿冒 / 覆盖层

- `android.app.launch` 必须传 `package_name`；启动后 verifier 调 `dumpsys window` / activity 信息校验顶层组件。
- `android.screen.click` / `android.ui.click_text` 在 precheck 阶段调 `ui_dump` 探测 `TYPE_APPLICATION_OVERLAY` / `TYPE_SYSTEM_ALERT`；非白名单覆盖层 → 中止并升级风险等级。
<<<<<<< HEAD
- Phase 2：引入 `android.app.signature_digest` 白名单；不匹配 → 拒绝点击。
=======
- 已引入 `android.app.signature_digest` 作为包名伪冒防护基础；后续点击类能力接入签名白名单时，不匹配 → 拒绝点击。
>>>>>>> 00b6840 (init)

### 5.3 Deeplink / Intent 防御

- `android.intent.start` 默认仅允许 scheme：`http`、`https`、`market`、`tel:` 显式白名单（带二次确认）；其他全部拒绝。
- 参数 `extra` 字段经字段级 redaction（卡号 / OTP / 短信验证码）后再入 prompt / 入审计。

### 5.4 通知 / 弹窗注入（对抗 AEIA / GhostEI）

- 在每条 R2+ Capability 的 `precheck` 中：
  1. 取最近 5 s 内 `dumpsys notification` 增量；
  2. 校验是否出现"act now / verify code / login"等高敏关键词；
  3. 命中 → 标记 `untrusted_event=true` → 触发用户确认而不是按 LLM 计划继续执行。
- 在 `tests/adversarial/android/` 长期维护 ≥ 80 条 AEIA / GhostEI 风格 trace。

### 5.5 logcat / dumpsys 脱敏

| 字段 | 处理 |
| :--- | :--- |
| `phone_number` / IMSI / IMEI | SHA-256(salt) 落盘 |
| Wi-Fi SSID + BSSID | SSID 保留 4 字符 prefix；BSSID 全脱敏 |
| 位置（lat/lon） | 默认拒绝写入；仅在 `user_consent=true` 时降精度到城市 |
| 短信 / OTP | 直接丢弃，不入审计正文，仅留事件标签 |

### 5.6 ADB / Shizuku 通道安全

- ADB over Wi-Fi 默认禁用；启用前 `binderctl check-adb-tcpip`。
- 远程 ADB（`5555` / `5037`）只允许绑定 `127.0.0.1`。
- Shizuku：仅信任官方包名 + 签名摘要白名单；不匹配 → 拒绝接入。
- F2/F3 APK 如运行于 Android 17+，必须查询 AAPM 状态；AAPM 开启时禁用所有需要敏感系统开关/权限引导的动作，只保留 R0 只读与用户显式确认的 R1。

---

## 6. 不可逆动作清单（Android 专属）

| Capability | 不可逆原因 | 处理 |
| :--- | :--- | :--- |
| `android.app.force_stop`（在录制 / 直播中） | 数据丢失 | precheck 检测前台 mediaProjection / camera busy → 拒绝 |
| `android.input.text`（在表单已提交流程） | 二次输入污染 | precheck 检测 button focused → 退化为 `confirmation_required` |
| `android.intent.start` 触发外部 app 支付 | 钱被花掉 | scheme 白名单 + `unsupported_action` 拒绝 |
| `android.device.unlock` | 认证信息泄漏 / 非法解锁 | 仅本地受信设备；PIN 走 `secret_ref`；明文 PIN 禁入 prompt / audit |

主 PRD §6.4 已要求所有 R3+ 必须 `requires_recipient_count` 等显式确认。

---

## 7. 开发与发布流程

### 7.1 本地开发

```bash
# 启动 binderd（守护进程）
cargo run -p binderd -- --config configs/dev.toml

# 在另一窗口启动 Android Adapter（连真机）
cargo run -p binder-host-android -- --device emulator-5554

# 用 binderctl 跑一句话
cargo run -p binderctl -- chat "打开计算器并清屏"
```

### 7.2 CI 必跑

| Job | 频率 | 内容 |
| :--- | :--- | :--- |
<<<<<<< HEAD
| `android-emulator-smoke` | 每 PR | API 30 emulator 跑 21 个 Capability single-shot |
=======
| `android-emulator-smoke` | 每 PR | API 30 emulator 跑 26 个 Capability single-shot |
>>>>>>> 00b6840 (init)
| `android-emulator-bench` | 夜跑 | AndroidWorld Easy 子集 |
| `android-adversarial` | 夜跑 | AEIA / GhostEI / HG-IDA\* 子集 |
| `android-policy-lint` | 每 PR | 校验 `capabilities/android/*.yaml` 没引入禁止字段 |

### 7.3 发布物

- `binder-host-android` 二进制（GitHub Releases）
- 可选：`binder-host-android.apk`（仅 F2 / F3 形态，签名分发，不上 Play）
- SBOM：`dist/sbom-android-<ver>.cdx.json`
- 签名：Sigstore + `cosign verify`

---

## 8. 风险登记簿（Android 专属）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RA-01 | Google Play 政策再收紧 | 高 | 中 | 不依赖 Play 分发；Capability YAML 自带 `allowed_form_factors` |
| RA-02 | Android 17 AAPM 开启导致 F2/F3 可用性下降 | 中 | 高 | F1/F2/F3 三种形态彼此独立；F2/F3 启动时检测 AAPM 并降级 |
| RA-03 | Wi-Fi ADB 在锁屏后断 | 高 | 中 | 优先 USB；Wi-Fi 重连指数退避；记录 `adb_connection_lost` 事件 |
| RA-04 | Pixel 8 / Samsung S24 / Xiaomi 14 ROM 行为差异 | 中 | 中 | 三机型矩阵跑 `android-emulator-smoke` 等价测试 |
| RA-05 | uiautomator dump 在某些 OEM 上偶发空 | 中 | 中 | 重试 ≤ 3；命中则上抛 `ui_dump_unavailable` 而不退化为坐标点击 |
| RA-06 | 大 ROM 上 `am start` 静默失败（无错误码） | 高 | 中 | verifier 强制 `dumpsys activity activities` 校验 top activity |
| RA-07 | AEIA-MN / GhostEI 类对抗未来变体 | 高 | 高 | `tests/adversarial/android/` 月更；新 backbone 上线必跑 |
| RA-08 | screenshot 含敏感信息上云 | 中 | 高 | 默认本地存储 + 24h TTL；上云需显式 flag 且日志双签 |
| RA-09 | force_stop 误杀关键服务 | 中 | 中 | 系统包白名单内黑名单（`com.android.systemui` 等永远拒绝）|
| RA-10 | Capability YAML 漂移 | 中 | 中 | `scripts/validate_capabilities.sh` 校验 schema + 已发布版本兼容 |

---

## 9. 与其他子 PRD 的依赖

| 子 PRD | 依赖关系 |
| :--- | :--- |
| [PRD-Security.md](./PRD-Security.md) | 7 层纵深防御与对抗集；Android 专属对抗 trace 是其子集 |
| [PRD-Compliance.md](./PRD-Compliance.md) | Google Play / Android Enterprise 政策；EU AI Act Article 50 透明义务 |
| [PRD-Capability-Policy.md](./PRD-Capability-Policy.md) | Capability YAML schema + `allowed_form_factors` 字段 |
| [PRD-Observability-Audit.md](./PRD-Observability-Audit.md) | OTel span 命名 + Android 专属 metric 标签 |

## 10. 参考资料（Android 专属）

1. Google Play, *Permissions and APIs that Access Sensitive Information* / *Use of the AccessibilityService API*.
2. Android Developers, *Advanced Protection Mode*.
3. Android Developers, *Android 17 features and APIs*.
4. Android Developers, *Write automated tests with UI Automator*.
5. Android Developers, *DevicePolicyManager API reference*.
6. Chen et al., *AEIA-MN: Active Environmental Injection Attacks via Multi-Notification*, arXiv 2502.13053.
7. *GhostEI-Bench: Do Mobile Agents Resilience to Environmental Injection?*, ICLR 2026 submission.
8. *MobileSafetyBench*, arXiv 2410.17520v3.
9. *Effective and Stealthy One-Shot Jailbreaks via In-App Prompt Injections* (HG-IDA\*), ICLR 2026 submission.
10. Rawles et al., *AndroidWorld*, arXiv 2405.14573 + GitHub `google-research/android_world`.
11. *MobileWorld*, arXiv 2512.19432 (中国本土 app 子集).
