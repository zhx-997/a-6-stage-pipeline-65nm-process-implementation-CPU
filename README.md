# RV32I · 六级流水线与七级自测处理器

**第十届全国大学生集成电路创新创业大赛 · 叩持电子 SoC 赛道 · 省级二等奖**

[六级 RTL](rtl/riscv.v) · [七级 RTL](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/riscv7_lbist.v) · [开发指南](docs/development.md) · [回归与综合](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51741509353) · [决赛报告](docs/RV32I-design.docx) · [答辩 PPT](docs/project_presentation.pptx)

六级竞赛版通过两级访存、动态分支预测和前递处理流水线冒险。赛后重构版把取指拆成两级，增加乘法和逻辑内建自测试（LBIST）指令。新控制器让种子装载、乘积捕获和上一组响应压缩并行执行。**四种子自测从 28 拍降至 12 拍**，模式 C 在两种签名宽度下均检出 128/128 个乘法器部分积固定故障。

![七级 CPU 的预测、前递和自测互锁](assets/pipeline.svg)

**图 1 · 七级流水线。** 橙色虚线标出分支纠错和暂停路径，蓝线标出前递与写回。EX 发现误预测时，优先冲刷错误路径上的自测请求。进入自测后，前端暂停，已进入后级的指令仍可写回。[六级原图](assets/pipeline_arch.png) · [可编辑矢量图与绘图源码](docs/development.md#figures)

## 从哪里开始

| 目标 | 入口 | 看什么 |
|---|---|---|
| 读竞赛设计 | [控制单元](rtl/ControlUnit.v) · [技术报告 PDF](docs/design_report.pdf) | 按命题给定的模块与接口实现 RV32I 子集。报告 §3.1 列出 16 条核心指令及 4 条扩展立即数指令 |
| 复现七级自测 | [七级分支](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/tree/codex/rv32i-seven-stage-lbist) · [指令手册](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/README.md) | 4 位和 16 位签名、故障注入、写回和恢复执行 |
| 了解 ASIC 流程 | [仿真说明](docs/simulation_notes.docx) · [DC 脚本](synth/dc_synth.tcl) | 六级版 VCS、Verdi、Design Compiler 与 Innovus 流程 |

## 七级重构 · 每拍处理一组种子

一条 `LBIST` 指令复用 EX 中的 8 × 8 无符号乘法器和 32 位 ALU。旧控制器每组需要 4 拍移位和 1 拍捕获。新版把种子的两个字节直接送入乘法器，每拍捕获一个新乘积，同时把**前一拍**的乘积压缩到签名寄存器中。最后 8 拍逐位移出末组乘积，并行检查 ALU 的 8 种操作。

![共享执行硬件与模式 C 逐拍调度](assets/lbist.svg)

**图 2 · 执行级自测与逐拍调度。** P0 至 P3 对应模式 C 的四个乘积。第 4 拍捕获 P3 并压缩 P2。第 5 至 12 拍，乘法器签名每拍接收 P3 的高、低字节各一位。ALU 的签名单独计算。

| 模式 | 双位移位 | 并行压缩 | 忙周期降幅 | 4 位 MISR 检出 | 16 位 MISR 检出 |
|---|---:|---:|---:|---:|---:|
| A · 64 组独热输入 | 328 | 72 | 78.0% | 124/128 | 128/128 |
| B · 4 组种子 | 28 | 12 | 57.1% | 125/128 | 128/128 |
| C · 重排 B | 28 | **12** | **57.1%** | **128/128** | **128/128** |
| D · FFFF、0001 | 18 | **10** | **44.4%** | **128/128** | **128/128** |

[双位移位回归](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51662023178/job/159693335217)与[并行压缩回归](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51741509353/job/159953259577)均统计自测忙周期，取指、发起与写回另计。B 与 C 只改变种子顺序，4 位签名多检出 3 个故障。D 用两个种子分别将 64 个部分积同时置一和置零。

[并行压缩器](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/lbist_core.sv)用归约异或树实现 8 步反馈。Yosys 对任意初始签名和 16 位响应核对[逐位参考逻辑](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/check_fold.sv)，4 位、16 位两种配置均通过。[软件参考](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/model.py)独立计算故障注入后的期望签名。

[整核测试](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/tb_cpu.sv)穷举 65,536 组无符号乘法，另在两种签名宽度下分别检查 128 个乘法器部分积固定故障和 64 个 ALU 输出采样点固定故障。模式 C 的 ALU 检出数为 **64/64**。流水线回归覆盖复位、前递、误预测冲刷、连续自测与恢复执行。默认 16 位配置通过 Yosys 通用综合和结构检查。

```bash
git clone --single-branch --branch codex/rv32i-seven-stage-lbist \
  https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU.git cpu-lbist
cd cpu-lbist
bash lbist/run.sh
```

## 取指拆分与预测器

IF1 一起寄存 PC、预测方向和目标地址，IF2 按寄存地址读指令。执行级优先处理误预测，冲刷错误路径上的自测指令。自测期间前端暂停，较早指令可以完成写回。

下表来自[此前的同程序对照](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51568675272)，使用相同的 37 字测试程序。两版 382 次有效寄存器写回逐项相同。七级版增加的 4 拍来自取指加深和 3 次误预测恢复。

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

## 六级竞赛版

![六级竞赛版原始架构](assets/pipeline_arch.png)

六级版将访存拆成两级。顶层 [riscv.v](rtl/riscv.v) 连接数据通路和[控制单元](rtl/ControlUnit.v)，[单文件版本](legacy/riscv_singlefile.v) 供对照阅读。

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

[项目报告 Word](docs/design_report.docx) · [决赛技术文档](docs/RV32I-design.docx) · [项目答辩幻灯片](docs/project_presentation.pptx) · [MIT 许可证](LICENSE)
