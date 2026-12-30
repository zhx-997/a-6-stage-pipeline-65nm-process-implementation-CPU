# CPU117 七级 RV32I 指令与版图回放

[40 条指令 · 4 分钟](media/rv32i.mp4?raw=true)　[七级设计报告 · Word](../CPU117-seven-stage.docx)　[离线播放器](player.html)

## 七级指令回放

[完整影片](media/rv32i.mp4?raw=true)按指令类别编排。每段 6 秒，合计 5,760 帧。各段使用各自测试程序的周期编号。流水级中的十六进制数为 PC，金色标出当前指令及其异常传递。下方显示本条指令的关键输入和最终结果。程序首条指令 ADDI、ORI、LUI 从首个下降沿的 IF2 开始显示。

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="media/rv32i.svg">
  <img src="media/rv32i.gif" width="100%" alt="48 秒节选，展示 SLT、SLTU、LB、LBU、SH、BEQ、ECALL、EBREAK。">
</picture>

| 起点 | 指令类别 | 观察内容 |
|---|---|---|
| 00:00 | 10 条寄存器运算 | 比较 SLT 与 SLTU 对符号位的处理 |
| 01:00 | 9 条立即数运算 | 比较立即数扩展和 5 位移位量 |
| 01:54 | LUI、AUIPC | 高位立即数与当前 PC 的关系 |
| 02:06 | 5 条加载 | LB 与 LBU 读取同一字节，扩展为不同结果 |
| 02:36 | SB、SH、SW | 第 9 拍 SH 写使能为 1100，只更新高半字 |
| 02:54 | 6 条分支 | 正确目标已经在 IF2 时只丢弃错误路径 |
| 03:30 | JAL、JALR | 直接和间接目标、链接地址、预测纠正 |
| 03:42 | FENCE | 前序存储和后续加载按序完成 |
| 03:48 | ECALL、EBREAK | 两次测试在第 9 拍分别报告 11 和 3 |

从 [15 组仿真](rv32i_trace.py)采集波形，最终选用 13 组程序中的 40 个实例。每条记录包含机器字、指令地址、实际输入、流水级地址、数据端口和写回或异常结果，见 [rv32i.json](geometry/rv32i.json)。ECALL 和 EBREAK 以完整机器字、硬件译码信号及异常原因交叉核对。

## 单条加载指令的数据通路

[分章影片 · 2 分 25 秒](media/story.mp4?raw=true)　[三维版图 · 66 秒](media/chip.mp4?raw=true)　[逐拍分解 · 109 秒](media/execution.mp4?raw=true)　[片上观测点](#片上观测点)　[复现方法](#复现方法)　[返回工程首页](../../README.md)

赛题程序在 `0x2080` 执行 `lw x28, 4(x29)`。两版处理器都从指令存储器读出 `0x004EAE03`，再从数据存储器读出 `0x000000AB`。前一个字决定访问哪个地址、写哪个寄存器，后一个字才是写入 `x28` 的数据。

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/system-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/system.svg">
  <source media="(max-width: 700px)" srcset="media/system-compact.gif">
  <img src="media/system.gif" width="100%" alt="六级与七级流水线分别从本次取指请求开始计数，黑底标出当前操作，虚线由写回端口返回寄存器堆。">
</picture>

两版按指令进入流水线后的相对拍数对齐。图中的拍号来自各自的测试台。六级采用 10 ns 仿真周期，七级采用 12.50 ns 仿真周期。两版的复位时序与前序指令执行时间不同，指令在流水线中占用的拍数应从各自的取指请求算起。[静态总图](media/system.svg)

下载仓库后，在浏览器打开 [player.html](player.html)，保留同级的 `media` 目录。默认页可按 40 个助记符选播，在本地文件地址后附加 `#SH` 等助记符可直接定位。分章影片可用画面底部编号跳转，片上走线页可切换六级与七级，逐拍分解页可从总图进入各模块。空格控制播放，左右方向键逐帧查看。四部视频均为 1920 × 1080、每秒 24 帧。

## 分章影片时间轴

片头展示两版核心的相对尺寸，随后按功能对齐两版的同一条 LW。电路图按金色文字标出的操作逐步高亮，每步显示 3 秒，最后 1 秒保留结果。版图对照中，每个核心独立放大，分别标注尺寸和仿真时刻。下表给出首页动图、[MP4](media/story.mp4?raw=true) 和离线播放器共同使用的[章节起点](story.ffmeta)。

| 起点 | 环节 | 本章需要核对的结果 |
|---:|---|---|
| 5 秒 | [① 指令字下标](#pc) | 两版的程序计数器均为 `0x2080`，指令字下标为 32 |
| 20 秒 | [② 取指采样](#im) | 从地址采样到锁存指令，六级相隔半周期，七级相隔一周期 |
| 36 秒 | [③ 译码](#decode) | `0x004EAE03` 译为 `lw x28, 4(x29)` |
| 52 秒 | [④ 读寄存器](#rf) | 读出 76，同时得到符号扩展后的 4 |
| 1 分 05 秒 | [⑤ 执行](#alu) | 字节地址为 80，后一条 BEQ 在译码级保持一拍 |
| 1 分 18 秒 | [⑥ 访存](#memory) | 先前写入第 20 号字的 171 由本条 LW 读出 |
| 1 分 38 秒 | [⑦ 前递](#forward) | BEQ 比较的两个操作数均为 171，目标为 `0x2094` |
| 1 分 55 秒 | [⑧ 写回选择](#wb) | 写回端口的数据为 171，地址为 28 |
| 2 分 08 秒 | [⑨ 写入寄存器](#commit) | 读出 32 个触发器的输出，复原 `0x000000AB` |

第 32 秒、1 分 34 秒、1 分 51 秒分别进入六级取指地址、七级访存地址和七级读数据的局部特写。每处特写持续 4 秒，金色标出当前选中的高电平网络。片尾回到同一观察台，给出两版最终写入值。

## 片上观测点

[三维版图视频](media/chip.mp4?raw=true)先走完六级，再从同一条指令的 PC 开始走完七级。下表给出原速视频的起始秒数。每版前八项取自相应周期的下降沿，最后一项在随后的写入上升沿读取触发器输出。取样时刻和存储器的请求采样沿分别列在视频和[时序图](#im)中。

| 操作 | 六级 · 秒 / 拍 | 七级 · 秒 / 拍 | 六级信号 | 七级信号 | 观测值 |
|---|---:|---:|---|---|---|
| 取指地址 | 4 / 572 | 33 / 575 | `PC` | `pc` | `0x2080` |
| 指令字下标 | 6 / 572 | 35 / 575 | `U_IM_addr` | `im_addr` | 32 |
| 指令返回 | 11.5 / 572 | 37.5 / 576 | `U_IM_Ins` | `im_data` | `0x004EAE03` |
| 基址寄存器 | 14 / 573 | 40 / 577 | `U_RF.register[29]` | `rf.regs[29]` | 76 |
| 有效字节地址 | 17 / 574 | 43 / 578 | `ALU_result` | `execute.result` | 80 |
| 数据字下标 | 20 / 575 | 46 / 579 | `U_DM_Addr` | `dm_addr` | 20 |
| 数据返回 | 23 / 576 | 52 / 580 | `U_DM_RD` | `dm_rdata` | 171 |
| 写回端口 | 26 / 577 | 58 / 581 | `WD` | `retire_data` | 171 |
| 写入后读出 | 28.5 / 577 | 60.5 / 581 | `U_RF.register[28]` | `rf.regs[28]` | `0x000000AB` |

左侧箭头表示数据从哪个模块送到哪个模块。右侧按版图坐标投影所选总线的物理网络。青色为逻辑 0，金色为逻辑 1。方块对应核边界引脚，圆点对应寄存器单元。地址计算一项标出接收运算结果的触发器，读寄存器和写入后读出两项标出相应的存储单元。两组存储器均在核外，读请求和返回数据分别在处理器端口观察。

### 三处局部互连

取指和访存地址均以 32 位字为单位。取指字下标 32 的第 5 位为 1，数据字下标 20 的第 4 位为 1，返回数据 171 的第 7 位为 1。特写左上角圆环给出各自的放大位置。坐标原点在所属核心的左下角。

| 起始时刻 | 信号 | 过孔中心坐标（µm） | 观察范围 | [局部几何](geometry) |
|---:|---|---|---|---|
| 8.5 秒 | 六级 `U_IM_addr[5]` | (68.695, 176.190) | M1 至 M6 | [fetch.npz](geometry/fetch.npz) |
| 49 秒 | 七级 `dm_addr[4]` | (225.630, 202.300) | M1 至 M3 | [address.npz](geometry/address.npz) |
| 55 秒 | 七级 `dm_rdata[7]` | (315.790, 15.810) | M1 至 M2 | [return.npz](geometry/return.npz) |

观察台、载片和探针是 Blender 示意模型。左侧六级核心用参赛 RTL 和 Nangate45 示例库重新布局布线，边长 239.735 µm。参赛版 TSMC 65 nm LP 的综合结果见[原报告](../design_report.pdf)第 5 节。右侧七级核心取自 [RV32I 版 SKY130 HD 最终版图](../../seven/results/rv32i/metrics.json)，边长 517.985 µm。两版核心在观察台上按相同的平面比例放置。

全片图由 GDS 金属层投影构成。特写从对应的 DEF 网络端点出发，逐层检查 GDS 中的金属与过孔。只有相邻两层金属都覆盖同一过孔，才沿该处继续追踪。七级地址特写隐藏相邻的 M3 走线和 V2 过孔，露出目标网络从 M2 到 M3 的转接。六级采用 `NangateOpenCellLibrary.tech.lef` 给出的高度和厚度，七级采用 [SKY130 工艺剖面标注](https://github.com/google/skywater-pdk/blob/main/docs/_static/metal_stack.svg)。轮廓加宽、表面反光和亮度变化用于区分连线，信号值来自零延迟门级仿真。视频播放时间只用于定位镜头。

## 分解动画

<a name="pc"></a>

### 01 指令字下标

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/pc-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/pc.svg">
  <source media="(max-width: 700px)" srcset="media/pc-compact.gif">
  <img src="media/pc.gif" width="100%" alt="取 PC 的第 11 至第 2 位，得到指令存储器的第 32 号字。">
</picture>

地址 `0x2080` 相对程序起点 `0x2000` 的偏移为 128 字节。每条指令占 4 字节，所以取指端口访问从 0 开始编号的第 32 号字。两版都直接连接 `PC[11:2]` 和 10 位地址端口。[赛题程序](../../sim/test_program.hex) · [矢量图](media/pc.svg)

<a name="im"></a>

### 02 取指采样沿

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/im-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/im.svg">
  <source media="(max-width: 700px)" srcset="media/im-compact.gif">
  <img src="media/im.gif" width="100%" alt="六级在 5750 ns 采样地址，5755 ns 锁存指令。七级在 7231.25 ns 采样地址，7243.75 ns 锁存指令。">
</picture>

六级的 [IM](../../rtl/IM.v) 在下降沿读指令，[IR](../../rtl/IR.v) 在下一上升沿锁存。按 50% 占空比计算，两个边沿相隔 5 ns。七级的 [IM7](../../seven/sim/riscv.sv) 在上升沿采样，IF1/IF2 同时保存请求的 PC 和预测地址。下一上升沿，ID 同时取得指令字、PC 和预测地址。图中两行的横轴分别按各自的时钟周期绘制。[矢量图](media/im.svg)

<a name="decode"></a>

### 03 指令字段

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/decode-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/decode.svg">
  <source media="(max-width: 700px)" srcset="media/decode-compact.gif">
  <img src="media/decode.gif" width="100%" alt="I 型加载指令分解为 12 位立即数、源寄存器号、功能码、目的寄存器号和操作码。">
</picture>

操作码 `0000011` 与 `funct3 = 010` 共同指定 LW。第 19 至 15 位为 `11101`，选中 `x29`。第 11 至 7 位为 `11100`，选中 `x28`。最高 12 位给出字节偏移量 4。[六级控制单元](../../rtl/ControlUnit.v) · [七级译码器](../../seven/rtl/decode.sv) · [矢量图](media/decode.svg)

<a name="rf"></a>

### 04 读寄存器和扩展立即数

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/rf-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/rf.svg">
  <source media="(max-width: 700px)" srcset="media/rf-compact.gif">
  <img src="media/rf.gif" width="100%" alt="寄存器堆读取 x29，立即数扩展电路产生偏移量 4。两个操作数在同一边沿进入 ID/EX。">
</picture>

赛题程序在 `0x2064` 用 `addi x29, x0, 76` 设置基址。LW 译码时，寄存器堆读出 `0x0000004C`，立即数扩展电路产生 `0x00000004`。两条通路并行工作，图中依次标出各自的输入和输出。[六级 RF](../../rtl/RF.v) · [七级寄存器堆](../../seven/rtl/regfile.sv) · [矢量图](media/rf.svg)

<a name="alu"></a>

### 05 地址计算和加载停顿

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/alu-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/alu.svg">
  <source media="(max-width: 700px)" srcset="media/alu-compact.gif">
  <img src="media/alu.gif" width="100%" alt="执行级产生地址 80，相关检测电路同时发现后一条 BEQ 需要 x28。">
</picture>

EX 对 76 和 4 做加法，得到字节地址 `0x50`。同时，ID 中的 `beq x27, x28, +16` 需要使用本条 LW 的结果。当前加法器给出的是地址，加载数据尚未返回。控制单元让 LW 继续进入 MEM1，将 BEQ 保留在 ID 一拍。[七级停顿与前递波形](../../seven/README.md#加载相关时序) · [矢量图](media/alu.svg)

<a name="memory"></a>

### 06 数据存储器的先写后读

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/memory-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/memory.svg">
  <source media="(max-width: 700px)" srcset="media/memory-compact.gif">
  <img src="media/memory.gif" width="100%" alt="前序 SW 将 171 写入第 20 号字，LW 对同一地址发起同步读，读出 171。">
</picture>

`0x2068` 处的 `addi x27, x0, 171` 产生写数据。随后，`0x206C` 处的 `sw x27, 4(x29)` 将 171 存入第 20 号字。两版从本次存储到本次加载之间都没有其他写操作。

| 数据口事件 | 六级 | 七级 |
|---|---|---|
| SW 写入第 20 号字 | 第 571 拍，5745 ns | 第 574 拍，7218.75 ns |
| LW 采样读地址 | 第 575 拍，5785 ns | 第 579 拍，7281.25 ns |
| MEM2 观测返回值 | 第 576 拍，5790 ns | 第 580 拍，7287.5 ns |

前两行是存储器采样请求的上升沿，末行是测试台观察读数的下降沿。[六级 DM](../../rtl/DM.v) · [七级 DM7](../../seven/sim/riscv.sv) · [矢量图](media/memory.svg)

<a name="forward"></a>

### 07 读数前递与分支比较

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/forward-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/forward.svg">
  <source media="(max-width: 700px)" srcset="media/forward-compact.gif">
  <img src="media/forward.gif" width="100%" alt="读数同时送入写回寄存器和分支比较器。比较器的两个输入相等，跳转目标为 0x2094。">
</picture>

六级在第 576 拍通过 `forwardB_data` 提供读数，七级在第 580 拍通过 `sel_b = 0010` 选中 `m2_value`。此时 LW 还在 MEM2，BEQ 已能比较两个值。比较结果相等，取指地址更新为 `0x2084 + 16 = 0x2094`。另一路数据进入 MEM2/WB，保留本条 LW 的写回结果。[矢量图](media/forward.svg)

<a name="wb"></a>

### 08 写回端口

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/wb-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/wb.svg">
  <source media="(max-width: 700px)" srcset="media/wb-compact.gif">
  <img src="media/wb.gif" width="100%" alt="六级先锁存读数，再在 WB 选择写回数据。七级先在 MEM2 选择数据，再将其锁存到 w_data。">
</picture>

六级先将 `RD` 存入 `DR_WB`，再由 `WDSel_WB = 01` 选择写回数据。七级在 MEM2 根据 `q_load` 选择返回字，`w_data` 在上升沿保存该值。两版的目的寄存器号均为 28，端口上的 32 位数据均为 171。[六级选择器](../../rtl/MUX_3to1_LMD.v) · [七级数据选择](../../seven/rtl/riscv7.sv) · [矢量图](media/wb.svg)

<a name="commit"></a>

### 09 上升沿更新寄存器

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="media/commit-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="media/commit.svg">
  <source media="(max-width: 700px)" srcset="media/commit-compact.gif">
  <img src="media/commit.gif" width="100%" alt="两版在各自的写回上升沿更新 x28，写入后第 7、5、3、1、0 位为 1。">
</picture>

六级在 5805 ns、七级在 7306.25 ns 更新 `x28`。逐位读取写入后的 32 个触发器，置位的是第 7、5、3、1、0 位，其和为 171。图中 `Q[28] = X` 指写入前存储单元的未知状态。七级另用 `written[28]` 标记该字是否写过，正常读取未写过的寄存器时返回 0，同拍写回命中时优先使用旁路数据。[矢量图](media/commit.svg)

## 复现方法

在仓库根目录运行以下命令可重新生成 40 条指令影片和节选。使用 Python 3.14、Icarus Verilog 13 和七级测试依赖。将 `FONT_DIR` 设为包含下文所列字体的目录。若使用仓库内已保存的 rv32i.json，可直接运行最后一行。

```sh
set -e
python3 -m pip install -r seven/test/requirements.txt -r docs/animation/requirements.txt
python3 seven/test/run.py
python3 docs/animation/rv32i_trace.py
python3 docs/animation/rv32i.py "$FONT_DIR" docs/animation/media
```

### 从观测数据生成动画

仓库已经保存[两版的波形采样](geometry/trace.json)、[六级网络](geometry/routes6.json)、[七级网络](geometry/routes7.json)、GDS 平面投影和三个局部窗口。直接重绘时可从这些数据开始。以下命令在仓库根目录执行，输出写入 `build/film`。渲染脚本使用 Python 3.14、Skia、Pillow、OpenCV 和 FFmpeg，依赖版本见 [requirements.txt](requirements.txt)。

将环境变量 `FONT_DIR` 指向本地字体目录。绘图使用 Noto Serif SC 可变字体、华文中宋、Times New Roman 和 Consolas，具体文件名见 [drawing.py](drawing.py)。

```sh
set -e
a=docs/animation
dest=build/film
python3 -m pip install -r "$a/requirements.txt"
python3 "$a/render.py" diagrams "$dest/media" --fonts "$FONT_DIR"
python3 "$a/render.py" lessons "$dest/media" --fonts "$FONT_DIR"
python3 "$a/sections.py" diagrams "$FONT_DIR" "$dest/media"
```

[logic.py](logic.py) 定义双行流水线和九段分解动画。[chapters.py](chapters.py) 定义三维镜头、所选网络和观测顺序。[scene.py](scene.py) 使用 Blender 4.5 LTS、Cycles 和 OptiX 渲染，每帧同时记录版图四角的投影坐标。[film.py](film.py) 根据这四个点将物理网络映射到当前镜头，添加模块图和时刻标注。渲染三维动画需要支持 OptiX 的设备。

```sh
set -e
a=docs/animation
dest=build/film
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "$a/scene.py" -- --out "$dest/shots" --size 1920 --samples 10
python3 "$a/render.py" composite "$dest/frames" --shots "$dest/shots" --fonts "$FONT_DIR"
python3 "$a/render.py" movie "$dest/media" --frames "$dest/frames"
python3 "$a/render.py" webp "$dest/media" --frames "$dest/frames"
python3 "$a/render.py" gif "$dest/media" --frames "$dest/frames"
python3 "$a/compact.py" "$FONT_DIR" "$dest/shots" "$dest/media"
python3 "$a/story.py" frames "$dest/chapters" --shots "$dest/shots" --fonts "$FONT_DIR"
python3 "$a/story.py" movie "$dest/chapters" --out "$dest/media"
python3 "$a/story.py" webp "$dest/chapters" --out "$dest/media"
python3 "$a/story.py" gif "$dest/chapters" --out "$dest/media"
python3 "$a/sections.py" movie "$FONT_DIR" "$dest/media" --frames "$dest/chapters" --shots "$dest/shots"
python3 "$a/rv32i.py" "$FONT_DIR" "$dest/media"
cp "$a/player.html" "$dest/"
```

### 从仿真波形与布线文件重新提取

先按[物理信号提取流程](../../synth/illustration/README.md#重新生成)准备 RTL 和门级 VCD、DEF、GDS 及配套网表。七级 RTL 波形保存为 `build/waveforms/contest.vcd`，布线后门级波形保存为 `build/contest.vcd`。完整工程归档已包含这两份波形。下面的提取命令会更新 `docs/animation/geometry` 中的对应数据。

```sh
set -e
a=docs/animation
six=build/six-view/results/nangate45/cpu117_six/base
seven=build/orfs/results/sky130hd/cpu117/base
python3 "$a/nets.py" . \
  --six build/six-routes.json.gz "$six/6_final.v" build/six-view/route.vcd \
  --seven build/seven-routes.json.gz "$seven/6_final.v" build/contest.vcd
python3 "$a/capture.py" . build/six.vcd build/waveforms/contest.vcd
python3.12 -m pip install klayout==0.30.14 numpy Pillow
python3.12 "$a/geometry.py" "$six/6_final.gds" "$seven/6_final.gds"
```

[nets.py](nets.py) 通过 Yosys 和[布线信号映射](../../seven/figures/chip.py)逐位对应网表与 DEF。取指地址端口与 PC 的第 11 至 2 位共用网络，这十位由地址端口还原。其余位取自 PC 寄存器。映射只穿过同相缓冲器和同相延迟单元，遇到逻辑门或触发器即停止。

[capture.py](capture.py) 核对 RTL 与门级观测值、前序 SW 和最终写入沿。[geometry.py](geometry.py) 用 KLayout 核对 GDS 校验值、顶层名称、版图边界和过孔位置，再把局部多边形分解为矩形，并检查分解前后的总面积。更换布线结果后，应先在新 DEF 中重新选定网络端点和对应过孔，再更新 [CUTS](chapters.py) 的坐标与层号。
