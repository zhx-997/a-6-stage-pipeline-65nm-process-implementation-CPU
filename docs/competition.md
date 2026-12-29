# 六级竞赛版

## 参赛环境 · TSMC 65 nm LP

[比赛技术报告](design_report.pdf)记录了六级处理器的设计流程。

| 阶段 | 工具 | 工作内容 |
|---|---|---|
| RTL 仿真与调试 | Synopsys VCS、Verdi | 运行定向指令测试，检查寄存器写回和分支跳转波形 |
| 逻辑综合 | Synopsys Design Compiler（DC） | 将 RTL 映射到 TSMC 65 nm LP 标准单元，按 5.75 ns 时钟约束检查时序 |
| 后端物理设计 | Cadence Innovus | 布局布线与时序优化 |

本文引用的时序数值取自原报告第 5 节的 DC 综合结果。下方的 Icarus Verilog 命令用于赛后回放原始程序。

## 提交文件与模块

提交包内的 `CPU117/riscv.v` 对应 [legacy/riscv_singlefile.v](../legacy/riscv_singlefile.v)。Windows 提交原件共 26,646 字节，使用 CRLF 换行，SHA-256 为 `6aee501e67f716bce6295b827823cb392eec56c893942e32ff9eb21a4f3623b3`。Git 工作区通过 `.gitattributes` 指定其换行格式。

仿真顶层为 `riscv(clk, rst)`。复位入口是 `0x2000`。两个存储器各有 1,024 个 32 位字，均以地址的第 11 至第 2 位索引。指令存储器在下降沿读，数据存储器在上升沿访问。[分模块工程](../rtl/riscv.v) 便于按信号追踪 [ControlUnit](../rtl/ControlUnit.v)、[寄存器堆](../rtl/RF.v) 和 [ALU](../rtl/ALU.v)。两套源码定义同名模块，应分开编译。

赛题的 16 条指令为 ADD、SUB、AND、OR、XOR、SLL、SRL、SRA、ADDI、ORI、LW、SW、BEQ、BNE、JAL、JALR。原件中 I 型指令的部分扩展编码与标准编码有差异，尤其是 XORI 和 SLLI。这里保留提交逻辑，下面的检验范围为赛题程序实际执行的指令。

## 单条加载指令的执行过程

[三维版图视频](animation/media/chip.mp4?raw=true)的第 4 至 31 秒跟踪六级核心。取指特写标出 `U_IM_addr[5]` 从 M1 到 M6 的连接。动画采用参赛 RTL 在 Nangate45 示例库下的独立实现，原工艺及其综合约束见[参赛报告](design_report.pdf)第 5 节。[逐拍对照与模块分解](animation/README.md)

<picture>
  <source media="(max-width: 700px)" srcset="../seven/figures/lw-6stage-compact.gif">
  <img src="../seven/figures/lw-6stage.gif" alt="六级 LW 逐级执行。地址 0x2080，指令字 0x004EAE03，写回 x28 的值为 171">
</picture>

以 `lw x28, 4(x29)` 为例。表中的周期按 [tb_six](../sim/tb_six.sv) 的下降沿编号，右列给出紧接的上升沿。测试台周期为 10 ns，参赛综合的时钟约束见[原报告](design_report.pdf)第 5 节。

| 周期 | 流水级 | 本级输入与操作 | 上升沿交接 |
|---:|---|---|---|
| 572 | IF | `PC = 0x2080`，IM 在下降沿读取第 32 号字 | 5755 ns，IR 锁存 `0x004EAE03` |
| 573 | ID | `rs1 = 29`、`rd = 28`，寄存器堆读出 76，EXT 将立即数扩展为 4 | 5765 ns，锁存基址、偏移量和控制位 |
| 574 | EX | ALU 计算 `76 + 4 = 80`，检测到 BEQ 依赖 `x28` | 5775 ns，地址进入 MEM1，ID 保留 BEQ |
| 575 | MEM1 | `ALU_result_r[11:2] = 20`，`DMCtrl_MEM = 0` | 5785 ns，DM 采样读地址 |
| 576 | MEM2 | `RD = 171`，`forwardB_data` 将读数前递给 BEQ | 5795 ns，`DR_WB` 锁存 171 |
| 577 | WB | `WDSel_WB = 01`，`WR_WB = 28`，`RFWrite_WB = 1` | 5805 ns，`x28` 更新为 171 |

[两版片上走线](../README.md#一条-lw-指令的片上走线)中的六级图使用 Nangate45 示例库进行赛后演示，布局数据与上述参赛工艺记录分开保存。

## 回放 37 个机器字

在仓库根目录用 Icarus Verilog 分别编译两套源码。测试台将第 37 号字设为原地跳转，避免完成后的取指引入额外寄存器写入。原始 0 至 36 号机器字保持不变。

```sh
set -e
mkdir -p build
iverilog -g2012 -s tb_six -o build/submission.vvp legacy/riscv_singlefile.v sim/tb_six.sv
vvp build/submission.vvp > build/submission.log
grep '^PASS' build/submission.log
cp build/six.hex build/submission.hex
iverilog -g2012 -Irtl -s tb_six -o build/modules.vvp rtl/*.v sim/tb_six.sv
vvp build/modules.vvp > build/modules.log
grep '^PASS' build/modules.log
cmp build/submission.hex build/six.hex
```

[测试台](../sim/tb_six.sv) 在复位释放后的首个下降沿计第 1 拍，在每个下降沿采集即将写入寄存器堆的值。写回记录每行 10 个十六进制数位，前两位为目的寄存器号，后八位为数据。写 x0 不计入记录。两套源码的记录逐项相同。

| 项目 | 结果 |
|---|---:|
| 有效寄存器写回 | 382 次 |
| 最后一次有效写回 | 第 577 拍 |
| 条件分支及其中的误判 | 181 次，误判 3 次 |
| 数据存储器写入 | 4 次 |
| 最终 x2、x3、x5 | 均为 192 |
| 最终 x28 与数据地址 0x50 的字 | 均为 171 |

### 赛题程序中的跳转

第 24 号字的 BNE 使计数循环反复执行。第 28 号字用 JAL 跨过三个填充字。最后一次 LW 从地址 `0x50` 读回 171，紧随其后的 BEQ 比较 x27 和 x28，条件成立时跳至 `0x2094`。这段代码同时检验了相邻加载依赖和分支纠错。

## 比赛资料与工艺条件

原报告 §5 采用 TSMC 65 nm LP 慢角、1.08 V、125 °C，时钟周期 5.75 ns，建立不确定度 0.25 ns。报告中的 +0.02 ns 为 Design Compiler 综合裕量。仓库中的 [DC 脚本](../synth/dc_synth.tcl) 根据报告整理。专用工艺库和存储器宏需另备，使用前应将行为存储器换成对应宏封装并核对层次路径。

- [比赛技术报告](design_report.pdf) · [可编辑报告](design_report.docx) · [决赛文档](RV32I-design.docx)
- [仿真说明](simulation_notes.docx) · [答辩演示文稿](project_presentation.pptx)
- [原始架构图](../assets/pipeline_arch.png) · [分支预测器](../assets/branch_predictor.png) · [综合时序](../assets/timing_report.png) · [重定时](../assets/retiming_opt.png)
