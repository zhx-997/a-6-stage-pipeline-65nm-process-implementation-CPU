# CPU117 · 六级流水线竞赛版

第十届全国大学生集成电路创新创业大赛“叩持”企业命题。处理器采用 32 位定长指令，按序单发射。六级依次为取指、译码、执行、访存请求、访存返回和写回。

[提交源码](legacy/riscv_singlefile.v) · [分模块源码](rtl/riscv.v) · [赛题程序](sim/test_program.hex) · [验证方法](docs/competition.md)

![六级流水线原始结构图](assets/pipeline_arch.png)

原始程序包含 37 个机器字。在测试台中执行后，共有 382 次非零寄存器写回，最后一次写回信号出现在第 577 拍。181 次条件分支中，3 次预测错误。

```sh
mkdir -p build
iverilog -g2012 -s tb_six -o build/six.vvp legacy/riscv_singlefile.v sim/tb_six.sv
vvp build/six.vvp > build/six.log
grep '^PASS' build/six.log
```

原比赛报告记录了 65 nm 低功耗标准单元库下的综合结果。目标时钟周期 5.75 ns，最差建立裕量 +0.02 ns。详细条件、原始文档和存储器接口见[竞赛版说明](docs/competition.md)。
