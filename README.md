# CPU117 六级与七级 RISC-V 处理器

[七级设计报告 · 53 页 Word](docs/CPU117-seven-stage.docx)　[40 条指令回放 · 4 分钟](docs/animation/media/rv32i.mp4?raw=true)　[按指令选播](docs/animation/README.md)　[LaTeX 独立编译包](docs/CPU117-LaTeX.zip)

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip-compact.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip.png">
  <source media="(max-width: 700px)" type="image/webp" srcset="docs/animation/media/story-compact.webp">
  <source media="(prefers-reduced-motion: no-preference)" type="image/webp" srcset="docs/animation/media/story.webp">
  <img src="docs/animation/media/story.gif" width="100%" alt="九章动画跟踪同一条 LW。由 PC 选中指令，经译码、读寄存器、计算地址、访存和前递，最后写入 x28。电路图与六级、七级的实际布线交替展示。">
</picture>

[分章影片 · 2 分 25 秒 · 1080p](docs/animation/media/story.mp4?raw=true)　[流水线对照](#architecture)　[分环节动画](#stage-1)　[片上走线](#一条-lw-指令的片上走线)　[六级](#六级参赛版)　[七级](#七级同步取指)　[物理实现](#综合与物理实现)　[验证](#本地复现与功能验证)

CPU117 是为第十届全国大学生集成电路创新创业大赛“叩持”赛题设计的 32 位单发射顺序处理器。六级参赛版采用两级访存和动态分支预测。七级版支持 [40 条 RV32I 基础指令](seven/README.md#指令集与源操作数)，取指与数据访存均使用上升沿同步存储器。

七级版复用已取回的跳转目标，并将加载结果直接前递给紧随其后的存储指令。在[原有 8 组混合程序](seven/README.md#原有程序的周期对照)中，4,285 条指令的总周期从 4,905 降到 4,529，减少 7.67%。赛题的 382 次写回与六级参赛版逐条一致。

**从取指到写回。** 赛题程序在 `0x2080` 执行 `lw x28, 4(x29)`。处理器从 `x29` 读出基址 76，加上偏移量 4，得到字节地址 `0x50`。先前的 `sw x27, 4(x29)` 已将 171 写入此处。本次加载把 171 送到两个位置，一路前递给紧随其后的分支指令，另一路在写回上升沿写入 `x28`。

观察台为三维示意。导线、过孔与寄存器位置取自两版核心各自的布线结果。六级参赛工艺为 TSMC 65 nm LP，动画使用 Nangate45 示例库重新实现的核心。七级动画使用 [40 条指令版的 SKY130 HD 版图](seven/results/rv32i/metrics.json)，边长 517.985 µm。

## 七级 RV32I 指令回放

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/rv32i.svg">
  <img src="docs/animation/media/rv32i.gif" width="100%" alt="从 40 条指令中节选 SLT、SLTU、LB、LBU、SH、BEQ、ECALL、EBREAK。金色标出当前指令的位置。">
</picture>

[完整影片](docs/animation/media/rv32i.mp4?raw=true)每条指令 6 秒。各段取自独立的仿真样例，金色标出被跟踪的 PC。第 2 分 42 秒，SH 直接接收上一条 LBU 的数据，以 `1100` 写使能更新高半字。第 2 分 54 秒，BEQ 复用 IF2 已经返回的指令。末两段分别演示 ECALL 与 EBREAK。[逐拍记录](docs/animation/geometry/rv32i.json) · [选播说明](docs/animation/README.md#七级指令回放)

<a name="architecture"></a>

## 六级与七级逐拍对照

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/system-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/system.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/system-compact.gif">
  <img src="docs/animation/media/system.gif" width="100%" alt="按各自取指后的相对拍数对齐六级和七级流水线。相同的加载指令依次经过指令存储器、寄存器堆、ALU、两级访存和写回端口，最后沿虚线返回寄存器堆。">
</picture>

**七级增加的一拍位于取指端。** 两版均以发出取指请求的周期为第 1 拍。第 2 拍，六级已经开始译码，七级仍在 IF2 将指令字与取指时保存的 PC 配对。从译码开始，两版都经过 ID、EX、MEM1、MEM2 和 WB。虚线标出从 WB 返回寄存器堆的写数据通路。

| 环节 | 分解动画 | 本条指令的结果 |
|---|---|---|
| 取指 | [① 字下标](#stage-1) · [② 采样沿](#stage-2) | `PC[11:2] = 32`，取出 `0x004EAE03` |
| 译码与执行 | [③ 指令字段](#stage-3) · [④ 读寄存器](#stage-4) · [⑤ 地址计算](#stage-5) | `rs1 = 29`，`rd = 28`，`76 + 4 = 80` |
| 访存与前递 | [⑥ 先写后读](#stage-6) · [⑦ 分支比较](#stage-7) | 读出 171，前递给紧随其后的 BEQ |
| 写回 | [⑧ 选择数据](#stage-8) · [⑨ 更新寄存器](#stage-9) | 六级第 577 拍、七级第 581 拍结束时均写入 `x28 = 0x000000AB` |

上表的编号对应影片的九个章节。① 至 ⑨ 分别说明每次数据交接，同一流水级可以包含多个环节。动画中的拍号取自各自的测试台，六级的仿真周期为 10 ns，七级为 12.50 ns。

[逐拍对照与分解视频 · 109 秒](docs/animation/media/execution.mp4?raw=true) · [总图矢量版](docs/animation/media/system.svg) · [影片时间轴和数据来源](docs/animation/README.md) · [离线播放器](docs/animation/player.html)

<a name="stage-1"></a>

## ① 从 PC 取得指令字下标

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/pc-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/pc.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/pc-compact.gif">
  <img src="docs/animation/media/pc.gif" width="100%" alt="从 0x2080 选出第 11 至 2 位，形成地址 32，指令存储器读出 0x004EAE03。">
</picture>

[赛题程序](sim/test_program.hex)从 `0x2000` 开始。当前 PC 比起始地址大 128 字节，每条指令占 4 字节，因此访问从 0 编号的第 32 号指令字。六级和七级都将 `PC[11:2]` 接到指令存储器的地址口。[矢量图](docs/animation/media/pc.svg)

<details>
<summary>地址位宽与两版接口</summary>

指令存储器共有 1,024 个 32 位字，地址口宽 10 位。字对齐的指令地址最低两位均为 0。硬件直接取第 11 至 2 位，高位不参与这块存储器的字选择。因此这套映射只适用于赛题的存储器窗口。

| 版本 | 取指拍号 | 地址信号 | 存储器下标 |
|---|---:|---|---:|
| [六级顶层](rtl/riscv.v) | 572 | `U_IM.addr` | 32 |
| [七级核心](seven/rtl/riscv7.sv) | 575 | `im_addr` | 32 |

</details>

<a name="stage-2"></a>

## ② 指令存储器采样与返回

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/im-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/im.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/im-compact.gif">
  <img src="docs/animation/media/im.gif" width="100%" alt="六级用下降沿和紧接的上升沿完成取指。七级在两个相邻上升沿分别采样地址和锁存指令。">
</picture>

六级 [IM](rtl/IM.v) 在下降沿读出指令，[IR](rtl/IR.v) 在随后的上升沿锁存。七级 [IM7](seven/sim/riscv.sv) 在 IF1 结束的上升沿接收地址，到 IF2 结束时，返回的指令字与请求时保存的 PC 一起进入 ID。[矢量图](docs/animation/media/im.svg)

<details>
<summary>取指时间预算与 PC 配对</summary>

| 版本 | 采样读地址 | 锁存指令字 | 两边沿间隔 |
|---|---:|---:|---:|
| 六级 | 5750 ns | 5755 ns | 5 ns |
| 七级 | 7231.25 ns | 7243.75 ns | 12.50 ns |

第 576 拍，七级取指端的 `pc` 已经是 `0x2084`，返回的 `im_data` 仍属于 `0x2080`。IF1/IF2 保存的 `f_pc = 0x2080` 和 `f_pred = 0x2084` 随指令进入 ID，供后续执行和预测校验使用。

</details>

<a name="stage-3"></a>

## ③ 将指令字拆分为五个字段

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/decode-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/decode.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/decode-compact.gif">
  <img src="docs/animation/media/decode.gif" width="100%" alt="从指令字中分别选出操作码、功能码、源寄存器号、立即数和目的寄存器号。">
</picture>

六级 [ControlUnit](rtl/ControlUnit.v) 与七级 [decode7](seven/rtl/decode.sv) 由操作码和功能码识别出 LW。译码结果指定从 `x29` 读取基址，将偏移量 4 加到基址上，再把读出的字写入 `x28`。[矢量图](docs/animation/media/decode.svg)

<details>
<summary>0x004EAE03 的字段与数据相关判定</summary>

| 位段 | 字段 | 二进制值 | 用途 |
|---|---|---|---|
| 31 至 20 | `imm[11:0]` | `000000000100` | 有符号字节偏移量 +4 |
| 19 至 15 | `rs1` | `11101` | 源寄存器 x29 |
| 14 至 12 | `funct3` | `010` | 32 位字 |
| 11 至 7 | `rd` | `11100` | 目的寄存器 x28 |
| 6 至 0 | `opcode` | `0000011` | 加载类指令 |

I 型指令的第 24 至 20 位属于立即数。七级译码器给出 `use_a = 1`、`use_b = 0`，相关检测电路只检查实际使用的源寄存器。

</details>

<a name="stage-4"></a>

## ④ 读出基址并扩展立即数

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/rf-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/rf.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/rf-compact.gif">
  <img src="docs/animation/media/rf.gif" width="100%" alt="两路组合电路并行工作，寄存器堆读出 76，符号扩展电路产生 4，随后同时锁存。">
</picture>

`0x2064` 处的 `addi x29, x0, 76` 设置了基址。LW 进入 ID 后，寄存器堆读出 `0x0000004C`。同时，立即数扩展电路将 12 位偏移量扩展成 `0x00000004`。两个操作数在同一上升沿进入 ID/EX。[矢量图](docs/animation/media/rf.svg)

<details>
<summary>读端口、立即数与 ID/EX 寄存器</summary>

| 版本 | 基址通路 | 偏移量通路 | 锁存沿 |
|---|---|---|---:|
| [六级 RF](rtl/RF.v) | `true_RD1 → RD1_r` | `Imm32 → Imm32_EX` | 5765 ns |
| [七级 regfile7](seven/rtl/regfile.sv) | `rf_a → x_a` | `imm → x_imm` | 7256.25 ns |

目的寄存器号 28 与加载控制信号也在这个边沿进入 EX。此后即使译码级已经接收下一条指令，执行级仍使用本条 LW 的操作数。

</details>

<a name="stage-5"></a>

## ⑤ 计算地址与检测加载相关

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/alu-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/alu.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/alu-compact.gif">
  <img src="docs/animation/media/alu.gif" width="100%" alt="加法器算出 80。同一拍的 BEQ 需要读取 x28，译码级保持一拍，LW 继续进入 MEM1。">
</picture>

六级第 574 拍、七级第 578 拍，EX 计算出字节地址 `76 + 4 = 80`。此时 ID 已经识别出 `beq x27, x28, +16`。BEQ 要比较的是存储器返回值，而 EX 当前只能提供地址，所以控制器让 BEQ 在 ID 多停留一拍。[六级 ALU](rtl/ALU.v) · [七级执行单元](seven/rtl/execute.sv) · [矢量图](docs/animation/media/alu.svg)

<details>
<summary>停顿时哪些寄存器保持，哪一级仍然前进</summary>

六级的 `load_use_stall` 置位，`actual_PCWrite` 与 `actual_IRWrite` 同时清零。七级的 `stall = 1` 使 `im_read = 0`，取指和译码寄存器保持原值。下一拍，七级 `x_valid = 0`，而 `m_valid = 1`，LW 继续发出读请求。两版均只在 EX 插入一个空拍。

[六级控制逻辑](rtl/ControlUnit.v) · [七级逐周期波形](seven/README.md#加载相关时序)

</details>

<a name="stage-6"></a>

## ⑥ 同一地址的写入与读出

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/memory-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/memory.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/memory-compact.gif">
  <img src="docs/animation/media/memory.gif" width="100%" alt="追踪第 20 号存储字。SW 先将 171 写入，LW 随后送出字下标 20，MEM2 读出同一个 171。">
</picture>

在 `0x2068`，程序将 171 写入 `x27`。下一条 `sw x27, 4(x29)` 把它存入地址 `0x50`。LW 访问同一地址，[DM](rtl/DM.v) 和 [DM7](seven/sim/riscv.sv) 取地址的第 11 至 2 位，得到字下标 20。两次访问之间没有其他写操作。[矢量图](docs/animation/media/memory.svg)

<details>
<summary>用读写方向、字下标和采样沿核对两次访问</summary>

| 数据口事件 | 六级 | 七级 |
|---|---|---|
| SW 在上升沿写入 171 | 第 571 拍，5745 ns | 第 574 拍，7218.75 ns |
| LW 在上升沿提交地址 20 | 第 575 拍，5785 ns | 第 579 拍，7281.25 ns |
| 在下降沿观测返回字 | 第 576 拍，5790 ns | 第 580 拍，7287.5 ns |

六级通过 `DMCtrl_MEM` 区分写和读。七级分开驱动 `dm_write` 与 `dm_read`。第 579 拍两者分别为 0 和 1，因此只发出读请求。[波形采样记录](docs/animation/geometry/trace.json)

</details>

<a name="stage-7"></a>

## ⑦ 将读数前递给分支比较器

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/forward-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/forward.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/forward-compact.gif">
  <img src="docs/animation/media/forward.gif" width="100%" alt="读数一路送入写回寄存器，另一路前递到 BEQ 的第二个操作数。两输入相等，目标地址为 0x2094。">
</picture>

MEM2 收到的 171 同时送往 MEM2/WB 寄存器和 EX 的前递选择器。BEQ 此时就能比较两个操作数，无需等待 `x28` 完成写回。条件成立，处理器将取指地址纠正为 `0x2084 + 16 = 0x2094`。[前递路径](seven/figures/load-path.svg) · [矢量图](docs/animation/media/forward.svg)

<details>
<summary>前递选择、比较输入与分支目标</summary>

六级第 576 拍，`forwardB_data = 171`。七级第 580 拍，`sel_b = 0010` 选中 `m2_value`。两版的比较器输入均为 171。分支偏移量以 BEQ 自身的地址 `0x2084` 为基准。更早的 LW 保留写回资格，错误路径中更年轻的指令被冲刷。

[加载与相邻分支波形](seven/figures/load-branch.svg) · [分支恢复过程](#分支误判与恢复)

</details>

<a name="stage-8"></a>

## ⑧ 选择写回数据

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/wb-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/wb.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/wb-compact.gif">
  <img src="docs/animation/media/wb.gif" width="100%" alt="六级在写回级选择 DR_WB，七级在 MEM2 选择读数并存入 w_data。写回端口得到相同的数据和寄存器号。">
</picture>

六级先用 `DR_WB` 保存返回字，再由[写回选择器](rtl/MUX_3to1_LMD.v)选择数据。七级将选择提前到 MEM2，用 `q_load` 从存储器读数与执行结果中选出前者，随后锁存到 `w_data`。两版写回端口的寄存器号均为 28，数据均为 171。[矢量图](docs/animation/media/wb.svg)

<details>
<summary>写回前的三个端口条件</summary>

| 条件 | 六级第 577 拍 | 七级第 581 拍 |
|---|---|---|
| 写使能 | `RFWrite_WB = 1` | `rf.commit = 1` |
| 目的地址 | `WR_WB = 28` | `retire_rd = 28` |
| 写数据 | `WD = 171` | `retire_data = 171` |

七级还给出 `retire_pc = 0x2080`，可据此核对写回对应的动态指令。下一节直接读取写入边沿后的存储位，检查写数据是否到达指定寄存器。

</details>

<a name="stage-9"></a>

## ⑨ 在上升沿写入 x28

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/commit-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/commit.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/commit-compact.gif">
  <img src="docs/animation/media/commit.gif" width="100%" alt="写入前存储单元为未知态。上升沿后逐位读出 x28，位 7、5、3、1、0 为 1，共计 171。">
</picture>

六级在 5805 ns、七级在 7306.25 ns 写入 `x28`。读取写入后的 32 个触发器，第 7、5、3、1、0 位为 1，即 `128 + 32 + 8 + 2 + 1 = 171`。至此，指令字指定的目的寄存器、存储器读数与实际写入结果三者相符。[矢量图](docs/animation/media/commit.svg) · [返回环节索引](#architecture)

<details>
<summary>存储单元初值与寄存器读端口</summary>

动画中的 `X` 来自门级波形，表示首次写入前存储单元的未知状态。七级[寄存器堆](seven/rtl/regfile.sv)另有 `written` 向量。复位后，尚未写入的字在普通读端口返回 0，同拍写回命中时直接返回旁路数据。写入边沿后，`written[28]` 置位，存储单元输出为 `0x000000AB`。

[六级存储位和布线坐标](docs/animation/geometry/routes6.json) · [七级存储位和布线坐标](docs/animation/geometry/routes7.json)

</details>

## 一条 LW 指令的片上走线

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip-compact.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip.png">
  <source media="(max-width: 700px)" type="image/webp" srcset="docs/animation/media/chip-compact.webp">
  <source media="(prefers-reduced-motion: no-preference)" type="image/webp" srcset="docs/animation/media/chip.webp">
  <img src="docs/animation/media/chip.gif" width="100%" alt="六级与七级各自连续执行一条加载指令，显示片上走线、局部金属层和过孔。">
</picture>

[三维版图视频 · 66 秒](docs/animation/media/chip.mp4?raw=true)从第 4 秒开始跟踪六级，从第 33 秒开始跟踪七级。模块图标出当前操作，版图同步显示对应的物理网络。青色表示逻辑 0，金色表示逻辑 1。观察台上的两个核心按同一比例放置，分章影片中的并排特写分别放大到各自的版图边界。[镜头与信号对应表](docs/animation/README.md#片上观测点)

下载仓库后，用浏览器打开 [docs/animation/player.html](docs/animation/player.html)。在片上数据通路中切换六级与七级，可定位到另一版的同一操作。在逐拍对照总图中选择模块，可跳到该模块的分解动画。空格控制播放，左右方向键逐帧查看。

<details>
<summary>展开两版平面布线图，按同一操作核对总线、引脚和寄存器</summary>

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/chip-lw-compact.gif">
  <img src="seven/figures/chip-lw.gif" alt="六级与七级执行同一条 LW 指令时，取指、读寄存器、地址计算、访存和写回所对应的物理走线与总线值">
</picture>

**两幅图按操作对齐。** 青色和黄色分别表示该信号位采样时的逻辑 0 和 1。方块标出接口引脚，圆点标出寄存器单元，图下方按高位到低位排列总线各位。每帧只突出当前观测信号，其他流水级仍可并行工作。

两版均将指令存储器和数据存储器置于核外。图中分别按各自的版图边界缩放，底部尺寸线给出版图边长。[信号与版图的对应方法](synth/illustration/README.md)

**逐步回放**　解压[离线演示包](docs/CPU117-LW.zip)，用浏览器打开 `CPU117-LW.html`。左右方向键切换观测点，空格控制播放。切换六级和七级时，模块图和片上走线保持在同一操作。

</details>

## 工程版本

| 版本 | 源码与顶层 | 工艺与时钟约束 |
|---|---|---|
| [六级](docs/competition.md) | [参赛原件](legacy/riscv_singlefile.v)、[分模块 RTL](rtl/riscv.v)，顶层 `riscv` | TSMC 65 nm LP，DC 综合约束 5.75 ns |
| [七级](seven/README.md) | [处理器核](seven/rtl/riscv7.sv) `riscv7`、[仿真顶层](seven/sim/riscv.sv) `riscv` | SKY130 HD，布线后按 12.50 ns（80 MHz）检查 |

`main` 包含两版源码和对照测试。`competition-6stage` 保留六级参赛版。两版仿真顶层同名，需分别编译。

**设计资料**　[六级参赛报告](docs/design_report.pdf)　[七级接口与验证](seven/README.md)　[七级设计报告（Word）](docs/CPU117-seven-stage.docx)　[LaTeX 源稿](docs/CPU117-seven-stage.tex)　[独立编译包](docs/CPU117-LaTeX.zip)　[OpenROAD 工程视图](docs/eda)

## 流水线架构

### 六级参赛版

![六级数据通路，访存请求与返回由 M1/M2 寄存器分隔](assets/six/pipeline.png)

六级流水线依次为取指、译码、执行、访存请求、访存返回和写回。原报告中的 ME1、ME2 对应图中的 M1、M2。ME1 向 [DM](rtl/DM.v) 提供地址、读写控制和写数据。存储器在上升沿采样请求，ME2 接收读数并保留对应的目的寄存器号。每条 `lw` 仅发起一次读请求。红色虚线表示从 WB 返回寄存器堆的写回通路。

原报告记录了单周期和五级两种前期架构。单周期实现要求一条加载指令在同一周期内完成取指、译码、地址计算、读存储器和写回。五级版将这些操作分级执行，采用数据前递和静态不跳转策略。六级版进一步拆分访存，并引入 8 项分支目标缓存（BTB）和单比特分支历史表（BHT）。

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/lw-6stage-compact.gif">
  <img src="seven/figures/lw-6stage.gif" alt="六级流水线第 572 至 577 拍，逐级显示 LW 的输入、模块运算、输出与下一上升沿锁存的结果">
</picture>

第 572 拍，IM 在下降沿读取第 32 号指令字 `0x004EAE03`。第 576 拍，读数 `RD = 171` 一路前递给 BEQ，另一路由 `DR_WB` 锁存。第 577 拍，写回选择器根据 `WDSel_WB = 01` 选中 `DR_WB`，寄存器堆在随后的上升沿写入 `x28`。[六级信号记录](docs/competition.md#单条加载指令的执行过程)

### 七级同步取指

![七级数据通路，在 PC 和 IM 之间增加 IF1/IF2 边界](seven/figures/pipeline.svg)

| 取指时序 | 六级 | 七级 |
|---|---|---|
| 地址采样 | [IM](rtl/IM.v) 在下降沿采样 | [IM7](seven/sim/riscv.sv) 在上升沿采样 |
| 指令锁存 | [IR](rtl/IR.v) 在紧接的上升沿锁存 | 下一上升沿将返回指令、PC 和预测值送入 ID |
| 存储器读出时间预算 | 半个周期（50% 占空比） | 一个周期 |
| 预测错误后 EX 无有效指令的周期数 | 2 | 1 至 3，取决于目标指令是否已在 IF2 或 IF1 |

七级新增 `IF1/IF2` 寄存器，保存请求时的 PC 和预测结果。访存仍分为请求和返回两级，加载数据的选择提前到 MEM2。WB 至 RF 的写回通路与 [MEM2 至 EX 的前递通路](seven/figures/load-path.svg)分别承担寄存器更新和操作数供应。总图的 [TikZ 源文件](seven/figures/tex/pipeline.tex)可独立编译。

七级版支持 [40 条 RV32I 基础指令](seven/README.md#指令集与源操作数)，包含六级赛题要求的全部 16 条。其中 38 条可以正常提交，ECALL 和 EBREAK 触发精确异常。外接数据 SRAM 需连接四位字节写使能 `dm_wstrb`。异常原因通过 `fault_cause` 输出。[接口与对齐规则](seven/README.md#处理器接口)

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/lw-7stage-compact.gif">
  <img src="seven/figures/lw-7stage.gif" alt="七级流水线第 575 至 581 拍，跟踪同一条 LW 从取指请求、指令返回到 x28 写回的全过程">
</picture>

第 575 拍，IF1 发出字下标 32。第 576 拍，IF2 把返回的指令与 `f_pc = 0x2080` 配对。第 580 拍，`q_load = 1`，MEM2 选择 `dm_rdata` 作为 `m2_value`。第 581 拍，写回端给出 `retire_rd = 28` 和 `retire_data = 171`。[七级信号记录](seven/README.md#单条加载指令的执行过程)

两段模块动画的底栏标注下一上升沿的仿真时刻。六级测试台周期为 10 ns，七级为 12.50 ns。各版均以复位释放后的首个下降沿为第 1 拍。

### 加载结果的前递

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/load-use-compact.gif">
  <img src="seven/figures/load-use.gif" alt="七级流水线第 575 至 583 拍。LW 和 BEQ 相邻执行，BEQ 在 ID 等待一拍，MEM2 将读数 171 前递至 EX">
</picture>

蓝色标记追踪 LW，橙色标记追踪紧随其后的 BEQ。第 578 拍检测到加载依赖，BEQ 在译码级停顿一拍。第 580 拍，EX 通过前递通路取得 171，在 `x28` 写回前完成比较。[逐周期说明与波形](seven/README.md#加载相关时序)

### 分支误判与恢复

循环最后一轮，`0x2060` 处的 BNE 预测跳回 `0x2058`。此时 `x3 = x5 = 192`，分支不成立，正确的下一条指令是 `0x2064` 处的 `addi x29, x0, 76`。

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/recovery-compact.gif">
  <img src="seven/figures/recovery.gif" alt="两版在循环退出时纠正取指地址，六级 EX 空闲两拍，七级 EX 空闲三拍">
</picture>

**同一次误判使六级 EX 空闲两拍、七级 EX 空闲三拍。** 图中以各自检测到误判的周期为 `T`，红线划去错误路径的地址。两版均在 `T+1` 重新取指。蓝色标出的 `0x2064` 分别在 `T+3` 和 `T+4` 到达 EX。六级的 `T` 为第 565 拍，七级为第 567 拍。[七级分支波形与预测表更新](seven/README.md#动态分支预测)

## 综合与物理实现

| 阶段 | 六级参赛版 · TSMC 65 nm LP | 七级重构版 · SKY130 HD |
|---|---|---|
| RTL 仿真与调试 | Synopsys VCS、Verdi | Icarus Verilog、Unicorn 参考模型 |
| 逻辑综合 | Synopsys Design Compiler（DC） | Yosys、ABC |
| 物理设计 | Cadence Innovus（参赛报告所述流程） | OpenROAD 布局布线、KLayout 版图检查 |
| 时序数据来源 | [参赛报告](docs/design_report.pdf)第 5 节的 DC 综合报告 | OpenSTA 布线后静态时序分析 |
| 时钟约束 | 5.75 ns，约 174 MHz | 12.50 ns，80 MHz |
| 结果依据 | [竞赛资料](docs/competition.md)、[综合脚本](synth/dc_synth.tcl) | [实现指标](seven/results/rv32i/metrics.json)、[布线后网表验证](seven/results/rv32i/route.txt) |

当前七级核心在 1.80 V、25 °C 典型角下通过 80 MHz 时序检查。提取布线寄生参数后，最小建立、保持裕量分别为 +0.281485 ns 和 +0.145176 ns。与原七级相比，综合面积增加 4.52%，赛题波形估算的核心平均功耗从 18.053 mW 增至 18.892 mW。两次估算均未计入核外 SRAM。[七级实现与时序报告](seven/README.md#布线后静态时序)

两版的工艺、存储器边界与时序分析阶段不同。评估取指分级本身对频率的影响，需要在相同条件下重新实现两版设计。

### 七级核心的局部布线

以下动画使用[七级 RV32I 版](seven/results/rv32i/metrics.json)的 GDS 和赛题活动下的供电分析结果。左图按实例配对电源与地端电压，右图逐层展开左侧峰值附近的互连。

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/metal-compact.gif">
  <img src="seven/figures/metal.gif" alt="七级核心的静态压降分布，放大峰值位置周围 40 × 24 微米的五层金属互连及过孔">
</picture>

**最大静态压降为 250 µV，最低有效供电为 1.799750 V。** 压降图按 40 × 40 个网格分别取最大值。[两处并列峰值](seven/figures/supply.svg)位于 `(144.90, 360.40) µm` 和 `(441.14, 422.96) µm`。动画放大前者周围 40 µm × 24 µm 的窗口，依次显示五层金属及层间过孔。

KLayout 设计规则检查（DRC）为 0 项违规，版图与网表一致性检查（LVS）的 116 对电路全部匹配。[最差时序路径](docs/eda/final_worst_path.png) · [时钟树](docs/eda/cts_default_clk_layout.png) · [最终布线](docs/eda/final_routing.png)

## 六级模块与信号

以下模块名和波形来自六级参赛版。七级信号定义见[处理器接口](seven/README.md#处理器接口)。

| 模块 | 主要信号 | 功能 |
|---|---|---|
| [PC](rtl/PC.v)、[IM](rtl/IM.v)、[IR](rtl/IR.v) | `actual_PCWrite`、`actual_IRWrite`、`out_ins` | 维护程序计数器，读取并锁存指令 |
| [ControlUnit](rtl/ControlUnit.v) | `ALUOp_EX`、`load_use_stall`、`branch_mispredict_EX` | 译码，控制前递、停顿、预测和冲刷 |
| [RF](rtl/RF.v)、[EXT](rtl/EXT.v) | `RD1`、`RD2`、`Imm32` | 读出源寄存器，扩展 I 型立即数 |
| [ALU](rtl/ALU.v)、[操作数选择器](rtl/MUX_3to1_B.v)、[NPC](rtl/NPC.v) | `ALU_result`、`zero`、`NPC_wire` | 运算、比较、计算访存和控制转移地址 |
| [流水线寄存器](rtl/Flopr.v)、[DM](rtl/DM.v) | `ALU_result_r`、`RD2_MEM`、`DMCtrl_MEM` | 锁存访存地址与写数据，完成同步读写 |
| [写回选择器](rtl/MUX_3to1_LMD.v) | `WDSel_WB`、`WR_WB`、`WD` | 选择运算结果、存储器读数或返回地址 |

<details>
<summary>六级 RTL 总连线图</summary>

![六级 RTL 总连线图](assets/six/rtl.png)

`U_ControlUnit` 生成各级控制信号。访存地址由 `U_ALU` 计算，经 `U_ALUOut` 锁存后送至 `U_DM`。写数据由第二路源操作数前递通路提供。

</details>

<details>
<summary>取指接口及地址映射</summary>

复位入口为 `0x2000`。IM 使用 `PC[11:2]` 作为字下标，每个存储字占 4 字节。指令地址 `0x2080` 对应 `U_IM.memory[32]`。停顿时，控制器同时禁止 PC 更新和 IR 写入。

![PC 输入输出和写使能](assets/six/pc.png)

![IM 的 10 位字地址与 32 位指令输出](assets/six/im.png)

![IR 的输入、写使能和输出](assets/six/ir.png)

</details>

<details>
<summary>译码、寄存器堆与立即数扩展</summary>

`RR1`、`RR2` 来自译码级，写地址 `WR` 来自写回级。I 型指令通过 EXT 扩展立即数，S 型指令将分散的偏移量字段拼接后进行符号扩展。控制单元的完整端口定义见 [ControlUnit.v](rtl/ControlUnit.v)。

![控制单元端口及流水线控制信号](assets/six/control.png)

![RF 的双读口和单写口](assets/six/rf.png)

</details>

<details>
<summary>ALU 输入选择与分支目标地址</summary>

`U_MUX_3to1_B` 的 X、Y、Z 分别接前递后的寄存器值、扩展立即数和存储偏移量。执行 `sw x27, 4(x29)` 时，ALU 将基址 76 与偏移量 4 相加，写数据 171 则经 `RD2_MEM` 送往 DM。执行 `beq` 时，ALU 通过减法判断相等关系，NPC 并行计算目标地址。

![ALU 的 A 端选择器](assets/six/mux-a.png)

![ALU 的 B 端选择器](assets/six/mux-b.png)

![NPC 的跳转目标和顺序地址输出](assets/six/npc.png)

</details>

<details>
<summary>数据存储器接口及连续写入波形</summary>

![DM 的地址、控制和写数据端口](assets/six/dm.png)

![SW 指令的地址和数据通路](assets/six/sw-path.png)

![三次连续写入期间的 DMCtrl_MEM、ALU_result_r 和 RD2_MEM](assets/six/sw.png)

当 `DMCtrl_MEM` 连续三个周期有效时，存储器在三个上升沿分别执行写入。字节地址依次为 4、0、4，写入值依次为 4、12、0。第 1 号字的第一次写入被第三次写入覆盖，因此验证时需要逐次核对访存记录。

</details>

### 写回控制

![六级参赛版的 ALU 运算结果与写回数据](assets/six/writeback.png)

六级波形以十六进制显示数据。执行 `add x11, x2, x1` 时，`ALU_result` 为 `0x14`。经过两级访存后，`WD` 输出相同的值。执行级的 `WR` 与当前写回数据属于不同流水级，检查写入目标时应使用同拍的 `RFWrite_WB`、`WR_WB` 和 `WD`。

<details>
<summary>ADD 与 ORI 的数据通路和写回波形</summary>

![ADD 的寄存器操作数通路](assets/six/add-path.png)

![ADD 的操作数 0xC、0x8 及写回结果 0x14](assets/six/add.png)

`add x11, x2, x1` 的操作数为 12 和 8，写回目标为 `x11`，数据为 20。`ori x23, x0, 123` 的 B 端选取立即数 `0x7B`，写回目标为 `x23`。

![ORI 的立即数通路](assets/six/ori-path.png)

![ORI 的立即数、ALU 输出与写回端口](assets/six/ori.png)

</details>

### 数据前递与加载停顿

![寄存器读数、前递结果和 ALU 操作数的时序关系](assets/six/forwarding.png)

前递逻辑按 MEM1、MEM2、WB 的优先级选择最近一次有效写入。图中 `RD2_r` 尚未确定时，`forwardB_data` 已提供 `0x08`。ALU 的 B 端还受指令类型控制，选用立即数时，`B` 可以与 `forwardB_data` 不同。

| 赛题中的相邻指令 | 数据依赖 | 处理方式 |
|---|---|---|
| `lw x5, -8(x1)` 后接 `sll x5, x2, x4` | 两条指令都写 `x5`，后者只读 `x2`、`x4` | 无停顿，`x5` 依次写入 12、192 |
| `lw x28, 4(x29)` 后接 `beq x27, x28, +16` | BEQ 需要 LW 返回的 `x28` | 停顿一个周期，MEM2 将读数 171 前递给 EX |

![加载相关时的 PC、IR 写使能与 ID_EX_flush](assets/six/stall.png)

`load_use_stall=1` 时，`actual_PCWrite` 和 `actual_IRWrite` 同时为 0，`ID_EX_flush=1`。PC 与 IR 保持上一周期的值，执行级插入一个气泡，加载指令继续进入访存级。

### 分支预测与冲刷

赛题循环入口处 `x2=12`、`x5=192`。每轮执行三条指令。

```asm
loop:
    addi x3, x2, 1
    or   x2, x3, x0
    bne  x3, x5, loop
```

BNE 执行 180 次，前 179 次跳转，最后一次退出循环。预测器按 `PC[4:2]` 选择表项，方向位记录上一次执行结果。首次进入循环和退出循环各误判一次，末条 BEQ 另误判一次。JAL 还触发一次地址纠正，因此条件分支误判数为 3，取指地址纠正次数为 4。

![六级分支误判及 IF/ID、ID/EX 冲刷](assets/six/flush.png)

图中预测跳转、实际顺序执行时，`branch_mispredict_EX`、`IF_ID_flush`、`ID_EX_flush` 同时有效。控制器将 `actual_in_ins` 置为 `0x00000013`，从正确地址重新取指。停顿保留依赖指令，冲刷丢弃错误路径上的指令。

<details>
<summary>冲刷与停顿对照、BNE 和 JAL 的地址选择</summary>

![六级冲刷与停顿控制对照](assets/six/recovery.png)

![BNE 预测与恢复通路](assets/six/bne-path.png)

![循环退出时 correct_pc_EX 恢复为 0x2064](assets/six/bne.png)

循环退出时，`correct_pc_EX=0x2064`。随后 `jal x0, +16` 的目标为 `0x2080`，返回地址为 `0x2074`。写回端选择返回地址，但 `WR_WB=0`，寄存器堆保持 `x0` 为零。

![JAL 的目标地址与返回地址通路](assets/six/jal-path.png)

![JAL 的 NPC、PCA4 和写回端口](assets/six/jal.png)

</details>

## 赛题程序与周期对照

赛题程序共 37 个机器字。循环前执行 22 条指令，循环体执行 180 轮，循环后执行 6 条，共提交 `22 + 180 × 3 + 6 = 568` 条。扣除 181 条条件分支、4 条存储和 1 条写 `x0` 的 JAL，得到 382 次有效寄存器写回。

| 字节地址 | 循环结束后的指令 | 执行结果 |
|---|---|---|
| `0x2064` | `addi x29, x0, 76` | `x29 = 76` |
| `0x2068` | `addi x27, x0, 171` | `x27 = 171` |
| `0x206C` | `sw x27, 4(x29)` | 将 171 写入字节地址 `0x50` |
| `0x2070` | `jal x0, +16` | 跳至 `0x2080`，跳过三个填充字 |
| `0x2080` | `lw x28, 4(x29)` | 从字节地址 `0x50` 读出 171 |
| `0x2084` | `beq x27, x28, +16` | 比较结果相等，跳至 `0x2094` |

两版均以复位释放后的第一个下降沿为第 1 拍，在下降沿采样下一上升沿即将写入的寄存器号和数据。

| 事件 | 六级 | 七级 |
|---|---:|---:|
| 首次有效写回，`x23 = 123` | 第 5 拍 | 第 6 拍 |
| 最后一次有效写回，`x28 = 171` | 第 577 拍 | 第 581 拍 |
| 条件分支误判次数 / 执行次数 | 3 / 181 | 3 / 181 |
| 数据存储器写入次数 | 4 | 4 |

七级版的末次写回比六级晚 4 拍。新增取指级占 1 拍，末次写回前的两次 BNE 和一次 JAL 地址纠正各增加 1 拍。末条 BEQ 的冲刷只影响后续指令，不改变先前 LW 的写回周期。

![七级 RTL 中加载、比较与提交的时序](seven/figures/load-branch.svg)

图中紫色为时钟，绿色为单比特控制信号，蓝色为多位总线。红框标出的第 580 拍，EX 使用 MEM2 前递的 171 完成分支比较。第 581 拍给出 `x28` 的写回值，第 583 拍提交 BEQ。周期判定需要同时检查级间地址和有效位，详见[加载相关的逐周期分析](seven/README.md#加载相关时序)。

## 本地复现与功能验证

在仓库根目录执行以下命令。环境需要 Python 3、Icarus Verilog 及 Yosys。Python 依赖版本见 [requirements.txt](seven/test/requirements.txt)。

> `--vcd` 会写入 `build/contest.vcd`。完整工程归档在同一路径保存布线后门级波形。复现 RTL 时应使用独立工作副本，以保留功耗分析的原始输入。

```sh
set -e
python3 -m pip install -r seven/test/requirements.txt
python3 seven/test/run.py --vcd
yosys -s seven/test/prove.ys
```

[验证脚本](seven/test/run.py) 分别编译六级提交原件和分模块版，随后执行七级 RTL 测试。两套六级源码均使用[赛题程序](sim/test_program.hex)。七级另含数据相关、控制转移、异常及混合指令测试。

| 检查项 | 通过条件 | 结果与依据 |
|---|---|---|
| 赛题写回比对 | 两版各 382 条写回记录，寄存器号和数据与 Unicorn 参考结果逐项相同 | `build/six.hex`、`build/seven.hex`、`build/gold.hex` |
| 七级 RTL 仿真 | 51 组通过，共核对 9,631 次提交、2,373 次数据访存、异常原因和每组程序的最终内存 | [逐组结果](seven/results/rv32i/rtl.txt)、`build/contest.vcd` |
| 译码与执行逻辑 | Yosys 证明 `mismatch = 0`，命令成功退出 | [验证条件](seven/test/isa_contract.sv)、[证明脚本](seven/test/prove.ys) |

RTL 测试通过时，脚本输出 `PASS rtl programs=51 commits=9631 requests=2373`。写回记录每行 10 个十六进制数位，前两位为寄存器号，后八位为写入值。末条记录 `1c000000ab` 表示向 `x28` 写入 171。波形层次为 `tb_seven.board.U_Core`。

[动画生成与数据来源](seven/README.md#生成-readme-动画)　·　[七级处理器接口](seven/README.md#处理器接口)　·　[返回页首](#cpu117-六级与七级-risc-v-处理器)
