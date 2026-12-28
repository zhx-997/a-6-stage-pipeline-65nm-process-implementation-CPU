# CPU117 片上信号追踪

[首页动画](../../README.md#一条-lw-指令的片上走线)显示 `lw x28, 4(x29)` 的七个观测点。解压[离线回放包](../../docs/CPU117-LW.zip)后，浏览器可同时显示当前模块、数据交接时刻和对应的物理走线。

## 版图与时间基准

| 项目 | 六级演示核心 | 七级重构核心 |
|---|---|---|
| 顶层 | `riscv6_view` | `riscv7` |
| 逻辑来源 | [六级参赛原件](../../legacy/riscv_singlefile.v) | [七级 RTL](../../seven/rtl) |
| 物理实现 | Nangate45 示例库，赛后单独生成 | SKY130 HD 项目最终版图 |
| 版图边长 | 239.735 µm | 506.695 µm |
| 波形周期 | 10 ns | 12.50 ns |
| 写回观测 | 第 577 拍，5805 ns 上升沿后读取 `x28` | 第 581 拍，7306.25 ns 上升沿后读取 `x28` |

六级参赛时的工艺为 TSMC 65 nm LP，原综合约束为 5.75 ns，见[参赛环境](../../docs/competition.md)。Nangate45 版图用于展示导线和单元的空间位置。两版分别按自己的版图边界缩放，图中尺寸线表示实际设计尺寸。

[接口提取脚本](expose.ys)通过 Yosys 的 `expose -evert` 引出原有 IM、DM 端口，并引出寄存器写回端口。逻辑综合与物理实现仅覆盖处理器核。[门级测试台](tb_route.sv)重新连接行为存储器，保留 IM 下降沿和 DM 上升沿的采样约定，并检查 382 次有效写回、4 次存储及最后一次写回的周期。

## 逐位对应关系

| 观测量 | 六级信号 | 七级信号 | 采样结果 |
|---|---|---|---|
| 取指字下标 | `U_IM_addr` | `im_addr` | 32 |
| 指令字 | `U_IM_Ins` | `im_data` | `0x004EAE03` |
| 基址 | `U_RF.register[29]` | `rf.regs[29]` | 76 |
| 有效字节地址 | `ALU_result` | `execute.result` | 80 |
| 数据字下标 | `U_DM_Addr` | `dm_addr` | 20 |
| 读回数据 | `U_DM_RD` | `dm_rdata` | 171 |
| 写入后的目的寄存器 | `U_RF.register[28]` | `rf.regs[28]` | 171 |

1. [版图提取脚本](../../seven/figures/extract_routes.py)通过 KLayout 读取 DEF 和配套 LEF，按网络名提取信号走线及接口引脚。寄存器位置由 GDS 单元边界和 DEF 放置变换共同确定。
2. [映射脚本](../../seven/figures/chip.py)核对网表校验值，再从 Yosys 导出的连接关系逐位匹配网络。仅沿同相缓冲器及同相延迟单元扩展，遇到逻辑门、反相器或寄存器即停止。EX 圆点标注接收运算结果的寄存器，读写寄存器堆时标注相应存储单元。
3. 前六项在各自周期的下降沿读取，最后一项在写入上升沿后读取。逻辑值来自零延迟门级仿真，青色为 0，黄色为 1。图中按金属层投影信号线，省略供电网络和过孔，加宽选中导线。颜色表示采样电平，转场时间只控制演示速度。

## 重新生成

以下命令从仓库根目录执行。使用包含 Yosys、OpenROAD、Kepler Formal、KLayout Python 模块、Nangate45 和 SKY130 HD 的 OpenROAD-flow-scripts 环境，设置 `ORFS_ROOT` 指向其根目录。另需 Icarus Verilog、Python 3.10 以上版本和 Noto Sans SC 常规、粗体字体。构建路径应避免空格。

### 1. 采集两版 RTL 波形

使用独立工作副本。七级布线后验证会将门级波形写入 `build/contest.vcd`，须先另存 RTL 波形。

```sh
set -e
python3 -m pip install -r seven/test/requirements.txt
python3 -m pip install matplotlib Pillow networkx lxml svgwrite==1.4.3 resvg-py==0.6.0 vcdvcd==2.6.0
python3 seven/test/run.py --vcd
mkdir -p build/waveforms
cp build/contest.vcd build/waveforms/contest.vcd
iverilog -g2012 -s trace_six -o build/trace_six.vvp legacy/riscv_singlefile.v sim/tb_six.sv seven/figures/trace_six.sv
vvp build/trace_six.vvp
python3 seven/figures/instruction.py --six build/six.vcd --seven build/waveforms/contest.vcd
```

### 2. 生成布线数据库和门级波形

六级的[构建脚本](run.sh)读取[约束](core.sdc)，执行综合、布局、时钟树、布线和 GDS 导出，随后检查设计规则和网表等价性。七级沿用[原实现流程](../../seven/README.md#6-实现流程与输出文件)。使用已含最终网表、布局与波形的完整工程归档时，可直接执行第 3 步。

```sh
set -e
bash synth/illustration/run.sh
six=build/six-view/results/nangate45/cpu117_six/base
iverilog -g2012 -Irtl -s tb_route -o build/six-view/route.vvp build/six-view/cells.v "$six/6_final.v" rtl/IM.v rtl/DM.v synth/illustration/tb_route.sv
vvp build/six-view/route.vvp
bash seven/flow/run.sh
bash seven/flow/postroute.sh
```

### 3. 匹配走线并导出动画

KLayout 使用平台目录下的技术 LEF 和标准单元 LEF。网表、DEF、GDS、门级 VCD 必须属于同一次实现。更换综合或物理设计工具版本可能改变网络命名和单元位置。

```sh
set -e
six=build/six-view/results/nangate45/cpu117_six/base
seven=build/orfs/results/sky130hd/cpu117/base
python3 seven/figures/extract_routes.py 6 "$six" build/six-routes.json.gz
python3 seven/figures/extract_routes.py 7 "$seven" build/seven-routes.json.gz
python3 seven/figures/chip.py \
  --six build/six-routes.json.gz "$six/6_final.v" build/six-view/route.vcd \
  --seven build/seven-routes.json.gz "$seven/6_final.v" build/contest.vcd \
  --player build/six.vcd build/waveforms/contest.vcd
```

动画输出到 `seven/figures/`，各观测点的 SVG 和离线页面保存在 `seven/figures/build/`，单文件演示包位于 `docs/CPU117-LW.zip`。
