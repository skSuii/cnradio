# 数字接收系统（rxproto + GNU Radio + MCP）

对"信号文件"进行 **观测 → 分析 → 解调 → 恢复** 的完整数字接收系统。
支持 **ASK / FSK / BPSK / QPSK** 混合调制，并带有窄带干扰抑制。
仓库同时包含一个可复现的合成信号文件、一套完整的 GRC 流图和一个接入 MCP 的信号库服务器。

## 1. 快速开始

所有 Python 命令都使用自带的 GNU Radio 环境：

```powershell
# 1) 生成信号文件（IQ + 真值 + 展示图）
.\gnuradio-env\python.exe -m rxproto simulate --out sim

# 2) 运行完整接收链
.\gnuradio-env\python.exe -m rxproto receive sim\sim_signal.cfile --truth sim\sim_truth.json --out out

# 3) 打开 GRC 界面（双击 启动GNU Radio.cmd），加载 rx_digital_receiver.grc
```

接收结果（实测）：

```
 #     t_start     dur   mod truth        sr     BER  text
 0      1.71m   2.66m   ASK   ASK   100.1k   0.000  'ASK:HELLO-RADIO-2026'
 1      5.79m   4.75m   FSK   FSK    50.2k   0.000  'FSK:HELLO-RADIO-2026'
 2     11.98m   2.71m  BPSK  BPSK   100.1k   0.000  'BPSK:HELLO-RADIO-2026'
 3     16.12m   1.64m  QPSK  QPSK   100.1k   0.000  'QPSK:HELLO-RADIO-2026'
```

4/4 调制识别正确，比特错误率全部为 0，四段报文全部恢复。

## 2. 信号文件（自建）

`sim/sim_signal.cfile`（complex64 IQ，1 MS/s，19 480 样点，约 19.5 ms）：

| 段 | 调制 | 符号率 | 载频 | 报文 |
|----|------|--------|------|------|
| 0  | ASK (OOK) | 100 kBd | +20 kHz | `ASK:HELLO-RADIO-2026` |
| 1  | FSK (2-FSK) | 50 kBd | 0 Hz | `FSK:HELLO-RADIO-2026` |
| 2  | BPSK | 100 kBd | −15 kHz | `BPSK:HELLO-RADIO-2026` |
| 3  | QPSK | 100 kBd | +12 kHz | `QPSK:HELLO-RADIO-2026` |

- 每段报文前有 32 bit 同步字 `0x1ACFFC1D`，首尾各 8 bit 保护位，便于定时与极性恢复。
- 干扰：+120 kHz / −210 kHz / +310 kHz 三个窄带单音 + AWGN（σ=0.06）。
- 旁带产物：`sim_signal.npy` + `sim_signal.json`（采样率等元数据）、`sim_truth.json`（真值比特/报文）。
- 展示图：`sim/overview.png`（包络 + 功率谱 + 瀑布图）、`sim/constellations.png`（每段的时域 / 频谱 / 幅度直方图 / 瞬时频率 / 星座图）。

真实赛题信号可直接替换：`rxproto` 支持 `.cfile/.npy/.iq/.bin/.wav/SigMF` 等格式，并在 `signal_io.py` 中自动读取旁带元数据。

## 3. 接收机结构

```
signal file
   │
   ▼
observe.py     功率谱 / 占用带宽 / 频谱峰 / 持续窄带干扰检测 / 能量分段
   │
   ▼
pipeline.py    频域挖除干扰 → 重新分段 → 逐段裁剪
   │
   ▼
classify.py    包络/频率/相位/累积量特征 → 规则分类器 → 符号率估计与细化
   │
   ▼
demod.py       ASK 包络判决 / FSK 鉴频 / PSK RRC+载波恢复+定时
               → 位变体（旋转、差分）→ 文本/同步头评分 → 报文提取
   │
   ▼
report.json + 恢复报文
```

模块：`rxproto/observe.py`、`classify.py`、`demod.py`、`pipeline.py`、`simulate.py`、`present.py`、`signal_io.py`。
命令行：`rxproto simulate | receive | info`。

## 4. 完整的 GRC 流图

`make_grc.py` 直接读取本机 GNU Radio 的模块模板（`.../grc/blocks/*.block.yml`）生成两个流图：
**GUI 版 114 个模块**、**headless 版 110 个模块**（各 80 条连线左右）。

- **`rx_digital_receiver.grc`**（完整 GUI 版，114 个模块）
  - **变量区**：采样率、信号 / 真值文件、输出目录、噪声与干扰幅度、信道参数（频偏 / 采样偏差 / 多径抽头）、滤波抽头、符号率、Costas 与符号同步带宽、同步字、星座对象、各链路输出文件，另有 3 个 QT GUI Range 滑块（增益 / 噪声 / 干扰幅度）。
  - **信号源与信道**：File Source → Throttle，叠加 3 个窄带单音（±120k / −210k / +310k）与高斯噪声，经 Channel Model（多径 + 频偏 + 采样偏差）→ AGC2 → 增益 → 低通滤波，供各实验链路使用。
  - **`数字接收机`（Python Block）**：直接接原始信号流，运行完整接收链，控制台打印结果并写出 `out_grc/recovered_messages.txt`（与实验链路互不影响）。
  - **四条并行解调链路**：ASK（包络 → AGC → 低通 → 判决 → 符号同步 → 同步字相关 → 组包）、FSK（正交鉴频 → …）、BPSK 与 QPSK（Costas 环 → 符号同步 → 星座判决 → 差分译码 → 解交织 → 组包）。
  - **编码与 PDU**：CCSDS-27 卷积编码 / 软判决译码、Tags → PDU → PDU Lambda → Message Debug、Tag Debug。
  - **观测仪表**：时域、频谱、瀑布图、星座图、直方图、眼图、时间栅格、数字表。
  - **文件输出**：滤波后 IQ、四条链路的比特流、FEC 译码结果等。
- **`rx_digital_receiver_headless.grc`**（110 个模块）：同样的 DSP 链路，无 GUI 仪表，改用 Probe / Vector Sink / File Sink，自动运行到结束，输出写入 `out_grc_headless/`（接收结果仍为 4/4 报文、BER 0）。

重新生成与编译：

```powershell
.\gnuradio-env\python.exe make_grc.py
$env:PATH = "C:\Users\14853\Documents\radio\gnuradio-env;C:\Users\14853\Documents\radio\gnuradio-env\Library\bin;C:\Users\14853\Documents\radio\gnuradio-env\Scripts;" + $env:PATH
.\gnuradio-env\Scripts\grcc.exe rx_digital_receiver.grc
.\gnuradio-env\Scripts\grcc.exe rx_digital_receiver_headless.grc
.\gnuradio-env\python.exe rx_digital_receiver_headless.py
```

GUI 里采样率、信号文件、真值文件、输出目录、增益 / 噪声 / 干扰幅度滑块都是变量，可直接在 GRC 中修改。

## 5. MCP 接入

`mcp_signal_server.py` 是一个零依赖的 MCP stdio 服务器，在 `opencode.json` 中注册为 `signal-corpus`：

```json
{
  "mcp": {
    "servers": {
      "signal-corpus": {
        "type": "local",
        "command": ["...\\gnuradio-env\\python.exe", "...\\mcp_signal_server.py"],
        "cwd": ".",
        "protocol": "legacy"
      }
    }
  }
}
```

提供的 MCP 能力：

| 类型 | 名称 | 作用 |
|------|------|------|
| Tool | `list_signals` | 扫描信号库 |
| Tool | `signal_info` | 观测分析（带宽、频谱峰、干扰…） |
| Tool | `read_samples` | 读取 IQ 切片统计与预览 |
| Tool | `receive_signal` | 运行完整接收链并返回报告 |
| Tool | `generate_signal` | 重新生成合成信号 |
| Resource | `signal://corpus` | 信号库索引 |
| Resource | `signal://sim/sim_truth.json` | 真值 |
| Resource | `signal://sim/overview.png` | 总览图 |
| Resource | `signal://sim/constellations.png` | 星座图 |

配置保存后 OpenCode 会自动重载并连接，无需重启。

## 6. 依赖

- GNU Radio 3.10.12（`gnuradio-env/`，含 numpy / scipy / matplotlib）
- MCP 服务器本身零第三方依赖

## 7. 主要文件

```
rxproto/                      接收机 Python 包
mcp_signal_server.py          MCP 信号库服务器
opencode.json                 MCP 注册配置
make_grc.py                   GRC 流图生成器
rx_digital_receiver.grc       完整 GUI 流图
rx_digital_receiver_headless.grc  无界面流图
sim/                          信号文件 + 真值 + 展示图
out/                          接收报告 report.json
README.md                     本文档
```
