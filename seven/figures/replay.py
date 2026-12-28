# Replay the contest load dependency and the final loop exit from RTL traces.
import argparse
from pathlib import Path

from vcdvcd import VCDVCD

from draw import Capture
from motion import (BLUE, INK, MONO, MUTE, RED, ROMAN, RULE, RUST, TEXT,
                    WHITE, Plate, ease, export)

STAGES = ("IF1", "IF2", "ID", "EX", "MEM1", "MEM2", "WB")
ADDRESSES = ("pc", "f_pc", "d_pc", "x_pc", "m_pc", "q_pc", "retire_pc")
ENABLES = ("im_read", "f_valid", "d_valid", "x_valid", "m_valid", "q_valid", "retire_valid")
CENTERS = tuple(96 + j * 148 for j in range(7))
LOAD, BRANCH = 0x2080, 0x2084
OPS = ((LOAD, "LW", "x28, 4(x29)", BLUE, "#E0EFFD"),
       (BRANCH, "BEQ", "x27, x28, +16", RUST, "#FCE9DD"))
START, LAST = 575, 583
PALE = "#F2F5F8"


def stages(trace, c):
    return tuple(trace.read(pc,c) if trace.read(en,c) else None for pc,en in zip(ADDRESSES,ENABLES))


def load_states(trace):
    # Instructions are identified by PC only within this non-repeating window.
    trace.expect(575,pc=LOAD,im_read=1,retire_rd=27,retire_data=171)
    trace.expect(576,f_pc=LOAD,im_data=0x004EAE03,pc=BRANCH)
    trace.expect(577,d_pc=LOAD,im_data=0x01CD8863,f_pc=BRANCH)
    trace.expect(578,d_pc=BRANCH,rs2=28,use_b=1,x_pc=LOAD,x_load=1,x_rd=28,
                 result=80,stall=1,im_read=0)
    trace.expect(579,d_pc=BRANCH,x_valid=0,dm_read=1,dm_addr=20,stall=0)
    trace.expect(580,x_pc=BRANCH,x_valid=1,q_load=1,m2_value=171,sel_b=2,
                 a=171,b=171,redirect=1,actual=0x2094,im_read=0)
    trace.expect(581,retire_valid=1,retire_rd=28,retire_data=171,pc=0x2094,
                 f_valid=0,d_valid=0,x_valid=0)
    trace.expect(582,retire_valid=0,q_valid=1,q_pc=BRANCH)
    trace.expect(583,retire_valid=1,retire_pc=BRANCH,retire_rd=0)
    slots=[stages(trace,c) for c in range(START,LAST+1)]
    for pc,expected in [(LOAD,[0,1,2,3,4,5,6,None,None]),(BRANCH,[None,0,1,2,2,3,4,5,6])]:
        positions=[row.index(pc) if pc in row else None for row in slots]
        if positions!=expected or any(row.count(pc)>1 for row in slots):
            raise ValueError((hex(pc), positions))
    return slots


def token(p,x,y,label,ink,width=108):
    p.box(x-width/2,y-15,width,30,ink,rx=3)
    p.polygon([(x-6,y+14),(x+6,y+14),(x,y+21)],ink)
    p.text(x,y,label,18,WHITE,MONO,bold=True)


def packet(p,points,t,color):
    # Position along a Manhattan connection. t is presentation time, not gate delay.
    lengths=[abs(x-a)+abs(y-b) for (a,b),(x,y) in zip(points,points[1:])]
    cur=t*sum(lengths)
    for (a,b),(x,y),length in zip(points,points[1:],lengths):
        if cur<=length:
            p.dot(a+(x-a)*cur/length,b+(y-b)*cur/length,5.4,color,WHITE,1.4)
            return
        cur-=length


def wires(p,xs,y):
    for x,r in zip(xs,xs[1:]):
        m=(x+r)/2
        p.box(m-5,y-35,10,70,"#E9EDF1",INK,1.25)
        p.arrow([(x+45,y),(m-5,y)])
        p.arrow([(m+5,y),(r-45,y)])


def datapath(p,row,next_row,t,c,pulse):
    y=184
    wires(p,CENTERS,y)
    blocks=("PC","IM","RF","ALU","DM","LMD","Commit")
    for j,(x,stage,op,pc) in enumerate(zip(CENTERS,STAGES,blocks,row)):
        ink,fill=INK,WHITE
        for addr,_,_,color,bg in OPS:
            if pc==addr and not (pc==BRANCH and stage in ("MEM1","MEM2")):
                ink,fill=color,bg
        p.text(x,87,stage,22,INK,ROMAN,bold=True)
        pen=2.1 if ink!=INK else 1.45
        if stage=="EX":
            p.polygon([(x-45,y-39),(x+45,y-15),(x+45,y+15),(x-45,y+39),
                       (x-45,y+8),(x-34,y),(x-45,y-8)],fill,ink,pen)
            p.line([(x-45,y),(x-34,y)])
        else:
            p.box(x-45,y-26,90,52,fill,ink,pen)
        p.text(x,y,op,21,ink,ROMAN,bold=ink!=INK)
        if pc not in (LOAD,BRANCH) and (t==0 or next_row[j] not in (LOAD,BRANCH)):
            discarded=c==580 and stage in ("IF2","ID")
            if c==579 and stage=="EX":
                p.text(x,119,"气泡",18,MUTE,bold=True)
            else:
                p.text(x,119,f"0x{pc:04X}" if pc is not None else "—",18,
                       RED if discarded else MUTE,MONO)
            if discarded:
                p.line([(x-40,119),(x+40,119)],RED,2)
    for addr,mnemonic,_,color,_ in OPS:
        if addr in row:
            a=CENTERS[row.index(addr)]
            b=CENTERS[next_row.index(addr)] if addr in next_row else a
            token(p,a+(b-a)*t,119,f"{mnemonic} 0x{addr:04X}",color,126)
    if c==578:
        p.line([(48,220),(48,231),(439,231),(439,220)],RUST,1.8)
        p.text(243,250,"保持 PC、IF2 与 ID",19,RUST)
        p.text(608,245,"76 + 4 = 80",19,INK,MONO)
    elif c==579:
        p.line([(688,211),(688,229)],BLUE,1.6)
        p.text(688,247,"dm_addr = 20",19,BLUE,MONO)
    elif c==580:
        path=[(836,210),(836,237),(555,237),(555,208)]
        p.arrow(path,BLUE,2.4,length=10)
        p.text(698,257,"m2_value = 171",18,BLUE,MONO,bold=True)
        branch=[(522,216),(522,237),(96,237),(96,211)]
        p.arrow(branch,RUST,2,"6 4",10)
        p.text(308,257,"PC ← 0x2094",18,RUST,MONO,bold=True)
        if pulse is not None:
            packet(p,path if pulse<=.5 else branch,(pulse*2)%1,BLUE if pulse<=.5 else RUST)
    else:
        active = c in (575,581)
        path=[(984,210),(984,242),(392,242),(392,211)]
        p.arrow(path,RED if active else "#AFB9C2",1.9,"6 4",9)
        p.text(688,260,{575:"x27 ← 171",581:"x28 ← 171",583:"retire_rd = 0"}.get(c,"Write Data (WD)"),
               18,RED if active else MUTE,MONO if active or c==583 else ROMAN,bold=active)
        if active and pulse is not None:
            packet(p,path,pulse,RED)


def timetable(p,rows,index):
    x0=273
    step=86
    p.line([(32,283),(1048,283)],INK,1.6)
    p.text(34,307,"指令与周期",18,MUTE,anchor="start")
    current=x0+step*index
    p.box(current+1,288,step-2,135,"#F2F5F8")
    for j,row in enumerate(rows):
        x=x0+step*j
        p.text(x+step/2,307,START+j,19,INK if j==index else MUTE,MONO,bold=j==index)
        for i,(pc,op,args,color,bg) in enumerate(OPS):
            y=351+47*i
            if j==0:
                p.text(34,y,op,20,color,MONO,"start",True)
                p.text(86,y,args,19,INK,MONO,"start")
            if pc in row:
                stage=STAGES[row.index(pc)]
                p.box(x+1,y-21,step-2,42,color if j==index else bg)
                p.text(x+step/2,y,stage,19,WHITE if j==index else color,ROMAN,bold=True)
            else:
                p.text(x+step/2,y,"—",18,MUTE,MONO)
    p.box(current+1,288,step-2,135,"none",INK,2)
    p.line([(32,428),(1048,428)],INK,1.4)


def compact_header(title,subtitle,signal):
    p=Plate(610,width=480)
    p.text(20,27,title,24,INK,anchor="start",bold=True)
    p.text(460,27,signal,18,BLUE,MONO,"end",True)
    p.text(20,64,subtitle,20,INK,anchor="start",bold=True)
    p.line([(20,88),(460,88)],RULE)
    return p


def compact_pipeline(rows,index,t,pulse,caption,signal):
    c=START+index
    p=compact_header(f"第 {c} 拍",caption,signal)
    row=rows[index]
    following=rows[min(index+1,len(rows)-1)]
    ys=[123+54*j for j in range(7)]
    for j,(stage,pc) in enumerate(zip(STAGES,row)):
        y=ys[j]
        p.text(60,y,stage,21,INK,ROMAN,bold=True)
        if j:
            p.arrow([(166,y-36),(166,y-19)],INK,1.5,length=7)
        unit=("PC","IM","RF","ALU","DM","LMD","Commit")[j]
        ink,bg=INK,WHITE
        for addr,_,_,color,tint in OPS:
            if addr==pc and not (addr==BRANCH and stage in ("MEM1","MEM2")):
                ink,bg=color,tint
        p.box(112,y-18,108,36,bg,ink,1.6)
        p.text(166,y,unit,20,ink,ROMAN,bold=ink!=INK)
        if pc not in (LOAD,BRANCH) and (t==0 or following[j] not in (LOAD,BRANCH)):
            if c==579 and stage=="EX":
                p.text(322,y,"气泡",19,MUTE)
            else:
                kill=c==580 and j in (1,2)
                p.text(322,y,"—" if pc is None else f"0x{pc:04X}",19,RED if kill else MUTE,MONO)
                if kill:
                    p.line([(280,y),(364,y)],RED,2)
    for i,(addr,op,args,ink,tint) in enumerate(OPS):
        status="已提交" if addr==LOAD else "待取指"
        if addr in row:
            y=ys[row.index(addr)]
            status=STAGES[row.index(addr)]
            if addr in following:
                y+=(ys[following.index(addr)]-y)*t
            p.box(251,y-17,142,34,ink,rx=3)
            p.polygon([(251,y-7),(243,y),(251,y+7)],ink)
            p.text(322,y,f"{op} 0x{addr:04X}",19,WHITE,MONO,bold=True)
        y=506+38*i
        p.text(23,y,op,19,ink,MONO,"start",True)
        p.text(82,y,args,18,INK,MONO,"start")
        p.box(355,y-16,103,32,tint)
        p.text(406,y,status,18,ink,ROMAN if addr in row else TEXT,bold=True)
    if c in (575,581):
        route=[(401,ys[6]),(441,ys[6]),(441,ys[2]),(401,ys[2])]
        p.arrow(route,RED,2,"6 4",9)
        if pulse is not None:
            packet(p,route,pulse,RED)
    elif c==578:
        p.line([(406,ys[0]),(436,ys[0]),(436,ys[2]),(406,ys[2])],RUST,2)
    elif c==580:
        route=[(400,ys[5]),(441,ys[5]),(441,ys[3]+5),(400,ys[3]+5)]
        redirect=[(400,ys[3]-5),(441,ys[3]-5),(441,ys[0]),(400,ys[0])]
        p.arrow(route,BLUE,2.5,length=9)
        p.arrow(redirect,RUST,2,"6 4",9)
        if pulse is not None:
            packet(p,route if pulse<.5 else redirect,(2*pulse)%1,BLUE if pulse<.5 else RUST)
    p.line([(20,480),(460,480)],INK)
    for i in range(len(rows)):
        x=48+i*48
        p.box(x-23,569,46,30,INK if index==i else PALE)
        p.text(x,584,START+i,17,WHITE if index==i else MUTE,MONO,bold=index==i)
    return p


def pipeline(trace,keys_only,compact=False):
    rows=load_states(trace)
    captions=[
        ("LW 发起取指，ADDI 写回 x27", "pc = 0x2080"),
        ("LW 返回，取指端发出 BEQ 请求", "f_pc = 0x2080"),
        ("LW 译码，读取基址寄存器 x29", "d_pc = 0x2080"),
        ("BEQ 依赖加载结果，前端停顿一拍", "stall = 1"),
        ("LW 发出读请求，执行级插入气泡", "dm_read = 1"),
        ("MEM2 前递 171，BEQ 比较相等", "a = b = 171"),
        ("LW 写回 x28，按跳转目标重新取指", "pc = 0x2094"),
        ("气泡到达写回级，本拍无指令提交", "retire_valid = 0"),
        ("BEQ 提交，寄存器堆无写入", "retire_pc = 0x2084"),
    ]
    for j,(caption,signal) in enumerate(captions):
        c=START+j
        def frame(t=0,pulse=None):
            if compact:
                return compact_pipeline(rows,j,t,pulse,caption,signal)
            p=Plate(448)
            p.text(32,34,f"第 {c} 拍",26,INK,anchor="start",bold=True)
            p.line([(171,19),(171,49)],RULE,1.6)
            p.text(193,34,caption,23,INK,anchor="start",bold=True)
            p.text(1048,34,signal,20,BLUE,MONO,"end",True)
            p.line([(32,63),(1048,63)],RULE,1.5)
            datapath(p,rows[j],rows[min(j+1,len(rows)-1)],t,c,pulse)
            timetable(p,rows,j)
            return p
        yield frame(), (740,980,950,1750,1570,820,800,1200,2100)[j], str(c)
        if keys_only:
            continue
        if c in (575,580,581):
            count=26 if c==580 else 14
            for k in range(count):
                yield frame(pulse=(k+.5)/count),50,None
            yield frame(),1150 if c==580 else 380,None
        if c<LAST:
            for k in range(1,9):
                yield frame(ease(k/9)),50,None


BNE, TARGET = 0x2060, 0x2064


def exit_states(six_vcd, trace):
    vcd=VCDVCD(str(six_vcd))
    prefix="trace_six.test.dut.U_ControlUnit."
    signals={key[len(prefix):].partition("[")[0]:vcd[key]
             for key in vcd.signals if key.startswith(prefix)}
    release,level=signals["rst"].tv[-1]
    ticks=[t for t,bit in signals["clk"].tv if bit=="0" and t>release]
    if level!="0" or float(vcd.timescale["timescale"])!=1e-12 or len(ticks)!=700:
        raise ValueError("Expected trace_six with the contest reset and 700 cycles")
    if any(b-a!=10000 for a,b in zip(ticks,ticks[1:])):
        raise ValueError("Invalid six-stage sampling clock")

    def read(c,name):
        return int(signals[name][ticks[c-1]],2)

    for name,value in {"PC_EX":BNE,"is_bne":1,"branch_mispredict_EX":1,
                       "pred_taken_EX":1,"pred_target_EX":0x2058,"correct_pc_EX":TARGET,
                       "IF_ID_flush":1,"ID_EX_flush":1}.items():
        if read(565,name)!=value:
            raise ValueError((name,565))
    if read(566,"out_ins")!=0x13 or read(566,"opcode_EX")!=0 or read(567,"opcode_EX")!=0x13:
        raise ValueError("Expected a flush followed by the injected NOP")
    trace.expect(567,x_pc=BNE,x_pred=0x2058,a=192,b=192,actual=TARGET,
                 x_valid=1,redirect=1,taken=0,im_read=0)
    # A flushed six-stage slot has PC=0. The seven-stage core uses valid bits.
    six=[tuple(read(c,k) or None for k in ("PC","PC_ID","PC_EX")) for c in range(565,570)]
    seven=[stages(trace,c)[:4] for c in range(567,572)]
    for rows,arrival in [(six,3),(seven,4)]:
        if any(row[i-1]!=TARGET for i,row in enumerate(rows[1:arrival+1],1)):
            raise ValueError("Recovery PC did not advance through every stage")
        if any(row[-1] is not None for row in rows[1:arrival]):
            raise ValueError("Unexpected instruction in the EX recovery interval")
    if six[0]!=(0x205C,0x2058,BNE) or seven[0]!=(None,0x205C,0x2058,BNE):
        raise ValueError("Unexpected speculative path")
    return six,seven


def front(p,rows,index,t):
    six=len(rows[0])==3
    names=("IF","ID","EX") if six else ("IF1","IF2","ID","EX")
    xs=(285,735,960) if six else (285,510,735,960)
    y=128 if six else 230
    row=rows[index]
    p.text(33,y-18,"六级" if six else "七级",23,INK,anchor="start",bold=True)
    p.text(33,y+14,f"第 {(565 if six else 567)+index} 拍",19,MUTE,anchor="start")
    for a,b in zip(xs,xs[1:]):
        p.arrow([(a+78,y),(b-78,y)],INK,1.6,length=9)
    if six:
        p.text(510,y-18,"下降沿读取指令",18,MUTE)
    for j,(x,stage,pc) in enumerate(zip(xs,names,row)):
        p.text(x,y-38,stage,22,INK,ROMAN,bold=True)
        rejected=index==0 and pc in (0x2058,0x205C)
        if pc==TARGET:
            edge,bg=BLUE,"#E0EFFD"
        elif pc==BNE:
            edge,bg=RUST,"#FCE9DD"
        elif rejected:
            edge,bg=RED,"#FFF2F1"
        elif pc is None:
            edge,bg=RULE,PALE
        else:
            edge,bg=INK,WHITE
        p.box(x-78,y-23,156,46,bg,edge,1.65)
        if pc is None:
            msg="取消请求" if index==0 else ("空闲" if j==len(xs)-1 else "—")
            p.text(x,y,msg,19,MUTE)
        else:
            p.text(x,y,f"0x{pc:04X}",22,edge,MONO,bold=pc in (TARGET,BNE))
        if rejected:
            p.line([(x-51,y),(x+51,y)],RED,2.3)
    if index==0:
        path=[(xs[-1],y+23),(xs[-1],y+39),(xs[0],y+39),(xs[0],y+23)]
        p.arrow(path,RUST,1.8,"6 4",8)
        if t:
            packet(p,path,t,RUST)
    elif t and TARGET in row and TARGET in rows[index+1]:
        a,b=xs[row.index(TARGET)],xs[rows[index+1].index(TARGET)]
        p.line([(a+79,y),(b-80,y)],BLUE,2.8)
        packet(p,[(a+80,y),(b-80,y)],t,BLUE)


def compact_recovery(pair,i,t,title):
    p=compact_header("T   误判" if not i else f"T + {i}",title,
                     "x3 = x5 = 192" if not i else "ADDI x29, x0, 76")
    for k,rows in enumerate(pair):
        x=147+232*k
        ys=(157,273,331) if k==0 else (157,215,273,331)
        labels=("IF","ID","EX") if k==0 else ("IF1","IF2","ID","EX")
        name,base=("六级",565) if k==0 else ("七级",567)
        p.text(x-28,112,f"{name} · 第 {base+i} 拍",19,INK,bold=True)
        for hi,lo in zip(ys,ys[1:]):
            p.arrow([(x,hi+19),(x,lo-19)],INK)
        for j,(stage,pc,y) in enumerate(zip(labels,rows[i],ys)):
            p.text(x-101,y,stage,20,INK,ROMAN,bold=True)
            kill=i==0 and pc in (0x2058,0x205C)
            color=RED if kill else BLUE if pc==TARGET else RUST if pc==BNE else MUTE
            label=f"0x{pc:04X}" if pc else ("取消请求" if i==0 else "—" if stage!="EX" else "空闲")
            p.box(x-65,y-19,130,38,"#E0EFFD" if pc==TARGET else PALE if not pc else WHITE,color,1.7)
            p.text(x,y,label,19,color,MONO if pc else TEXT,bold=pc in (BNE,TARGET))
            if kill:
                p.line([(x-42,y),(x+42,y)],RED,2)
        if i==0:
            route=[(x+65,ys[-1]),(x+78,ys[-1]),(x+78,ys[0]),(x+65,ys[0])]
            p.arrow(route,RUST,2,"5 3")
            if t:
                packet(p,route,t,RUST)
        elif t and TARGET in rows[i] and TARGET in rows[i+1]:
            a=ys[rows[i].index(TARGET)]
            b=ys[rows[i+1].index(TARGET)]
            packet(p,[(x,a+19),(x,b-19)],t,BLUE)
    p.line([(20,371),(460,371)],INK)
    for x,label in [(69,"周期"),(205,"六级 EX"),(377,"七级 EX")]:
        p.text(x,393,label,18,MUTE)
    for j in range(5):
        y=429+j*37
        p.text(69,y,"T" if j==0 else f"T + {j}",18,INK,MONO,bold=i==j)
        for k,rows in enumerate(pair):
            x=205+172*k
            pc=rows[j][-1]
            fg,bg=(BLUE,"#E0EFFD") if pc==TARGET else (RUST,"#FCE9DD") if pc==BNE else (MUTE,PALE)
            p.box(x-83,y-17,166,34,fg if i==j else bg)
            p.text(x,y,f"0x{pc:04X}" if pc else "空闲",18,WHITE if i==j else fg,
                   MONO if pc else TEXT,bold=i==j)
    p.box(20,410+37*i,440,37,"none",INK,1.8)
    return p


def recovery(six_vcd,trace,keys_only,compact=False):
    pair=exit_states(six_vcd,trace)
    titles=[
        "BNE 退出循环，取指地址纠正为 0x2064",
        "两版均从 0x2064 重新取指",
        "六级进入 ID，七级在 IF2 收到指令",
        "六级恢复执行，七级进入 ID",
        "七级恢复执行，EX 多空闲一拍",
    ]
    for i,title in enumerate(titles):
        def frame(t=0):
            if compact:
                return compact_recovery(pair,i,t,title)
            p=Plate(448)
            p.text(32,34,"T   误判" if not i else f"T + {i}",25,INK,anchor="start",bold=True)
            p.line([(171,19),(171,49)],RULE,1.6)
            p.text(193,34,title,23,INK,anchor="start",bold=True)
            p.text(1048,34,"x3 = x5 = 192" if not i else "ADDI x29, x0, 76",20,BLUE,MONO,"end",True)
            p.line([(32,63),(1048,63)],RULE,1.5)
            for rows in pair:
                front(p,rows,i,t)
            p.line([(32,283),(1048,283)],INK,1.6)
            p.text(34,307,"执行级 PC",18,MUTE,anchor="start")
            for j in range(5):
                x=233+163*j
                p.text(x+81.5,307,"T" if not j else f"T + {j}",19,INK if i==j else MUTE,MONO,bold=i==j)
                for k,rows in enumerate(pair):
                    pc=rows[j][-1]
                    y=351+47*k
                    if j==0:
                        p.text(34,y,("六级 EX","七级 EX")[k],19,INK,anchor="start")
                    fg,bg=(BLUE,"#E0EFFD") if pc==TARGET else (RUST,"#FCE9DD") if pc==BNE else (MUTE,PALE)
                    p.box(x+1,y-21,161,42,fg if i==j else bg)
                    p.text(x+81.5,y,"空闲" if pc is None else f"0x{pc:04X}",19,
                           WHITE if i==j else fg,MONO if pc else TEXT,bold=i==j)
            p.box(234+i*163,288,161,135,"none",INK,2)
            p.line([(32,428),(1048,428)],INK,1.4)
            return p
        yield frame(), (1330,1280,1280,1750,2500)[i], f"t{i}"
        if not keys_only and i<4:
            count=18 if i==0 else 10
            for k in range(1,count+1):
                yield frame(ease(k/(count+1))),50,None


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--vcd",type=Path,required=True,help="contest VCD from the seven-stage RTL, not a gate netlist")
    cli.add_argument("--six",type=Path,help="six-stage VCD from trace_six.sv for the comparison")
    cli.add_argument("--figure",choices=("load-use","recovery","both"),default="load-use")
    cli.add_argument("--layout",choices=("wide","compact","both"),default="both")
    cli.add_argument("--keys-only",action="store_true",help="render the sampled cycles without interpolation")
    opts=cli.parse_args()
    if opts.figure!="load-use" and opts.six is None:
        cli.error("The recovery comparison requires --six")
    t=Capture(opts.vcd)
    for layout in ("wide","compact"):
        if opts.layout not in ("both",layout):
            continue
        compact=layout=="compact"
        suffix="-compact" if compact else ""
        if opts.figure!="recovery":
            export("load-use"+suffix,pipeline(t,opts.keys_only,compact),opts.keys_only)
        if opts.figure!="load-use":
            export("recovery"+suffix,recovery(opts.six,t,opts.keys_only,compact),opts.keys_only)
