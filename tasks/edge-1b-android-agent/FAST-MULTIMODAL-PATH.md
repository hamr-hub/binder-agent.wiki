# Fast Multimodal Path

## Problem

Real-device MiniCPM-V full-image calls on the Samsung SM-G9910 are too slow for interactive UI perception:

| Task | Observed latency |
| --- | ---: |
| OCR + shape fixture through MiniCPM-V | 14068 ms |
| UI label recognition through MiniCPM-V | 9245 ms |

The 30 ms target is therefore not a model-tuning target. It is a routing target: common perception must avoid a general VLM.

## Routing Policy

| Question type | Primary path | Target | VLM fallback |
| --- | --- | ---: | --- |
| UI label text, bounds, click target | UIAutomator hierarchy + `target_resolver` | <= 30 ms after hierarchy is available | Only if hierarchy is missing or contradictory |
| OCR in screenshots | Native on-device OCR on cropped ROI, then cached text | <= 30 ms for warm small ROI; larger/full-screen OCR can exceed this | Only for semantic visual interpretation |
| Simple visual evidence: color, shape, badge, icon-like regions | Deterministic image features or tiny CV model | <= 30 ms | Only when symbolic evidence is insufficient |
| Ambiguous visual semantics | MiniCPM-V / VLM | seconds-class fallback | N/A |

## Implementation Notes

- `binderctl model fast-perception-bench` benchmarks the first local fast-path slice without sending pixels to MiniCPM-V.
- `ui_text_extraction_ocr_replacement` parses UIAutomator XML and resolves `WI-FI` through `binder-host-android`'s existing `parse_ui_nodes` + `resolve_text_target`.
- `simple_shape_detection` uses deterministic RGB thresholds on a synthetic fixture. This represents the class of simple evidence checks that should not consume VLM tokens.
- `LocalHttpTacticalAgent` and `binderctl model bench` now send `/no_think`, cap `max_tokens`, and pass `chat_template_kwargs.enable_thinking=false` so MiniCPM-V fallback returns usable content instead of spending tokens in `reasoning_content`.

## Current Benchmark

Fast-path command:

```bash
cargo run -p binderctl -- model fast-perception-bench --iterations 1000 --budget-ms 30
```

Result on the current development machine in debug build:

| Fast path | P95 |
| --- | ---: |
| UI text extraction / OCR replacement | 0.040 ms |
| Simple shape detection | 1.770 ms |

This benchmark intentionally excludes ADB shell startup and full-screen VLM inference. It measures the hot-path processing that should run after an observation provider has supplied structured UI or a cropped image buffer.

Closed-loop command:

```bash
cargo run -p binderctl -- model closed-loop-bench --iterations 1000 --budget-ms 30 --fault-every 20
```

Result on the current development machine in debug build:

| Check | Result |
| --- | ---: |
| Closed-loop P95 | 1.902 ms |
| Planned safe actions | 906 |
| Corrections / unsafe actions prevented | 94 / 94 |
| OODA cycles / task rule violations | 1000 / 0 |
| Element-not-found faults | 49 |
| Ambiguous-match faults | 45 |
| Geometry drift cycles | 857 |

The closed-loop benchmark injects missing-target and ambiguous-target UI faults, plus deterministic geometry drift. The expected behavior is not to tap the first candidate or fallback to VLM; it should expose the fault, request reobserve/replan, and keep the hot path under the 30 ms budget.

## Official References

- llama.cpp documents multimodal input through `llama-server` and `--mmproj`, validating MiniCPM-V as a fallback server path: https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md
- llama.cpp server documents OpenAI-compatible chat completions, multimodal support, and function calling/tool use: https://www.mintlify.com/ggml-org/llama.cpp/inference/server
- AndroidX UIAutomator exposes `dumpWindowHierarchy` for XML hierarchy extraction: https://developer.android.com/reference/androidx/test/uiautomator/UiDevice
- Google ML Kit Text Recognition is on-device and documented as realtime for Latin text on most devices; it recommends lower-resolution/cropped inputs to reduce latency: https://developers.google.com/ml-kit/vision/text-recognition/v2/android

## Next Steps

1. Add an Android instrumentation helper that streams `dumpWindowHierarchy(OutputStream)` over a persistent local socket instead of paying repeated ADB shell startup costs.
2. Add an optional ML Kit OCR helper for cropped screenshot ROIs, with warm-up and backpressure.
3. Feed fast-path perception into `ObservationPack` as structured, untrusted evidence before `LocalHttpTacticalAgent`.
4. Keep MiniCPM-V for semantic fallback and audit every fallback reason so benchmark reports can show fallback rate.
