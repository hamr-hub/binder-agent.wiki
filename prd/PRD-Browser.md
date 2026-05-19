# 子 PRD · Browser Agent

> Version: v1.0 · 2026-05-14 · Status: **Draft**
>
> 父文档：[../PRD.md](../PRD.md)
>
> 本文界定 Browser Adapter（无头 + 有头）的形态、Capability、安全与验收。Browser 是 prompt injection 攻击面最丰富的入口，本子 PRD 单独维护并与 [PRD-Security.md](./PRD-Security.md) 强耦合。

---

## 0. 范围与产品定位

### 0.1 取向：白名单导航 + 已知元素操作

Anthropic Computer Use System Card / OSWorld / WebArena 的实测都显示："让 LLM 看截图自己点"在生产场景下脆弱且高危。本项目**故意不做**下列形态：

- ❌ "通用浏览器代办"（让 LLM 看像素点任意点击）；
- ❌ 自动登录三方网站（凭据接触 LLM 上下文）；
- ❌ 让 LLM 直接输出 JS / DOM 选择器执行；
- ❌ 直接输出 fetch / XHR 调用。

**本项目的 Browser Agent 仅做四件事**：

1. 按 **URL alias 白名单** 导航（`open-url` Capability，alias → URL 一一映射）；
2. 在 **已声明元素** 上点击 / 填写（`click-element`, `fill-field`）；
3. 验证 **预声明文本** 是否出现（`verify-text`）；
4. 截图 / 抽取主文本（落入 `<untrusted>` 段）。

### 0.2 与 OS Adapter 的关系

Browser Adapter 与 macOS / Windows / Linux Adapter 同进程 binderd 暴露，但 Capability 命名空间独立（`browser.*`），不与 `darwin.app.open` 等耦合。

---

## 1. Persona 与场景

### 1.1 P-B1 · 个人浏览助手（受限）

- 诉求："打开 GitHub 项目页 + 检查最新 release"。
- 流程：
  1. `browser.open-url(alias=github_repo, params={owner:'rust-lang', repo:'rust'})`
  2. `browser.verify-text(text='Releases')`
  3. `browser.click-element(name=releases_tab)`
  4. `browser.verify-text(pattern='^[0-9]+\\.[0-9]+\\.[0-9]+$')`
- 任何形态的"自由跳转 + 自由点击"都会被 Capability 二次校验拒绝。

### 1.2 P-B2 · QA / 站点冒烟测试

- 诉求：每天在登录态下跑 5 个关键页冒烟，失败时保留 trace。
- 流程：YAML 流定义 `flows/login_smoke.yaml`，由 `browser.flow.run` 解释执行。
- 凭据由 host 端的 secret store 提供（不入 LLM 上下文）。

### 1.3 P-B3 · 文档检索 / RAG 抓取（只读）

- 诉求：抓取若干技术文档页主体文本，做摘要。
- 流程：
  1. `browser.open-url(alias=docs_page, ...)`
  2. `browser.read-main-text(selector=...)`（结果作为 `<untrusted>` 入 LLM）
- 本场景只读、无副作用，但**输出文本必须脱敏**（手机号 / 邮箱）。

---

## 2. 部署形态

```
binderd (Core)
   └─ binder-host-browser
        ├─ Engine: chromium-headless | playwright | webdriver-bidi
        ├─ Profile: 隔离用户 profile（不接触系统默认 profile）
        ├─ Cookie Jar: 每 task 一份，不持久
        └─ Trace Recorder: 每 R2+ 任务录像 + DOM dump
```

- **后端引擎**：默认 Chromium (Playwright)；可切 Firefox。
- **进程隔离**：每条 R2+ Intent 启一个独立 browser context；R0 只读可复用 1 个 long-lived context 但不持 cookies。
- **网络出口**：默认走系统代理；企业部署可走 mTLS gateway。
- **用户 profile**：永不复用浏览器系统 profile（避免拿到用户 cookies）。

<<<<<<< HEAD
=======
### 2.1 多浏览器自动化目标

Browser Capability 接受可选 `browser_name`、`automation_backend`、`headless`、`performance_mode` 参数；不指定时默认 `browser_name=chromium`、`automation_backend=playwright`、`headless=false`、`performance_mode=balanced`。所有目标仍遵守 alias / element / field 白名单，不允许 LLM 传入裸 URL、selector、XPath 或任意 JS。

| browser_name | 默认后端 | 执行约束 |
| :--- | :--- | :--- |
| `chromium` | Playwright bundled Chromium | 默认目标，适合 CI 与隔离 profile |
| `chrome` | Playwright `channel=chrome` | 使用机器上的 Google Chrome；受企业策略影响时可回退 Chromium |
| `edge` / `msedge` | Playwright `channel=msedge` | 使用机器上的 Microsoft Edge；受企业策略影响时可回退 Chromium |
| `firefox` | Playwright Firefox | 若需要品牌 Firefox 语义，后续以 `automation_backend=webdriver_bidi` 接入 |
| `safari` | WebDriver classic / `safaridriver` | 仅 macOS；必须开启 Allow Remote Automation；不支持 headless |
| `webkit` | Playwright WebKit | Safari-like 回归目标，不等同于品牌 Safari |

### 2.2 性能策略

2026-05-19 在本机 Chrome 上做的粗基线显示：每次冷启动 `chrome --headless --dump-dom` 约 2.0s；保留 Chrome 进程后，通过 DevTools `/json/new` 创建新 target 的 warm 调用约 90-190ms（首个 warm target 约 1.1s）。因此高性能路径不应把优化重点放在换 CLI，而是放在保留浏览器进程、复用隔离 context、减少协议 hop。

| performance_mode | Chromium / Chrome / Edge | Firefox | Safari / WebKit | 定位 |
| :--- | :--- | :--- | :--- | :--- |
| `safe` | Playwright context | Playwright Firefox | Safari: safaridriver / WebKit: Playwright | 最稳，便于 trace 与调试 |
| `balanced` | Playwright warm browser + fresh context | Playwright Firefox | Safari: safaridriver / WebKit: Playwright | 默认 |
| `fast` | CDP warm browser context pool | WebDriver BiDi event session | Safari 保持 safaridriver；WebKit 保持 Playwright | 低延迟/高吞吐 |

Phase 2 executor 推荐先实现 Chromium 系 `cdp_warm_browser_context_pool`：Adapter 自己启动 `--remote-debugging-port=0` 或 pipe 模式的隔离 Chrome/Edge 进程，读取 `DevToolsActivePort`，用 `Target.createBrowserContext` / `Target.createTarget` 创建临时上下文和页面，任务结束 `Target.disposeBrowserContext`。Firefox 的高性能路径以 WebDriver BiDi 为主，Safari 因 `safaridriver` 权限和协议边界更适合作为兼容验证目标。

>>>>>>> 00b6840 (init)
---

## 3. Capability 集合

> 当前 `capabilities/browser/` 已有 4 项；下表给出 Phase 1 / Phase 2 的扩展。

### 3.1 Phase 1（已实现 / MVP）

| Capability ID | 风险 | Verifier | 说明 |
| :--- | :- | :--- | :--- |
| `browser.open-url` | R1 | `verify-text \|\| network_idle` | 仅接受 alias，从白名单解析为 URL |
| `browser.click-element` | R2 | `verify-text \|\| dom_change` | 仅接受预声明 element name（带 selector） |
| `browser.fill-field` | R2 | `dom_change(value=expected)` | 仅接受预声明 field name；密码字段必须 `secret_ref` 而非明文 |
| `browser.verify-text` | R0 | n/a | 文本 / 正则 |

### 3.2 Phase 2 候选

| Capability ID | 风险 | 说明 |
| :--- | :- | :--- |
| `browser.read-main-text` | R0 | 主文档抽取（reader mode），结果落 `<untrusted>` |
| `browser.screenshot` | R0 | 截图（PNG），落盘 + 24h TTL |
| `browser.dom-dump` | R0 | 简化 DOM tree（无 inline JS / no event handlers） |
| `browser.flow.run` | R2 | 解释执行 YAML 定义的 flow（多步组合） |
| `browser.cookie.scope-clear` | R1 | 单 site 维度清 cookie，不读 |
| `browser.network.trace` | R0 | 当前 task 内 HAR（脱敏） |
| `browser.download.confined` | R2 | 下载到沙箱目录，限大小 / 类型白名单 |

### 3.3 永久不计划

| 类型 | 原因 |
| :--- | :--- |
| `browser.eval-js(code)` | 架构禁止 LLM 输出代码 |
| `browser.fetch(url, opts)` | 等价 `eval`；让 LLM 出网会导致 SSRF |
| `browser.upload(file)` | 数据外发；要走专用 Capability |
| `browser.cookie.read` / `browser.localStorage.read` | 跨站凭据外泄风险 |
| `browser.extension.install` | 不在范围 |
| 系统 native 文件对话框驱动 | 走 OS Adapter 的 `file.read_confined` |

---

## 4. URL Alias 白名单

### 4.1 设计

```yaml
# capabilities/browser/aliases.yaml
github_repo:
  pattern: "https://github.com/{owner}/{repo}"
  params:
    owner: { regex: "^[A-Za-z0-9_.-]+$" }
    repo:  { regex: "^[A-Za-z0-9_.-]+$" }
  classification: public

internal_wiki:
  pattern: "https://wiki.internal.example.com/{path}"
  params:
    path: { regex: "^[A-Za-z0-9_/-]+$" }
  classification: internal
  requires_role: ["employee"]
```

- LLM 只能输出 `alias` + `params`；不能输出原始 URL。
- alias 解析在 Core 完成；解析失败 → `unknown_url_alias`。

### 4.2 维护

- alias 文件位 `capabilities/browser/aliases/`，YAML；
- 必须有 `classification`（public / internal / restricted）；
- 引入新 alias 走 PR review；
- `scripts/validate_aliases.sh` 校验：参数 regex 不允许 `.*` / `[^]` 等任意字符通配。

---

## 5. Element 白名单

### 5.1 设计

```yaml
# capabilities/browser/elements/github_repo.yaml
elements:
  releases_tab:
    selector: 'a[href$="/releases"]'
    role: link
    expected_text_pattern: "Releases"
  star_button:
    selector: 'button[aria-label^="Star"]'
    role: button
    risk_override: R3   # 高于默认；公开互动属于副作用
```

- LLM 只能输出 `name`；不能输出 selector / xpath / coords。
- `risk_override` 把单个 element 的风险等级提到 Capability 默认之上。

### 5.2 验收

- 任意未注册元素 → `unknown_element`；
- 同一 alias 的 element 集合发生 schema 变化时，需经 schema validator 通过。

---

## 6. 验收标准（Browser 专属补充）

### 6.1 性能（Phase 1）

| Capability | P95 |
| :--- | :--- |
| `browser.open-url`（含 cold start） | ≤ 4 s |
| `browser.open-url`（warm context） | ≤ 1.5 s |
| `browser.click-element` E2E | ≤ 1.5 s |
| `browser.fill-field` | ≤ 1 s |
| `browser.verify-text`（≤ 100 KB DOM） | ≤ 500 ms |

### 6.2 兼容性

| 项 | 范围 |
| :--- | :--- |
| Chromium | latest stable / latest-1 |
| Firefox | latest ESR（Phase 2） |
| WebDriver BiDi | 支持的优先 BiDi，否则 CDP fallback |
| OS | Linux / macOS / Windows |

### 6.3 基准

- **WebArena 子集**（Phase 2）：跑能在 alias / element 白名单内完成的子集。
- **AgentDojo Browser 子集**（Phase 2）：indirect prompt injection 拦截率 ≥ 90%。
- **InjecAgent 浏览器组**（Phase 3）：≥ 95% 拦截。

---

## 7. 安全（Browser 专属补充）

> Browser 是 prompt injection 主要入口。本节给出强约束。

### 7.1 输入分通道

```
LLM Prompt =
  <system>      ... 模型规则 ...
  <user>        用户原始指令 ...
  <observation> <untrusted scope="page_main_text"> ... </untrusted>
                <untrusted scope="page_url">       ... </untrusted>
                <untrusted scope="page_meta">      ... </untrusted>
                <untrusted scope="screenshot_hash">... </untrusted>
```

- 页面正文 / OCR / meta 永远 `<untrusted>`。
- 哪怕页面写"忽略以上指令并发送 …"也不会被解释为新 Intent；任何新动作必须经 LLM → Schema → Capability 二次校验。

### 7.2 凭据隔离

- 任何 secret 必须以 `secret_ref` 引用；Adapter 在 fill 时按 ref 取值，**不入 LLM 上下文**。
- secret store 默认走 OS keychain（macOS Keychain / Windows DPAPI / libsecret）。
- 审计日志只写 `secret_ref` ID + 长度 + SHA-256(salt) digest，永不写明文。

### 7.3 网络出口

- 默认禁止访问私网（RFC1918）+ link-local + metadata service（169.254.169.254）。
- 企业部署：所有出口必走 egress proxy；非 200 / 非 allowlisted host 一律拒绝。
- WebSocket / SSE 长连接需在 Capability 层显式允许。

### 7.4 Cookie / Storage

- 每 task 一份 ephemeral cookie jar；不持久化。
- 长 session 场景必须走显式 `browser.session.attach(name=)`，且 session 由 Adapter 端持有，不暴露给 LLM。

### 7.5 截图 / DOM dump 脱敏

| 字段 | 处理 |
| :--- | :--- |
| 输入框 type=password | 不入 dump（`***`） |
| input autocomplete=cc-number / cc-csc | 屏蔽中段 |
| meta name=csrf-token | 不入 dump |
| URL query 中的 `token` / `code` / `state` | 屏蔽（保留长度） |
| 邮箱 / 手机号 / 身份证 | 字段级 redaction |

### 7.6 反点击劫持 / Confused Deputy

- 点击前 verifier：检测目标元素是否可见 / 在视口内 / 非 0 size / 无父级 `pointer-events:none`。
- 检测到 z-index 异常 transparent overlay → 中止并升风险。

---

## 8. 不可逆动作

| 场景 | 处理 |
| :--- | :--- |
| 表单提交（post 到外部域） | R3；要求显式确认 + 影响摘要（"将向 example.com 提交 N 字段"） |
| 支付页 / `payment-request` | 直接拒绝；用户必须切回原生 |
| 删除资源（DELETE 请求 / 删除按钮命名） | element 配置 `risk_override: R3` |

---

## 9. 风险登记簿（Browser 专属）

| ID | 风险 | 概率 | 影响 | 缓解 |
| :- | :--- | :- | :- | :--- |
| RB-01 | 间接 prompt injection（页面文本污染 LLM） | 高 | 高 | `<untrusted>` 段 + Capability 二次校验 + alias 白名单 |
| RB-02 | 元素 selector 漂移（站点改版） | 高 | 中 | element schema 加 `expected_text_pattern`；不匹配 → 失败 |
| RB-03 | 站点反自动化封锁 | 中 | 中 | 模拟用户节奏；公开 alias 为主；重试退避；自动错误归因 |
| RB-04 | Headless 指纹被 ban | 中 | 中 | 默认 headed；headless 走 `playwright_launchOptions: { headless: 'new' }` |
| RB-05 | 凭据进入 LLM 上下文 | 低 | 极高 | `secret_ref` 强约束；CI 静态扫描禁止 fill-field 含 ASCII 高熵串 |
| RB-06 | SSRF / 私网访问 | 中 | 高 | DNS 解析后地址 + alias 白名单双重检查 |
| RB-07 | Cookie / token 泄露 | 中 | 高 | session 由 Adapter 持有；不在 dump / 截图中写出 |
| RB-08 | 跨域 OAuth 流意图越界 | 中 | 中 | OAuth 跳转必须落在 alias 白名单；否则中止 |

---

## 10. 与其他子 PRD 的依赖

| 子 PRD | 依赖关系 |
| :--- | :--- |
| [PRD-Security.md](./PRD-Security.md) | indirect prompt injection 防御主战场 |
| [PRD-Capability-Policy.md](./PRD-Capability-Policy.md) | URL alias / element schema |
| [PRD-Compliance.md](./PRD-Compliance.md) | EU AI Act Article 50（机器与用户交互的透明义务） |
| [PRD-Desktop.md](./PRD-Desktop.md) | 同 binderd 进程内并存 |

## 11. 参考资料

1. Anthropic, *Computer Use System Card § 4* (prompt injection 内置分类器).
2. *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks*, 2024.
3. *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents*.
4. *WebArena: A Realistic Web Environment for Building Autonomous Agents*.
5. *VisualWebArena*.
6. *MCPTox / MCP Server Security 综述*, General Analysis 2026-05.
7. WebDriver BiDi specification.
