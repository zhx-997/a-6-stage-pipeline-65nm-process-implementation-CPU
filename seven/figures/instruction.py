# Replay one dynamic instruction in the CPU117 competition program.
import argparse
from dataclasses import dataclass
from pathlib import Path

from vcdvcd import VCDVCD

from motion import (BLUE, INK, MONO, MUTE, RED, ROMAN, RULE, RUST, WHITE,
                    Plate, ease, export)

PC = 0x2080
WORD = 0x004EAE03
TEAL = "#007260"
SOFT = "#E5F1FC"
MINT = "#DDF4EF"
GREY = "#F1F5F8"
SAND = "#FFF1E6"
SIX = ("IF", "ID", "EX", "MEM1", "MEM2", "WB")
SEVEN = ("IF1", "IF2", *SIX[1:])


class Trace:
    """Sample settled RTL values at falling edges and check the next register edge."""

    def __init__(self, path, depth):
        data = VCDVCD(str(path))
        six = depth == 6
        prefix = "trace_six.test.dut." if six else "tb_seven.board.U_Core."
        self.s = {name[len(prefix):].partition("[")[0]: data[name]
                  for name in data.signals if name.startswith(prefix)}
        if six:
            self.s["x28"] = data["trace_six.x28[31:0]"]
        release, value = self.s["rst"].tv[-1]
        if value != "0" or float(data.timescale["timescale"]) != 1e-12:
            raise ValueError("Expected a released reset and a 1 ps VCD time unit")
        self.ticks = [t for t, b in self.s["clk"].tv if b == "0" and t > release]
        rising = {t for t, b in self.s["clk"].tv if b == "1"}
        self.period = 10000 if six else 12500
        self.stages = SIX if six else SEVEN
        self.depth = depth
        self.start = 572 if six else 575
        self.cycle = {s: self.start + i for i, s in enumerate(self.stages)}
        if len(self.ticks) < self.cycle["WB"] + 1:
            raise ValueError("Incomplete contest simulation")
        for c in self.cycle.values():
            if self.ticks[c]-self.ticks[c-1] != self.period or self.edge(c) not in rising:
                raise ValueError(f"Unexpected clock at cycle {c}")
        self.check()

    def edge(self, cycle):
        return self.ticks[cycle-1] + self.period//2

    def at(self, name, time):
        return int(self.s[name][time], 2)

    def read(self, stage, name):
        return self.at(name, self.ticks[self.cycle[stage]-1])

    def check(self):
        def expect(stage, values):
            for name, expected in values.items():
                actual = self.read(stage, name)
                if actual != expected:
                    raise ValueError((self.depth, stage, name, expected, actual))

        def latched(stage, name, expected):
            if self.at(name, self.edge(self.cycle[stage])) != expected:
                raise ValueError((self.depth, stage, name, "rising edge", expected))

        control = "U_ControlUnit."
        if self.depth == 6:
            expect("IF", {"PC": PC, "InsMemRW": 1, "U_IM.addr": 32, "in_ins": WORD,
                          "actual_IRWrite": 1, "actual_in_ins": WORD, "final_next_pc": PC+4})
            latched("IF", "out_ins", WORD)
            expect("ID", {control+"PC_ID": PC, "out_ins": WORD, "rs1": 29, "rd": 28,
                          "Imm12": 4, "Imm32": 4, "true_RD1": 76, "RFWrite": 1, "WDSel": 1})
            latched("ID", "RD1_r", 76)
            expect("EX", {"PC_EX": PC, "rd_EX": 28, "RD1_r": 76, "Imm32_EX": 4,
                          "A": 76, "B": 4, "ALUSrcB_EX": 1,
                          "ALUOp_EX": 0, "ALU_result": 80, "load_use_stall": 1,
                          "actual_PCWrite": 0, "actual_IRWrite": 0, "out_ins": 0x01CD8863})
            latched("EX", "ALU_result_r", 80)
            expect("MEM1", {control+"WR_MEM": 28, control+"PCA4_MEM": PC+4, "PC_EX": 0,
                            "ALU_result_r": 80, "U_DM.Addr": 20, "DMCtrl_MEM": 0})
            latched("MEM1", "RD", 171)
            expect("MEM2", {control+"WR_MEM2": 28, control+"PCA4_MEM2": PC+4,
                            control+"WDSel_MEM2": 1, control+"RFWrite_MEM2": 1, "RD": 171,
                            "PC_EX": PC+4, "forwardB_data": 171, "A": 171, "B": 171,
                            control+"is_beq": 1, control+"correct_pc_EX": 0x2094})
            latched("MEM2", "DR_WB", 171)
            expect("WB", {"PCA4_WB": PC+4, "WDSel_WB": 1, "DR_WB": 171, "WR_WB": 28,
                          "RFWrite_WB": 1, "WD": 171})
            latched("WB", "x28", 171)
        else:
            expect("IF1", {"pc": PC, "im_read": 1, "im_addr": 32, "predicted": PC+4})
            latched("IF1", "f_pc", PC)
            latched("IF1", "im_data", WORD)
            expect("IF2", {"f_valid": 1, "f_pc": PC, "f_pred": PC+4, "im_data": WORD,
                           "pc": PC+4})
            latched("IF2", "insn", WORD)
            latched("IF2", "d_pc", PC)
            latched("IF2", "d_pred", PC+4)
            expect("ID", {"d_valid": 1, "d_pc": PC, "insn": WORD, "load": 1, "rs1": 29,
                          "rd": 28, "imm": 4, "rf_a": 76, "use_a": 1, "use_b": 0})
            latched("ID", "x_a", 76)
            expect("EX", {"x_valid": 1, "x_pc": PC, "x_load": 1, "x_rd": 28,
                          "x_a": 76, "sel_a": 8, "a": 76,
                          "x_imm": 4, "execute.addr": 80, "result": 80,
                          "insn": 0x01CD8863, "stall": 1, "im_read": 0})
            latched("EX", "m_result", 80)
            expect("MEM1", {"m_valid": 1, "m_pc": PC, "m_rd": 28, "m_result": 80,
                            "x_valid": 0, "dm_read": 1, "dm_write": 0, "dm_addr": 20})
            latched("MEM1", "dm_rdata", 171)
            expect("MEM2", {"q_valid": 1, "q_pc": PC, "q_rd": 28, "q_load": 1,
                            "dm_rdata": 171, "m2_value": 171, "sel_b": 2, "a": 171, "b": 171,
                            "x_pc": PC+4, "x_branch": 1, "redirect": 1, "actual": 0x2094})
            latched("MEM2", "w_data", 171)
            expect("WB", {"retire_valid": 1, "retire_pc": PC, "retire_rd": 28,
                          "retire_data": 171, "rf.commit": 1, "rf.rd": 28, "rf.data": 171})
            # regfile7.written is indexed [31:1]. x28 maps to bit 27 in the VCD value.
            if not self.at("rf.written", self.edge(self.cycle["WB"])) & (1 << 27):
                raise ValueError("Missing x28 write at WB")


@dataclass(frozen=True)
class Step:
    name: str
    title: str
    source: str
    operation: str
    result: str
    handoff: str


def story(trace):
    read = trace.read
    six = trace.depth == 6
    first = trace.stages[0]
    pc = read(first, "PC" if six else "pc")
    index = read(first, "U_IM.addr" if six else "im_addr")
    word = read("ID", "out_ins" if six else "insn")
    rs = read("ID", "rs1")
    dest = read("ID", "rd")
    base = read("ID", "true_RD1" if six else "rf_a")
    offset = read("ID", "Imm32" if six else "imm")
    ea = read("EX", "ALU_result" if six else "result")
    addr = read("MEM1", "U_DM.Addr" if six else "dm_addr")
    data = read("MEM2", "RD" if six else "m2_value")
    wd = read("WB", "WD" if six else "retire_data")
    if six:
        yield Step("IF", "下降沿读取指令", f"PC = 0x{pc:04X}",
                   f"PC[11:2] 选中第 {index} 号字", f"in_ins = 0x{word:08X}",
                   "IR 锁存指令字，PC_ID 保存取指地址。")
    else:
        yield Step("IF1", "发出取指请求", f"pc = 0x{pc:04X}",
                   "查询预测表，选择顺序地址", f"im_addr = {index}，im_read = 1",
                   "IM7 采样字地址，IF1/IF2 保存 PC 和预测地址。")
        yield Step("IF2", "配对指令与地址", f"im_data = 0x{word:08X}",
                   f"与 f_pc = 0x{pc:04X} 配对", f"d_pc ← 0x{pc:04X}",
                   "指令、原 PC 与预测地址同步进入译码级。")
    yield Step("ID", "译码与寄存器读取", f"rs1 = x{rs}，rd = x{dest}",
               f"读出 x{rs}，符号扩展偏移量", f"基址 {base}，偏移量 {offset}",
               f"ID/EX 锁存操作数、目的寄存器号 {dest} 和加载控制信号。")
    yield Step("EX", "计算有效地址", f"基址 {base}，偏移量 {offset}",
               "加法器计算字节地址", f"0x{ea:08X}  ({ea})",
               "LW 进入 MEM1，依赖 x28 的 BEQ 在 ID 停顿一拍。")
    yield Step("MEM1", "发起同步读", f"字节地址 0x{ea:02X}",
               "地址右移两位，保留低 10 位", f"字下标 {addr}，读操作",
               f"{'DM' if six else 'DM7'} 采样第 {addr} 号字的地址，目的寄存器号继续传递。")
    yield Step("MEM2", "读数前递与写回准备", f"{'RD' if six else 'dm_rdata'} = {data}",
               "选择 RD 并前递至 EX" if six else "选择读数作为 m2_value",
               "BEQ 比较相等，跳至 0x2094",
               f"{'DR_WB' if six else 'w_data'} 锁存 {data}，取指地址纠正为 0x2094。")
    yield Step("WB", "写入寄存器堆", f"{'DR_WB' if six else 'w_data'} = {wd}",
               "写回选择器选中 DR_WB" if six else "提交有效，寄存器写使能置位",
               f"x{dest} ← 0x{wd:08X}",
               f"寄存器堆写入 x{dest}，新值为 {wd}。")


class Detail(Plate):
    """One module view. A phase selects a bus, never an extra RTL clock."""

    def __init__(self, phase, progress):
        super().__init__(228, width=600)
        self.phase = phase
        self.progress = progress

    def block(self, x, y, w, h, name, value, ink=INK, fill=WHITE, register=False):
        self.box(x, y, w, h, fill, ink, 1.8)
        self.text(x+w/2, y+h/2-15, name, 20, ink, ROMAN, bold=True)
        self.text(x+w/2, y+h/2+14, value, 19, ink, MONO, bold=True)
        if register:
            self.line([(x+7,y+h),(x+14,y+h-9),(x+21,y+h)],ink,1.5)

    def bus(self, points, phase, ink=BLUE, dashed=False):
        active = self.phase == phase
        self.arrow(points, ink, 2.6 if active else 1.7, "6 4" if dashed else None, 9)
        if active and self.progress is not None:
            lengths = [abs(x-a)+abs(y-b) for (a,b),(x,y) in zip(points,points[1:])]
            pos = sum(lengths) * self.progress
            for (a,b),(x,y),length in zip(points,points[1:],lengths):
                if pos <= length:
                    px,py = a+(x-a)*pos/length, b+(y-b)*pos/length
                    self.dot(px,py,6,ink,WHITE,1.5)
                    break
                pos -= length

    def code(self, x, y, label, ink=MUTE, size=18, bold=False):
        self.text(x, y, label, size, ink, MONO, bold=bold)

    def fetch(self, six):
        if not six:
            self.block(10,75,119,78,"PC","0x2080",BLUE,SOFT,True)
            self.block(424,9,165,80,"IM7","word 32",INK,WHITE,True)
            self.bus([(129,96),(173,96),(173,48),(424,48)],0)
            self.code(293,27,"im_addr = 32",BLUE,18,True)
            self.code(301,88,"im_read = 1",TEAL)
            self.bus([(366,88),(394,88),(394,72),(424,72)],1,TEAL)
            self.block(207,139,158,78,"predictor7","0x2084",TEAL,MINT)
            self.block(424,136,165,82,"IF1 / IF2","0x2080",BLUE,SOFT,True)
            self.bus([(129,118),(170,118),(170,178),(207,178)],1,TEAL)
            self.dot(170,118,3.4,BLUE)
            self.bus([(170,118),(501,118),(501,136)],2)
            self.bus([(365,178),(424,178)],2,TEAL)
            return
        self.block(9,70,112,79,"PC","0x2080",BLUE,SOFT,True)
        self.bus([(121,109),(227,109)],0)
        self.code(174,91,"[11:2]",BLUE)
        self.code(174,131,"32",BLUE,19,True)
        self.block(228,67,143,84,"IM","word 32")
        self.code(300,22,"InsMemRW = 1",TEAL)
        self.bus([(300,39),(300,67)],1,TEAL)
        self.block(445,70,146,79,"IR","0x004EAE03",TEAL,MINT,True)
        self.bus([(371,109),(445,109)],2)
        self.code(408,89,"Ins",BLUE)
        self.text(300,175,"下降沿读出",18,INK)
        self.text(518,175,"上升沿锁存",18,TEAL)
        self.code(300,211,"in_ins = 0x004EAE03",INK,19,True)

    def pair(self):
        self.block(8,15,170,75,"IM7","0x004EAE03",BLUE,SOFT)
        self.block(8,136,170,75,"IF1 / IF2","0x2080",TEAL,MINT,True)
        self.bus([(178,53),(400,53)],0)
        self.code(285,34,"im_data",BLUE)
        self.bus([(178,157),(313,157),(313,115),(400,115)],1,TEAL)
        self.code(241,139,"f_pc",TEAL)
        self.bus([(178,190),(400,190)],2,TEAL)
        self.code(287,211,"f_pred = 0x2084",TEAL)
        self.box(400,9,190,210,GREY,INK,1.6)
        for y,s,value in [(53,"insn","0x004EAE03"),(115,"d_pc","0x2080"),(186,"d_pred","0x2084")]:
            self.code(495,y-14,s)
            self.code(495,y+10,value,INK,19,True)
        self.line([(400,82),(590,82)],RULE)
        self.line([(400,148),(590,148)],RULE)
        self.line([(409,219),(417,210),(425,219)])

    def decode(self, six):
        self.code(300,16,"0x004EAE03",INK,20,True)
        fields = [(12,"imm[11:0]",BLUE,SOFT),(5,"rs1",TEAL,MINT),(3,"funct3",INK,GREY),
                  (5,"rd",RUST,SAND),(7,"opcode",INK,GREY)]
        x,hi=6,32
        for count,label,ink,bg in fields:
            # Widths include room for the field labels on a narrow screen.
            w={12:168,5:96,3:90,7:138}[count]
            bits=(WORD >> (hi-count)) & ((1 << count)-1)
            self.box(x,40,w,60,bg,ink,1.25)
            self.code(x+w/2,55,label,ink,17)
            self.code(x+w/2,82,f"{bits:0{count}b}",ink,18,True)
            x,hi=x+w,hi-count
        for x,j,ink in [(90,0,BLUE),(222,1,TEAL),(408,2,RUST),(525,0,INK)]:
            self.bus([(x,100),(x,148)],j,ink)
        self.block(10,148,153,72,"EXT" if six else "Sign extend","+4",BLUE,SOFT)
        self.block(172,148,147,72,"RF" if six else "regfile7","x29 = 76",TEAL,MINT)
        self.block(329,148,122,72,"rd","x28",RUST,SAND)
        self.block(461,148,130,72,"Control" if six else "decode7","LW")

    def execute(self, six):
        self.block(8,13,151,74,"RD1_r" if six else "x_a","76",BLUE,SOFT,True)
        self.block(8,136,151,74,"Imm32_EX" if six else "x_imm","+4",BLUE,SOFT,True)
        self.bus([(159,50),(266,50)],0)
        self.bus([(159,173),(266,173)],0)
        self.code(212,31,"A" if six else "a",BLUE)
        self.code(212,155,"B" if six else "imm",BLUE)
        self.polygon([(266,17),(373,81),(373,142),(266,206),(266,133),(287,111),(266,90)],
                     SOFT,BLUE,2)
        self.text(321,99,"ALU" if six else "Addr",22,BLUE,ROMAN,bold=True)
        self.code(323,129,"+",BLUE,29,True)
        self.bus([(373,111),(449,111)],1)
        self.block(449,69,142,84,"ALU result" if six else "result","0x50",TEAL,MINT)
        self.code(520,46,"76 + 4",TEAL,19,True)
        self.bus([(520,153),(520,188)],2,TEAL)
        self.code(503,207,"EX / MEM1",TEAL,18,True)

    def memory(self, six):
        self.code(135,27,"0x00000050",INK,20,True)
        self.box(8,54,199,72,SOFT,BLUE,1.6)
        self.box(207,54,65,72,GREY,INK,1.6)
        self.code(107,74,"[11:2]",BLUE)
        self.code(107,103,"0000010100",BLUE,21,True)
        self.code(239,74,"[1:0]",INK,17)
        self.code(239,103,"00",INK,21,True)
        self.bus([(108,126),(108,169),(335,169),(335,115),(400,115)],1)
        self.code(209,193,"Addr = 20" if six else "dm_addr = 20",BLUE,18,True)
        self.box(401,15,188,193,WHITE,INK,1.8)
        self.text(495,39,"DM" if six else "DM7",23,INK,ROMAN,bold=True)
        self.line([(401,59),(589,59)],INK)
        self.code(495,73,"19",MUTE,16)
        self.box(401,90,188,51,MINT if self.phase==2 else GREY,TEAL,1.6)
        self.code(495,115,"memory[20]",TEAL,20,True)
        self.code(495,154,"21",MUTE,16)
        self.line([(401,173),(589,173)],INK)
        self.code(495,190,"DMCtrl = 0" if six else "dm_read = 1",TEAL,17,True)
        self.bus([(336,190),(401,190)],2,TEAL)
        self.line([(406,208),(416,198),(426,208)],INK,1.3)
        self.bus([(108,39),(108,54)],0,BLUE)

    def forward(self, six):
        self.block(8,76,132,76,"RD" if six else "dm_rdata","171",BLUE,SOFT)
        if six:
            self.bus([(140,114),(273,114)],0)
            self.code(205,94,"171",BLUE,19,True)
            self.code(132,38,"WDSel_MEM2 = 01",TEAL,17)
        else:
            self.bus([(140,114),(183,114)],0)
            self.polygon([(183,63),(237,84),(237,144),(183,165)],GREY,INK,1.6)
            self.text(208,114,"MUX",17,INK,ROMAN,bold=True)
            self.code(206,26,"q_load = 1",TEAL,17)
            self.bus([(206,39),(206,72)],0,TEAL)
            self.line([(237,114),(273,114)],BLUE,2)
            self.code(342,87,"m2_value",BLUE,16,True)
        self.dot(273,114,4,BLUE)
        self.bus([(273,114),(273,44),(415,44)],2,BLUE)
        self.bus([(273,114),(273,181),(415,181)],1,RUST,True)
        self.block(415,8,176,74,"DR_WB" if six else "w_data","171",BLUE,SOFT,True)
        self.block(415,143,176,76,"EX  /  BEQ","171 = 171",RUST,SAND)
        self.text(333,24,"下一上升沿",17,BLUE)
        self.text(338,159,"本拍前递",17,RUST)
        self.code(131,205,"forwardB_data" if six else "sel_b = 0010",RUST,17)
        self.code(497,114,"x27 = 171",RUST)
        self.bus([(501,126),(501,143)],1,RUST)

    def writeback(self, six):
        self.block(7,78,139,74,"DR_WB" if six else "w_data","171",BLUE,SOFT,True)
        if six:
            self.polygon([(231,51),(293,80),(293,150),(231,179)],GREY,INK,1.6)
            self.text(258,114,"MUX",17,INK,ROMAN,bold=True)
            self.bus([(146,115),(231,115)],0)
            self.code(262,22,"WDSel_WB = 01",TEAL,17)
            self.bus([(262,36),(262,65)],1,TEAL)
            self.bus([(293,115),(415,115)],2,RED,True)
            self.code(353,94,"WD",RED,18,True)
        else:
            self.bus([(146,115),(415,115)],2,RED,True)
            self.code(278,93,"retire_data = 171",RED,17,True)
            self.code(283,49,"retire_valid = 1",TEAL,17)
            self.bus([(368,48),(490,48),(490,68)],1,TEAL)
        self.block(415,68,174,94,"RF" if six else "regfile7","x28 ← 171",RED,"#FFF1F1",True)
        self.code(299,204,"WR_WB = 28" if six else "retire_rd = 28",TEAL,18)
        self.bus([(398,203),(501,203),(501,162)],1 if six else 0,TEAL)
        if six:
            self.code(501,24,"RFWrite_WB = 1",TEAL,17)
            self.bus([(501,38),(501,68)],1,TEAL)


def module_view(step,six,phase,progress):
    sketch=Detail(phase,progress)
    if step.name in ("IF","IF1"):
        sketch.fetch(six)
    elif step.name=="IF2":
        sketch.pair()
    else:
        action={"ID":sketch.decode, "EX":sketch.execute, "MEM1":sketch.memory,
                "MEM2":sketch.forward, "WB":sketch.writeback}
        action[step.name](six)
    return sketch


def ns(t):
    return f"{t/1000:.2f}".rstrip("0").rstrip(".")


def rail(p,trace,index,small):
    margin=18 if small else 30
    width=p.width-2*margin
    gap=12 if small else 37
    pitch=(width+gap)/trace.depth
    for j,stage in enumerate(trace.stages):
        x=margin+j*pitch
        y=72 if small else 76
        w=pitch-gap
        if j:
            p.arrow([(x-gap,y+28),(x,y+28)],MUTE,1.3,length=6 if small else 8)
        if j==index:
            bg,fg,edge=BLUE,WHITE,BLUE
        elif j<index:
            bg,fg,edge=SOFT,BLUE,BLUE
        else:
            bg,fg,edge=WHITE,MUTE,RULE
        p.box(x,y,w,56,bg,edge,1.5)
        p.text(x+w/2,y+16,stage,18 if small else 21,fg,ROMAN,bold=True)
        p.text(x+w/2,y+40,trace.cycle[stage],18,fg,MONO,bold=index==j)
        if j==index:
            p.polygon([(x+w/2-7,y+56),(x+w/2+7,y+56),(x+w/2,y+64)],BLUE)


def panel(trace,steps,index,small,phase=0,progress=None):
    step=steps[index]
    c=trace.cycle[step.name]
    six=trace.depth==6
    width,height=(600,720) if small else (1080,504)
    p=Plate(height,width=width)
    pad=18 if small else 30
    p.text(pad,30,"六级流水线" if six else "七级流水线",23 if small else 26,INK,anchor="start",bold=True)
    p.line([(pad+148,17),(pad+148,44)],RULE)
    p.text(pad+169,30,"lw x28, 4(x29)",22 if small else 25,BLUE,MONO,"start",True)
    if not small:
        p.text(825,30,"0x004EAE03",20,MUTE,MONO,"end")
    p.text(width-pad,30,"PC 0x2080",19 if small else 21,INK,MONO,"end",True)
    p.line([(pad,57),(width-pad,57)],INK,1.6)
    rail(p,trace,index,small)
    p.text(pad,170,step.title,24,INK,anchor="start",bold=True)
    p.text(width-pad,170,f"第 {c} 拍",22,BLUE,anchor="end",bold=True)
    sketch=module_view(step,six,phase,progress)
    art=p.doc.g(transform="translate(12 202) scale(.96)" if small else "translate(25 199) scale(1.05)")
    for elem in sketch.doc.elements:
        if elem.elementname!="defs":
            art.add(elem)
    p.doc.add(art)
    if not small:
        p.line([(679,209),(679,427)],RULE)
    left=pad if small else 711
    for j,(title,s,color) in enumerate([("输入",step.source,BLUE),("处理",step.operation,TEAL),
                                        ("输出",step.result,RED if step.name=="WB" else BLUE)]):
        y=(457+j*55) if small else 246+j*71
        if j==phase:
            p.box(left,y-24,width-pad-left,48,SOFT if color==BLUE else MINT if color==TEAL else "#FFF1F1")
            p.box(left,y-24,4,48,color)
        p.text(left+17,y,title,19,color,anchor="start",bold=True)
        p.text(left+76,y,s,21 if small else 19,INK,anchor="start",bold=j==phase)
    y=606 if small else 452
    p.line([(pad,y),(width-pad,y)],INK,1.3)
    # A rising edge marks capture. The VCD sample itself is on the falling edge.
    x=pad+1
    p.line([(x,y+32),(x+13,y+32),(x+13,y+15),(x+35,y+15)],TEAL,2)
    p.arrow([(x+13,y+34),(x+13,y+12)],TEAL,1.8,length=8)
    p.text(x+48,y+25,ns(trace.edge(c))+" ns",19,TEAL,MONO,"start",True)
    if small:
        p.text(width-pad,y+25,"下一上升沿",18,TEAL,anchor="end")
        p.text(pad,y+75,step.handoff,20,INK,anchor="start")
    else:
        p.text(x+202,y+25,"下一上升沿",18,TEAL,anchor="start")
        p.text(x+326,y+25,step.handoff,20,INK,anchor="start")
    return p


def frames(trace,small,keys):
    steps=list(story(trace))
    if tuple(s.name for s in steps)!=trace.stages:
        raise ValueError("Unexpected stage order")
    for i,step in enumerate(steps):
        if keys:
            yield panel(trace,steps,i,small),1000,step.name
            continue
        for phase in range(3):
            yield panel(trace,steps,i,small,phase),320,step.name if phase==0 else None
            for k in range(1,8):
                yield panel(trace,steps,i,small,phase,ease(k/8)),60,None
            yield panel(trace,steps,i,small,phase),900 if phase==2 else 430,None


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--six",type=Path,help="six-stage VCD recorded with trace_six.sv")
    cli.add_argument("--seven",type=Path,help="seven-stage RTL contest VCD")
    cli.add_argument("--layout",choices=("wide","compact","both"),default="both")
    cli.add_argument("--keys-only",action="store_true")
    opts=cli.parse_args()
    if not (opts.six or opts.seven):
        cli.error("supply --six, --seven, or both")
    for path,depth in [(opts.six,6),(opts.seven,7)]:
        if path is None:
            continue
        trace=Trace(path,depth)
        for layout in ("wide","compact"):
            if opts.layout not in ("both",layout):
                continue
            small=layout=="compact"
            name=f"lw-{depth}stage" + ("-compact" if small else "")
            export(name,frames(trace,small,opts.keys_only),opts.keys_only)


if __name__=="__main__":
    main()
