# CPU117 六级与七级 RISC-V 处理器

CPU117 是为第十届全国大学生集成电路创新创业大赛“叩持”赛题设计的 32 位单发射顺序处理器。六级参赛版采用两级访存和动态分支预测。七级重构版把取指请求与指令返回分为两级，使指令存储器和数据存储器均可在时钟上升沿采样。

[三维版图视频 · 66 秒](docs/animation/media/chip.mp4?raw=true)　[逐拍对照与分解 · 109 秒](docs/animation/media/execution.mp4?raw=true)　[六级](#六级参赛版)　[七级](#七级同步取指)　[物理实现](#综合与物理实现)　[验证](#本地复现与功能验证)

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip-compact.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/chip.png">
  <source media="(max-width: 700px)" type="image/webp" srcset="docs/animation/media/chip-compact.webp">
  <source media="(prefers-reduced-motion: no-preference)" type="image/webp" srcset="docs/animation/media/chip.webp">
  <img src="docs/animation/media/chip.gif" width="100%" alt="CPU117 三维版图示意。六级和七级分别从 PC 取指，经译码、寄存器读取、地址计算和数据存储器访问，把 171 写回 x28。三个特写显示取指地址、访存地址和返回数据的金属走线及过孔。">
</picture>

**从取指到写回。** 赛题程序在 `0x2080` 执行 `lw x28, 4(x29)`。处理器取出指令字 `0x004EAE03`，从 `x29` 读出基址 76，加上偏移量 4，得到字节地址 `0x50`。该地址对应数据存储器的第 20 号字。先前的 `sw x27, 4(x29)` 已将 171 写入此处，本次加载把它读回并写入 `x28`。

首页动图加速播放。[原速视频](docs/animation/media/chip.mp4?raw=true)从第 4 秒开始跟踪六级，从第 33 秒开始跟踪七级。模块图标出当前操作，版图同步显示对应的物理网络。青色表示逻辑 0，金色表示逻辑 1。[镜头与信号对应表](docs/animation/README.md#片上观测点)

观察台为三维示意。导线、过孔与寄存器位置取自两版核心各自的布线结果。六级参赛工艺为 TSMC 65 nm LP，动画使用 Nangate45 示例库重新实现的核心。七级使用本工程的 SKY130 HD 最终版图。

## 一条 LW 指令的片上走线

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: reduce)" srcset="docs/animation/media/system-compact.svg">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/animation/media/system.svg">
  <source media="(max-width: 700px)" srcset="docs/animation/media/system-compact.gif">
  <img src="docs/animation/media/system.gif" width="100%" alt="按各自取指后的相对拍数对齐六级和七级流水线。相同的加载指令依次经过指令存储器、寄存器堆、ALU、两级访存和写回端口，最后沿虚线返回寄存器堆。">
</picture>

**七级增加的一拍位于取指端。** 两版均以发出取指请求的周期为第 1 拍。第 2 拍，六级已经开始译码，七级仍在 IF2 将指令字与取指时保存的 PC 配对。从译码开始，两版都经过 ID、EX、MEM1、MEM2 和 WB。虚线标出从 WB 返回寄存器堆的写数据通路。

| 环节 | 分解动画 | 本条指令的结果 |
|---|---|---|
| 取指 | [① 字下标](docs/animation/README.md#pc) · [② 采样沿](docs/animation/README.md#im) | `PC[11:2] = 32`，取出 `0x004EAE03` |
| 译码与执行 | [③ 指令字段](docs/animation/README.md#decode) · [④ 读寄存器](docs/animation/README.md#rf) · [⑤ 地址计算](docs/animation/README.md#alu) | `rs1 = 29`，`rd = 28`，`76 + 4 = 80` |
| 访存与前递 | [⑥ 先写后读](docs/animation/README.md#memory) · [⑦ 分支比较](docs/animation/README.md#forward) | 读出 171，前递给紧随其后的 BEQ |
| 写回 | [⑧ 选择数据](docs/animation/README.md#wb) · [⑨ 更新寄存器](docs/animation/README.md#commit) | 六级第 577 拍、七级第 581 拍结束时均写入 `x28 = 0x000000AB` |

下载仓库后，用浏览器打开 [docs/animation/player.html](docs/animation/player.html)。播放片上数据通路时，切换六级与七级可定位到另一版的同一操作。在逐拍对照总图中选择模块，可跳到该模块的分解动画。空格控制播放，左右方向键逐帧查看。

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

**设计资料**　[六级参赛报告](docs/design_report.pdf)　[七级接口与验证](seven/README.md)　[七级报告（Word）](docs/CPU117-seven-stage.docx)　[LaTeX 源稿](docs/CPU117-seven-stage.tex)　[独立编译包](docs/CPU117-LaTeX.zip)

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
| 预测错误后 EX 无有效指令的周期数 | 2 | 3 |

七级新增 `IF1/IF2` 寄存器，保存请求时的 PC 和预测结果。访存仍分为请求和返回两级，加载数据的选择提前到 MEM2。WB 至 RF 的写回通路与 [MEM2 至 EX 的前递通路](seven/figures/load-path.svg)分别承担寄存器更新和操作数供应。总图的 [TikZ 源文件](seven/figures/tex/pipeline.tex)可独立编译。

七级版在赛题要求的 16 条指令基础上增加 XORI、SLLI、SRLI 和 SRAI，共支持 [20 条 RV32I 指令](seven/README.md#指令集与源操作数)。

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
| 结果依据 | [竞赛资料](docs/competition.md)、[综合脚本](synth/dc_synth.tcl) | [实现指标](seven/results/metrics.json)、[布线后网表验证](seven/results/route.txt) |

两版的工艺、存储器边界与时序分析阶段不同。评估取指分级本身对频率的影响，需要在相同条件下重新实现两版设计。

### 七级核心的局部布线

<picture>
  <source media="(max-width: 700px)" srcset="seven/figures/metal-compact.gif">
  <img src="seven/figures/metal.gif" alt="七级核心的静态压降分布，放大峰值位置周围 40 × 24 微米的五层金属互连及过孔">
</picture>

**最大静态压降为 333 µV，最低有效供电为 1.799667 V。** 压降图按 40 × 40 个网格分别取最大值。白框对应放大的 40 µm × 24 µm 窗口，中心十字标出峰值单元两供电端口的中点 `(247.48, 254.32) µm`。局部布线图逐层显示最终 GDS 中的五层金属及层间过孔，压降分布保持不变。

七级核心在 1.80 V、25 °C 典型工艺角下，提取互连寄生参数后的最小建立裕量为 +1.49543 ns，最小保持裕量为 +0.212162 ns。设计规则检查（DRC）为 0 项违规，版图与网表一致性检查（LVS）的 115 对电路全部匹配。[建立路径](seven/README.md#布线后静态时序) · [单元布局](seven/README.md#版图与一致性检查) · [功耗与静态压降](seven/README.md#功耗与静态压降)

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
| 七级 RTL 仿真 | 23 组通过，共核对 5,057 次指令提交、1,053 次数据访存和每组程序的最终内存 | [逐组结果](seven/results/rtl.txt)、`build/contest.vcd` |
| 译码与执行逻辑 | Yosys 证明 `mismatch = 0`，命令成功退出 | [验证条件](seven/test/isa_contract.sv)、[证明脚本](seven/test/prove.ys) |

RTL 测试通过时，脚本输出 `PASS rtl programs=23 commits=5057 requests=1053`。写回记录每行 10 个十六进制数位，前两位为寄存器号，后八位为写入值。末条记录 `1c000000ab` 表示向 `x28` 写入 171。波形层次为 `tb_seven.board.U_Core`。

[动画生成与数据来源](seven/README.md#生成-readme-动画)　·　[七级处理器接口](seven/README.md#处理器接口)　·　[返回页首](#cpu117-六级与七级-risc-v-处理器)
