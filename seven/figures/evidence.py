from pathlib import Path
from io import BytesIO
from xml.dom import minidom
import argparse
import json

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle, FancyArrowPatch

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
BUILD=HERE/"build"
mpl.rcParams.update({"font.family":"DejaVu Sans","svg.fonttype":"path","svg.hashsalt":"cpu117-rv32i"})
INK="#152738"
BLUE="#135981"
RED="#aa3830"
TEAL="#006d5f"


def canvas(height):
    fig=Figure(figsize=(9.4,height/100))
    ax=fig.add_axes([0,0,1,1],xlim=(0,940),ylim=(height,0))
    ax.set_axis_off()
    return fig,ax


def save(fig,name):
    # Serialize SVG attributes with XML whitespace normalization.
    svg=BytesIO()
    fig.savefig(svg,format="svg",metadata={"Date":None,"Creator":"CPU117"})
    with minidom.parseString(svg.getvalue()) as doc:
        (HERE/(name+".svg")).write_bytes(doc.toxml(encoding="utf-8")+b"\n")
    fig.savefig(BUILD/(name+".pdf"),metadata={"CreationDate":None,"Creator":"CPU117"})


def line(ax,pts,color=INK):
    ax.plot(*zip(*pts),color=color,lw=1.35)
    ax.add_patch(FancyArrowPatch(pts[-2],pts[-1],arrowstyle="-|>",mutation_scale=13,
                                 color=color,lw=1.35,shrinkA=0,shrinkB=0))


def label(ax,x,y,text,size=13,color=INK,ha="center",mono=False,bold=False):
    ax.text(x,y,text,fontsize=size,color=color,ha=ha,va="center",
            fontfamily="DejaVu Sans Mono" if mono else "DejaVu Sans",
            fontweight="bold" if bold else "normal")


def ports(name,signals):
    panel=[[item for item in signals if item[1]==kind] for kind in ("input","output")]
    h=80+32*max(map(len,panel))
    fig,ax=canvas(h)
    ax.add_patch(Rectangle((0,0),940,h,color="#101c28"))
    ax.add_patch(Rectangle((311,26),318,h-52,fc="#172939",ec="#94adbf",lw=1.5))
    label(ax,470,h/2-14,name,20,"#f5cc85",mono=True,bold=True)
    label(ax,470,h/2+20,f"{len(panel[0])} in  /  {len(panel[1])} out",13,"#d1dce4")
    for right,side in enumerate(panel):
        color="#8be3c8" if right else "#8acdf4"
        for j,(port,_,width) in enumerate(side):
            y=h/2+32*(j-(len(side)-1)/2)
            txt=port+(f"[{width-1}:0]" if width>1 else "")
            label(ax,705 if right else 235,y,txt,14,color,"left" if right else "right",mono=True)
            x=629 if right else 248
            line(ax,[(x,y),(x+63,y)],color)
    save(fig,"ports-"+name)


def hierarchy(interfaces):
    fig,ax=canvas(318)
    for col,(title,sub) in enumerate([("Fetch","predictor7"),("Decode","decode7"),("Execute","execute7"),("Memory","store7"),("Writeback","retire")]):
        x=100+185*col
        ax.add_patch(Rectangle((x-76,74),152,80,facecolor="#eef5f7",edgecolor=INK,lw=1.4))
        label(ax,x,97,title,15,BLUE,bold=True)
        label(ax,x,131,sub,13,mono=True)
        if col<4:
            line(ax,[(x+76,114),(x+109,114)])
    for x,name in [(285,"regfile7"),(655,"load7")]:
        ax.add_patch(Rectangle((x-76,209),152,50,facecolor="#eef5f7",edgecolor=INK,lw=1.4))
        label(ax,x,234,name,14,mono=True)
        line(ax,[(x,154),(x,209)],BLUE)
    line(ax,[(361,234),(470,234),(470,154)],TEAL)
    line(ax,[(579,234),(515,234),(515,154)],TEAL)
    line(ax,[(731,234),(840,234),(840,154)],BLUE)
    line(ax,[(891,154),(891,294),(285,294),(285,259)],RED)
    line(ax,[(471,74),(471,32),(100,32),(100,74)],RED)
    label(ax,283,16,"next PC / redirect",12,RED)
    label(ax,610,279,"WB to RF",12,RED)
    label(ax,775,25,"riscv7   /   17 ports",15,INK,mono=True)
    assert set(interfaces)=={"predictor7","regfile7","decode7","execute7","store7","load7","riscv7"}
    save(fig,"hierarchy")


def datapath(r):
    i=r["name"]
    x,b,w=r["inputs"],r["bus"],r["wb"]
    src=f"a = {x['a']}"
    rhs=f"b = {x['b']}"
    action=f"ALU = {x['result']}"
    mem=["Pass result","No request"]
    commit=f"x{w['retire_rd']} = {w['retire_data']}"
    note=f"retire_data = 0x{w['retire_data']:08X}"
    if i=="ORI":
        rhs=f"imm = {x['x_imm']}"
    if i=="SW":
        rhs="imm = -4"
        action=f"EA = {x['result']}"
        mem=[f"DM[{b['dm_addr']}] = {b['dm_wdata']}","wstrb = 1111"]
        commit="Store done"
        note="rs2 = x4   /   store data = 4"
    if i in ("BNE","JAL"):
        action=("a = b" if i=="BNE" else "PC + 16")
        if i=="JAL":
            src="PC = 2070"
            rhs="imm = 16"
        mem=["No request","No register write"]
        commit="rd = x0"
        note=f"predicted = 0x{x['x_pred']:04X}     actual = 0x{x['actual']:04X}"
    fig,ax=canvas(212)
    label(ax,24,25,r["asm"],16,INK,"left",True,True)
    label(ax,912,25,f"PC  0x{r['pc']:04X}",15,BLUE,"right",True)
    rows=[("ID",src,rhs),("EX",action,f"cycle {r['ex']}"),("MEM1 / MEM2",*mem),("WB",commit,f"cycle {r['ex']+3}")]
    for n,(stage,v1,v2) in enumerate(rows):
        center=121+232*n
        ax.add_patch(Rectangle((center-101,55),202,106,fc="#f7fafc",ec=INK,lw=1.4))
        label(ax,center,78,stage,14,BLUE,bold=True)
        label(ax,center,111,v1,13,mono=True)
        label(ax,center,140,v2,12,TEAL,mono=True)
        if n<3:
            line(ax,[(center+101,108),(center+131,108)])
    label(ax,470,189,note,14,RED,mono=True)
    save(fig,"path-"+i.lower())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--design",type=Path)
    parser.add_argument("--trace",type=Path)
    args=parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    index=DATA/"interfaces.json"
    if args.design:
        design=json.loads(args.design.read_text(encoding="utf8"))["modules"]
        pinsets={m:[[k,v["direction"],len(v["bits"])] for k,v in module["ports"].items()]
                 for m,module in design.items()}
        index.write_text(json.dumps(pinsets,indent=1)+"\n",encoding="ascii")
    interfaces=json.loads(index.read_text(encoding="ascii"))
    for name,signals in interfaces.items():
        ports(name,signals)
    hierarchy(interfaces)
    trace=args.trace or HERE.parents[1]/"docs/animation/geometry/rv32i.json"
    for row in json.loads(trace.read_text(encoding="utf8")):
        if row["name"] in ("ADD","ORI","SW","BNE","JAL"):
            datapath(row)


if __name__=="__main__":
    main()
