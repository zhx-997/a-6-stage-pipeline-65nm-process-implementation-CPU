import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
import skia as sk

from chapters import FPS
from compact import WIDTH, HEIGHT, compact_frame
from drawing import Drawing, Fonts, ramp, raster
from film import GOLD, ICE, WHITE
from logic import TOPICS, run
from render import stream
from sequence import sec_label, TIMELINE
from story import (timepoint, START, TOTAL, LABELS, NOTES, OUTRO, motion,
                   diagram_phase, body_light)


TITLES = ("", "取指字下标", "指令存储器的采样沿", "拆分指令字", "基址与立即数",
          "地址计算与加载相关", "同一地址的先写后读", "前递与分支比较", "写回数据选择", "写入目的寄存器")
SHADE=16


class Section(Drawing):
    def __init__(self, canvas, book, k, u):
        super().__init__(canvas,book)
        self.a,self.b=run(6),run(7)
        self.t=u
        self.k=k
        self.topic=TOPICS[k]
        self.step=min(len(self.topic.tabs)-1,int(u*len(self.topic.tabs)))
        self.phase=u*len(self.topic.tabs)-self.step

    def title(self,x,y,txt,sz=33,face="strong",width=660,ink=SHADE):
        self.text(x,y,txt,sz,face,ink,maxw=width)

    def node(self,x,y,w,tag,data="",on=False,h=106):
        shade=255 if on else SHADE
        self.box(x-w/2,y-h/2,w,h,SHADE if on else 255,SHADE,2.1)
        self.title(x,y-21 if data else y,tag,31,"strong",w-21,shade)
        if data:
            self.title(x,y+21,data,30,"mono",w-18,shade)

    def line(self,points,phase=None,dash=False):
        self.path(points,SHADE if phase is not None else 110,2.6,dash,13)
        if phase is not None and .05 < phase < .95:
            self.dot_on(points,ramp(phase,.03,.97),SHADE,7)

    def tag(self,first,second):
        self.title(360,798,first,31,"strong")
        self.title(360,849,second,28,"cn")

    def render(self,film=False):
        self.g.clear(sk.ColorWHITE)
        self.text(28,51,f"{self.k:02d}",43,"bold",align="left")
        self.path([(94,30),(94,74)],108)
        self.text(119,51,TITLES[self.k],38,"strong",align="left",maxw=562)
        self.path([(28,99),(692,99)],15,2.4)
        self.path([(28,106),(692,106)],70,1.1)
        getattr(self,self.topic.name)()
        self.path([(29,893),(691,893)],165,1.5)
        if not film:
            self.box(29,890,662*self.t,6,16)
            self.text(29,927,self.topic.tabs[self.step],28,"strong",align="left")
            self.text(692,927,self.a.assembly,26,"mono",align="right")

    def pc(self):
        a=self.a
        self.node(360,202,455,"程序计数器",f"0x{a.pc:08X}",self.step==0)
        for x,w,label,word,on in [(158,245,"PC[31:12]","0x00002",False),
                                  (428,260,"PC[11:2]",f"{a.index:010b}",self.step==1),
                                  (633,105,"[1:0]","00",False)]:
            self.line([(360,255),(360,299),(x,299),(x,343)],ramp(self.t,.12,.4))
            self.node(x,396,w,label,word,on)
        self.line([(428,449),(428,510),(360,510),(360,566)],ramp(self.t,.51,.82))
        self.title(224,508,f"字下标 {a.index}",30)
        self.node(360,628,488,f"指令存储器 IM[{a.index}]",f"0x{a.opcode:08X}",self.step==2,124)
        self.tag("每个指令字占 4 字节","0x2080 相对程序起点偏移 128 字节。")

    def im(self):
        for r,y in ((self.a,270),(self.b,591)):
            first="IF" if r.six else "IF1"
            t0=r.trace["edge_ps"][first]-r.trace["period_ps"]
            self.text(35,y-113,f"{r.name}   ·   {r.im}",34,"strong",align="left")
            self.text(686,y-111,"半周期  5 ns" if r.six else "一周期  12.50 ns",30,"cn",align="right")
            points=[(39,y+13)]
            x0=82
            dx=257 if r.six else 132
            n=1 if r.six else 2
            end=2*n
            for j in range(end+1):
                x=x0+dx*j
                row=y-28 if j%2==0 else y+13
                points.extend([(x,points[-1][1]),(x,row)])
                self.path([(x,y-42),(x,y+93)],160,1.6,True)
            points.append((685,y-28))
            self.path(points,15,3)
            for j,tag in [(0,"发出地址"),(n,"采样地址"),(end,"锁存指令")]:
                x=x0+dx*j
                self.title(x,y+64,tag,28)
                self.title(x,y+120,sec_label(t0+j*r.trace["period_ps"]/2),27,"roman")
            cursor=x0+min(4*self.t,end)*dx
            self.path([(cursor,y-43),(cursor,y+24)],17,4.2)
            self.circle(cursor,y+24,7,16)
            if 4*self.t>=n:
                self.circle(x0+dx*n,y-8,10,17,255)
        self.path([(30,430),(690,430)],150,1.6)
        self.tag("取指端的两个采样沿","七级将请求的 PC 与返回的指令字配对。")

    def decode(self):
        r=self.a
        self.title(360,175,f"0x{r.opcode:08X}",45,"code")
        for x,label in [(95,"位段"),(234,"字段"),(433,"二进制值"),(620,"译码")]:
            self.title(x,265,label,29)
        fields=((31,20,"imm",f"+{r.imm}",2),(19,15,"rs1",f"x{r.src}",1),
                (14,12,"funct3","字",0),(11,7,"rd",f"x{r.dst}",3),(6,0,"opcode","加载",0))
        for i,(hi,lo,name,meaning,step) in enumerate(fields):
            y=349+i*86
            on=self.step==step
            self.box(26,y-43,668,86,16 if on else 255,29,1.5)
            color=255 if on else 18
            s=f"{r.opcode:032b}"[31-hi:32-lo]
            self.title(95,y,f"{hi}:{lo}",29,"mono",112,color)
            self.title(225,y,name,29,"mono",115,color)
            self.title(433,y,s,31,"mono",226,color)
            self.title(621,y,meaning,29,"strong",119,color)
        self.tag("LW 只使用一个源寄存器","第 24 至 20 位属于立即数。")

    def rf(self):
        r=self.a
        for j,(x,key,raw,what,out,value) in enumerate([
                (180,"rs1",f"{r.src:05b}","读端口 A",f"x{r.src} = {r.base}",r.base),
                (540,"imm[11:0]",f"{r.imm:012b}","符号扩展",f"+{r.imm}",r.imm)]):
            self.node(x,210,294,key,raw,self.step==j)
            self.line([(x,263),(x,362)],self.phase if self.step==j else None)
            self.node(x,415,294,what,out,self.step==j)
            self.line([(x,468),(x,597)],self.phase if self.step==2 else None)
            self.node(x,650,294,"ID/EX",f"0x{value:08X}",self.step==2)
        self.tag("两路操作数在同一上升沿锁存","六级第 573 拍，七级第 577 拍。")

    def alu(self):
        r=self.a
        for x,label,value in ((180,"基址",str(r.base)),(540,"字节偏移",str(r.imm))):
            self.node(x,207,259,label,value,self.step==0)
            self.line([(x,260),(x,288),(260 if x<360 else 460,288),(260 if x<360 else 460,331)],
                      ramp(self.t,.03,.27))
        self.path([(126,331),(320,331),(360,358),(400,331),(594,331),
                   (513,466),(207,466)],16,2.2,fill=16 if self.step==0 else 255)
        self.title(360,405,f"{r.base} + {r.imm} = {r.ea}",36,"mono",320,255 if self.step==0 else 16)
        self.title(360,544,"检测到对 x28 的数据相关",31)
        self.node(180,661,283,"EX 级的 LW","rd = x28",self.step==1)
        self.node(540,661,283,"ID 级的 BEQ","rs2 = x28",self.step==1)
        self.title(360,660,"=",44,"bold")
        self.tag("LW 进入 MEM1，BEQ 停顿一拍","EX 给出字节地址，MEM2 才能提供读数。")

    def memory(self):
        r=self.a
        self.node(360,207,550,"先执行 SW",f"0x{r.trace['store']['pc']:04X}   sw x27, 4(x29)",self.step==0)
        self.line([(228,260),(228,380)],ramp(self.t,.03,.23))
        self.text(256,317,"写数据 171",30,"strong",align="left")
        self.node(360,438,550,"数据存储器",f"DM[{r.addr}] = 0x{r.data:08X}",self.step==2,116)
        self.node(360,687,550,"再执行 LW",f"0x{r.pc:04X}   {r.assembly}",self.step in (1,3))
        self.line([(155,634),(155,496)],ramp(self.t,.3,.61))
        self.line([(568,496),(568,634)],ramp(self.t,.7,.98))
        self.text(178,543,"读地址 20",28,"cn",align="left")
        self.text(544,592,"返回 171",28,"cn",align="right")
        self.tag("两次请求分别相隔 4 拍和 5 拍","六级第 571、575 拍，七级第 574、579 拍。")

    def forward(self):
        a=self.a
        self.node(360,204,517,"MEM2 加载读数",f"0x{a.data:08X}",self.step==0)
        for x,tag,data in [(184,"写回寄存器","171"),(535,"前递操作数 B","B = 171")]:
            self.line([(360,257),(360,307),(x,307),(x,367)],ramp(self.t,.14,.56))
            self.node(x,420,294,tag,data,self.step==1)
        self.line([(535,473),(535,552),(450,552),(450,609)],ramp(self.t,.58,.83))
        self.title(216,544,"A = 171",33,"mono")
        self.line([(216,571),(216,609)],ramp(self.t,.58,.83))
        self.node(360,665,544,"EX 执行 BEQ","171 = 171",self.step==2,112)
        self.tag("比较结果相等，分支成立","目标地址为 0x2084 + 16 = 0x2094。")

    def wb(self):
        for x,r in ((180,self.a),(540,self.b)):
            self.title(x,157,f"{r.name}   ·   第 {r.cycles['WB']} 拍",31)
            nodes = (("级间寄存器","DR_WB"),("写回选择器","WDSel = 01"),("写回端口","WD = 171")) if r.six else (
                ("MEM2 选择器","q_load = 1"),("级间寄存器","w_data"),("提交端口","data = 171"))
            for j,(tag,val) in enumerate(nodes):
                y=266+j*196
                on=(self.step==2 if j==2 else self.step==r.depth-6 and j==int(r.six))
                self.node(x,y,295,tag,val,on)
                if j:
                    v=self.phase*2-j+1
                    self.line([(x,y-143),(x,y-53)],v if self.step==r.depth-6 else None)
        self.tag("写回数据均为 171","六级在 WB 选择，七级在 MEM2 选择。")

    def commit(self):
        active=self.t>=.5
        for x,r in ((180,self.a),(540,self.b)):
            self.node(x,215,294,f"{r.name}写入沿",sec_label(r.trace["edge_ps"]["WB"]),not active)
            self.line([(x,268),(x,332)],ramp(self.t,.16,.53))
            self.node(x,385,294,"存储单元",f"x{r.dst} = 171" if active else "Q[28] = X",active)
        for row in range(4):
            y=510+row*61
            high=31-row*8
            self.text(142,y,f"{high}:{high-7}",28,"mono",align="right")
            for col in range(8):
                x=187+61*col
                val=self.a.core["write"]["bits"][row*8+col] if active else "X"
                on=val=="1"
                self.box(x,y-27,54,54,16 if on else 255,16)
                self.title(x+27,y,val,31,"mono",47,255 if on else 16)
        self.tag("第 7、5、3、1、0 位为 1","128 + 32 + 8 + 2 + 1 = 171")


def gray(book,k,t,film=False):
    shape=sk.ImageInfo.Make(WIDTH,HEIGHT,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType)
    image=np.empty((HEIGHT,WIDTH),dtype="u1")
    surface=sk.Surface.MakeRasterDirect(shape,image,WIDTH)
    Section(surface.getCanvas(),book,k,t).render(film)
    surface.flushAndSubmit()
    return image


def export(book,dest,k):
    name=TOPICS[k].name+"-compact"
    data=sk.FILEWStream(str(dest/(name+".svg")))
    canvas=sk.SVGCanvas.Make(sk.Rect.MakeWH(WIDTH,HEIGHT),data,sk.SVGCanvas.kConvertTextToPaths_Flag)
    Section(canvas,book,k,.61 if k!=9 else .94).render()
    del canvas
    data.flush()
    with stream(dest/(name+".gif"),WIDTH,20,gray=True,height=HEIGHT) as sink:
        for i in range(180):
            sink.write(gray(book,k,i/180))
    print("Chapter",k,name,flush=True)


def mobile_story(book,frames,shots,output):
    with stream(output,WIDTH,6,height=HEIGHT,quality=56) as video:
        for f in range(0,TOTAL,FPS//6):
            shot,i=timepoint(f)
            k,kind,idx=shot.chapter,shot.kind,shot.index
            if kind=="diagram":
                state=gray(book,k,diagram_phase(shot,i),True)
                img=cv2.cvtColor((255-state).clip(14,245),cv2.COLOR_GRAY2RGB)
                light=body_light(shot,i)
                img[110:750]=cv2.convertScaleAbs(img[110:750],alpha=light,beta=14*(1-light))
            elif kind=="compare":
                base=np.full((HEIGHT,WIDTH,3),14,dtype="u1")
                with Image.open(frames/f"{f:04d}.png") as paired:
                    for x,top in ((63,163),(997,525)):
                        base[top:top+317,21:434]=paired.crop((x,189,x+860,849)).resize(
                            (413,317),Image.Resampling.LANCZOS)
                rgba,canvas=raster(base)
                p=Drawing(canvas.getCanvas(),book)
                p.text(30,47,"版图  ·  "+TITLES[k],37,"title",WHITE,"left",656)
                p.text(30,111,run(6).values[idx],35,"mono",GOLD,"left",664)
                for top,r in ((163,run(6)),(525,run(7))):
                    e=r.events[idx]
                    p.text(464,top+40,r.name+"  ·  "+e["stage"],31,"strong",WHITE,"left",235)
                    p.text(464,top+107,"第 "+str(e["cycle"])+" 拍",29,"cn",237,"left")
                    p.text(464,top+167,sec_label(e["time_ps"]),29,"roman",237,"left")
                    p.text(464,top+235,e["signal"],27,"mono",WHITE,"left",235)
                for x,c,label in ((515,ICE,0),(637,GOLD,1)):
                    p.path([(x-50,869),(x-13,869)],c,5)
                    p.text(x+13,869,label,30,"mono",WHITE)
                canvas.flushAndSubmit()
                img=np.ascontiguousarray(rgba[:,:,:3])
            else:
                j,=[j for j,p in enumerate(TIMELINE) if p.shot==kind]
                source=round(motion(shot,i)*(TIMELINE[j].length-1))
                img=compact_frame(book,shots,j,source)
                video.write(cv2.convertScaleAbs(img,alpha=body_light(shot,i)))
                continue
            rgba,surface=raster(img)
            p=Drawing(surface.getCanvas(),book)
            if kind=="diagram":
                action,result=NOTES[k][idx]
                p.box(0,751,WIDTH,138,14)
                p.text(360,787,f"{idx+1} / {len(NOTES[k])}    {action}",34,"strong",GOLD,maxw=670)
                p.text(360,850,result,29,"cn",246,maxw=674)
            p.path([(28,891),(692,891)],100,2)
            progress = (f/FPS-START[k])/(min(START[k+1],OUTRO)-START[k])
            p.box(28,888,664*progress,6,WHITE)
            p.text(28,925,f"{k:02}   {LABELS[k-1]}",29,"strong",WHITE,"left")
            p.text(691,925,run(6).assembly,29,"mono",WHITE,"right")
            surface.flushAndSubmit()
            video.write(np.ascontiguousarray(rgba[:,:,:3]))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=("diagrams","movie","sample"))
    cli.add_argument("fonts",type=Path)
    cli.add_argument("dest",type=Path)
    cli.add_argument("--frames",type=Path)
    cli.add_argument("--shots",type=Path)
    a=cli.parse_args()
    a.dest.mkdir(parents=True,exist_ok=True)
    fonts=Fonts(a.fonts)
    if a.action=="movie":
        if not a.frames or not a.shots:
            cli.error("Supply story frames and the original rendered shots")
        mobile_story(fonts,a.frames,a.shots,a.dest/"story-compact.webp")
    else:
        for k in range(1,10):
            if a.action=="sample":
                Image.fromarray(gray(fonts,k,.62)).resize((360,480),Image.Resampling.LANCZOS).save(a.dest/f"c{k}.png")
            else:
                export(fonts,a.dest,k)
