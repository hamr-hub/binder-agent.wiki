# PRD-α: capture_screenshot 3-op → 1-op fast-path

> status: candidate
> 范围: crates/binder-host-android/src/eastmoney_navigate.rs 单文件,~30 行

## 1. 目标

`eastmoney_navigate::capture_screenshot` 当前做 3 个 ADB 调用:

```
screencap -p /sdcard/binder_eastmoney_capture.png     # op 1: device-side file write
pull /sdcard/binder_eastmoney_capture.png <host_path> # op 2: device → host transfer
rm -f /sdcard/binder_eastmoney_capture.png            # op 3: cleanup
```

`crates/binder-host-android/src/lib.rs:2543` 的 `android.screen.pull_screenshot` 已经用了 1-op 模式 (`exec-out screencap -p` → stdout → write to host)。把同模式套到 `capture_screenshot`,每张截图省 ~200-400ms(典型 2-3 个 ADB round-trip)。

## 2. 范围 / 不做

**做:**

- `capture_screenshot` 改用 `run_adb(&["exec-out", "screencap", "-p"])` 拿 stdout
- stdout bytes 直接写 host_path
- 删除 `device_tmp` 临时文件路径与 `rm` 调用
- 错误处理:success + 非空 stdout 才算成功
- 单元测试:`pub fn capture_screenshot_writes_png_to_host_path` 用 `ScriptedDumpBackend` 验证 1-op

**不做:**

- 不改 public API 签名(`pub async fn capture_screenshot(adapter, host_path) -> Result<PathBuf>`)
- 不改 `pull_screenshot`(已优化)
- 不改 `confined_host_output_path` 校验逻辑
- 不引入新依赖

## 3. 接口契约 (delta)

无接口变更。`run_adb` 接受 `&[&str]` 参数列表,新代码用 `["exec-out", "screencap", "-p"]` 即可。

## 4. 安全边界

- `host_path` 仍走 `confined_host_output_path` 校验(只允许 BINDER_ARTIFACT_ROOTS)
- 不再写入 `/sdcard/` 临时文件 → 减少 device-side 痕迹(隐私加分)
- 不留 device-side 临时文件 → 失败时不会留垃圾

## 5. 测试计划

- 现有 `lib.rs` 测试若有依赖 capture_screenshot 行为,跑 `cargo test -p binder-host-android --lib` 全绿
- 新增单元测试模拟 ADB 返回 PNG 字节,验证 host_path 写入正确
- `cargo clippy -p binder-host-android --tests -- -D warnings` 干净
- `cargo fmt --all -- --check` 干净

## 6. 验收清单

- [ ] `capture_screenshot` 实现改用 `exec-out screencap -p`
- [ ] `device_tmp` 路径与 `rm` 调用删除
- [ ] 单元测试 `capture_screenshot_writes_png_to_host_path` 通过
- [ ] `cargo test -p binder-host-android --lib` 全绿
- [ ] `cargo clippy -p binder-host-android --tests -- -D warnings` 干净
- [ ] `cargo fmt --all -- --check` 干净

## 7. 风险与回滚

- 风险: 某些设备/ADB 版本 `exec-out screencap -p` 行为差异(已在 pull_screenshot 路径生产验证)
- 风险: stdout 二进制 bytes 处理需小心
- 回滚: 单个 `git revert`

## 8. 依赖与外延

- 与 `c4b6f8a perf(host-android)` 同一组 hot-path 优化
- 完成后可继续做 `tap_text` cache-awareness(下轮候选)

## 9. 实施拆分

1. 读 pull_screenshot 现有实现,模仿其 exec-out + retry + 字节写文件模式
2. 改写 capture_screenshot
3. 加单元测试
4. 跑 cargo test + clippy + fmt
5. 提交 + push
