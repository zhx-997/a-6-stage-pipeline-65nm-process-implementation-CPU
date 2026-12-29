# CPU117 七级处理器设计与验证

CPU117 七级版采用 32 位定长指令、单发射和顺序提交，支持 20 条 RV32I 指令。取指和数据访存各分为请求、返回两级。两组存储器接口均在时钟上升沿采样请求，读延迟固定为一个周期。

[处理器核](rtl/riscv7.sv)　[仿真顶层](sim/riscv.sv)　[技术文档（Word）](../docs/CPU117-seven-stage.docx)　[LaTeX 源稿](../docs/CPU117-seven-stage.tex)　[独立编译包](../docs/CPU117-LaTeX.zip)　[六级与七级对照](../README.md)

**动画与数据**　[单条 LW](#单条加载指令的执行过程) · [片上走线](../README.md#一条-lw-指令的片上走线) · [加载前递](#加载相关时序) · [分支恢复](#两版分支恢复时序) · [局部布线](#峰值单元的局部布线) · [离线回放](../docs/CPU117-LW.zip) · [生成动画](#生成-readme-动画)

## 1. 总体架构

![七级流水线数据通路与六组级间寄存器](figures/pipeline.svg)

图中六个窄矩形标出级间寄存器。M1、M2 对应 MEM1、MEM2，红色虚线表示 WB 至寄存器堆 RF 的写回通路。IM 和 DM 是核外同步存储器，图中包含两者以标明请求和返回的时序关系。

| 流水级 | PC 与有效信号 | 主要操作 |
|---|---|---|
| IF1 取指请求 | `pc`、`im_read` | 提交取指地址，查询分支预测表，选择下一地址 |
| IF2 取指返回 | `f_pc`、`f_valid` | 将返回指令与请求时的 PC、预测地址配对 |
| ID 译码 | `d_pc`、`d_valid` | 生成立即数，读寄存器，检测数据相关并预选前递源 |
| EX 执行 | `x_pc`、`x_valid` | 选择操作数，执行运算、地址计算、分支判定和异常检测 |
| MEM1 访存请求 | `m_pc`、`m_valid` | 驱动数据口地址、写数据和读写使能 |
| MEM2 访存返回 | `q_pc`、`q_valid` | 在存储器读数和执行结果之间选择 `m2_value` |
| WB 写回 | `retire_pc`、`retire_valid` | 按程序顺序提交，对非零目的寄存器执行写入 |

### 单条加载指令的执行过程

[三维版图视频](../docs/animation/media/chip.mp4?raw=true)从第 33 秒开始跟踪七级核心。第 49 秒和第 55 秒分别放大读地址 `dm_addr[4]` 与返回数据 `dm_rdata[7]` 的局部互连。两处坐标取自 SKY130 HD 最终版图。[片上观测点](../docs/animation/README.md#片上观测点) · [取指采样沿](../docs/animation/README.md#im) · [读数前递](../docs/animation/README.md#forward)

<picture>
  <source media="(max-width: 700px)" srcset="figures/lw-7stage-compact.gif">
  <img src="figures/lw-7stage.gif" alt="七级 LW 从第 575 拍 IF1 发出请求到第 581 拍 WB 提交，逐级显示输入、控制信号、输出和锁存时刻">
</picture>

以下信号均属于赛题地址 `0x2080` 的 `lw x28, 4(x29)`。周期号对应测试台的下降沿采样点，最右列给出下一上升沿的仿真时刻。图中连线上的移动标记表示信号传递方向。

| 周期 | 流水级 | 本级输入与操作 | 上升沿交接 |
|---:|---|---|---|
| 575 | IF1 | `im_addr = 32`，`im_read = 1`，预测顺序执行至 `0x2084` | 7231.25 ns，IM7 采样地址，保存 PC 和预测值 |
| 576 | IF2 | `im_data = 0x004EAE03`，`f_pc = 0x2080` | 7243.75 ns，指令和地址进入 ID |
| 577 | ID | `decode7` 给出 `rd = 28`、`imm = 4`，`regfile7` 读出 76 | 7256.25 ns，锁存 `x_a`、`x_imm` 和 `x_rd` |
| 578 | EX | `execute7` 计算字节地址 80，`stall = 1` | 7268.75 ns，LW 进入 MEM1，后续 BEQ 保留在 ID |
| 579 | MEM1 | `dm_addr = 20`，`dm_read = 1`，`dm_write = 0` | 7281.25 ns，DM7 采样读请求 |
| 580 | MEM2 | `q_load = 1`，`m2_value = 171`，通过 `sel_b = 0010` 前递给 BEQ | 7293.75 ns，`w_data` 锁存 171 |
| 581 | WB | `retire_valid = 1`，`retire_rd = 28`，`retire_data = 171` | 7306.25 ns，寄存器堆写入 `x28` |

[六级参赛版](../docs/competition.md#单条加载指令的执行过程)在 WB 通过 `WDSel_WB` 选择加载数据。七级在 MEM2 已完成选择，因此读数据可以同时送往 EX 比较器和写回寄存器。

### 处理器接口

综合顶层 [`riscv7`](rtl/riscv7.sv) 提供 15 个端口。下表中的方向均相对于处理器核。赛题仿真顶层 [`riscv(clk, rst)`](sim/riscv.sv) 在内部连接 `IM7` 和 `DM7`，测试台通过 `U_IM.memory` 和 `U_DM.memory` 初始化指令和数据。

| 端口 | 方向 | 位宽 | 接口约定 |
|---|---|---:|---|
| `clk` | 输入 | 1 | 状态寄存器在上升沿更新 |
| `rst` | 输入 | 1 | 高电平同步复位，复位入口为 `0x2000` |
| `im_read` | 输出 | 1 | 为 1 时，指令存储器在上升沿采样地址 |
| `im_addr` | 输出 | 10 | 指令字下标，取 `pc[11:2]` |
| `im_data` | 输入 | 32 | 同步返回的指令字，与 `f_pc` 配对 |
| `dm_read` | 输出 | 1 | 整字加载请求，与 `dm_write` 互斥 |
| `dm_write` | 输出 | 1 | 为 1 时，数据存储器在上升沿写入一个字 |
| `dm_addr` | 输出 | 10 | 数据字下标，取有效字节地址的第 11 至第 2 位 |
| `dm_wdata` | 输出 | 32 | 与写请求在同一上升沿采样 |
| `dm_rdata` | 输入 | 32 | MEM2 接收的同步读数 |
| `retire_valid` | 输出 | 1 | WB 有效提交，包含分支和存储指令 |
| `retire_pc` | 输出 | 32 | 正常提交时为指令 PC，停机时保持出错指令的 PC |
| `retire_rd` | 输出 | 5 | 目的寄存器号，提交时无寄存器写入则为 0 |
| `retire_data` | 输出 | 32 | 写回值，有效提交且 `retire_rd=0` 时为 0 |
| `fault` | 输出 | 1 | 异常到达提交端后置 1，保持至复位 |

两块存储器各有 1,024 个 32 位字，容量各为 4 KiB。高位地址不参与索引，间隔 4 KiB 的同偏移地址映射到同一存储字。读使能有效时，存储器在上升沿采样地址，返回数据必须在下一上升沿前稳定。无新读请求时保持原读数，保证前端停顿期间不会丢失指令。接口没有等待应答信号，接入可变延迟存储器需要增加应答与流水线停顿控制。

### 取指地址与返回指令配对

IF1 发出取指请求时，将当前 PC 和预测地址保存到 `f_pc`、`f_pred`。下一上升沿，`im_data`、`f_pc` 和 `f_pred` 分别进入 `insn`、`d_pc` 和 `d_pred`。执行级将随指令传递的 `x_pred` 与实际下一地址比较。

![取指开始后的六个周期](figures/fetch.svg)

第 1 拍，取指端已更新至 `0x2004`，返回的首条指令 `0x07B06B93` 仍对应 `f_pc=0x2000`。第 2 拍，`d_pc=0x2000`、`f_pc=0x2004`、`pc=0x2008`，分别对应译码、取指返回和取指请求。首条指令 `ori x23, x0, 123` 在第 6 拍提交。

**波形采样约定**　波形来自 Icarus Verilog 的 VCD 记录。以最后一次解除复位后的首个下降沿为第 1 拍，每列为 12.50 ns，列中点为采样时刻。紫色表示时钟，绿色表示其他单比特信号，蓝色表示多位总线，红色虚线框标出关键周期。短横线表示该拍按使能条件忽略的值。PC 和指令字按十六进制显示，前递选择信号按二进制显示，寄存器号、字下标和运算数据按十进制显示。

## 2. 译码与执行

### 指令集与源操作数

[`decode7`](rtl/decode.sv) 根据操作码和功能字段判定指令合法性，并生成立即数、目的寄存器号及控制信号。赛题规定的 16 条指令和七级版增加的 4 条立即数指令如下。

| 类型 | 指令 | 源操作数 |
|---|---|---|
| 寄存器运算 | ADD、SUB、AND、OR、XOR、SLL、SRL、SRA | `rs1`、`rs2`，移位量取第二操作数的低 5 位 |
| 立即数运算 | ADDI、ORI | `rs1` 和符号扩展后的立即数 |
| 扩展立即数运算 | XORI、SLLI、SRLI、SRAI | `rs1` 和立即数或 5 位移位量 |
| 整字访存 | LW、SW | 基址 `rs1` 和偏移量，SW 另读 `rs2` 作为写数据 |
| 条件分支 | BEQ、BNE | 比较 `rs1` 与 `rs2`，按当前 PC 和偏移量计算目标 |
| 跳转并链接 | JAL、JALR | JAL 使用 PC，JALR 使用 `rs1` 作为基址 |

### 加载相关判定

ID 和 EX 均有效、EX 正在加载且目的寄存器非零时，控制器只比较 ID 指令实际读取的源寄存器。满足以下任一条件即置位 `stall`。

- `use_a=1` 且 `rs1=x_rd`。
- `use_b=1` 且 `rs2=x_rd`。

![immediate 测试中立即数字段与加载目的寄存器号相同](figures/immediate.svg)

在 [`immediate` 测试](test/vectors.py)中，`lw x7, 0(x0)` 后接 `addi x4, x0, 7`。第 3 拍，`insn[24:20]` 与 `x_rd` 同为 7，但该字段属于立即数，`use_b=0`。第 5 拍的移位量 5 也满足这一条件。测试台要求整组程序的停顿次数为零。

### 寄存器堆与前递优先级

[`regfile7`](rtl/regfile.sv) 有两个组合读口和一个同步写口。复位清除 31 个写入标记，未写过的寄存器读零，`x0` 始终为零。WB 写入的非零寄存器与 ID 读地址相同时，读口旁路当前写回值。

[`bypass`](rtl/riscv7.sv) 在 ID 预选最近的有效写入，EX 按 `sel_a` 和 `sel_b` 选择操作数。相同源寄存器命中多级时，优先级依次为 MEM1、MEM2、WB，均未命中时使用 ID 锁存值。

| 选择信号（二进制） | EX 数据来源 |
|---|---|
| `0000` | 常数零，对应 `x0` |
| `0001` | MEM1 的 `m_result` |
| `0010` | MEM2 的 `m2_value`，可直接使用访存返回值 |
| `0100` | WB 的 `w_data` |
| `1000` | ID 锁存的 `x_a` 或 `x_b` |

```asm
addi x2, x0, -1
addi x2, x2, -1
addi x2, x2, -1
sw   x2, 12(x0)
```

![bypass 测试中连续三次写 x2 时的前递选择](figures/bypass.svg)

在 `bypass` 测试的第 6 拍，三路候选值依次为 −3、−2、−1。`sel_b=0001` 选中 MEM1 的 −3，由 `m_data` 锁存。第 7 拍，数据口向字节地址 12 写入 `0xFFFFFFFD`。偏移量 12 参与地址计算，前递值作为存储数据。

### 算术逻辑与地址计算

[`execute7`](rtl/execute.sv) 执行加减、逻辑、移位、地址计算和分支比较。SRL 以零填充高位，SRA 以符号位填充。以 `0xFFFFFFFD` 右移一位为例，结果分别为 `0x7FFFFFFE` 和 `0xFFFFFFFE`。

直接跳转与条件分支的目标在 ID 由指令 PC 加偏移量得到。JALR 在 EX 计算 `(rs1 + imm) & ~1`。JAL 与 JALR 的链接地址均为该指令的 `PC + 4`。

![赛题加法指令的运算结果与提交时刻](figures/add.svg)

第 8 拍，`x_pc=0x2014` 对应 `add x11, x2, x1`，操作数为 12 和 8，结果为 20。同拍的 `retire_pc=0x2008` 属于更早的指令。第 11 拍，`retire_pc=0x2014`、`retire_rd=11`、`retire_data=20`，加法指令完成提交。

## 3. 访存与流水线控制

### 加载相关时序

赛题末尾的 `lw x28, 4(x29)` 与 `beq x27, x28, +16` 存在相邻加载依赖。LW 的有效字节地址为 `76 + 4 = 80`，对应字下标 20。BEQ 需要该地址返回的数值 171。

<picture>
  <source media="(max-width: 700px)" srcset="figures/load-use-compact.gif">
  <img src="figures/load-use.gif" alt="七级指令流与周期表。第 578 和 579 拍 BEQ 均在 ID，第 580 拍使用 MEM2 返回的 171">
</picture>

蓝色标记追踪 `0x2080` 的 LW，橙色标记追踪 `0x2084` 的 BEQ。图下方标出当前周期。IF1 只显示有效请求，其他级只显示有效指令。红线划去即将被冲刷的地址。第 581、582 拍 BEQ 依次通过 MEM1、MEM2，期间不发起数据存储器访问。

![MEM2 返回数据分别送到写回寄存器和 EX 的比较端口](figures/load-path.svg)

加载指令进入 MEM2 时，`m2_value` 直接选择 `dm_rdata`。实线路径经 M2/WB 寄存器进入写回级，红色虚线路径在同一周期把返回值送至 EX 的 `b` 端。两条路径相差一个时钟沿。

![第 578 至 583 拍的停顿、前递和提交波形](figures/load-branch.svg)

| 周期 | LW | BEQ | 关键状态 |
|---:|---|---|---|
| 578 | EX | ID | 计算字节地址 80，`stall=1` |
| 579 | MEM1 | ID | `dm_read=1`、`dm_addr=20`，EX 插入气泡 |
| 580 | MEM2 | EX | `a=b=171`，`redirect=1`，目标为 `0x2094` |
| 581 | WB | MEM1 | `retire_valid=1`，向 `x28` 写回 171 |
| 582 | 已提交 | MEM2 | 气泡到达 WB，`retire_valid=0` |
| 583 | 已提交 | WB | `retire_pc=0x2084`、`retire_valid=1`、`retire_rd=0` |

第 579 和 580 拍的 `x_pc` 均为 `0x2084`。第 579 拍 `x_valid=0`，执行级地址不参与指令计数。BEQ 仅在第 580 拍执行一次。该程序最后一次寄存器写回在第 581 拍，最后一次指令提交在第 583 拍。

### 动态分支预测

[`predictor7`](rtl/predictor.sv) 使用 8 项直接映射表。`PC[4:2]` 选择表项，`PC[31:5]` 与 27 位标签比较。标签匹配且方向位为 1 时，将保存的 30 位目标补两个低位零作为下一地址，否则顺序取 `PC + 4`。复位清除全部方向位，EX 在有效控制转移指令无异常时更新表项。

![循环退出时的预测地址、实际地址和表项更新](figures/prediction.svg)

地址 `0x2060` 的 BNE 使用第 0 项。最后一轮循环中，`x3=x5=192`，实际下一地址为 `0x2064`，与表中记录的 `0x2058` 不同。

![第 567 拍退出循环，第 571 拍正确路径进入 EX](figures/exit.svg)

第 567 拍触发纠正，第 568 拍从 `0x2064` 重新取指。第 568 至 570 拍 `x_valid` 连续为 0，第 571 拍正确路径进入 EX。

| 赛题周期 | EX 指令 | 预测地址 `x_pred` | 实际地址 `actual` |
|---:|---|---|---|
| 27 | BNE 首次进入循环 | `0x2064` | `0x2058` |
| 567 | BNE 退出循环 | `0x2058` | `0x2064` |
| 574 | JAL 跨过三个填充字 | `0x2074` | `0x2080` |
| 580 | BEQ 比较加载结果 | `0x2088` | `0x2094` |

### 两版分支恢复时序

<picture>
  <source media="(max-width: 700px)" srcset="figures/recovery-compact.gif">
  <img src="figures/recovery.gif" alt="以 EX 检测出误判的周期 T 为基准，目标指令在六级的 T+3 和七级的 T+4 进入 EX">
</picture>

两版均将循环退出时的 BNE 误判为跳转。以 EX 纠正地址的周期为 `T`，下一拍从 `0x2064` 重新取指。六级在第 565 拍检测到误判，第 568 拍恢复执行。七级在第 567 拍检测到误判，第 571 拍恢复执行。新增的 IF2 将 EX 的空闲区间从两拍延长至三拍。

六级冲刷时清零级间 PC，并向 IR 写入 `0x00000013`。七级清除有效位，数据寄存器仍可能保留旧值。图中按各自的控制信号判定空闲，横向对齐的是相对周期。

### 停顿、冲刷与异常优先级

| 条件 | 取指与译码 | 访存与提交 |
|---|---|---|
| 加载相关 | 保持 PC、IF2 和 ID，下一周期令 EX 无效 | 较早指令继续执行 |
| 地址纠正 | 取消当前取指，PC 改为 `actual`，清除 `f_valid`、`d_valid`、`x_valid` | 控制转移指令和较早指令继续执行 |
| 非法编码、非对齐访存或跳往非字对齐目标 | 停止取指，清除后续指令，禁止出错指令进入有效访存状态 | 较早指令排空，异常到达 WB 后保持 `fault=1` |

复位优先级最高。正常运行期间，异常优先于地址纠正，二者均优先于加载停顿。处理器比较完整的下一地址，因此可同时检测方向错误和目标地址错误。

![第 574 拍跳转纠正与较早存储请求同时有效](figures/jump.svg)

第 574 拍，`0x2070` 的 JAL 使 `redirect=1`，同时 `0x206C` 的 SW 在 MEM1 保持 `dm_write=1`，向第 20 号字写入 171。冲刷保留该次写入。

![retarget 测试中间接跳转目标改变](figures/retarget.svg)

`retarget` 测试两次执行 `0x200C` 的 JALR。首次目标为 `0x2018`，第二次目标为 `0x2028`。两次均跳转，但第 15 拍预测地址与实际地址不同，第 16 拍从新地址取指。

## 4. 功能验证与判定条件

### RTL 仿真与组合逻辑证明

在仓库根目录执行。需要 Python 3、Icarus Verilog 和 Yosys。使用完整工程归档时，应在独立副本中执行，避免覆盖 `build/contest.vcd` 中已有的门级波形。

```sh
set -e
python3 -m pip install -r seven/test/requirements.txt
python3 seven/test/run.py --vcd
yosys -s seven/test/prove.ys
```

[`run.py`](test/run.py) 先验证六级原件及分模块版，再运行下列七级测试。[`vectors.py`](test/vectors.py) 使用 riscv-model 编码指令，由 Unicorn 生成参考提交序列和数据访存记录。[`tb_seven`](test/tb_seven.sv) 逐条比较 PC、目的寄存器号和写回值，逐次比较访存方向、地址与数据，最后核对全部 1,024 个数据字。

| 测试类别 | 组数 | 主要检查项 |
|---|---:|---|
| 赛题程序 | 1 | 568 次提交、6 次访存、382 次写回、1 次加载停顿、4 次地址纠正 |
| 定向程序 | 6 | 立即数字段、前递优先级、复位取消写入、链接地址、预测表冲突、间接跳转 |
| 错误输入 | 8 | 保留编码、非法移位、非对齐读写和控制转移、未定义指令 |
| 混合程序 | 8 | 种子 117000 至 117007，覆盖算术、逻辑、移位、访存及分支 |

![赛题三次连续存储及两次连续写入 x5](figures/stores.svg)

第 21 和 23 拍分别向字下标 1 写入 4 和 0。第 26 和 27 拍分别向 `x5` 写入 12 和 192。两处后写都会覆盖前写，逐次比较可以检出仅核对最终状态时遗漏的错误。

![末条分支提交、停止取指与异常到达 WB](figures/drain.svg)

赛题在 `0x2094` 放置非法指令作为结束标记。第 584 拍 EX 置位 `trap` 并停止取指，第 587 拍 `fault=1`、`retire_pc=0x2094`、`retire_valid=0`。测试台再检查四个周期，要求故障状态和出错地址保持稳定，期间不发生取指、数据访问或提交。

[`prove.ys`](test/prove.ys) 对译码器和执行单元进行组合逻辑验证。[`isa_contract.sv`](test/isa_contract.sv) 独立定义指令掩码和预期结果。Yosys 对任意指令字、两个操作数和字对齐 PC 检查合法性、源操作数使用条件、目的寄存器、运算结果、分支方向、实际跳转目标及对齐判定。

### 各阶段结果

| 验证对象 | 通过组数 | 指令提交 | 数据访存 | 验证条件 |
|---|---:|---:|---:|---|
| [RTL](results/rtl.txt) | 23/23 | 5,057 | 1,053 | 上升沿同步存储器 |
| [综合网表](results/synth.txt) | 23/23 | 5,057 | 1,053 | 零延迟标准单元模型 |
| [布线后网表](results/route.txt) | 23/23 | 5,057 | 1,053 | 零延迟标准单元模型 |

表中各阶段复用同一组输入，次数按阶段独立统计。门级仿真检查逻辑和周期行为。建立、保持时间由布线后静态时序分析核对。

## 5. 逻辑综合与物理实现

### 工艺和时序约束

Yosys 和 ABC 将 [五个 RTL 文件](rtl) 映射为 7,082 个标准单元，综合面积为 101,887.72 µm²。物理实现采用 SKY130HD 标准单元库，典型工艺角为 1.80 V、25 °C。面积和功耗范围仅包含 `riscv7` 核心。

| [约束项](flow/core.sdc) | 取值 |
|---|---|
| 时钟周期 | 12.50 ns（80 MHz） |
| 时钟不确定度 | 建立 0.25 ns，保持 0.05 ns |
| 输入延迟 | 最大 2.00 ns，最小 0.30 ns，含同步复位 |
| 输出延迟 | 最大 1.00 ns，最小 −0.05 ns |
| 输入转换时间、输出负载 | 0.12 ns、0.02 pF |

### 布线后静态时序

| 路径 | 起点 | 终点 | 最小裕量 |
|---|---|---|---:|
| 建立，全路径 | `dm_rdata[28]` | `im_read` | +1.49543 ns |
| 建立，寄存器间 | `q_load` | `d_pc[27]` | +3.26687 ns |
| 保持，全路径 | `m_pc[8]` | `q_pc[8]` | +0.212162 ns |

![最差建立路径的输入延迟、内部延迟、输出预算及裕量](figures/timing.svg)

MEM2 的读数据可直接前递至 EX，执行级判定控制转移后影响取指使能，形成从数据口到指令口的组合路径。图中橙色段为输入延迟、输出延迟与建立不确定度，蓝色段为核内路径延迟，绿色段为建立裕量。

`load.rpt` 中的要求到达时间为 `12.50 − 0.25 − 1.00 = 11.25 ns`。实际到达时间为 9.75457 ns，已包含输入延迟 2.00 ns，建立裕量为 `11.25 − 9.75457 = 1.49543 ns`。接入实际 SRAM 宏时需依据宏时序重新核对接口预算。

### 版图与一致性检查

![按最终 GDS 的单元放置位置与方向绘制的布局](figures/placement.svg)

GDS 共含 32,949 个标准单元实例，其中填充单元 22,038 个。图中按实际位置绘出其余 10,911 个实例，省略金属走线和过孔。蓝色表示时序单元，橙色表示组合逻辑与缓冲器，绿色表示接触单元与天线保护单元。按放置边界统计的非填充面积为 115,445.7 µm²，与 OpenROAD 的整数报告一致。

| [物理实现指标](results/metrics.json) | 结果 |
|---|---:|
| 版图尺寸 | 506.695 µm × 506.695 µm |
| 非填充单元面积、核心区利用率 | 115,446 µm²、45.75% |
| 时序单元 | 2,178 个 |
| 详细布线总长度、过孔数 | 384,594 µm、65,176 个 |
| 建立、保持总负裕量 | 均为 0 ns |
| 详细布线违规、天线违规、[KLayout DRC 违规](results/6_drc.lyrdb) | 均为 0 项 |
| 版图与网表一致性检查（LVS） | 115 对电路全部匹配 |

Kepler Formal 分别比较时序修复前后的网表、综合网表与布线后网表，两次逻辑等价检查均通过。重新读取寄生参数时，285 个未标注输出与 OpenDB 中无负载的输出逐项对应。

### 功耗与静态压降

OpenSTA 使用布线后网表执行赛题程序产生的 7.425 µs 零延迟波形，覆盖复位、正常运行和流水线排空。29,165 个引脚获得活动标注，另有 2 个未标注。估计值未计入外部存储器及实际门延迟产生的毛刺。

| [功耗分项](results/power.json) | 平均功耗 |
|---|---:|
| 时序单元 | 8.078 mW |
| 组合逻辑 | 3.159 mW |
| 时钟网络 | 6.815 mW |
| 核心合计，按未舍入数据计算 | 18.053 mW |

![按实例配对供电端与地端电压得到的静态压降分布](figures/supply.svg)

每个实例的压降为 `1.80 V − (VDD − VSS)`，两个电压按实例名配对。图中 40 × 40 个网格分别取各区域内的最大压降，色标从深紫到亮黄，对应 0–360 µV。红圈处的最大静态压降为 333 µV，最低有效供电为 1.799667 V。中位数 29 µV 和第 95 百分位 84 µV 均按全部单元统计。

### 峰值单元的局部布线

<picture>
  <source media="(max-width: 700px)" srcset="figures/metal-compact.gif">
  <img src="figures/metal.gif" alt="静态压降峰值周围的 40 × 24 微米区域，依次隐藏并恢复五层金属和相邻层间的过孔">
</picture>

供电分析中，最低有效供电单元的 VDD、VSS 端口坐标中点为 `(247.48, 254.32) µm`。局部布线图以该点为中心，从 `6_final.gds` 截取宽 40 µm、高 24 µm 的区域。两图均以版图左下角为坐标原点，横轴向右、纵轴向上。

局部布线图上方标出当前显示的金属层范围，白色方块为可见金属层之间的过孔。切换可见层时，压降图保持不变。金属层与过孔按 [SKY130 图层定义](https://skywater-pdk.readthedocs.io/en/main/rules/layers.html)选取，分别使用 `68/20` 至 `72/20` 和 `68/44` 至 `71/44`。

## 6. 实现流程与输出文件

在包含 SKY130HD、Kepler Formal 和 KLayout Python 包的 OpenROAD-flow-scripts 环境中，将 `ORFS_ROOT` 设为工具工程根目录。工程和工具路径应避免空格。安装第 4 节中的依赖，确保 `iverilog`、`vvp` 可执行，在 CPU117 仓库根目录运行以下命令。

```sh
set -e
bash seven/flow/run.sh
bash seven/flow/postroute.sh
```

1. [`run.sh`](flow/run.sh) 按 [`config.mk`](flow/config.mk) 完成综合、核心区与供电规划、布局、时钟树、布线、天线修复、填充、寄生提取和 GDS 导出，随后执行 DRC、LVS 和等价结果检查。单独运行某一阶段时，可指定 `synth`、`place`、`cts` 或 `route` 等目标。
2. [`postroute.sh`](flow/postroute.sh) 执行 RTL 仿真与组合逻辑证明，从同一 Liberty 库导出功能模型，验证综合及布线后网表。[`postroute.tcl`](flow/postroute.tcl) 读取最终 ODB、SDC 和 SPEF，按传播时钟检查时序，并导出 SDF、功耗与供电报告。
3. [`verify.py`](flow/verify.py) 核对三个阶段的测试记录、等价检查、时序、供电及 KLayout 数据库。归档中已有完整结果时，可单独执行 `python3 seven/flow/verify.py`。

默认工作目录为 `build/orfs`，可通过 `WORK_HOME` 指定。下表中各目录均位于该工作目录下，设计子目录为 `sky130hd/cpu117/base/`。

| 目录 | 主要文件 |
|---|---|
| `results/sky130hd/cpu117/base/` | `1_2_yosys.v`、`6_final.v`、`6_final.gds`、`6_final.odb`、`6_final.def`、`6_final.sdc`、`6_final.spef`、`6_final.sdf`、`6_lvs.lvsdb` |
| `reports/sky130hd/cpu117/base/` | `synth_stat.txt`、`6_finish.rpt`、`6_drc.lyrdb` |
| `reports/sky130hd/cpu117/base/readback/` | `setup.rpt`、`hold.rpt`、`load.rpt`、`power.json`、`VDD.csv`、`VSS.csv`、`metrics.json` |
| `logs/sky130hd/cpu117/base/` | `5_2_route.json`、`6_report.json`、`6_lvs.log`、`6_final_lec_check.log` |

文件名前缀 `6_final` 对应物理流程的最终阶段，设计顶层为 `riscv7`。仓库中的 [results](results) 保存验证摘要及关键文件的 SHA-256。原始网表、版图和完整日志由上述流程生成。

复现环境使用 Icarus Verilog 13、Unicorn 2.1.4、riscv-model 0.6.6、Yosys 0.56 与 0.68+post、OpenROAD 26Q4-3723-ge545fa7c8a 和 KLayout 0.30.14。

## 7. 技术文档与插图

### 编译 LaTeX 稿件和插图

总图 [`pipeline.tex`](figures/tex/pipeline.tex) 可在文件所在目录单独执行 `pdflatex pipeline.tex` 编译。完整报告的 [独立源码包](../docs/CPU117-LaTeX.zip) 包含正文、图稿、采样数据以及 Shell 和 Windows PowerShell 编译说明。

编译环境需要 CTeX、TikZ、pgfplotstable、standalone 和 mathptmx。以下命令从仓库根目录或解压后的 `CPU117-LaTeX` 目录执行，直接使用已有的 [CSV 数据](figures/data)。

```sh
set -e
python3 -m pip install numpy matplotlib PyMuPDF
python3 seven/figures/physical.py
cd seven/figures
pdflatex -halt-on-error -output-directory=build figures.tex
python3 export.py
cd ../../docs
mkdir -p build
xelatex -halt-on-error -output-directory=build CPU117-seven-stage.tex
```

[`figures.tex`](figures/figures.tex) 排版 16 幅图，正文按页引用矢量图。[导出脚本](figures/export.py) 生成 README 中的 SVG。

### 从原始数据重绘

以下命令适用于完整代码仓库。[`draw.py`](figures/draw.py) 重放四组程序，以半个时钟周期为单位记录信号变化。已有四份 RTL VCD 时，可直接运行 `python3 seven/figures/draw.py --vcd-dir build/waveforms`。

```sh
set -e
python3 -m pip install vcdvcd==2.6.0
python3 seven/test/run.py
python3 seven/figures/draw.py
```

[`physical.py`](figures/physical.py) 根据七级 GDS 和对应的电压表重新提取物理数据。脚本检查版图校验值、实例数和放置面积，输入须与 [归档指标](results/metrics.json) 对应。更新 CSV 后，重新编译插图和正文。

```sh
set -e
python3 -m pip install gdstk==1.0.3
python3 seven/figures/physical.py --gds build/orfs/results/sky130hd/cpu117/base/6_final.gds
```

### 生成 README 动画

[绘图脚本](figures/motion.py)将关键帧以独立 SVG 保存到 `seven/figures/build/`。模块动画以 VCD 的下降沿采样值确定当前流水级，底栏注明下一上升沿的交接时刻。GIF 帧间隔只控制演示速度。

**流水线与分支恢复**　运行环境需安装 Noto Sans SC 常规与粗体字体。STIXGeneral 和 DejaVu Sans Mono 由 Matplotlib 提供。先在独立工作副本中执行第 4 节的 RTL 仿真，生成 `build/contest.vcd`。以下命令从仓库根目录执行。

```sh
set -e
python3 -m pip install matplotlib Pillow svgwrite==1.4.3 resvg-py==0.6.0 vcdvcd==2.6.0
iverilog -g2012 -s trace_six -o build/trace_six.vvp legacy/riscv_singlefile.v sim/tb_six.sv seven/figures/trace_six.sv
vvp build/trace_six.vvp
python3 seven/figures/instruction.py --six build/six.vcd --seven build/contest.vcd
python3 seven/figures/replay.py --vcd build/contest.vcd --six build/six.vcd --figure both
```

[六级观测模块](figures/trace_six.sv)复用原测试台，记录数据通路、控制单元、存储器接口和 `x28` 的变化。[单指令脚本](figures/instruction.py)检查两版各级数据与时钟沿，生成 [六级](figures/lw-6stage.gif)和[七级](figures/lw-7stage.gif)动画。[流水线回放脚本](figures/replay.py)输出 [加载前递](figures/load-use.gif)和[分支恢复](figures/recovery.gif)动画。完整归档中的七级 RTL 波形为 `build/waveforms/contest.vcd`，可直接作为上述 `--seven` 和 `--vcd` 的输入。

**片上走线**　[物理回放流程](../synth/illustration/README.md)使用两版的最终 DEF、GDS、门级网表和门级波形。[走线图](figures/chip-lw.gif)按操作对齐，六级在第 572 拍同时给出取指地址和返回指令，七级把这两项拆分到第 575、576 拍。

**金属层与静态压降**　[图层脚本](figures/layers.py)读取第 6 节生成的 GDS、对应的 `readback/VDD.csv`、`readback/VSS.csv` 及 [40 × 40 压降网格](figures/data/drop.csv)，按归档校验值核对版图后导出 [metal.gif](figures/metal.gif)。

```sh
set -e
python3 -m pip install gdstk==1.0.3
python3 seven/figures/layers.py --gds build/orfs/results/sky130hd/cpu117/base/6_final.gds
```

各动画脚本默认同时生成横版和竖版。竖版文件名以 `-compact.gif` 结尾，供窄屏排版使用。指定 `--layout wide` 或 `--layout compact` 可单独生成一种尺寸。指定 `--keys-only` 仅生成静态关键帧。
