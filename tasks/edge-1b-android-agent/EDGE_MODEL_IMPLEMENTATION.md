# 端侧 1B 模型实现与调试手册

> Task ID: `edge-1b-android-agent`  
> Date: 2026-05-18  
> Scope: 模型主干、真机部署测试、训练与优化闭环。

## 1. 工程主干

端侧模型不直接获得执行权限。它只在 `TacticalAgent` 层输出一个 Binder Intent，随后继续通过 Schema、Capability、Policy、Adapter、Verifier、Audit 链路。

本轮新增 `EdgeModelProfile` 作为统一主干契约：

- `backbone`: 默认 `Qwen/Qwen3-1.7B`，低内存回退 `Qwen/Qwen3-0.6B`，GGUF Q4_K_M。
- `runtime`: OpenAI-compatible HTTP sidecar，默认 `http://127.0.0.1:8000/v1`。
- `prompt_contract`: strict JSON、Intent-only、禁止 shell/adb/javascript/free-form command。
- `android_deployment`: adb、远端目录、llama-server、GGUF 文件、端口和上下文长度。
- `real_device_test`: `/v1/models`、`/v1/chat/completions`、P95 延迟预算和 smoke prompt。
- `training`: Experience JSONL -> QLoRA LoRA candidate，默认人工审核，不自动应用。
- `optimization`: prompt token、output token、P95 延迟、UI tree 优先和量化候选。

相关文件：

- `crates/binder-schemas/src/edge_model.rs`
- `schemas/edge-model-profile.schema.json`
- `config/edge-model-qwen3-1b.example.json`
- `crates/binder-llm/src/tactical.rs`

## 2. 本地模型联调

输出默认模型 Profile：

```bash
cargo run -p binderctl -- model profile \
  --output /tmp/edge-model-profile.json
```

探活本地 sidecar：

```bash
cargo run -p binderctl -- model probe \
  --base-url http://127.0.0.1:8000/v1
```

压测 strict JSON Tactical 合同：

```bash
cargo run -p binderctl -- model bench \
  --base-url http://127.0.0.1:8000/v1 \
  --model Qwen/Qwen3-1.7B
```

`bench` 会返回：

- HTTP status
- latency_ms
- 是否在 Profile 的 `latency_budget_ms` 内
- 模型输出是否能解析为 JSON
- 解析后的 Intent JSON

## 3. Android 真机部署

推送并启动 sidecar：

```bash
cargo run -p binderctl -- model deploy-android \
  --adb adb \
  --device <adb-serial> \
  --server-bin ./llama-server-android-arm64 \
  --model ./Qwen3-1.7B-Instruct-Q4_K_M.gguf \
  --remote-dir /data/local/tmp/binder-model \
  --port 8000
```

只推送不启动：

```bash
cargo run -p binderctl -- model deploy-android \
  --device <adb-serial> \
  --server-bin ./llama-server-android-arm64 \
  --model ./Qwen3-1.7B-Instruct-Q4_K_M.gguf \
  --no-start
```

探测真机 sidecar：

```bash
cargo run -p binderctl -- model probe-android \
  --device <adb-serial> \
  --port 8000
```

按 Profile 部署：

```bash
cargo run -p binderctl -- model deploy-profile \
  --profile config/edge-model-qwen3-1b.example.json \
  --device <adb-serial>
```

采集诊断信息：

```bash
cargo run -p binderctl -- model diagnose-android \
  --device <adb-serial> \
  --remote-dir /data/local/tmp/binder-model \
  --port 8000
```

诊断输出包含：

- `adb get-state`
- CPU ABI / Android SDK
- 远端模型目录
<<<<<<< HEAD
- sidecar 进程
- `llama-server.log` 尾部
- adb port forward 结果
- `/v1/models` 探测结果

=======
- 远端 `.so` 共享库目录
- sidecar 进程
- `llama-server.log` 尾部
- 动态链接错误关键字
- adb port forward 结果
- `/v1/models` 探测结果

说明：Android 预编译 `llama-server` 可能依赖同目录或共享库目录下的 `lib*.so`。`binderctl model deploy-android` / `deploy-profile` 现在会优先读取 `shared_libs`，并默认自动扫描 `server_bin` 同目录下的 `.so`，推送后通过 `LD_LIBRARY_PATH` 启动。若探测失败，优先执行 `diagnose-android` 检查共享库缺失、动态链接路径或 ABI 不匹配。

>>>>>>> 00b6840 (init)
## 4. Mission 接入

运行 `binderd` 时启用本地模型：

```bash
export BINDER_TACTICAL_BASE_URL=http://127.0.0.1:8000/v1
export BINDER_TACTICAL_MODEL=Qwen/Qwen3-1.7B
export BINDER_TACTICAL_API_KEY=
cargo run -p binderd
```

Mission 执行时优先调用 `LocalHttpTacticalAgent`。如果本地模型不可用、返回非 JSON、输出越过 `allowed_capabilities`，系统会回退到规则基线或升级重规划，不会绕过 Binder 安全链路。

## 5. 训练与优化

第一阶段不在手机上在线训练，只生成可审核候选包：

```bash
cargo run -p binderctl -- evolution prepare \
  --mission <mission_id> \
  --base-model Qwen/Qwen3-1.7B \
  --output /tmp/adapter-candidate.json \
  --dataset-output /tmp/adapter-dataset.jsonl
```

将 Binder Experience JSONL 转成 chat SFT JSONL：

```bash
python3 tools/edge_model/experience_to_sft.py \
  --input /tmp/adapter-dataset.jsonl \
  --output /tmp/binder-sft.jsonl \
  --report /tmp/binder-sft-report.json
```

离线 QLoRA 训练 dry run：

```bash
python3 tools/edge_model/train_qlora.py \
  --dataset /tmp/binder-sft.jsonl \
  --profile config/edge-model-qwen3-1b.example.json \
  --output-dir /tmp/binder-qwen3-lora \
  --dry-run
```

真实训练需要单独安装 `torch transformers datasets peft`，并准备可访问的 `Qwen/Qwen3-1.7B` 或本地模型目录；训练脚本默认拒绝 `auto_apply=true` 的 Profile。

构建 Android 部署 bundle：

```bash
python3 tools/edge_model/build_android_bundle.py \
  --profile config/edge-model-qwen3-1b.example.json \
  --server-bin ./llama-server-android-arm64 \
  --model ./Qwen3-1.7B-Instruct-Q4_K_M.gguf \
  --output /tmp/binder-edge-model.tar.gz
```

数据筛选规则：

- 优先失败样本，再混入成功回放样本。
- `secret` / `personal` 默认排除。
- 敏感 key 递归脱敏。
- 候选包 `status=pending_review`、`approved=false`、`auto_apply=false`。

推荐离线训练闭环：

```text
Experience JSONL
  -> 人工抽检与标注修正
  -> QLoRA 训练候选 adapter
  -> JSON 合同评测
  -> allowed_capabilities 越界评测
  -> Android smoke mission 真机评测
  -> 签名 adapter manifest
  -> 人工批准后灰度加载
```

优化优先级：

1. 压缩 observation：UI tree 摘要优先，截图/视觉 grounding 后置。
2. 固定 JSON 输出模板：降低输出漂移和解析失败率。
3. 量化对比：先 Q4_K_M，低内存机型回退 Q4_0，质量不足再评估 Q5_K_M。
4. 端侧温控：连续 Mission 采样 latency、失败率和 log 中的 OOM/kill 信息。
5. 数据回放：失败样本优先，但保留成功回放防止适配器遗忘稳定路径。
