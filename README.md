# RISC-V 流水线处理器与逻辑内建自测试

**[七级 CPU 源码](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/tree/codex/rv32i-seven-stage-lbist) · [LBIST 实验手册](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/README.md) · [自动验证记录](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51568675272) · [六级竞赛版设计报告](docs/design_report.pdf)**

这个项目从一颗带动态分支预测的六级 RISC-V 处理器开始。后续版本将取指拆成两级，在执行级加入逻辑内建自测试（LBIST）。程序可以用一条指令启动自测，再从通用寄存器读出故障标志、测试周期数和乘法器签名。

| 版本 | 设计重点 | 验证结果 |
|---|---|---|
| [七级自测版](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/tree/codex/rv32i-seven-stage-lbist) | 分级取指、共享乘法器与 ALU、多目标选种和签名压缩 | 双种子模式用 **28 个自测周期** 检出 **128/128** 个乘法器部分积固定故障 |
| [六级竞赛版](rtl/riscv.v) · 当前分支 `main` | 两级访存、动态分支预测、数据前递、65 nm 综合与物理设计 | Design Compiler 综合时钟约束为 **5.75 ns**（约 **174 MHz**） |

两个版本运行[同一段 37 字机器码](sim/test_program.hex)时，**382 次寄存器写回**的顺序、目标寄存器和数据逐项一致。七级版已通过 RTL 仿真和 Yosys 通用综合，65 nm 时序数据仅对应六级竞赛版。

## 多一级取指的代价

[同程序对照测试](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/tb_legacy.sv)从复位释放后开始计时，记录最后一次有效寄存器写回对应的周期。两个版本都执行了 181 条条件分支，均误预测 3 次。七级版多用 4 拍，与取指多一级、3 次误预测需要重新取指的情况相符。这个差值适用于本段程序。比较实际运行时间还需要两个版本在相同工艺下的时钟周期。

| RTL 版本 | 最后写回所在周期 | 有效写回次数 | 条件分支误预测 |
|---|---:|---:|---:|
| 六级 | 577 | 382 | 3 / 181 |
| 七级 | 581 | 382 | 3 / 181 |

### 换预测器能减少多少次误判？

[方向回放脚本](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/branch_replay.py)逐条读取分支地址与实际方向，先预测，再更新。下表列出误判次数。第一行来自 RTL，其余三行是合成序列。三种动态策略各用 8 个表项，gshare 引入 3 位全局历史。

| 序列 | 分支数 | 恒预测不跳转 | 1 位 | 2 位饱和计数 | gshare |
|---|---:|---:|---:|---:|---:|
| 原程序 | 181 | 180 | 3 | 3 | 5 |
| 每 8 次退出一次循环 | 256 | 224 | 64 | 33 | 38 |
| 同一地址交替跳转 | 256 | 128 | 255 | 128 | 2 |
| 两个分支争用同一表项 | 256 | 128 | 255 | 128 | 2 |

在循环出口，1 位表会记住刚发生的退出，下一轮第一次跳转又会误判。2 位计数器能保留此前连续跳转的影响。原程序中两者同为 3 次误判。硬件保留 1 位预测，其余结果来自离线回放，未模拟目标地址缓存、推测更新或时序开销。

## 七级自测版

`IF1 → IF2 → ID → EX → MEM1 → MEM2 → WB`

IF1 保存取指地址和分支预测结果，IF2 读取指令。正常执行时，`MUL8U` 计算两个寄存器低 8 位的无符号乘积。执行 `LBIST` 时，控制器暂停取指和译码，允许前面的指令完成写回，再用同一个乘法器和执行级 ALU 做自测。分支误预测会冲刷错误路径上的自测指令。

[七级顶层](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/riscv7_lbist.v) · [自测控制器](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/lbist_core.sv) · [选种与签名模型](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/model.py) · [整核测试平台](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/tb_cpu.sv)

### 种子顺序如何影响漏检

实验对 8×8 乘法器的 64 个部分积输出逐一注入固定为 0 或固定为 1 的故障，共 128 个。多输入签名寄存器（MISR）将每轮测试响应压缩为一个签名。故障电路与正常电路产生相同签名时，该故障就会漏检。

| 测试模式 | 种子数 | 自测忙周期 | 4 位 MISR 检出数 | 16 位 MISR 检出数 |
|---|---:|---:|---:|---:|
| A · 单目标独热输入 | 64 | 648 | 124/128 | 128/128 |
| B · 多目标选种加两组控制向量 | 4 | 48 | 125/128 | 128/128 |
| C · 重排 B 的四个种子 | 4 | 48 | **128/128** | 128/128 |
| D · 双种子 `FFFF`、`0001` | 2 | **28** | **128/128** | 128/128 |

- 模式 C 只调整了 B 的输入顺序，在相同的 48 个周期内，4 位 MISR **多检出 3 个故障**。
- 模式 D 用 `FFFF` 将所有部分积置 1，再用 `0001` 将它们全部置 0。与 A 相比，自测忙周期从 648 降至 28，减少 **95.7%**。计数范围为自测控制器的忙周期，取指和写回另计。

另一次实验在 ALU 的 32 位响应采样点注入固定故障，模式 C 检出 **64/64**。以上检出数仅覆盖指定的 RTL 注入点，未统计整核门级故障。

### 复现实验

在装有 Git、Bash、Python 3、Icarus Verilog 和 Yosys 的 Linux 环境中运行以下命令。代码会下载到独立目录 `cpu-lbist`。

```bash
git clone --single-branch --branch codex/rv32i-seven-stage-lbist \
  https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU.git cpu-lbist
cd cpu-lbist
bash lbist/run.sh
```

[运行脚本](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/run.sh) 会生成期望签名、[对比两个版本的写回记录](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/tb_legacy.sv)、穷举 65,536 组乘法输入，并检查复位中断、分支冲刷、连续自测及恢复执行。仿真与综合日志保存在 `build/`。指令编码、汇编示例和写回位定义见[实验手册](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/codex/rv32i-seven-stage-lbist/lbist/README.md)。

## 六级竞赛版

`IF → ID → EX → MEM1 → MEM2 → WB`

六级版将访存拆成两级。顶层 [riscv.v](rtl/riscv.v) 连接数据通路和[控制单元](rtl/ControlUnit.v)，[单文件版本](legacy/riscv_singlefile.v) 供对照阅读。

![六级流水线架构](assets/pipeline_arch.png)

### 分支预测与数据冒险

- 取指级用 `PC[4:2]` 索引 8 项分支目标缓存（BTB）和 8 项单比特分支历史表（BHT）。执行级核对实际跳转方向和目标地址，误预测时冲刷后续指令并修正 PC。
- 执行级按 MEM1、MEM2、WB 的优先级选择前递数据。遇到相邻指令依赖加载结果时，控制器保持 PC 和指令寄存器，在执行级插入一个气泡。

<details>
<summary>查看分支预测器结构图</summary>

![动态分支预测器](assets/branch_predictor.png)

</details>

### 功能仿真

[仿真脚本](sim/run_sim.sh) 调用 Synopsys VCS 和 Verdi。测试程序覆盖算术逻辑、移位、分支、访存和跳转指令。波形分析见[仿真验证说明](docs/simulation_notes.docx)。

```bash
# 在 main 分支的仓库根目录执行，替换本机 Verdi 安装路径
cd sim
export VERDI_HOME=/path/to/Verdi
bash run_sim.sh --no-gui
```

### 65 nm 逻辑综合与物理设计

竞赛版使用 Design Compiler 进行逻辑综合，使用 Innovus 进行物理设计。下表列出[综合脚本](synth/dc_synth.tcl)中的主要约束，所需标准单元库、SRAM 库和运行命令见[综合说明](synth/README.md)。

| 项目 | 设置 |
|---|---|
| 工艺与存储器 | TSMC 65 nm LP，2048 × 64 位 SRAM 宏单元 |
| 时钟周期与不确定度 | 5.75 ns，0.25 ns |
| 输入与输出延迟 | 1.0 ns，0.5 ns |
| 优化方法 | 寄存器重定时，SRAM 路径分组 |

<details>
<summary>查看关键路径时序报告和重定时优化对比</summary>

![关键路径时序报告](assets/timing_report.png)

![寄存器重定时优化对比](assets/retiming_opt.png)

</details>

[决赛技术文档](docs/design_report.pdf) · [项目答辩幻灯片](docs/project_presentation.pptx) · [MIT 许可证](LICENSE)
