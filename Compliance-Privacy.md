# Compliance & Privacy — 合规与隐私

> Version: v1.1 · 2026-05-17 · 与 PRD v3.1 §6.3 对齐
>
> 参考：GDPR / 个人信息保护法（中国）/ NIST AI-RMF / ISO 27001 / SOC2

---

## 1. 数据生命周期

```mermaid
flowchart LR
    Capture["采集<br/>截图/UI dump/日志"] --> Redact["入库前脱敏<br/>Redactor"]
    Redact --> Local["本地加密存储<br/>AES-256-GCM"]
    Local --> Retain["默认保留 24h–30d"]
    Retain --> Export["可选导出<br/>用户主动"]
    Retain --> Purge["到期自动清理"]
    Export --> Sigstore["Ed25519 签名"]
```

---

## 2. PII 脱敏规则

| 类型 | 规则 | 示例 |
| :--- | :--- | :--- |
| 手机号（E.164） | 仅留国家码 | `+86 ***` |
| 邮箱 | 隐藏本地部分 | `***@gmail.com` |
| 身份证（CN 18 位） | 全脱敏 | `***` |
| 银行卡 | 仅留后 4 位 | `**** 1234` |
| 经纬度 | 截断到 0.01 度 | `39.91, 116.40` |
| IP 地址 | 仅留 /24 子网 | `192.168.1.*` |
| 包名 | 不脱敏（业务必须） | — |

---

## 3. 数据保留策略

| 类型 | 默认保留 | 可配置 |
| :--- | :--- | :--- |
| 截图 | 24 h | `BINDER_SCREENSHOT_TTL` |
| UI dump | 24 h | `BINDER_UIDUMP_TTL` |
| 审计日志 | 30 天（本地） | `BINDER_AUDIT_TTL` |
| 审计签名导出 | 永久 | 用户自管 |
| Snapshot | 24 h | `BINDER_SNAPSHOT_TTL` |
| LLM Prompt 历史 | 0 天（默认不留） | `BINDER_PROMPT_HISTORY` |

---

## 4. 合规框架对齐

### 4.1 GDPR

| 条款 | 实现 |
| :--- | :--- |
| Art. 5 数据最小化 | 默认不收集 PII；脱敏入库 |
| Art. 17 被遗忘权 | `binderctl audit purge --user <id>` |
| Art. 20 数据可携带 | `binderctl audit export --json` |
| Art. 25 设计阶段保护 | 架构层禁止 LLM 输出 PII |
| Art. 32 安全保障 | AES-256-GCM 加密 + 哈希链审计 |

### 4.2 个保法（中国）

| 条款 | 实现 |
| :--- | :--- |
| 第 13 条 同意 | 首次启动收集设备指纹前显示同意 |
| 第 17 条 告知 | README + UI 显示数据用途 |
| 第 47 条 删除 | `audit purge` |
| 第 51 条 安全 | 同 GDPR Art. 32 |
| 跨境传输 | 默认境内；上云开关需用户显式开启 |

### 4.3 SOC2 (Type II)

| 准则 | 实现 |
| :--- | :--- |
| Security | 7 层纵深防御（见 Threat-Model） |
| Availability | systemd 自启 / 心跳 / SLO |
| Processing Integrity | Verify-then-Commit + 哈希链 |
| Confidentiality | AES-256-GCM + 字段级脱敏 |
| Privacy | 数据最小化 + 用户控制 |

---

## 5. 供应链安全 (SSC)

### 5.1 SBOM

- 每次 Release 由 `cargo cyclonedx` 生成 CycloneDX 1.5 SBOM。
- 保留至 `dist/SBOM-<version>.cdx.json`。
- 提供 `binderctl sbom verify` 校验运行时实际依赖与 SBOM 一致。

### 5.2 签名

- Release 二进制由 Sigstore `cosign sign-blob` 签名。
- Android APK 由 `apksigner` v3 签名；构建机器密钥由 KMS 管理。
- 审计日志每日导出由 Ed25519 签名。

### 5.3 依赖审计

- `cargo deny check`：禁止 yanked / GPL 污染 / 双重协议未声明。
- `cargo vet`：关键 crate（`tokio`, `jsonrpsee`, `rusqlite`, `ring`）必须有 Trust 记录。
- CI 对 `Cargo.lock` diff 强制 Review。

---

## 6. 用户权利与界面

| 权利 | CLI 命令 | UI 入口 |
| :--- | :--- | :--- |
| 查看我的数据 | `binderctl audit list --user me` | "我的数据" 面板 |
| 导出 | `binderctl audit export --user me --out ~/me.json` | "导出" 按钮 |
| 删除（被遗忘权） | `binderctl audit purge --user me` | "删除我的数据" |
| 关闭遥测 | `BINDER_TELEMETRY=0` | 设置 → 隐私 |
| 切换本地 LLM | `BINDER_LLM_BASE_URL=http://localhost:11434` | 设置 → AI Provider |

---

## 7. 地域差异（Phase 4 重点）

| 区域 | 限制 |
| :--- | :--- |
| 中国大陆 | 默认 LLM Provider 为合规 Provider；审计存储区域可配置 |
| 欧盟 | 启用 GDPR 模式；默认关闭遥测；明确同意流程 |
| 美国 | CCPA "Do Not Sell"；HIPAA 模式（医疗场景关闭日志详情） |
| 其他 | 配置驱动 |

---

## 8. 未成年人保护

- 系统提供 `BINDER_USER_AGE_VERIFIED` 配置；
- 未验证或 `< 18`：禁用 R3+ 操作；屏蔽外部消息 / 支付 / 删除类 Capability；
- 默认强制确认所有 R2 动作。

---

## 9. 事件响应（Incident Response）

| 类别 | SLA |
| :--- | :--- |
| 0day 漏洞 / 严重攻击 | 24 h 内 Hotfix |
| 中等漏洞 | 7 天内修复 |
| 低危 | 下个 Release |
| 数据泄漏（疑似）| 72 h 内通知用户（GDPR / 个保法要求） |

事件记录路径：`docs/incidents/<YYYY-MM-DD>-<title>.md`。
