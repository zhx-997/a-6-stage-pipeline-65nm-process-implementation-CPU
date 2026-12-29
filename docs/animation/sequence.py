import json
from pathlib import Path

from chapters import sequence, FPS, CUTS


ROOT = Path(__file__).resolve().parent
GEO = ROOT/"geometry"
TIMELINE = tuple(sequence())
NAMES = ("程序计数器", "取指请求", "指令返回", "译码与读寄存器", "计算字节地址",
         "数据存储器读请求", "读数与前递", "写回数据", "更新寄存器")


def sec_label(ps):
    return f"{ps/1000:.2f}".rstrip("0").rstrip(".")+" ns"


class Run:
    def __init__(self, depth):
        self.depth = depth
        self.six = depth == 6
        self.name = "六级" if self.six else "七级"
        self.process = "Nangate45" if self.six else "SKY130 HD"
        self.core = json.loads((GEO/f"routes{depth}.json").read_text(encoding="utf-8"))
        self.trace = json.loads((GEO/"trace.json").read_text(encoding="utf-8"))[str(depth)]
        self.events = self.core["events"]
        self.side = self.core["side"]
        self.cycles = self.trace["cycles"]
        self.regs = self.trace["rtl"]
        self.im, self.dm = ("IM", "DM") if self.six else ("IM7", "DM7")
        (self.pc, self.index, self.opcode, self.base, self.ea, self.addr, self.data,
         self.wdata, self.result) = [e["value"] for e in self.events]
        self.dst = self.regs["ID"]["rd"]
        self.src = self.regs["ID"]["rs1"]
        self.imm = self.regs["ID"]["Imm32" if self.six else "imm"]
        self.target = self.regs["MEM2"]["U_ControlUnit.correct_pc_EX" if self.six else "actual"]
        if (self.index != (self.pc >> 2) & 1023 or self.addr != (self.ea >> 2) & 1023 or
                self.ea != self.base+self.imm or self.data != self.wdata or self.wdata != self.result or
                self.opcode != self.imm << 20 | self.src << 15 | 2 << 12 | self.dst << 7 | 3):
            raise ValueError("Trace is not a consistent word load")
        self.assembly = f"lw x{self.dst}, {self.imm}(x{self.src})"
        self.titles = ("程序计数器", ("下降沿取指" if self.six else "发出同步取指请求"),
                       ("指令存储器读出" if self.six else "指令与 PC 配对"), "译码与读寄存器",
                       "计算字节地址", f"读取第 {self.addr} 号字", "读数前递给 BEQ",
                       "写回数据", "上升沿更新寄存器")
        self.values = (f"PC = 0x{self.pc:04X}", f"PC[11:2] = {self.index}",
                       f"0x{self.opcode:08X}", f"x{self.src} = {self.base}    imm = {self.imm}",
                       f"{self.base} + {self.imm} = {self.ea}   (0x{self.ea:02X})",
                       f"0x{self.ea:02X} >> 2 = {self.addr}",
                       f"{self.dm}[{self.addr}] = {self.data}", f"rd = x{self.dst}    data = {self.wdata}",
                       f"x{self.dst} = 0x{self.result:08X}")
        self.short = (f"0x{self.pc:04X}", f"{self.im}[{self.index}]", f"{self.opcode:08X}",
                      f"x{self.src} = {self.base}", f"0x{self.ea:02X}", f"{self.dm}[{self.addr}]",
                      str(self.data), f"x{self.dst} \u2190 {self.wdata}", f"x{self.dst} = {self.result}")
        if set(self.core["write"]["previous"]) != {"x"}:
            raise ValueError("Expected unknown Q outputs before the first x28 write")


def schedule():
    start = 0
    entries = []
    for p in TIMELINE:
        if p.shot in CUTS:
            title = {"fetch":"取指地址走线", "address":"访存地址走线", "return":"返回数据走线"}[p.shot]
        elif p.depth:
            title = NAMES[p.event]
        else:
            title = {"stage":"两种流水线", "transfer":"七级同步取指", "pair":"写回结果"}[p.shot]
        entries.append(dict(start=start/FPS, duration=p.length/FPS, name=title,
                            depth=p.depth, event=p.event, shot=p.shot))
        start += p.length
    return entries
