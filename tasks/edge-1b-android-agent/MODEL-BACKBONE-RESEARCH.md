# 端侧 1B 模型主干与自我进化方案补充

> Date: 2026-05-18  
> Scope: 端侧部署运行、模型主干选择、自我进化候选适配器包。

## 1. 最新资料结论

| 资料 | 对本项目的启发 | 取舍 |
| :--- | :--- | :--- |
| [Qwen3 Technical Report](https://arxiv.org/abs/2505.09388) | Qwen3 覆盖 0.6B 到 235B，统一支持快响应与复杂推理两种模式；0.6B/1.7B 正好覆盖 Android 端侧文本战术决策的体量区间。 | **主干首选 Qwen3-1.7B，低内存回退 Qwen3-0.6B**。 |
| [Gemma 3n model overview](https://ai.google.dev/gemma/docs/gemma-3n) | Gemma 3n 面向手机/笔记本/平板，提供 MatFormer、PLE caching、条件参数加载以及音频/视觉/文本多模态能力。 | Phase 3 作为多模态端侧路线；MVP 不引入，避免把视觉模型和执行安全混在一起。 |
| [llama.cpp server](https://www.mintlify.com/ggml-org/llama.cpp/inference/server) | `llama-server` 提供 OpenAI-compatible HTTP API，Rust 侧可以用同一协议接本机、Android 侧车或边缘小模型服务。 | **Phase 2 首选运行时**，当前已接 `LocalHttpTacticalAgent`。 |
| [MLC LLM Android SDK](https://llm.mlc.ai/docs/deploy/android.html) | MLC 支持 Android 物理机 GPU 加速、模型打包和本地 app 形态。 | Phase 3 用于真正 APK 内嵌模型；当前先用 sidecar 减小工程耦合。 |
| [Mobile-Agent-v3](https://arxiv.org/abs/2508.15144) | 最新 GUI Agent 强调大规模环境基础设施、自演化轨迹生成、验证闭环；AndroidWorld 达到较高成绩。 | 借鉴“轨迹生成 + 正确性验证 + 自改进闭环”，但执行仍限制为 Binder Intent。 |
| [D-Artemis](https://huggingface.co/papers/2509.21799) | 引入预执行一致性检查、动作纠正、执行后反思，降低 GUI Agent 延迟发现错误的成本。 | 对应本项目的 TacticalDecision 预检、Binder Policy、Experience Reflection。 |
| [Ferret-UI Lite](https://www.emergentmind.com/papers/2509.26539) | 小型端侧 GUI Agent 通过数据混合、推理时工具使用和 RL 提升 grounding/navigation。 | 证明“小模型可做 GUI 决策”，但本项目先走 UI tree 文本决策，视觉 grounding 后置。 |
| [ERI-LoRA](https://www.sciencedirect.com/science/article/abs/pii/S0885230824001207) | 经验回放 + LoRA 是缓解持续学习遗忘的实用组合。 | **自我进化第一版采用失败样本优先 + 成功样本回放 + 候选 LoRA 包**。 |

## 2. 模型主干选择

### 2.1 推荐默认

```text
Text tactical backbone: Qwen3-1.7B-Instruct / GGUF Q4_K_M
Low-memory fallback:   Qwen3-0.6B-Instruct / GGUF Q4_K_M
Multimodal future:     Gemma 3n E2B or dedicated GUI grounding model
Runtime MVP:           llama.cpp llama-server / OpenAI-compatible HTTP
Runtime APK future:    MLC LLM or platform-native runtime
```

选择 Qwen3-1.7B 的原因：

- 参数规模接近“端侧 1B 战术指挥官”的目标，并且比 0.6B 更适合结构化 JSON 输出和多步 UI 上下文。
- 对中文自然语言和 Android 中文 UI 更友好。
- 支持快响应模式，适合 TacticalAgent 的局部决策；复杂任务仍交给云端 Planner。
- 可通过 GGUF 4bit 在 llama.cpp sidecar 中快速验证，避免一开始陷入 Android NPU/厂商 SDK 适配。

### 2.2 为什么不直接上端侧 VLM

当前仓库的核心资产是 Intent、Capability、Policy、Audit 安全链路；而 Android 的 Accessibility/UIAutomator 已能提供大量结构化 UI tree。先让 1B 文本模型在 UI tree 上做“选择哪个受限 Intent”，比让 VLM 每步看截图更低延迟、更低隐私风险，也更容易审计。

视觉模型进入顺序：

1. UI tree 为空、WebView/Canvas/图标无文字时，使用 Set-of-Mark 截图。
2. 只让视觉模型做 grounding，不让它直接执行。
3. grounding 结果仍转换为 Binder Intent，再走 Policy/Verifier/Audit。

## 3. 本地部署运行方案

### 3.1 Sidecar 协议

本项目统一接 OpenAI-compatible endpoint：

```text
GET  /v1/models
POST /v1/chat/completions
```

环境变量：

```bash
export BINDER_TACTICAL_BASE_URL=http://127.0.0.1:8000/v1
export BINDER_TACTICAL_MODEL=Qwen/Qwen3-1.7B
export BINDER_TACTICAL_API_KEY=
```

CLI：

```bash
cargo run -p binderctl -- model probe --base-url http://127.0.0.1:8000/v1
cargo run -p binderctl -- model deploy-android \
  --server-bin ./llama-server-android-arm64 \
  --model ./Qwen3-1.7B-Instruct-Q4_K_M.gguf
cargo run -p binderctl -- model probe-android
```

### 3.2 失败回退

`binderd` 执行 Mission 时：

1. 若 `BINDER_TACTICAL_BASE_URL` 可用，优先调用 `LocalHttpTacticalAgent`。
2. 本地模型 HTTP 失败、返回非 JSON、输出越过 `allowed_capabilities` 时，回退 `RuleBasedTacticalAgent` 或升级重规划。
3. 无论模型来源，最终 Intent 都必须走现有 Binder 安全执行链路。

## 4. 自我进化方案

### 4.1 当前实现边界

当前版本实现“候选适配器包生成”，不在端侧直接训练或应用：

```text
ExperienceStore
  -> privacy/trainable filter
  -> failure-first sample selection
  -> success replay
  -> sensitive key redaction
  -> AdapterCandidatePackage(status=pending_review, approved=false)
```

安全红线：

- `secret` / `personal` 轨迹默认不进入训练包。
- 候选包 `auto_apply=false`，不能自动加载到模型。
- Policy、安全规则、命令授权模块不进入 LoRA 更新范围。
- 训练、评估、签名、回滚属于后续显式授权流程。

### 4.2 CLI

```bash
cargo run -p binderctl -- evolution prepare \
  --mission <mission_id> \
  --base-model Qwen/Qwen3-1.7B \
  --output /tmp/adapter-candidate.json \
  --dataset-output /tmp/adapter-dataset.jsonl
```

输出对象：

- `candidate`: 候选适配器元数据、训练 recipe、数据摘要、安全说明。
- `dataset_jsonl`: 脱敏后的训练样本。
- `policy`: 生成该候选包使用的筛选策略。

## 5. 下一步

1. 增加真实 UI tree observation，而不是空 observation。
2. 把 ExperienceRecord 补齐 decision confidence、decision source、pre/post observation summary。
3. 引入离线 trainer 脚本：JSONL -> QLoRA adapter -> evaluation report -> signed adapter manifest。
4. 增加 adapter registry：只加载签名、评估通过、可回滚的 adapter。
