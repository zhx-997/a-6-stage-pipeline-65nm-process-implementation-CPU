# CPU117 · RISC-V 六级与七级流水线

CPU117 源于第十届全国大学生集成电路创新创业大赛“叩持”企业命题。六级版保留参赛时提交的 RTL。七级版把取指请求和同步存储器返回分开，保留两级访存、动态分支预测和按序写回，完成了从 RTL 到 GDS 的实现。

| 版本 | 设计入口 | 验证与资料 |
|---|---|---|
| `competition-6stage` · 六级参赛版 | [原始单文件](legacy/riscv_singlefile.v) · [分模块源码](rtl/riscv.v) | [比赛资料和复现方法](docs/competition.md) |
| `main` · 七级改进版 | [处理器核](seven/rtl/riscv7.sv) · [赛题仿真顶层](seven/sim/riscv.sv) | [设计与实现](seven/README.md) · [物理验证数据](seven/results/metrics.json) |

## 同一段程序，两版各用了多少拍

[赛题程序](sim/test_program.hex) 有 37 个机器字，执行循环后共经过 568 条指令。两版的 382 次非零寄存器写回与 Unicorn 逐项一致。末次加载从地址 `0x50` 读出 171，随后 BEQ 比较成功，跳到 `0x2094`。

| 同一采样口径 | 六级 | 七级 |
|---|---:|---:|
| 最后一次有效寄存器写回信号 | 第 577 拍 | 第 581 拍 |
| 条件分支误判 / 执行次数 | 3 / 181 | 3 / 181 |
| 写入数据存储器 | 4 次 | 4 次 |

每次在下降沿观察即将写入寄存器堆的值。七级多用 4 拍，其中 1 拍来自取指加深，另 3 拍来自末次写回前的两次 BNE 纠错和一次 JAL 纠错。七级末条 BEQ 在第 583 拍提交。它只改变控制流，没有寄存器写回。

## 七级实现结果

在 SKY130HD 典型工艺角、1.80 V、25 °C 下，CPU 核按 **80 MHz** 完成布局布线。计入提取的互连寄生参数后，最差建立裕量为 **+1.495 ns**，保持裕量为 **+0.212 ns**。KLayout 设计规则检查为 0 项违规，版图与网表一致，综合和布线后网表通过逻辑等价检查。

两块同步存储器各有 1,024 个 32 位字。仿真顶层提供行为模型，物理设计以外部存储器接口为边界。六级比赛报告中的 65 nm 综合结果见[原始工艺条件](docs/competition.md)。

## 复现功能验证

在仓库根目录执行。需要 Icarus Verilog、Python 和 Yosys。

```sh
python3 -m pip install -r seven/test/requirements.txt
python3 seven/test/run.py
yosys -s seven/test/prove.ys
```

执行脚本先分别编译六级原件与分模块源码，再对七级版核对 23 组程序。每个七级验证阶段都检查 5,057 次指令提交、1,053 次数据访存以及各程序的最终内存。逐组结果见 [RTL](seven/results/rtl.txt)、[综合网表](seven/results/synth.txt) 和 [布线后网表](seven/results/route.txt)。
