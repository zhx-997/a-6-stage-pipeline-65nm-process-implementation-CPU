# 七级处理器开发指南

[项目首页](../README.md) · [已验证代码](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/tree/c9be1428dd134943a9cd660adfced347394c6852) · [指令和种子表](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/c9be1428dd134943a9cd660adfced347394c6852/lbist/README.md) · [回归记录](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/actions/runs/51662023178)

## 复现双位移位版

在 Linux 上准备 Git、Bash、Python 3、Icarus Verilog、Yosys。六级版和七级版使用各自的控制单元，在单独目录检出七级版本。

```bash
git clone --single-branch --branch codex/rv32i-seven-stage-lbist https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU.git rv7
cd rv7
git switch --detach c9be1428dd134943a9cd660adfced347394c6852
bash lbist/run.sh
grep LBIST_BENCH build/test16.log
```

1. [model.py](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/c9be1428dd134943a9cd660adfced347394c6852/lbist/model.py) 从部分积位置独立计算故障乘积，用串行反馈产生签名。先检查选种和全排列，再生成 `build/sig4.hex`、`sig16.hex`、`alu.hex`。
2. [tb_cpu.sv](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/c9be1428dd134943a9cd660adfced347394c6852/lbist/tb_cpu.sv) 实际发出自测指令。每种位宽执行 4 × 129 组乘法试验和 64 组 ALU 试验。每次检查忙周期、PC 保持、签名、失败位及后继 ADDI 的写回。
3. [run.sh](https://github.com/zhx-997/a-6-stage-pipeline-65nm-process-implementation-CPU/blob/c9be1428dd134943a9cd660adfced347394c6852/lbist/run.sh) 移除仿真故障注入端口，按默认 16 位签名做 Yosys 综合。查看 `build/synth.log` 的层次与结构检查。需要六级历史对照时另加 `--compare-six`。

## 从一条指令读懂状态字

```asm
.insn r 0x0b, 1, 2, x5, x0, x0
addi x6, x5, 1
```

第一条指令选择模式 C。无故障、16 位签名时，x5 应写入 `0x001c2f2c`，x6 应写入 `0x001c2f2d`。位 31 是失败标志，位 25:16 的 0x1c 表示 28 个忙周期，低 16 位 0x2f2c 是乘法器签名。ALU 签名单独从 `alu_signature` 读取，期望值为 0xdc7f。

## RTL 调试顺序

| 现象 | 先检查 |
|---|---|
| 周期对，签名错 | 在 SHIFT 看 x、y 的低两位。先压缩位 0，再用更新后的签名压缩位 1 |
| 最后一组签名错 | 在 DRAIN 检查 8 拍单步移出和第 8 拍对下一签名的比较 |
| 错误路径启动自测 | 检查 EX 误预测冲刷相对 ID 自测请求的优先级 |
| 写回两次或后继指令读旧值 | 观察 done 单拍、WB 目的寄存器及前递选择 |

## 改动边界

自测忙周期由 `10N+8` 变为 `5N+8`。状态字的周期字段随之改变，签名位序、种子内容和指令编码保持不变。两步反馈增加了组合逻辑深度，工艺时钟评估需对相同约束做静态时序分析。六级版的 65 nm 约束见[综合说明](../synth/README.md)。
