# 七级处理器开发指南

[项目首页](../README.md) · [已验证代码](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/tree/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471) · [指令和种子表](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/README.md) · [回归记录](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51741509353)

## 复现并行签名压缩版

在 Linux 上准备 Git、Bash、Python 3、Icarus Verilog、Yosys。六级版和七级版使用各自的控制单元，在单独目录检出七级版本。

```bash
git clone --single-branch --branch codex/rv32i-seven-stage-lbist https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU.git rv7
cd rv7
git switch --detach 2c067f5883b0c52a1d6c4a58bbd1e134c35f2471
bash lbist/run.sh
grep LBIST_BENCH build/test16.log
```

1. [model.py](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/model.py) 从部分积位置独立计算故障乘积，用串行反馈产生签名。先检查选种和全排列，再生成 `build/sig4.hex`、`sig16.hex`、`alu.hex`。
2. [tb_cpu.sv](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/tb_cpu.sv) 实际发出自测指令。每种位宽执行 4 × 129 组乘法试验和 64 组 ALU 试验。每次检查忙周期、PC 保持、签名、失败位及后继 ADDI 的写回。
3. [run.sh](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/run.sh) 移除仿真故障注入端口，按默认 16 位签名做 Yosys 综合。查看 `build/synth.log` 的层次与结构检查。需要六级历史对照时另加 `--compare-six`。

## 从一条指令读懂状态字

```asm
.insn r 0x0b, 1, 2, x5, x0, x0
addi x6, x5, 1
```

第一条指令选择模式 C。无故障、16 位签名时，x5 应写入 `0x000c2f2c`，x6 应写入 `0x000c2f2d`。位 31 是失败标志，位 25:16 的 0x0c 表示 12 个忙周期，低 16 位 0x2f2c 是乘法器签名。ALU 签名单独从 `alu_signature` 读取，期望值为 0xdc7f。

## RTL 调试顺序

| 现象 | 先检查 |
|---|---|
| 周期对，签名错 | 检查 CAPTURE 中的 `blockno`。第 0 组跳过压缩，之后 `folded` 的输入取上一拍寄存的 `{y,x}` |
| 最后一组签名错 | 在 DRAIN 检查 8 拍单步移出和第 8 拍对下一签名的比较 |
| 错误路径启动自测 | 检查 EX 误预测冲刷相对 ID 自测请求的优先级 |
| 写回两次或后继指令读旧值 | 观察 done 单拍、WB 目的寄存器及前递选择 |

## 改动边界

双位移位版的忙周期为 `5N+8`，并行版为 `N+8`。状态字的周期字段随之改变，签名位序、种子内容和指令编码保持不变。乘积寄存器隔开乘法和压缩两条组合路径。工艺评估时应分别检查种子寄存器到乘积寄存器、乘积和签名寄存器到下一签名的时序。六级版的 65 nm 约束见[综合说明](../synth/README.md)。

### 对照一轮模式 C

| 忙周期 | 当前乘积 | 压缩输入 | ALU |
|---:|---|---|---|
| 1 | P0，55AA | 保持初值 0 | 空闲 |
| 2 | P1，AA55 | P0，8 步并行更新 | 空闲 |
| 3 | P2，FFFF | P1，8 步并行更新 | 空闲 |
| 4 | P3，0001 | P2，8 步并行更新 | 空闲 |
| 5–12 | 保持末组结果并移出 | P3，按两个字节的位 0 到位 7 依次更新 | ADD、SUB、AND、OR、XOR、SLL、SRL、SRA |

表中十六进制数为输入种子，高低字节相乘得到对应的 P。每个并行输出位的掩码在 RTL 展开时生成。[check_fold.sv](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/2c067f5883b0c52a1d6c4a58bbd1e134c35f2471/lbist/check_fold.sv) 用 8 次串行反馈计算参照值，输入签名和响应均可任取。`run.sh` 对两种宽度执行 `sat -verify -prove mismatch 0`，报告在 `build/fold4.log` 和 `build/fold16.log`。[实测记录](lbist.log)摘录了上述提交的回归结果。

<a id="figures"></a>
## 重绘架构与时序图

在主分支根目录运行以下命令。[绘图脚本](../tools/figures.py)使用 Matplotlib，保留 SVG 文字、模块和连线。加上 `--proof build/figures` 可同时检查 README 排版宽度下的预览。

```bash
python3 -m pip install matplotlib
python3 tools/figures.py
```

[七级流水线](../assets/pipeline.svg)的分级底色、跨级反馈和组合单元画法参考 Zaruba 与 Benini 的 [Ariane 图 1](https://arxiv.org/pdf/1904.05442#page=3)。各级划分与连接来自本项目的 ControlUnit 和 riscv7_lbist。[自测数据通路](../assets/lbist.svg)下半部按上述模式 C 的真实状态转换展开。
