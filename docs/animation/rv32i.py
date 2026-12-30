import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import skia as sk

from drawing import Drawing, Fonts, raster
from render import stream

HERE=Path(__file__).resolve().parent
DATA=json.loads((HERE/"geometry/rv32i.json").read_text(encoding="utf8"))
GROUPS=[(10,"寄存器运算"),(19,"立即数运算"),(21,"高位立即数"),(26,"加载"),
        (29,"存储"),(35,"条件分支"),(37,"跳转与链接"),(38,"访存排序"),(40,"精确异常")]
STAGES="IF1 IF2 ID EX MEM1 MEM2 WB".split()
BG=(13,22,32)
LINE=(51,71,87)
INK=(239,245,248)
SOFT=(162,186,201)
GOLD=(255,194,99)
TEAL=(84,219,203)
INFO="""加法|减法|按位与|按位或|按位异或|逻辑左移|逻辑右移|算术右移|有符号小于|无符号小于|立即数加法|立即数按位与|立即数按位或|立即数异或|立即数左移|立即数逻辑右移|立即数算术右移|有符号立即数比较|无符号立即数比较|装入高位立即数|相对 PC 加高位立即数|字节符号扩展|字节零扩展|半字符号扩展|半字零扩展|加载整字|写入一个字节|写入半字|写入整字|相等时跳转|不相等时跳转|有符号小于时跳转|有符号大于等于时跳转|无符号小于时跳转|无符号大于等于时跳转|直接跳转|间接跳转|按程序顺序访存|环境调用|断点""".split("|")
assert len(DATA)==len(INFO)==len({row["name"] for row in DATA})==40


def hex32(n):
    return f"0x{n:08X}"


def detail(i,r):
    x,wb,b=r["inputs"],r["wb"],r["bus"]
    name=r["name"]
    target=f"0x{x['actual']:04X}"
    if i>=38:
        return [("执行级检测","trap = 1"),("异常原因",f"fault_cause = {wb['fault_cause']}"),
                ("保留触发地址",f"PC = 0x{r['pc']:04X}")],"较早指令完成后停机，本条指令和后续指令均不提交。"
    if i==37:
        return [("访问顺序","SH  >  FENCE  >  LH"),("额外读写请求","0"),("下一地址",target)],"数据口顺序完成请求，FENCE 本身不写寄存器。"
    if 29<=i<37:
        info="顺序执行" if not x["taken"] else "跳转"
        if x["redirect"]:
            hint="重新取指" if x["refetch"] else ("复用 IF2 返回指令" if x["keep_if2"] else "保留 IF1 请求")
        else:
            hint="预测正确"
        note=f"{info}，{hint}。"
        if i>=35:
            note+=f"返回地址为 0x{r['pc']+4:04X}，" + (f"写入 x{wb['retire_rd']}。" if wb["retire_rd"] else "目的寄存器 x0 保持零。")
        return [("取指预测",f"0x{x['x_pred']:04X}"),("实际下一地址",target),("地址纠正",f"redirect = {x['redirect']}")],note
    dest=f"x{wb['retire_rd']} = {hex32(wb['retire_data'])}"
    if b["dm_write"]:
        lane=b["dm_wstrb"]
        mask=sum(255<<(8*j) for j in range(4) if (lane>>j)&1)
        return [("字节地址",str(x['result'])),("字节写使能",f"dm_wstrb = {lane:04b}"),
                ("选通后的总线值",hex32(b["dm_wdata"]&mask))],("MEM2 直接提供上一条加载的写数据。" if b["late"] else "")+"写使能从右向左依次对应字节 0 至 3。"
    if b["dm_read"]:
        return [("字节地址",str(x["result"])),("存储器返回字",hex32(b["dm_rdata"])),("写回",dest)],f"从第 {b['dm_addr']} 号字选择数据，扩展结果在 MEM2 即可用于前递。"
    lhs=hex32(x["a"]) if i<19 else ("0" if i==19 else f"PC = 0x{r['pc']:04X}")
    rhs=x["b"] if i<10 else x["x_imm"]
    if name in ("SLL","SLLI","SRL","SRLI","SRA","SRAI"):
        right=("移位量",str(rhs&31))
    else:
        right=("第二操作数" if i<10 else "立即数",hex32(rhs))
    note="结果使用低 32 位，经过两级访存寄存器后按序写回。"
    if name in ("SLT","SLTI","SLTU","SLTIU"):
        note=("按无符号数比较。" if name.endswith("U") else "按有符号数比较。")+"小于时写入 1，否则写入 0。"
    if i>=19:
        note="高 20 位立即数的低位补 12 个零。" + ("与当前指令的 PC 相加。" if i==20 else "直接写入目的寄存器。")
    return [("第一操作数",lhs), right, ("写回",dest)],note


def paint(p,i,t):
    r=DATA[i]
    group=next(title for end,title in GROUPS if i<end)
    p.box(0,0,1600,900,BG)
    p.text(65,59,"CPU117   /   RV32I",33,"code",TEAL,"left")
    p.text(1535,59,f"七级流水线     {group}     {i+1:02d} / 40",32,"strong",INK,"right")
    p.path([(65,110),(1535,110)],LINE)
    p.text(65,183,r["asm"],55,"code",INK,"left",820)
    p.text(1535,178,INFO[i],43,"strong",GOLD,"right",575)
    p.text(65,248,f"PC  0x{r['pc']:04X}      {hex32(r['code'])}      {r['test']}",31,"mono",SOFT,"left")
    timeline=r["timeline"]
    u=min(len(timeline)-1,t*1.50)
    row=timeline[int(u)]
    p.text(1535,248,f"第 {row[0]} 拍",30,"strong",SOFT,"right")
    for n,(stage,address) in enumerate(zip(STAGES,row[1:],strict=True)):
        left=65+212*n
        active=address==r["pc"] and row[0]-r["ex"]==n-3
        halt=i>=38 and row[0]>=r["ex"] and row[0]-r["ex"]==n-3
        col=GOLD if active or halt else SOFT
        p.box(left,310,196,141,(53,46,34) if active or halt else (20,35,48))
        p.box(left,310,196,5,col if active or halt else LINE)
        p.text(left+98,353,stage,33,"code",col)
        p.text(left+98,409,"TRAP" if halt else (f"{address:04X}" if address!=None else "--"),35,"code",col)
    p.text(65,493,"流水级内显示指令 PC（十六进制）",25,"cn",SOFT,"left")
    p.text(1535,493,"金色标出当前指令及其异常传递",25,"cn",SOFT,"right")
    fields,note=detail(i,r)
    for j,(label,value) in enumerate(fields):
        x=65+j*500
        p.text(x,585,label,30,"strong",SOFT,"left")
        col=TEAL if j==2 else INK
        p.text(x,652,value,38,"code",col,"left",454)
    p.path([(65,715),(1535,715)],LINE)
    p.text(65,779,note,33,"strong",INK,"left",1470)
    for j in range(40):
        p.box(65+j*36.9,850,30,5,TEAL if j<i else LINE)
    p.box(65+i*36.9,848,30*t/6,9,GOLD)


def render(book,i,t):
    pixels,surface=raster(np.zeros((1080,1920,3),dtype="u1"))
    canvas=surface.getCanvas()
    canvas.scale(1.2,1.2)
    paint(Drawing(canvas,book),i,t)
    surface.flushAndSubmit()
    return np.ascontiguousarray(pixels[:,:,:3])


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("fonts",type=Path)
    cli.add_argument("dest",type=Path)
    arg=cli.parse_args()
    dest=arg.dest
    dest.mkdir(parents=True,exist_ok=True)
    book=Fonts(arg.fonts)
    vector=sk.FILEWStream(str(dest/"rv32i.svg"))
    canvas=sk.SVGCanvas.Make(sk.Rect.MakeWH(1600,900),vector,sk.SVGCanvas.kConvertTextToPaths_Flag)
    paint(Drawing(canvas,book),27,3.36)
    del canvas
    vector.flush()
    with stream(dest/"rv32i.mp4",1920,24,quality=18) as movie, stream(dest/"rv32i.gif",960,6) as preview:
        for i in range(40):
            for k in range(72):
                rgb=render(book,i,k/12)
                movie.write(rgb)
                movie.write(rgb)
                if i in (8,9,21,22,27,29,38,39) and k%2==0:
                    preview.write(np.asarray(Image.fromarray(rgb).resize((960,540),Image.Resampling.LANCZOS)))
            print(i,DATA[i]["name"],flush=True)


if __name__=="__main__":
    main()
