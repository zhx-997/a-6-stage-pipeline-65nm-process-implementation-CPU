from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import skia as sk

from drawing import Drawing, ramp, limit
from sequence import Run, sec_label


@dataclass(frozen=True)
class Topic:
    name: str
    title: str
    seconds: int
    tabs: tuple


TOPICS = (
    Topic("system", "加载指令在两条流水线中的位置", 28,
          ("取指", "返回", "译码", "执行", "读请求", "数据返回", "写回", "写入完成")),
    Topic("pc", "从程序计数器取得指令字下标", 9, ("取指地址", "选择地址位", "读取指令字")),
    Topic("im", "指令存储器的采样沿", 9, ("发出地址", "六级下降沿", "七级上升沿", "指令进入译码级")),
    Topic("decode", "将指令字拆分为五个字段", 9, ("指令类型", "源寄存器", "立即数", "目的寄存器")),
    Topic("rf", "寄存器堆读出基址", 9, ("选择读端口", "扩展立即数", "锁存操作数")),
    Topic("alu", "计算地址与处理加载相关", 9, ("地址加法", "检测数据相关", "保持后一条指令")),
    Topic("memory", "数据存储器的先写后读", 9, ("存入数据", "发出读请求", "上升沿采样", "返回读数")),
    Topic("forward", "读数前递与分支比较", 9, ("加载数据", "向执行级前递", "比较与重定向")),
    Topic("wb", "选择加载结果并送入写回端口", 9, ("六级选择数据", "七级选择数据", "写回端口")),
    Topic("commit", "上升沿写入目的寄存器", 9, ("确认写使能", "写入寄存器", "核对存储位")),
)


@lru_cache(maxsize=2)
def run(depth):
    return Run(depth)


class Diagram(Drawing):
    def __init__(self, canvas, fonts, k, t):
        super().__init__(canvas, fonts)
        self.a, self.b = run(6), run(7)
        self.topic = TOPICS[k]
        self.k = k
        self.t = min(max(t, 0.), self.topic.seconds-1e-5)
        self.p = self.t/self.topic.seconds
        self.tab = int(self.p*len(self.topic.tabs))
        self.phase = self.p*len(self.topic.tabs)-self.tab

    def rule(self, y, tone=25, weight=2):
        self.path([(47, y), (1553, y)], tone, weight)

    def note(self, text, x=800, y=749, size=33, face="strong", tone=18, maxw=1495):
        self.text(x, y, text, size, face, tone, maxw=maxw)

    def module(self, cx, cy, w, h, title, value="", on=False, fade=False, font="strong"):
        edge = 125 if fade else 17
        fill = 16 if on else 255
        self.box(cx-w/2, cy-h/2, w, h, fill, edge, 2.7 if on else 2.1)
        self.note(title, cx, cy-22 if value else cy, 34, font, 255 if on else edge, w-18)
        if value:
            self.note(value, cx, cy+24, 31, "mono", 255 if on else edge, w-17)

    def moving(self, path, u=None, dashed=False, tip=15, weight=2.4):
        active = u is not None
        self.path(path, 14 if active else 100, weight if active else 1.9, dashed, tip)
        if active and .01 < u < .985:
            self.dot_on(path, u, 12, 8.8)

    def banner(self):
        self.g.clear(sk.ColorWHITE)
        x = 47
        if self.k:
            self.text(x, 51, f"{self.k:02d}", 47, "bold", align="left")
            self.path([(119, 28), (119, 74)], 109, 2)
            x = 149
        self.text(x, 49, self.topic.title, 43, "strong", align="left", maxw=923)
        self.text(1553, 51, f"0x{self.a.pc:04X}     /     {self.a.assembly}",
                  34, "mono", align="right", maxw=508)
        self.rule(96, weight=2.8)
        self.rule(104, 70, 1.35)

    def footer(self):
        n = len(self.topic.tabs)
        span = 1518/n
        for i, s in enumerate(self.topic.tabs):
            x = 47+i*span
            width = span-12
            current = i == self.tab
            self.path([(x, 810), (x+width, 810)], 155, 1.8)
            fraction = limit(self.p*n-i)
            if fraction > 0:
                self.box(x, 807, fraction*width, 6, 15)
            if not self.k:
                s = "完成" if i == 7 else f"第 {i+1} 拍"
            face = "strong" if current else "cn"
            size = 31 if current else 28
            if current:
                self.circle(x+width*.5-self.fonts.width(s, face, size)/2-14, 857, 5.8, 15)
            self.note(s, x+width*.5+(5 if current else 0), 856, size, face, 16 if current else 90, width-16)

    def draw(self):
        self.banner()
        getattr(self, self.topic.name)()
        self.footer()

    def pipeline(self, r, y):
        # Both rows use the same module positions. Only seven-stage IF1 has
        # a pipeline boundary between the PC and the returning instruction.
        xs = (231, 423, 625, 835, 1040, 1241, 1457)
        widths = (136, 158, 168, 126, 155, 152, 186)
        first = self.tab
        c = min(first, r.depth-1)
        done = first >= r.depth
        wb = first == r.depth-1
        fields = list(r.cycles)
        stage = fields[c]
        number = r.cycles[stage]
        self.note(r.name, 91, y-21, 37, "strong")
        self.note(f"{r.trace['period_ps']/1000:g} ns", 91, y+24, 28, "roman")
        am = [0, 0, 1, 2, 3, 4, 5] if r.six else list(range(7))
        labels = ["PC", r.im, "RF", "ALU", r.dm, "MEM2", "WB"]
        above = ["IF" if r.six else "IF1", "" if r.six else "IF2", "ID", "EX", "MEM1", "MEM2", "WB"]
        below = [f"0x{r.pc:04X}", f"[{r.index}]", f"x{r.src}={r.base}", str(r.ea),
                 f"[{r.addr}]", str(r.data), f"x{r.dst}={r.result}"]
        if done:
            below[2] = f"x{r.dst}={r.result}"
        for i in range(len(xs)-1):
            start = xs[i]+widths[i]/2
            end = xs[i+1]-widths[i+1]/2
            mid = .5*(start+end)
            on = first == am[i]
            if r.six and i == 0:
                u = ramp(self.phase, .04, .4) if first == 0 else None
            elif r.six and i == 1:
                u = ramp(self.phase, .42, .965) if first == 0 else None
            else:
                u = ramp(self.phase, .20, .95) if on else None
            self.moving([(start, y), (end, y)], u, tip=11)
            if not (r.six and i == 0):
                self.box(mid-6.5, y-66, 13, 132, 25 if on and self.phase >= .52 else 234, 24, 1.6)
                if u is not None and .02 < u < .98:
                    self.dot_on([(start, y), (end, y)], u, 10, 8.3)
        for i, (x, w) in enumerate(zip(xs, widths, strict=True)):
            on = (not done and am[i] == c) or (done and i == 2)
            gray = 14 if first >= am[i] else 111
            if above[i]:
                cx = (xs[0]+xs[1])/2 if r.six and i == 0 else x
                self.note(above[i], cx, y-94, 33, "bold", 17 if on else 87)
            if r.six and i == 0:
                self.path([(xs[0]-43, y-79), (xs[0]-43, y-72),
                           (xs[1]+43, y-72), (xs[1]+43, y-79)], 74, 1.6)
            if i == 3:
                self.path([(x-63,y-66), (x+64,y-34), (x+64,y+34), (x-63,y+66),
                           (x-63,y+11), (x-53,y), (x-63,y-11)], gray, 2.3, fill=15 if on else 255)
            else:
                self.box(x-w/2, y-50, w, 100, 15 if on else 255, gray, 2.3)
            self.note(labels[i], x, y-18, 32, "bold", 255 if on else gray)
            self.note(below[i], x, y+20, 28, "mono", 255 if on else gray, w-14)
        ret = [(xs[-1],y+50), (xs[-1],y+105), (xs[2],y+105), (xs[2],y+50)]
        self.moving(ret, ramp(self.phase, .09, .975) if wb else None, True, 15, 3.6)
        self.note(f"写回 x{r.dst}    ·    {sec_label(r.trace['edge_ps']['WB'])}", 1033, y+135, 27,
                  "strong" if wb or done else "cn", 14 if wb or done else 92)
        self.text(49, y+109, f"第 {number} 拍写入完成" if done else f"第 {number} 拍   ·   {stage}", 29,
                  "strong", 18, "left")

    def system(self):
        self.pipeline(self.a, 232)
        self.pipeline(self.b, 531)
        self.rule(399, 154, 1.4)
        self.note((
            "两版从各自的取指请求开始计数。六级在下降沿读取指令，七级在上升沿采样字地址。",
            "六级进入译码。七级将返回的指令字与请求时保存的 PC 配对。",
            "六级计算字节地址 76 + 4 = 80。七级从 x29 读出基址 76。",
            "六级向数据存储器提交字下标 20。七级得到相同的字节地址 0x50。",
            "六级读回 171 并前递给分支比较器。七级发出读请求。",
            "六级把 171 写入 x28。七级在 MEM2 接收同一存储字。",
            "七级写回端口给出寄存器号 28 和数据 171，随后的上升沿完成写入。",
            "两版执行同一条 LW，最终均写入 x28 = 0x000000AB。"
        )[self.tab], y=749)

    def strip(self, x, y, w, value, ranges, active, unit=32):
        # Each tuple gives the number of bits, field name and value displayed below.
        if sum(n for n, _, _ in ranges) != unit:
            raise ValueError(ranges)
        dx, bit = w/unit, unit-1
        for j, (size, label, text) in enumerate(ranges):
            on = j in active
            center = x+size*dx/2
            self.note(label, center, y-78, 32, "bold", 14 if on else 73, size*dx-4)
            self.box(x, y-38, size*dx, 76, 18 if on else 255, 18)
            for k in range(size):
                color = 255 if on else 18
                self.note((value >> (bit-k)) & 1, x+(k+.5)*dx, y, min(33, dx*.78), "mono", color)
                if k:
                    self.path([(x+k*dx, y-38), (x+k*dx, y+38)], 91 if on else 167, 1)
            self.note(text, center, y+83, 30, "mono", 13 if on else 70, size*dx+4)
            bit -= size
            x += size*dx

    def pc(self):
        r = self.a
        self.note(f"PC = 0x{r.pc:08X}", y=173, size=40, face="mono")
        self.strip(56, 327, 1488, r.pc, [(20, "PC[31:12]", "0x00002"),
                  (10, "PC[11:2]", f"{r.index}"), (2, "[1:0]", "0")], [1] if self.tab else [])
        self.module(287, 579, 415, 134, "程序计数器", f"0x{r.pc:04X}", self.tab == 0)
        self.module(797, 579, 351, 134, "指令字下标", f"addr = {r.index}", self.tab == 1)
        self.module(1319, 579, 433, 134, "核外指令存储器", f"0x{r.opcode:08X}", self.tab == 2)
        self.moving([(495,579), (621,579)], ramp(self.p,.14,.41))
        self.moving([(973,579), (1102,579)], ramp(self.p,.56,.93))
        self.note("指令存储器按 32 位字编址。PC 的第 11 至 2 位选择 1024 个存储字中的第 32 号字。")

    def im(self):
        r, s = self.a, self.b
        for d, y in ((r, 242), (s, 523)):
            self.note(d.name, 120, y-6, 40)
            self.note(d.im, 120, y+46, 34, "bold")
            xs = [273, 573, 873, 1173, 1473]
            points = [(xs[0]-41, y+19)]
            for j, x in enumerate(xs):
                level = y-31 if j%2 == 0 else y+19
                points.extend([(x, points[-1][1]), (x, level)])
                self.path([(x, y-53), (x, y+125)], 151, 1.3, True)
            points.append((1535, y-31))
            self.path(points, 19, 3.2)
            n = 1 if d.six else 2
            end = 2 if d.six else 4
            first = "IF" if d.six else "IF1"
            t = d.trace["edge_ps"][first]-d.trace["period_ps"]
            for j in [0, n, end]:
                self.note(sec_label(t+j*d.trace["period_ps"]/2), xs[j], y-81, 29, "roman")
            self.note("发出地址", xs[0]+19, y+76, 29)
            self.note("采样", xs[n], y+76, 29)
            self.note("锁存", xs[end], y+76, 29)
            self.path([(xs[n]+51, y+75), (xs[end]-53, y+75)], 21, 2.4, tip=15)
            self.note("半周期  5 ns" if d.six else "一周期  12.50 ns",
                      .5*(xs[n]+xs[end]), y+129, 28)
            advance = 4*self.p
            xpos = min(xs[end], xs[0]+advance*300)
            self.path([(xpos, y-49), (xpos, y+28)], 10, 4.1)
            self.circle(xpos, y+28, 7.3, 10)
            if advance >= n:
                self.circle(xs[n], y-6, 9, 15, 255, 2)
        self.rule(414, 142, 1.6)
        self.note("两行各以本版时钟为基准。六级在下降沿采样，七级用相邻两个上升沿分隔请求与锁存。")

    def decode(self):
        r = self.a
        fields = [(12, "imm[11:0]", f"+{r.imm}"), (5, "rs1", f"x{r.src}"), (3, "funct3", "010"),
                  (5, "rd", f"x{r.dst}"), (7, "opcode", "0000011")]
        names = (("加载一个字", "LW"), ("基址寄存器", f"x{r.src}"),
                 ("字节偏移量", f"+{r.imm}"), ("写回寄存器", f"x{r.dst}"))
        self.note(f"0x{r.opcode:08X}", y=173, size=41, face="mono")
        self.strip(56, 332, 1488, r.opcode, fields, [(2,4), (1,), (0,), (3,)][self.tab])
        for i, (label, value) in enumerate(names):
            x = 232+379*i
            self.module(x, 579, 320, 144, label, value, i == self.tab)
        self.note(("操作码 0000011 选择加载指令，funct3 = 010 指定 32 位字。",
                   "rs1 位于第 19 至 15 位。寄存器堆从读端口 A 取得 x29 的内容。",
                   "指令最高 12 位是立即数。符号扩展到 32 位后，偏移量为 4 字节。",
                   "rd 位于第 11 至 7 位。寄存器号 28 随加载指令逐级传到写回端口。")[self.tab])

    def rf(self):
        a, b = self.a, self.b
        self.note("译码输出", 231, 178, 35)
        self.note("组合逻辑", 775, 178, 35)
        self.note("ID/EX 寄存器", 1342, 178, 35)
        for j, (y, field, raw, label, converted, name) in enumerate([
                (317, "rs1", f"{a.src:05b}", "读端口 A", f"x{a.src} = {a.base}", "基址"),
                (531, "imm[11:0]", f"{a.imm:012b}", "符号扩展", f"0x{a.imm:08X}", "字节偏移量")]):
            self.module(231, y, 345, 132, field, raw, self.tab == j, font="bold")
            self.module(775, y, 383, 132, label, converted, self.tab == j)
            result = a.base if j == 0 else a.imm
            self.module(1342, y, 353, 132, name, f"0x{result:08X}", self.tab == 2)
            u = ramp(self.phase, .04, .91)
            self.moving([(404,y), (583,y)], u if self.tab == j else None)
            self.moving([(967,y), (1165,y)], u if self.tab == 2 else None)
        s = "    /    ".join(f"{r.name}第 {r.cycles['ID']} 拍   {sec_label(r.trace['edge_ps']['ID'])}"
                             for r in (a, b))
        self.note(s, y=668, size=31, face="cn")
        self.note("ID/EX 在上升沿同时保存操作数和目的寄存器号。执行级用这两个操作数计算访存地址。")

    def alu(self):
        r, s = self.a, self.b
        self.module(206, 225, 295, 109, "基址", f"x{r.src} = {r.base}", self.tab == 0)
        self.module(206, 393, 295, 109, "偏移量", f"imm = {r.imm}", self.tab == 0)
        op = [(519,153), (768,242), (768,376), (519,465), (519,335), (549,309), (519,284)]
        on = self.tab == 0
        self.path(op, 16, 2.6, fill=15 if on else 255)
        self.note("ALU", 650, 277, 41, "bold", 255 if on else 15)
        self.note(f"{r.base} + {r.imm}", 650, 343, 34, "mono", 255 if on else 15)
        for y in (225, 393):
            self.moving([(354,y), (519,y)], ramp(self.phase, .06, .51) if on else None)
        self.moving([(768,309), (914,309)], ramp(self.phase, .47, .96) if on else None)
        self.module(1229, 309, 628, 172, "EX/MEM1 锁存字节地址", f"0x{r.ea:08X}  ({r.ea})")
        self.rule(508, 142, 1.6)
        for j, (x, w, name, value) in enumerate([
                (280, 430, "EX 级的 LW", f"rd = x{r.dst}"),
                (795, 419, "ID 级的 BEQ", f"rs2 = x{r.dst}"),
                (1315, 450, "译码停顿一拍", "stall = 1")]):
            self.module(x, 614, w, 120, name, value, self.tab == (1 if j < 2 else 2))
        self.note("=", 540, 614, 57, "bold", 16 if self.tab >= 1 else 135)
        self.moving([(1005,614), (1090,614)], ramp(self.phase,.03,.95) if self.tab == 2 else None)
        self.note(("加法器给出字节地址 0x50。此时加载数据尚未从存储器返回。",
                   f"六级第 {r.cycles['EX']} 拍、七级第 {s.cycles['EX']} 拍，后一条 BEQ 需要读取 LW 的目的寄存器。",
                   "LW 继续进入 MEM1。BEQ 在 ID 多停留一拍，下一拍 EX 空闲。")[self.tab])

    def memory(self):
        r, s = self.a, self.b
        store = r.trace["store"]
        self.text(51, 174, "先写入同一地址", 35, "strong", align="left")
        self.text(1549, 174, f"0x{store['pc']:04X}   sw x27, 4(x29)", 33, "mono", align="right")
        self.module(259, 301, 414, 136, "写数据", f"x27 = {store['data']}", self.tab == 0)
        self.module(792, 301, 377, 136, "核外数据存储器", f"DM[{store['addr']}] = {store['data']}",
                    self.tab == 2)
        self.module(1333, 301, 429, 136, "读数据", f"0x{r.data:08X}", self.tab == 3)
        self.moving([(466,301), (603,301)], ramp(self.p,.03,.24))
        self.moving([(981,301), (1118,301)], ramp(self.p,.73,.96))
        self.text(53, 451, "随后读出", 35, "strong", align="left")
        self.text(1549, 451, f"0x{r.pc:04X}   {r.assembly}", 33, "mono", align="right")
        self.module(259, 572, 414, 130, "字节地址", f"0x{r.ea:08X}", self.tab == 1)
        self.module(792, 572, 377, 130, "地址位 [11:2]", f"addr = {r.addr}", self.tab == 1)
        self.moving([(466,572), (603,572)], ramp(self.p,.26,.46))
        self.moving([(792,507), (792,369)], ramp(self.p,.44,.70))
        self.note("读请求采样沿", 1333, 524, 31)
        for j, d in enumerate((r, s)):
            self.note(f"{d.name}    {sec_label(d.trace['edge_ps']['MEM1'])}", 1333, 578+47*j, 29, "cn")
        self.note((f"六级第 {store['cycle']} 拍、七级第 {s.trace['store']['cycle']} 拍，SW 把 171 写入第 20 号字。",
                   "LW 忽略字节地址的低两位。0x50 右移两位得到 0x14，即十进制 20。",
                   "MEM1 发出地址。两版数据存储器均在随后的上升沿采样读请求。",
                   "SW 与 LW 之间没有其他写操作。MEM2 接收到的 32 位字为 0x000000AB。")[self.tab])

    def forward(self):
        a = self.a
        self.note(f"0x{a.pc+4:04X}    beq x27, x28, +16", y=170, size=35, face="mono")
        self.module(265, 334, 422, 134, "MEM2 加载读数", f"0x{a.data:08X}", self.tab == 0)
        self.module(265, 571, 422, 134, "MEM2/WB 寄存器", str(a.data))
        self.module(799, 334, 343, 134, "前递操作数 B", f"B = {a.data}", self.tab == 1)
        self.module(799, 571, 343, 134, "操作数 A", f"x27 = {a.regs['MEM2']['A']}")
        self.moving([(265,401), (265,504)], ramp(self.p,.18,.58))
        self.moving([(476,334), (627,334)], ramp(self.p,.27,.59))
        self.note("前递", 551, 296, 27)
        for y, pin in ((334, 412), (571, 492)):
            self.moving([(971,y), (1064,y), (1064,pin), (1156,pin)], ramp(self.p,.58,.8))
        self.module(1351, 452, 389, 166, "EX 分支比较", "171 = 171", self.tab == 2)
        self.note(f"PC = 0x{a.target:04X}", 1351, 605, 35, "mono")
        self.note(("同一个读数分成两路。一路送入写回寄存器，另一路直接供执行级使用。",
                   "BEQ 的第二个源寄存器是 x28。前递选择器用 MEM2 的读数代替先前读出的操作数。",
                   "两个操作数相等。分支目标按 BEQ 自身的地址计算，0x2084 + 16 = 0x2094。")[self.tab])

    def wb(self):
        for index, (r, y) in enumerate(((self.a, 272), (self.b, 567))):
            self.note(r.name, 104, y-20, 38)
            self.note(f"{r.cycles['MEM2']} 至 {r.cycles['WB']} 拍", 106, y+31, 26, "cn", 177)
            text = (("访存返回", "RD"), ("级间寄存器", "DR_WB"),
                    ("写回选择器", "WDSel_WB = 01"), ("写回端口", "WD = 171")) if r.six else (
                ("访存返回", "dm_rdata"), ("MEM2 选择器", "q_load = 1"),
                ("级间寄存器", "w_data"), ("提交端口", "retire_data = 171"))
            xs = (329, 661, 985, 1365)
            widths = (244, 268, 276, 370)
            for j, (x, w, (name, val)) in enumerate(zip(xs, widths, text, strict=True)):
                selected = (j == 3 and self.tab == 2) or (self.tab == index and j == (2 if r.six else 1))
                self.module(x, y, w, 154, name, val, selected)
                if j < 3:
                    f = self.phase*3-j if self.tab == index else -1.
                    self.moving([(x+w/2,y), (xs[j+1]-widths[j+1]/2,y)], ramp(f, .04,.98) if f > 0 else None)
        self.rule(419, 148, 1.4)
        self.note(("六级先保存存储器读数。WB 选择器根据 WDSel_WB 选中 DR_WB。",
                   "七级在 MEM2 选定加载数据，再由 w_data 把结果送到写回端口。",
                   "两版写回端口均给出目的寄存器号 28 和数据 171。在下一上升沿，寄存器堆执行写入。")[self.tab])

    def commit(self):
        a, b = self.a, self.b
        on = self.p >= .5
        for r, y in ((a, 233), (b, 451)):
            cycle = r.cycles["WB"]
            edge = r.trace["edge_ps"]["WB"]
            self.note(r.name, 111, y-22, 38)
            self.note(f"第 {cycle} 拍", 111, y+26, 27, "cn")
            self.module(407, y, 411, 125, "写使能", "RFWrite_WB = 1" if r.six else "rf.commit = 1",
                        not on)
            self.moving([(613,y), (967,y)], ramp(self.p,.22,.55))
            self.note(sec_label(edge), 790, y-46, 31, "roman")
            self.note("上升沿", 790, y+43, 28, "cn")
            self.module(1257, y, 580, 125, "目的寄存器的存储单元",
                        f"Q[28] = 0x{r.result:08X}" if on else "Q[28] = X", on)
        self.note("x28[31:0]", 172, 621, 31, "mono")
        for i, val in enumerate(a.core["write"]["bits"]):
            x = 315+i*38
            self.box(x, 591, 38, 61, 17 if on and val == "1" else 255, 19, 1.8)
            self.note(val if on else "X", x+19, 621, 31, "mono", 255 if on and val == "1" else 18)
        self.note(("两版的 x28 存储单元此前均为未知态 X。七级另用 written 位控制未写寄存器的读出。",
                   "写地址、数据和写使能在同一上升沿生效，32 个触发器同时更新。",
                   "写入后第 7、5、3、1、0 位为 1，合计 128 + 32 + 8 + 2 + 1 = 171。")[self.tab])


def grayscale(fonts, k, t, width):
    height = width*9//16
    pixels = np.empty((height, width), dtype="u1")
    shape = sk.ImageInfo.Make(width, height, sk.ColorType.kGray_8_ColorType, sk.AlphaType.kOpaque_AlphaType)
    surface = sk.Surface.MakeRasterDirect(shape, pixels, width)
    g = surface.getCanvas()
    g.scale(width/1600, height/900)
    Diagram(g, fonts, k, t).draw()
    surface.flushAndSubmit()
    return pixels


def vector(fonts, k, t, path):
    stream = sk.FILEWStream(str(path))
    g = sk.SVGCanvas.Make(sk.Rect.MakeWH(1600, 900), stream, sk.SVGCanvas.kConvertTextToPaths_Flag)
    Diagram(g, fonts, k, t).draw()
    del g
    stream.flush()
