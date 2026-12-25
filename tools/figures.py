"""Rebuild the editable figures with Python 3 and Matplotlib. See the development guide."""
import argparse
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle

ROOT = Path(__file__).resolve().parents[1]
INK, DIM, GRID = "#182733", "#425665", "#9babb5"
BLUE, TEAL, RUST = "#165993", "#00675e", "#a13e11"
B, G, O, GRAY = "#e1effc", "#d8f2ea", "#ffe6ce", "#eff2f5"
WHITE = "#ffffff"
mpl.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "rtl-figures",
                     "font.family": ["DejaVu Sans", "Arial", "sans-serif"], "font.sans-serif": ["DejaVu Sans", "Arial"], "font.size": 12,
                     "axes.unicode_minus": False, "lines.solid_capstyle": "butt"})
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--proof", type=Path, help="Also render PNG proofs at README scale")
args = parser.parse_args()


def canvas(height):
    global fig, ax
    fig = plt.figure(figsize=(820 / 72, height / 72), facecolor=WHITE)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 820), ylim=(height, 0))
    ax.set_axis_off()


def save(name, title):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Date": None, "Creator": "Matplotlib", "Title": title})
    if args.proof:
        args.proof.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.proof / (path.stem + ".png"), dpi=76)
    plt.close(fig)


def label(x, y, s, size=12, color=INK, bold=False, align="center", angle=0):
    ax.text(x, y, s, fontsize=size, ha=align, va="center", color=color,
            weight="bold" if bold else "normal", rotation=angle, linespacing=1.22, zorder=6)


def rect(x, y, w, h, face=WHITE, edge=INK, lw=1, ls="-", z=2):
    ax.add_patch(Rectangle((x, y), w, h, fc=face, ec=edge, lw=lw, ls=ls, zorder=z))


def box(x, y, w, h, title, detail="", face=WHITE, edge=INK, fs=12):
    rect(x, y, w, h, face, edge)
    mid = y + h / 2
    label(x + w / 2, mid - (8 if detail else 0), title, fs, bold=True)
    if detail:
        label(x + w / 2, mid + 8, detail, fs - 1, DIM)


def line(*points, color=INK, width=1.2, dashed=False, z=3):
    ax.plot(*zip(*points), color=color, lw=width, solid_joinstyle="miter",
            ls=(0, (4, 3)) if dashed else "-", zorder=z)


def arrow(*pts, color=INK, width=1.25, both=False, dashed=False, head=6):
    def tip(p, q):
        x, y = q
        dx, dy = x - p[0], y - p[1]
        k = head / (dx * dx + dy * dy)**0.5
        dx, dy = dx * k, dy * k
        ax.add_patch(Polygon([q, (x-dx+dy*.46, y-dy-dx*.46), (x-dx-dy*.46, y-dy+dx*.46)],
                             closed=True, color=color, linewidth=0, zorder=5))
    line(*pts, color=color, width=width, dashed=dashed)
    tip(pts[-2], pts[-1])
    if both:
        tip(pts[1], pts[0])


def dot(x, y, color=INK):
    ax.add_patch(Circle((x, y), 2.2, color=color, linewidth=0, zorder=5))


def panel(x, y, tag, heading):
    label(x, y, "(" + tag + ")", 15, INK, True, "left")
    label(x+32, y, heading, 15, INK, True, "left")


def pipeline():
    canvas(324)
    # Stage boundaries distinguish registered transfers from direct bypasses.
    edges = (15, 128, 232, 357, 505, 602, 702, 805)
    stages = ("IF1", "IF2", "ID", "EX", "MEM1", "MEM2", "WB")
    for i, name in enumerate(stages):
        x, end = edges[i:i+2]
        rect(x, 36, end-x, 245, (G, G, GRAY, B, "#f5efe4", "#f5efe4", O)[i],
             "none", z=0)
        if i:
            line((x, 75), (x, 182), color=GRID, width=.75, dashed=True, z=1)
            if i > 1:
                line((x, 214), (x, 235), color=GRID, width=.75, dashed=True, z=1)
        label((x+end)/2, 20, name, 14, INK, True)
    box(27, 91, 89, 46, "Next PC", "BTB + BHT")
    box(140, 91, 80, 46, "I-MEM", "PC[11:2]")
    box(245, 91, 99, 46, "Decode", "Register file")
    box(372, 91, 118, 46, "Execute", "ALU / MUL8U")
    box(516, 91, 75, 46, "D-MEM", "Address", fs=11.5)
    box(613, 91, 78, 46, "Return", "Load data", fs=11.5)
    box(713, 91, 81, 46, "WB mux", "rd, data", fs=11.5)
    for a,b in ((116,140),(220,245),(344,372),(490,516),(591,613),(691,713)):
        arrow((a,114), (b,114))
    arrow((431,91),(431,63),(72,63),(72,91), color=RUST, dashed=True)
    label(246, 51, "EX redirect and predictor update", 11.5, RUST, True)
    label(652, 63, "Older instructions retire during LBIST", 11.5, DIM)
    box(245, 173, 99, 44, "Interlock", "Hold / flush")
    box(372, 173, 118, 44, "LBIST", "Test control", O, RUST)
    arrow((294,137),(294,173), color=RUST, dashed=True)
    arrow((344,195),(372,195), color=RUST, dashed=True, both=True)
    arrow((431,173),(431,137), color=RUST, both=True)
    arrow((245,195),(72,195),(72,137), color=RUST, dashed=True)
    arrow((180,195),(180,137), color=RUST, dashed=True)
    dot(180,195,RUST)
    label(127, 210, "Hold PC and fetch", 11.5, RUST, True)
    # Three separate sources and one priority selector, not a shorted bus.
    box(516, 176, 200, 38, "Bypass select", "MEM1 > MEM2 > WB", fs=11.5)
    for x in (554,652):
        arrow((x,137),(x,176), color=BLUE)
    arrow((754,157),(694,157),(694,176),color=BLUE)
    dot(754,157,BLUE)
    arrow((616,214),(616,235),(362,235),(362,132),(372,132),color=BLUE)
    label(490, 247, "Forward A / B", 11.5, BLUE, True)
    arrow((754,137),(754,267),(237,267),(237,131),(245,131), color=BLUE)
    label(161, 266, "Register write", 12, BLUE, True)
    for x, text, c, dashed in ((20,"Pipeline data",INK,False),(236,"Correction / hold",RUST,True),
                                (505,"Forwarding and writeback",BLUE,False)):
        arrow((x,302),(x+32,302),color=c,dashed=dashed)
        label(x+41,302,text,12,c,align="left")
    save("assets/pipeline.svg", "Seven-stage RV32I: prediction, hazards, bypass and self-test")


def lbist():
    canvas(430)
    panel(18, 22, "a", "Shared execution hardware")
    label(800, 22, "Test path active while busy = 1", 12, DIM, align="right")
    box(18, 52, 103, 50, "Seed logic", "Mode, index", G, TEAL)
    box(18, 137, 103, 50, "ALU tests", "8 operations", G, TEAL)
    for y, operand, unit, spec in ((77, "rs1, rs2", "8 × 8 MUL", "Unsigned"),
                                    (162, "A, B, op", "32-bit ALU", "Shared EX")):
        arrow((121,y-9),(189,y-9),color=TEAL)
        label(150,y+8,operand,11,DIM)
        arrow((175,y+8),(189,y+8),color=INK,head=5)
        ax.add_patch(Polygon([(189,y-22),(205,y-15),(205,y+15),(189,y+22)],
                             fc=WHITE,ec=INK,lw=1,zorder=4))
        arrow((205,y),(229,y))
        box(229,y-25,104,50,unit,spec,B,BLUE)
    box(360,52,108,50,"Product Q","16-bit register",GRAY)
    arrow((333,77),(360,77))
    box(496,52,121,50,"MISR","4 or 16 bits",O,RUST)
    box(496,137,121,50,"ALU MISR","16 bits",O,RUST)
    arrow((468,77),(496,77),color=RUST)
    arrow((333,162),(496,162),color=RUST)
    label(414,148,"XOR halves",11.5,RUST,True)
    box(648,52,154,135,"",face=GRAY)
    label(725,84,"Compare",13,INK,True)
    label(725,108,"Golden signatures",11.5,DIM)
    line((662,125),(788,125),color=GRID,width=.9)
    label(725,146,"fail  |  cycles  |  sig",11.5,INK,True)
    label(725,166,"Status to WB",11.5,DIM)
    for y in (77,162):
        arrow((617,y),(648,y),color=RUST)
    label(410,212,"CAPTURE compresses the previous product. DRAIN shifts the final product one bit pair per cycle.",12)
    line((18,231),(802,231),color=GRID,width=.8)
    panel(18,253,"b","Mode C schedule")
    label(802,253,"4 captures + 8 drain cycles = 12 busy cycles",12,INK,True,"right")
    rows = ("Cycle","MUL capture","MISR input","ALU test")
    data = (list(range(1,13)),["P0","P1","P2","P3"]+[""]*8,
            ["–","P0","P1","P2"]+["P3."+str(i) for i in range(8)],
            [""]*4+["ADD","SUB","AND","OR","XOR","SLL","SRL","SRA"])
    for i, row in enumerate(rows):
        y=283+i*28
        label(18,y,row,11.5,INK,True,"left")
        for j,val in enumerate(data[i]):
            x=129+56*j
            if i:
                rect(x,y-13,56,26,(GRAY,B,O,G)[i] if val and val!="–" else "#fafbfc",GRID,.65)
            label(x+28,y,str(val),11.5,INK,i==0)
    line((353,269),(353,387),color=RUST,width=1.5)
    label(410,406,"P0–P3 are the four products. P3.i denotes bit i from each byte of the final product.",11.5,DIM)
    save("assets/lbist.svg","LBIST datapath and cycle-accurate mode C schedule")


pipeline()
lbist()
