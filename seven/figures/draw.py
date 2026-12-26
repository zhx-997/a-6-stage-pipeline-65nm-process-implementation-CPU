# Run from the repository root after the Icarus simulations.
from itertools import groupby
from pathlib import Path
import math
import argparse
import shutil
import subprocess

import svgwrite
from vcdvcd import VCDVCD

HERE = Path(__file__).resolve().parent
INK = "#102c45"
MUTED = "#425b70"
BLUE = "#175694"
TEAL = "#006d68"
ORANGE = "#a0400c"
PALE = "#eaf3fb"
ICE = "#e2f5f0"
SAND = "#fff0df"
LINE = "#bccdd9"
WHITE = "#ffffff"
FONT = "Microsoft YaHei, Noto Sans CJK SC, PingFang SC, sans-serif"
MONO = "Consolas, DejaVu Sans Mono, monospace"


class Figure:
    def __init__(self, name, height, title):
        self.d = svgwrite.Drawing(str(HERE / (name + ".svg")), size=(1260, height),
                                  viewBox=f"0 0 1260 {height}", debug=False)
        self.d.set_desc(title=title)
        self.box(0, 0, 1260, height, WHITE, WHITE, 0, 0)

    def box(self, x, y, w, h, fill=WHITE, edge=LINE, rad=9, sw=2):
        self.d.add(self.d.rect(insert=(x, y), size=(w, h), rx=rad, fill=fill,
                               stroke=edge, stroke_width=sw))

    def text(self, x, y, s, size=24, color=INK, bold=False, mono=False, align="middle"):
        self.d.add(self.d.text(str(s), insert=(x, y + size * .34), fill=color,
                               font_family=MONO if mono else FONT, font_weight="bold" if bold else "normal",
                               font_size=size, text_anchor=align))

    def wire(self, coords, color=INK, width=3, arrow=True, dash="none"):
        self.d.add(self.d.polyline(coords, fill="none", stroke=color, stroke_width=width,
                                   stroke_linejoin="round", stroke_dasharray=dash))
        if arrow:
            x, y = coords[-1]
            a, b = coords[-2]
            angle = math.atan2(y - b, x - a)
            u, v = math.cos(angle), math.sin(angle)
            self.d.add(self.d.polygon([(x, y), (x-14*u+7*v, y-14*v-7*u),
                                       (x-14*u-7*v, y-14*v+7*u)], fill=color))

    def dot(self, x, y, color=TEAL):
        self.d.add(self.d.circle(center=(x, y), r=5.4, fill=color))

    def save(self):
        self.d.save(pretty=True)


def overview():
    f = Figure("pipeline", 625, "CPU117 七级流水线与两组同步存储器接口")
    cols = [99, 276, 453, 630, 807, 984, 1161]
    for x, title in [(187.5, "同步指令存储器  IM7"), (895.5, "同步数据存储器  DM7")]:
        f.box(x-161, 16, 322, 78, "#f4f7fa", MUTED)
        f.text(x, 39, title, 25, INK, True)
        f.text(x, 73, "核外  /  1,024 × 32 位", 22, MUTED)
    for x, s, up in [(99, "字地址、读使能", True), (276, "返回指令", False),
                     (807, "读写请求", True), (984, "读数据", False)]:
        f.wire([(x, 177 if up else 94), (x, 94 if up else 177)], BLUE)
        f.box(x-82, 119, 164, 34, WHITE, WHITE, 0, 0)
        f.text(x, 135, s, 22, BLUE)
    f.box(377, 16, 329, 121, SAND, "#e3b285")
    f.text(541, 42, "加载后停顿  /  stall", 24, ORANGE, True)
    f.text(541, 77, "IF1、IF2、ID 保持一拍", 23, INK)
    f.text(541, 109, "下拍 EX 无有效指令", 23, INK)
    for x in (453, 630):
        f.wire([(x, 177), (x, 137)], ORANGE, 3, True, "8 5")
    f.text(1161, 43, "提交接口", 25, INK, True)
    f.text(1161, 79, "retire_*", 23, BLUE, True, True)
    f.wire([(1161, 177), (1161, 102)], BLUE)
    stages = [
        ("IF1", "取指请求", "PC 与预测", "pc", "im_read"),
        ("IF2", "取指返回", "指令配对", "f_pc", "im_data"),
        ("ID", "译码", "读寄存器", "立即数", "预选前递"),
        ("EX", "执行", "运算与比较", "a   b", "actual"),
        ("MEM1", "访存请求", "地址与数据", "dm_addr", "dm_wdata"),
        ("MEM2", "访存返回", "结果选择", "dm_rdata", "m2_value"),
        ("WB", "写回", "按序提交", "w_rd", "w_data")
    ]
    for j, (x, info) in enumerate(zip(cols, stages)):
        color = BLUE if j < 2 else TEAL if j in (4, 5) else INK
        f.box(x-73, 177, 146, 228, WHITE, color, 9, 2.8)
        f.box(x-73, 177, 146, 89, color, color, 9, 0)
        f.box(x-73, 248, 146, 18, color, color, 0, 0)
        f.text(x, 202, info[0], 33, WHITE, True, True)
        f.text(x, 242, info[1], 25, WHITE, True)
        f.text(x, 295, info[2], 23, INK, True)
        f.text(x, 338, info[3], 23, MUTED, mono=(j != 2))
        f.text(x, 374, info[4], 23, MUTED, mono=(j != 2))
        if j < 6:
            f.wire([(x+73, 299), (cols[j+1]-74, 299)], INK, 3.5)
    f.wire([(594,405), (594,475), (99,475), (99,405)], ORANGE, 4, True, "10 6")
    f.text(270, 448, "纠正取指地址，更新预测器", 24, ORANGE, True)
    f.wire([(1124,405), (1124,475), (666,475), (666,405)], TEAL, 4)
    for x in (807,984):
        f.wire([(x,405), (x,475)], TEAL, 4, False)
        f.dot(x,475)
    f.text(891, 506, "三路前递到 EX，优先选最近的结果", 23, TEAL, True)
    f.wire([(1193,405), (1193,562), (454,562), (454,485)], BLUE, 3.6, False)
    f.d.add(f.d.path(d="M 454 485 C 440 485 440 465 454 465", stroke=BLUE, fill="none", stroke_width=3.6))
    f.wire([(454,465), (454,405)], BLUE, 3.6)
    f.text(822, 593, "写回寄存器堆  /  WB 与 ID 同拍读写时直接旁路", 23, BLUE, True)
    f.save()


def operand_path():
    f = Figure("load-path", 472, "从数据存储器读出 171 后，比较和写回分别在两拍完成")
    def block(x, y, w, title, sub, color, bg):
        f.box(x,y,w,98,bg,color)
        f.text(x+w/2,y+30,title,26,color,True)
        f.text(x+w/2,y+68,sub,23,INK)
    block(22,157,238,"MEM1  发出读请求","字地址 20",BLUE,PALE)
    block(331,157,235,"MEM2  收到数据","m2_value = 171",TEAL,ICE)
    block(675,89,251,"EX  执行 beq","171 与 171 比较",TEAL,ICE)
    block(997,89,240,"纠正取指地址","目标 0x2094",ORANGE,SAND)
    block(675,306,251,"WB  提交 lw","x28 写回 171",BLUE,PALE)
    f.text(141,119,"第 579 拍",25,BLUE,True)
    f.text(449,119,"第 580 拍",25,TEAL,True)
    f.text(800,267,"第 581 拍",25,BLUE,True)
    f.wire([(260,206),(331,206)],BLUE,4)
    f.wire([(566,206),(617,206),(617,139),(675,139)],TEAL,4)
    f.wire([(617,206),(617,355),(675,355)],BLUE,4)
    f.dot(617,206)
    f.text(580,66,"同拍前递给 b",23,TEAL,True)
    f.text(580,277,"锁存",22,BLUE,True)
    f.text(802,24,"a 来自 x27",23,INK,True)
    f.wire([(801,46),(801,89)],INK)
    f.wire([(926,139),(997,139)],ORANGE,4)
    f.text(1115,230,"redirect = 1",23,ORANGE,True,True)
    f.text(1090,343,"retire_rd = 28",23,BLUE,True,True)
    f.text(1090,376,"retire_valid = 1",23,BLUE,True,True)
    f.text(27,326,"lw   x28, 4(x29)",28,INK,True,True,"start")
    f.text(27,375,"beq  x27, x28, +16",28,INK,True,True,"start")
    f.wire([(26,427),(1234,427)],LINE,2,False)
    f.text(630,448,"同一个读数分两路走。比较器在第 580 拍用到它，下一拍才看到写回信号。",22,MUTED)
    f.save()


def predict_path():
    f = Figure("prediction", 490, "以循环出口为例说明预测检查与取指恢复")
    def node(x, y, w, title, sub, color=INK, bg=WHITE):
        f.box(x,y,w,92,bg,color)
        f.text(x+w/2,y+26,title,25,color,True)
        f.text(x+w/2,y+64,sub,23,INK)
    node(22,24,245,"取指 PC","0x2060",BLUE,PALE)
    node(341,24,330,"索引 PC[4:2] = 0","标签与 PC[31:5] 匹配",BLUE,PALE)
    node(742,24,490,"方向位为 1，沿用上次跳转目标","目标字段末尾补 00，预测 0x2058",BLUE,PALE)
    f.wire([(267,70),(341,70)],BLUE)
    f.wire([(671,70),(742,70)],BLUE)
    node(22,194,245,"执行 bne","x3 = x5 = 192",TEAL,ICE)
    node(341,194,330,"实际不跳转","PC + 4 = 0x2064",TEAL,ICE)
    node(742,194,490,"第 567 拍  /  比较两个地址","0x2058 与 0x2064 不同",ORANGE,SAND)
    f.wire([(267,240),(341,240)],TEAL)
    f.wire([(671,240),(742,240)],TEAL)
    f.wire([(987,116),(987,194)],BLUE)
    f.text(968,153,"随指令传到 EX",22,BLUE,False,False,"end")
    f.text(22,151,"循环最后一轮，两个操作数相等。",23,MUTED,False,False,"start")
    node(22,377,362,"更新第 0 项","方向位改为 0",BLUE,PALE)
    node(441,377,364,"清除错误路径","f_valid、d_valid、x_valid 清零",ORANGE,SAND)
    node(862,377,370,"从正确地址取指","第 568 拍  /  PC = 0x2064",TEAL,ICE)
    f.wire([(144,286),(144,377)],BLUE,3,True,"9 5")
    f.text(163,332,"按实际方向更新",22,BLUE,False,False,"start")
    f.wire([(987,286),(987,332),(623,332),(623,377)],ORANGE)
    f.wire([(987,332),(1047,332),(1047,377)],ORANGE)
    f.dot(987,332,ORANGE)
    f.save()


class Capture:
    def __init__(self, path):
        self.name = path.stem
        v = VCDVCD(str(path))
        assert float(v.timescale["timescale"]) == 1e-12
        scope = "tb_seven.board.U_Core."
        self.signals = {s[len(scope):].partition("[")[0]: v[s] for s in v.signals
                        if s.startswith(scope) and "." not in s[len(scope):]}
        released = self.signals["rst"].tv[-1]
        assert released[1] == "0"
        self.ticks = [t for t, level in self.signals["clk"].tv if level == "0" and t > released[0]]
        assert all(b-a == 12500 for a,b in zip(self.ticks, self.ticks[1:]))

    def read(self, signal, cycle):
        val = self.signals[signal][self.ticks[cycle - 1]]
        return None if set(val) - {"0", "1"} else int(val, 2)

    def expect(self, cycle, **values):
        for s, expected in values.items():
            observed = self.read(s, cycle)
            if observed != expected:
                raise ValueError((self.name, cycle, s, observed, expected))


def wave(s, file, start, count, highlight, event, rows):
    # Every column is one period, centred on the falling sampling edge.
    # Data rows show sampled values, including held data unless a guard masks them.
    left, right, rh = 230, 1234, 49
    dx = (right - left) / count
    cycles = range(start, start + count)
    height = 172 + rh * (1 + len(rows))
    f = Figure(file, height, event)
    f.text(24,33,event,29,INK,True,False,"start")
    f.text(1234,33,f"{s.name}   /   RTL",22,MUTED,True,True,"end")
    f.wire([(24,62),(right,62)],LINE,2,False)
    f.text(24,91,"下降沿采样",23,MUTED,True,False,"start")
    for i,c in enumerate(cycles):
        x = left + dx*i
        shade = SAND if c == highlight else "#f1f6fa" if i%2 == 0 else WHITE
        f.box(x,68,dx,height-132,shade,WHITE,0,0)
        f.text(x+dx/2,91,str(c),27,ORANGE if c==highlight else INK,True,True)
    for i in range(count+1):
        f.wire([(left+i*dx,111),(left+i*dx,height-64)],LINE,1.4,False,"4 5")
    for j, item in enumerate(["clk"] + rows):
        signal, _, guard = item.partition("@")
        signal, _, fmt = signal.partition(":")
        y = 137 + j*rh
        bit = int(s.signals[signal].size) == 1
        f.text(24,y,signal,25,INK,True,True,"start")
        if bit:
            levels = [s.read(signal,c) for c in cycles]
            assert all(t in (0,1) for t in levels)
            color = ORANGE if signal in ("stall","redirect","fault","trap") else TEAL
            if signal == "clk":
                color = MUTED
                levels = [1,0]*count
                for c in cycles:
                    assert s.signals["clk"][s.ticks[c-1]-1] == "1" and s.read(signal,c) == 0
            delta = (right-left)/len(levels)
            pts = []
            for i,b in enumerate(levels):
                x = left + delta*i
                if b and signal != "clk":
                    f.box(x,y-12,delta,24,"#ffe2bc" if color == ORANGE else "#c5e9e2",WHITE,0,0)
                pts += [(x,y+12-24*b), (x+delta,y+12-24*b)]
            f.wire(pts,color,3.5,False)
            continue
        values = []
        for c in cycles:
            x = s.read(signal,c)
            if guard and not any(all(s.read(g,c) == 1 for g in term.split("&")) for term in guard.split("|")):
                val = "—"
            elif x is None:
                val = "X"
            elif fmt == "d":
                val = str(x)
            elif fmt == "s":
                val = str(x-2**32 if x>=2**31 else x)
            elif fmt == "sel":
                val = f"{x:04b}"
            else:
                val = f"{x:0{int(fmt)}X}"
            values.append(val)
        pos = 0
        for val, group in groupby(values):
            span = len(list(group))
            x1, x2 = left + dx*pos, left + dx*(pos+span)
            pos += span
            idle = val in ("—","X")
            color = MUTED if idle else BLUE
            pts = [(x1,y),(x1+9,y-17),(x2-9,y-17),(x2,y),(x2-9,y+17),(x1+9,y+17)]
            f.d.add(f.d.polygon(pts,fill="#f7f9fb" if idle else PALE,
                                stroke=LINE if idle else color,stroke_width=1.8))
            f.text((x1+x2)/2,y,val,24 if len(val)>6 else 26,color,not idle,True)
    note = "每列 12.50 ns，列中点为下降沿。PC 和指令字用十六进制，短横线省略无效值。"
    if file in ("jump","stores"):
        note = "每列 12.50 ns，列中点为下降沿。PC 用十六进制，数据口的字地址和写入值用十进制。"
    if file == "bypass":
        note = "每列 12.50 ns，列中点为下降沿。PC 用十六进制，sel_b 用二进制，数据用有符号十进制。"
    f.text(24,height-30,note,22,MUTED,False,False,"start")
    f.save()


def waveforms(root):
    t = Capture(root / "contest.vcd")
    t.expect(1,pc=0x2004, f_pc=0x2000, im_data=0x07b06b93, d_valid=0)
    t.expect(2,d_pc=0x2000, insn=0x07b06b93, f_pc=0x2004)
    t.expect(6,retire_rd=23, retire_data=123)
    t.expect(8,x_pc=0x2014, a=12, b=8, result=20)
    t.expect(11,retire_rd=11, retire_data=20)
    for n, addr, data in [(21,1,4),(22,0,12),(23,1,0),(574,20,171)]:
        t.expect(n,dm_write=1,dm_addr=addr,dm_wdata=data)
    t.expect(26,retire_rd=5, retire_data=12)
    t.expect(27,retire_rd=5, retire_data=192)
    t.expect(567, x_pc=0x2060, x_pred=0x2058, actual=0x2064, taken=0)
    t.expect(574, x_pc=0x2070, m_pc=0x206c, redirect=1, actual=0x2080)
    t.expect(578, stall=1, d_pc=0x2084, x_pc=0x2080)
    t.expect(579, x_valid=0, x_pc=0x2084, dm_read=1, dm_addr=20)
    t.expect(580, x_valid=1, x_pc=0x2084, a=171, b=171, sel_b=2, m2_value=171, redirect=1)
    t.expect(581, retire_valid=1, retire_data=171, retire_rd=28)
    t.expect(582, retire_valid=0)
    t.expect(583, retire_valid=1, retire_pc=0x2084, retire_rd=0)
    t.expect(587, fault=1, retire_pc=0x2094)
    assert [c for c in range(1,584) if t.read("redirect",c)] == [27,567,574,580]
    assert [c for c in range(1,584) if t.read("stall",c)] == [578]
    assert sum(t.read("retire_valid",c) for c in range(1,584)) == 568
    wave(t,"fetch",1,6,2,"取指返回与对应的 PC 一起进入译码级",
         ["pc:4","f_pc:4@f_valid","im_data:8@f_valid","d_valid","d_pc:4@d_valid","insn:8@d_valid",
          "retire_valid","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"add",6,6,8,"加法的两个操作数与写回结果（十进制）",
         ["x_pc:4@x_valid","a:d@x_valid","b:d@x_valid","result:d@x_valid","retire_pc:4@retire_valid",
          "retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"stores",21,7,23,"同一个字先写 4 再写 0（数据为十进制）",
         ["m_pc:4@m_valid","dm_write","dm_read","dm_addr:d@dm_read|dm_write","dm_wdata:d@dm_write",
          "stall","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"exit",565,7,567,"最后一轮循环，预测跳转而实际顺序执行",
         ["x_valid","x_pc:4@x_valid","x_pred:4@control","actual:4@control","redirect",
          "im_read","pc:4","d_valid","f_valid"])
    wave(t,"jump",572,6,574,"跳转纠错与前一条存储指令同时发生",
         ["x_pc:4@x_valid","redirect","actual:4@control","im_read","m_pc:4@m_valid",
          "dm_write","dm_addr:d@dm_write","dm_wdata:d@dm_write"])
    wave(t,"load-branch",578,6,580,"加载后的停顿、前递和写回（数据为十进制）",
         ["stall","x_pc:4","x_valid","dm_read","m2_value:d@q_valid&q_load",
          "a:d@x_valid","b:d@x_valid","redirect","retire_valid","retire_pc:4@retire_valid",
          "retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"drain",582,6,584,"测试结束时，最后一条分支先于故障标志提交",
         ["x_pc:4@x_valid","trap","im_read","stopping","retire_valid","retire_pc:4@retire_valid|fault","fault"])
    u = Capture(root / "bypass.vcd")
    u.expect(6,x_pc=0x200c,b=0xfffffffd,sel_b=1)
    u.expect(7,dm_addr=3,dm_write=1,dm_wdata=0xfffffffd)
    wave(u,"bypass",4,6,6,"三次写 x2 后选取最近的值（有符号十进制）",
         ["x_pc:4@x_valid","m_result:s@m_valid","m2_value:s@q_valid","w_data:s@w_valid",
          "sel_b:sel@x_valid","b:s@x_valid","dm_write","dm_wdata:s@dm_write"])
    v = Capture(root / "retarget.vcd")
    v.expect(6,x_pc=0x200c,actual=0x2018)
    v.expect(15,x_pc=0x200c,x_pred=0x2018,actual=0x2028,redirect=1)
    wave(v,"retarget",13,6,15,"同一条 jalr 第二次执行时目标地址改变",
         ["pc:4","d_pc:4@d_valid","x_valid","x_pc:4@x_valid","x_pred:4@control",
          "actual:4@control","redirect","im_read"])
    q = Capture(root / "immediate.vcd")
    assert not any(q.read("stall",c) for c in range(1,12))
    wave(q,"immediate",3,6,3,"立即数和目的寄存器号相同，流水线继续前进",
         ["d_pc:4@d_valid","rs2:d@d_valid","use_b","x_pc:4@x_valid","x_rd:d@x_valid",
          "x_load","stall","retire_data:d@retire_valid"])


def capture():
    build = Path("build").resolve()
    root = build / "waveforms"
    for name, commits, accesses, stop in [
        ("contest",568,6,0x2094), ("immediate",6,3,0x2018),
        ("bypass",17,8,0x2044), ("retarget",9,2,0x2030)
    ]:
        job = root / name
        dest = job / "build" / name
        dest.mkdir(exist_ok=True, parents=True)
        for item in ("im", "dm", "trace", "bus"):
            shutil.copyfile(build/name/(item+".hex"), dest/(item+".hex"))
        subprocess.run(["vvp",build/"rtl.vvp",f"+NAME={name}",f"+COUNT={commits}",
                        f"+ACCESSES={accesses}",f"+STOP={stop}","+VCD"],cwd=job,check=True)
        shutil.copyfile(job/"build/contest.vcd",root/(name+".vcd"))
    return root


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--vcd-dir", type=Path, help="Read existing VCDs instead of running the testbench")
    source = args.parse_args().vcd_dir
    waveforms(capture() if source is None else source)
    overview()
    operand_path()
    predict_path()
