# Roadmap — 阶段性路线图

> Version: v1.1 · 2026-05-17 · 与 PRD v3.1 §8 对齐

---

## 1. 时间线总览

```mermaid
gantt
    title AI Intent Binder Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 0 — 文档
    PRD / TS / API 对齐      :done, p0, 2026-05-01, 2026-05-17
    section Phase 1 — MVP
    Core 状态机 / Schema     :active, p1a, 2026-05-15, 14d
<<<<<<< HEAD
    Android Adapter 21 项    :p1b, 2026-05-15, 21d
=======
    Android Adapter 26 项    :p1b, 2026-05-15, 21d
>>>>>>> 00b6840 (init)
    Browser/Linux/Win/macOS  :p1c, 2026-05-22, 14d
    CLI binderctl            :p1d, 2026-05-22, 7d
    section Phase 2 — Alpha
    Policy / Confirmation UX :p2a, after p1c, 14d
    Rollback / OTel          :p2b, after p1c, 14d
    Adversarial 全集成       :p2c, after p2a, 7d
    section Phase 3 — Mobile
    Android Host App + iOS   :p3, after p2c, 28d
    section Phase 4 — 生产化
    多租户 / SOC2 / 审批流   :p4, after p3, 30d
```

---

## 2. 各 Phase 详细出口标准

### Phase 0 — 文档（已完成）

- ✅ `docs/PRD.md` v3.1
- ✅ `docs/Tech-Solution.md` v3.1
- ✅ `docs/API-Protocol.md` v1.1
- ✅ `docs/Threat-Model.md` / `Capabilities.md` / `Observability.md` / `Testing-Strategy.md`

### Phase 1 — MVP（2-4 周）

| 模块 | 出口 |
| :--- | :--- |
| Binder Core | 15 态状态机跑通；Intent Schema + Capability 二次校验 |
<<<<<<< HEAD
| Android Adapter | 21 项 Capability 真机通过 |
=======
| Android Adapter | 26 项 Capability 真机通过 |
>>>>>>> 00b6840 (init)
| Browser/Linux/Windows/macOS Adapter | 各 5 项关键能力 |
| CLI | `chat / intent / health / capabilities / audit` |
| KPI | Intent 准确率 100%；AndroidWorld 子集 ≥ 60% |

### Phase 2 — 跨平台 Alpha（4-8 周）

| 模块 | 出口 |
| :--- | :--- |
| Policy Engine | RBAC × 风险 × 时段 × 设备策略；规则可热加载 |
| Confirmation UX | CLI / 桌面托盘 / Android 通知 |
| Rollback | 5 种策略全部实现；成功率 ≥ 95% |
| OTel / Prometheus | 全 Span / 10 指标 |
| 对抗集 | 拦截率 ≥ 95% |

### Phase 3 — Mobile + 企业内测（8-12 周）

| 模块 | 出口 |
| :--- | :--- |
| Android Host App | F2 MDM / F3 Shizuku 两套受控通道；不默认发布 Magisk/root |
| iOS SDK | App Intents 接入 5 项能力 |
| 安全 | mTLS / 设备注册 / 远端审计 |
| 基准 | AndroidWorld ≥ 90%；AgentScan 全部 0/10 |

### Phase 4 — 生产化

| 模块 | 出口 |
| :--- | :--- |
| 多租户 | 数据隔离 / 配额 |
| 审计不可篡改 | Ed25519 + Sigstore + WORM 存档 |
| 审批流 | R3+ 操作支持二级审批 |
| 远程更新 | Capability YAML 灰度下发 |
| 合规 | SOC2 / 等保二级 关键控制项 |

---

## 3. 依赖与假设

| 依赖 | 阻塞 | 备注 |
| :--- | :- | :--- |
| ADB over USB / Wi-Fi | 是 | Phase 1 |
| Android 8+ (API 26) | 是 | ADB shell / `uiautomator dump`；F2/F3 检测 Android 17 AAPM |
| Rust 1.75+ | 是 | workspace |
| SQLite 3.35+ | 是 | bundled |
| LLM Provider | 否 | trait 抽象 |
| Apple Developer 账户 | 是（Phase 3） | iOS 分发 |
| 真机 / 模拟器集群 | 是（Phase 1+） | 基准测试 |

---

## 4. 里程碑产物

| 版本 | 产物 |
| :--- | :--- |
<<<<<<< HEAD
| v0.2 | Android 21 项 + Mock + CLI |
=======
| v0.2 | Android 26 项 + Mock + CLI |
>>>>>>> 00b6840 (init)
| v0.3 | Policy + Confirmation + 哈希链 |
| v0.4 | Linux Adapter 10 项 |
| v0.5 | Browser + macOS Adapter |
| v0.6 | Windows Adapter |
| v1.0 | 所有 KPI 达标，第一次正式 Release |

---

## 5. 不在 Roadmap 内的（Non-Goals）

- ❌ 通用代码生成 / 自由 shell
- ❌ 内容安全审查（由上游 LLM Provider 负责）
- ❌ 分布式任务编排（多设备由上层 orchestrator 处理）
- ❌ 免 root 的系统级 hook
- ❌ 业务侧合法性校验（业务方负责）
