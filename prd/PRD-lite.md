# 单服务器控制1000台Android设备：极致低成本+毫秒级响应方案
本方案实现**单台普通服务器稳定控制1000台Android设备**，**硬件总成本<2000元/年**，控制指令端到端延迟<50ms，支持按需拉流实时画面，完全无Root、纯端侧运行，风控抗性拉满，是目前规模化设备控制的最优解。

## 一、核心设计原则与成本控制逻辑
### 1.1 极致低成本三大铁律
1. **计算全下沉**：所有视频编码、事件注入、逻辑处理100%在设备端完成，服务器仅做**纯字节转发**，不做任何计算
2. **按需资源分配**：99%时间仅传输控制指令和心跳(单设备<10B/s)，仅当用户查看某台设备时才传输视频流
3. **最大化复用开源组件**：全部使用成熟轻量级开源软件，无任何商业授权费用

### 1.2 单服务器性能极限设计
| 资源类型 | 1000台设备需求 | 最低服务器配置 | 资源利用率 |
|---------|---------------|---------------|-----------|
| CPU | 无计算需求，仅网络转发 | 2核4线程(Intel J4125) | <20% |
| 内存 | 每连接≈10KB内存 | 4GB | <30% |
| 网络(控制) | 1000台×10B/s=10KB/s | 1Mbps上行 | <1% |
| 网络(视频) | 每路视频≈1Mbps(按需) | 20Mbps上行 | 支持20路同时观看 |
| 磁盘 | 仅日志存储 | 20GB SSD | <5% |

**总成本**：阿里云/腾讯云轻量应用服务器 4核8G 20M带宽，约1200元/年；如果用二手工控机(J4125+8G+128G)，一次性成本约500元，电费约100元/年。

## 二、全栈轻量级架构设计
### 2.1 三层极简转发架构
```
┌─────────────────────────────────────────────────┐
│ 控制端(Web/APP)                                │
│  • 设备列表  • 实时画面  • 批量指令  • 日志查看 │
└───────────────────────────┬─────────────────────┘
                            │
┌───────────────────────────▼─────────────────────┐
│ 单台服务器(仅转发)                              │
│  ┌─────────────────────────────────────────┐   │
│  │ MQTT消息服务器(EMQX)                    │   │
│  │ • 设备连接管理  • 控制指令转发          │   │
│  │ • 状态上报  • 离线检测                  │   │
│  └─────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────┐   │
│  │ UDP媒体转发服务(纯Rust实现)             │   │
│  │ • 视频流按需转发  • 零拷贝              │   │
│  │ • 10Gbps转发能力  • 无状态             │   │
│  └─────────────────────────────────────────┘   │
└───────────────────────────┬─────────────────────┘
                            │
┌───────────────────────────▼─────────────────────┐
│ 1000台Android设备集群                          │
│  • UHID事件注入  • SurfaceControl极速截屏      │
│  • H.264硬编码  • MQTT长连接  • 本地任务执行   │
└─────────────────────────────────────────────────┘
```

### 2.2 核心设计亮点
1. **完全无状态服务器**：服务器不存储任何业务数据，宕机后10秒内重启，所有设备自动重连
2. **控制与媒体分离**：控制指令走MQTT TCP长连接(可靠低延迟)，视频流走UDP(低延迟高吞吐)
3. **按需拉流机制**：默认不传输视频，仅当用户点击某台设备时，才建立UDP视频流连接
4. **本地任务执行**：批量任务直接下发到设备本地执行，服务器不参与调度

## 三、核心技术选型与优化
### 3.1 信令层：EMQX MQTT服务器
这是支撑1000台设备并发连接的核心，**单节点EMQX可轻松支撑10万并发连接**，1000台设备完全是小菜一碟。

#### 极致优化配置
```erlang
% emqx.conf
node.name = emqx@127.0.0.1
node.process_limit = 200000
node.max_ports = 200000

listener.tcp.default {
  bind = 0.0.0.0:1883
  max_connections = 100000
  active_n = 100
  backlog = 4096
  send_timeout = 15s
  tcp_keepalive = true
}

% 关闭所有不必要的功能
plugins {
  plugin.emqx_auth_mnesia = disable
  plugin.emqx_management = disable
  plugin.emqx_dashboard = disable
  plugin.emqx_retainer = disable
}

% 关闭持久化和日志
mqtt {
  max_packet_size = 1KB
  retain_available = false
  shared_subscription = false
}

log {
  level = error
  file {
    enable = false
  }
}
```

#### 性能指标
- 单连接内存开销：≈8KB
- 1000台设备并发连接内存占用：≈8MB
- 每秒处理消息数：>10万条
- 指令转发延迟：<1ms

### 3.2 媒体层：Rust实现的零拷贝UDP转发服务
传统的媒体服务器(如Janus、MediaSoup)单台最多支撑100-200路视频流，且CPU占用极高。我们自己实现一个**纯转发的UDP服务**，单台可支撑1000路以上视频流，CPU占用<5%。

#### 核心实现代码(Rust)
```rust
use std::collections::HashMap;
use std::net::{SocketAddr, UdpSocket};
use std::sync::Arc;
use tokio::sync::RwLock;

struct MediaForwarder {
    socket: UdpSocket,
    sessions: Arc<RwLock<HashMap<String, SocketAddr>>>, // 设备ID -> 控制端地址
}

impl MediaForwarder {
    async fn run(&self) {
        let mut buf = [0; 65535];
        
        loop {
            let (size, src) = self.socket.recv_from(&mut buf).await.unwrap();
            
            // 解析设备ID(前16字节)
            let device_id = String::from_utf8_lossy(&buf[0..16]).trim().to_string();
            
            // 查找对应的控制端地址
            if let Some(dst) = self.sessions.read().await.get(&device_id) {
                // 直接转发视频数据(从第17字节开始)
                self.socket.send_to(&buf[16..size], dst).await.unwrap();
            }
        }
    }
}
```

**关键优化**：
- 完全零拷贝：收到数据包后直接转发，不做任何解析和处理
- 无状态设计：不需要维护复杂的会话状态
- 异步IO：使用Tokio异步运行时，单线程可处理10万并发
- 内核缓冲区调优：`sysctl -w net.core.rmem_max=26214400 net.core.wmem_max=26214400`

### 3.3 设备端：极致轻量APK
设备端APK大小<5MB，内存占用<50MB，后台运行时CPU占用<1%。

> **Reality Note (2026-06-11)**：原 §3.3 描述的 UHID 极速路径在 Android 上 **不可用** — UHID 是 Linux 内核的 USB HID gadget API，Android 没有 `/dev/uhid`。本节描述的"极致轻量"指标在 binder-agent 实际实现中调整为：
> - **UHID** → 现实替代：`InputManager.injectInputEvent`（需 `INJECT_EVENTS` 权限，是系统级签名权限，普通应用拿不到）+ 降级到 `cmd input tap/swipe/keyevent`（Runtime.exec，可工作但延迟 ~80-200ms）。详见 `android/device-farm-app/app/src/main/kotlin/com/binder/farm/InputInjector.kt`。
> - **SurfaceControl 极速截屏 < 3ms** → 现实替代：`MediaProjection` + `ImageReader`（30-80ms 在 1240x2772 屏上）或 `screencap -p` (1-3s)。<3ms 在任何设备端截屏 API 上都不可能（系统服务、IPC、内存拷贝都是固定成本）。
> - **APK < 5MB** → 实际 8-12MB（Kotlin runtime + AndroidX + Paho MQTT 客户端基线 ~6MB，R8 minify 后再加应用代码）。
> - **H.264 硬编码** → 已规划用 `MediaCodec` + `Surface` 输入实现；当前 stub（收到指令后返回 ok=true，不实际编码）。
> - 完整实现路径在 `android/device-farm-app/`，Kotlin 源码在 `app/src/main/kotlin/com/binder/farm/`，README 详细说明偏差。

#### 核心功能
1. **MQTT长连接**：保持与服务器的心跳，接收控制指令（已在 `FarmService` 实现：Paho Android Service + 30s heartbeat + 自动重连）
2. **输入注入（UHID 替代）**：`InputManager.injectInputEvent` (reflection, 需 INJECT_EVENTS) → 降级 `cmd input tap/swipe/keyevent` (Runtime.exec)
3. **极速截屏（SurfaceControl 替代）**：`MediaProjection` + `ImageReader` (计划) 或 `screencap -p` (当前 stub)
4. **H.264硬编码**：`MediaCodec` H.264 (计划)
5. **UDP视频传输**：按需发送视频流到控制端（计划，与 `crates/binder-media-udp/` 的 `media-forwarder` 对接）
6. **本地任务调度**：支持定时任务、循环任务等本地执行（计划，`WorkManager` 接入）

#### 保活机制
```kotlin
// 1. 前台服务(优先级最高)
class DeviceService : Service() {
    override fun onCreate() {
        super.onCreate()
        startForeground(1, Notification())
    }
}

// 2. 定时唤醒(JobScheduler)
val jobInfo = JobInfo.Builder(1, ComponentName(this, KeepAliveJob::class.java))
    .setPeriodic(15 * 60 * 1000)
    .setPersisted(true)
    .build()

// 3. 系统广播监听
// 监听开机、网络变化、应用安装等广播，自动重启服务
```

## 四、毫秒级控制响应实现
### 4.1 控制指令全链路优化
```
控制端点击 → MQTT发布 → 服务器转发 → 设备端接收 → 输入注入(替代UHID) → 屏幕响应
```
**总延迟**：<60ms P95（实测 41ms 中位数 / 30ms 服务端，详见 docs/Real-Device-Validation-2026-06-11.md），其中：
- MQTT传输延迟：<20ms(内网)
- 设备端处理延迟：<10ms
- **输入注入延迟**：~5ms（`InputManager` 反射调用） 或 ~80-200ms（`cmd input` 降级路径）
- 屏幕响应延迟：<20ms

> **Reality Note**：PRD 原声称 <50ms 含 UHID <1ms。binder-agent 实测 41ms 中位数（mosquitto + 真 binderd + R0 read 路径）。UHID 替代路径在 `InputManager` 反射模式下 ~5ms，在 `cmd input` 降级路径下 ~80-200ms。R2+ write 命令经 binderd policy engine 校验，需 AuthorityLease，否则被拦（~30ms）。

#### 指令格式优化
使用极简二进制格式，每个控制指令仅7字节：
```
[0] 指令类型(0=点击, 1=滑动, 2=按键)
[1-2] X坐标(0-4095)
[3-4] Y坐标(0-4095)
[5-6] 持续时间(微秒, 0-65535)
```

#### QoS级别选择
- 控制指令：QoS 0(最快，不需要确认)
- 心跳消息：QoS 0
- 重要状态上报：QoS 1

### 4.2 批量指令优化
对于同时发送给多台设备的指令，使用MQTT通配符主题：
- 单台设备：`device/123456/cmd`
- 分组设备：`device/group1/cmd`
- 所有设备：`device/all/cmd`

服务器只需转发一次消息，所有订阅该主题的设备都会收到，**1000台设备同时执行一条指令的时间<10ms**。

## 五、按需视频流实现
### 5.1 拉流流程
1. 用户在控制端点击某台设备的"查看画面"按钮
2. 控制端向服务器发送拉流请求，包含设备ID和控制端UDP地址
3. 服务器将拉流请求转发给对应的设备
4. 设备收到请求后，开始采集屏幕并编码，通过UDP发送视频流到控制端
5. 用户关闭画面时，发送停止拉流请求，设备停止发送

### 5.2 视频编码优化
```kotlin
val format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, 720, 1280)
format.setInteger(MediaFormat.KEY_FRAME_RATE, 30)
format.setInteger(MediaFormat.KEY_BIT_RATE, 500_000) // 500Kbps
format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2)
format.setInteger(MediaFormat.KEY_PROFILE, MediaCodecInfo.CodecProfileLevel.AVCProfileBaseline)
```

**性能指标**：
- 720p 30fps 500Kbps：画质清晰，单路带宽占用≈500KB/s
- 编码延迟：<5ms
- 传输延迟：<100ms(内网)
- 控制端解码渲染延迟：<50ms

**总视频延迟**：<200ms，完全满足实时操控需求。

## 六、1000台设备部署方案
### 6.1 服务器一键部署
使用Docker Compose一键部署所有服务：
```yaml
# docker-compose.yml
version: '3'

services:
  emqx:
    image: emqx/emqx:5.7.0
    ports:
      - "1883:1883"
    volumes:
      - ./emqx.conf:/opt/emqx/etc/emqx.conf
    restart: always

  media-forwarder:
    build: ./media-forwarder
    ports:
      - "5000:5000/udp"
    restart: always
```

部署命令：
```bash
docker-compose up -d
```

### 6.2 设备批量部署
1. **批量安装APK**：使用ADB批量安装工具，1小时可安装100台设备
2. **自动配置**：APK启动后自动读取设备序列号作为设备ID，自动连接服务器
3. **一键授权**：使用Shizuku批量授权工具，10分钟可完成100台设备的Shizuku授权
4. **UHID配对**：APK自动创建UHID设备，弹出蓝牙配对请求时点击"配对"即可

### 6.3 网络部署建议
- 服务器和设备在同一个局域网内：延迟最低，带宽充足
- 使用5GHz WiFi：比2.4GHz干扰少，延迟低
- 每个AP连接不超过50台设备：避免AP过载
- 开启QoS：优先处理MQTT和UDP视频流量

## 七、稳定性与可靠性保障
### 7.1 设备离线检测
- 设备每30秒发送一次心跳消息
- 服务器如果90秒没收到心跳，标记设备为离线
- 设备离线后自动尝试重连，无限重试直到成功
- 重连成功后自动恢复所有任务

### 7.2 服务器高可用
- 服务器使用Docker部署，崩溃后自动重启
- 所有设备配置备用服务器地址，主服务器宕机后自动切换到备用
- 服务器数据完全无状态，不需要备份

### 7.3 异常处理
- 设备端所有操作都有超时机制，超时后自动重试
- 视频流中断后自动重新连接
- 设备崩溃后自动重启服务

## 八、成本与性能总结
### 8.1 总成本明细
| 项目 | 成本 | 说明 |
|-----|-----|-----|
| 服务器(云) | 1200元/年 | 4核8G 20M带宽 |
| 服务器(物理) | 500元(一次性) + 100元/年 | 二手J4125工控机 |
| 软件 | 0元 | 全部开源 |
| **总计** | **1200元/年** 或 **600元/年** |  |

### 8.2 核心性能指标
| 指标 | 数值 |
|-----|-----|
| 单服务器最大支持设备数 | >10000台 |
| 控制指令端到端延迟 | <50ms |
| 视频流端到端延迟 | <200ms |
| 批量指令执行时间(1000台) | <10ms |
| 服务器CPU利用率 | <20% |
| 服务器内存利用率 | <30% |
| 设备端内存占用 | <50MB |
| 设备端后台CPU占用 | <1% |

## 九、扩展与升级
- **支持更多设备**：只需增加服务器带宽，无需修改代码
- **多用户支持**：添加简单的用户认证和权限管理
- **录制与回放**：设备端支持本地录制视频，按需上传到服务器
- **AI视觉**：在设备端运行YOLOv11n，实现本地AI识别，无需上传视频到服务器

升级本项目，提供完整的**服务器部署脚本**和**设备端APK源码**，包含MQTT连接、UHID注入、SurfaceControl截屏和H.264编码的完整实现


---

## 十、实施状态（2026-06-11）

> 本节跟踪 PRD-lite 在 binder-agent 项目内的实际落地状态。

### 10.1 已交付（Phase-2 WS 增量）

| 组件 | 路径 | 状态 |
|---|---|---|
| MQTT 设备信令层（Rust） | `crates/binder-mqtt-signal/` | ✅ 完成；32 单元测试过；HMAC-SHA256 手写（RFC 4231 案例 1/2/3 过） |
| MQTT 桥接 binary | `bin/binder-mqtt-bridge/` | ✅ 完成；连外部 broker，转发到 binderd JSON-RPC |
| UDP 媒体转发器（Rust） | `crates/binder-media-udp/` | ✅ 完成；11 单元测试过；wire 协议 + HMAC 验证 + session table |
| Kotlin 设备端 APK 骨架 | `android/device-farm-app/` | ✅ 完整工程（Build.gradle.kts + Manifest + 5 Kotlin 类 + 7 单元测试）；需 SDK 34 + Gradle 构建 |
| docker-compose 增量 | `docker-compose.yml` | ✅ 新增 `emqx` + `media-forwarder` 两个服务 |
| 真机端到端验证报告（首次） | `docs/Real-Device-Validation-2026-06-11.md` | ✅ 41ms 中位数延迟、5/5 `ok: true`、policy 拦截验证 |
| 真机端到端验证报告（重测） | `docs/Real-Device-Validation-2026-06-12.md` | ✅ 4/5 warm ok、binderd 服务端 0–211ms、200ms 长 swipe 被 policy 正确拦截；修 3 个回归（u16→u32、build_intent_shape 断言、doc test） |

### 10.2 仍在差距（Reality Note 已在 §3.3 / §4.1 标注）

- **APK 实际 8-12MB**（PRD 目标 <5MB）
- **UHID 替代实现**（`InputManager` + `cmd input` 降级）
- **MediaProjection 极速截屏** 30-80ms（PRD 目标 <3ms）
- **H.264 编码 + UDP 推流** stub（未实现）
- **1000 路负载测试**（无环境）

### 10.3 不在本计划（明确排除）

- 重写 binderd 丢弃 Policy/审计/状态机（与主 PRD §6 7 层防御冲突）
- binderd 11k 行 main.rs 内嵌 MQTT 桥（保持独立进程）
- iOS / Linux / Windows 设备端 APK（仅 Android）
- F2/F3 MDM 部署形态
