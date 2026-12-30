import argparse
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from itertools import accumulate
import json
from pathlib import Path
import subprocess

import cv2
import imageio_ffmpeg as ff
import numpy as np
from PIL import Image
import skia as sk

from chapters import FPS
from drawing import Fonts, Drawing, limit, ramp, raster
from film import Film, paths, GOLD, ICE, H, W
from logic import TOPICS, Diagram, run
from render import stream, read
from sequence import TIMELINE, sec_label


HERE = Path(__file__).resolve().parent
LABELS = ("取址", "取指", "译码", "读寄存器", "执行", "访存", "前递", "写回", "写入")
PAPER = 14
STEP_SECONDS = 3
INTRO_SECONDS = 5
OUTRO_SECONDS = 4
MOVES = (
    (),
    (("compare", 0, 3), ("compare", 1, 3)),
    (("fetch", 1, 4),),
    (("compare", 2, 4),),
    (("compare", 3, 4),),
    (("compare", 4, 4),),
    (("compare", 5, 4), ("address", 5, 4)),
    (("compare", 6, 4), ("return", 6, 4)),
    (("compare", 7, 4),),
    (("compare", 8, 4), ("pair", 8, OUTRO_SECONDS)),
)
NOTES = (
    (),
    (("给出指令地址", "PC 指向 0x2080 处的加载指令。"),
     ("截取地址位", "取 PC 的第 11 至 2 位，得到字下标 32。"),
     ("读出指令字", "第 32 号指令字为 0x004EAE03。")),
    (("发出取指请求", "两版都向指令存储器送出字下标 32。"),
     ("六级采样地址", "5750 ns，六级 IM 在下降沿采样。"),
     ("七级采样地址", "7231.25 ns，七级 IM7 在上升沿采样。"),
     ("锁存返回的指令", "七级将指令和原 PC 一起送入译码级。")),
    (("识别加载类型", "操作码和功能码指定加载一个 32 位字。"),
     ("选择源寄存器", "rs1 = 29，从 x29 读取基址。"),
     ("提取立即数", "最高 12 位给出偏移量 4 字节。"),
     ("确定写入位置", "rd = 28，加载结果将写入 x28。")),
    (("读出基址", "寄存器堆的读端口 A 给出 76。"),
     ("扩展立即数", "符号扩展后，偏移量为 0x00000004。"),
     ("锁存两个操作数", "ID/EX 在同一上升沿锁存 76 和 4。")),
    (("计算字节地址", "基址加偏移量，76 + 4 = 80。"),
     ("检测数据相关", "BEQ 需要读取 LW 即将写入的 x28。"),
     ("保持译码级", "LW 继续访存，BEQ 在 ID 等待一拍。")),
    (("前序 SW 写入", "七级 dm_wstrb = 1111，将 171 写入第 20 号字的全部四个字节。"),
     ("本次 LW 寻址", "字节地址 0x50 右移两位，得到 20。"),
     ("存储器采样", "上升沿到达，存储器接收读地址 20。"),
     ("返回加载数据", "MEM2 读到 0x000000AB，即 171。")),
    (("保留写回数据", "读数 171 同时送往写回和前递通路。"),
     ("前递给 BEQ", "执行级直接用 171 作为操作数 B。"),
     ("比较并跳转", "两个操作数相等，目标地址为 0x2094。")),
    (("六级在 WB 选择", "先锁存到 DR_WB，再选择读数 171。"),
     ("七级在 MEM2 选择", "先选出读数 171，再锁存到 w_data。"),
     ("核对写回端口", "两版均给出写地址 28 和写数据 171。")),
    (("检查写使能", "写使能有效，等待下一个上升沿。"),
     ("写入 x28", "上升沿到达，32 个存储位同时更新。"),
     ("核对写入结果", "置位的是第 7、5、3、1、0 位，合计 171。")),
)


@dataclass(frozen=True)
class Shot:
    chapter: int
    kind: str
    index: int
    seconds: int


def shots():
    yield Shot(0,"stage",0,INTRO_SECONDS)
    for k in range(1,len(TOPICS)):
        if len(NOTES[k]) != len(TOPICS[k].tabs):
            raise ValueError(("Operation and diagram disagree", k))
        for step in range(len(NOTES[k])):
            yield Shot(k,"diagram",step,STEP_SECONDS)
        for kind, index, seconds in MOVES[k]:
            yield Shot(k,kind,index,seconds)


SHOTS = tuple(shots())
EDGES = tuple(accumulate((s.seconds for s in SHOTS), initial=0))
START = tuple(EDGES[i] for i,s in enumerate(SHOTS)
              if i == 0 or s.chapter != SHOTS[i-1].chapter)+(EDGES[-1],)
OUTRO = EDGES[-2]
TOTAL = EDGES[-1]*FPS


def passage(shot, event):
    part, = [p for p in TIMELINE if p.shot == shot and p.event == event]
    return part


def timepoint(frame):
    if not 0 <= frame < TOTAL:
        raise ValueError(frame)
    pos = bisect_right(EDGES,frame/FPS)-1
    return SHOTS[pos], frame-EDGES[pos]*FPS


def motion(shot, local):
    # Establish the inputs, then move, then hold the result for one second.
    lead = FPS//3 if shot.kind == "diagram" else 0
    return limit((local-lead)/((shot.seconds-1)*FPS-1-lead))


def diagram_phase(shot, local):
    k,j = shot.chapter,shot.index
    u = motion(shot,local)
    if k == 2:
        # Stop the cursors on address launch, the two sample edges and ID.
        points = (0.,0.,.25,.5,1.)
        return min(.999999, points[j]+(points[j+1]-points[j])*u)
    return (j+min(.999999,u))/len(NOTES[k])


def body_light(shot,local):
    # Change layouts through a short dip in brightness. Text stays sharp.
    first = shot.kind!="diagram" or shot.index==0
    last = shot.kind!="diagram" or shot.index==len(NOTES[shot.chapter])-1
    incoming = ramp(local,0,7) if first and shot.kind!="stage" else 1.
    outgoing = ramp(shot.seconds*FPS-1-local,0,7) if last and shot.kind!="pair" else 1.
    return .55 + .45*min(incoming,outgoing)


def circuit(book,shot,local):
    k = shot.chapter
    shape = sk.ImageInfo.Make(W,H,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType)
    pixels = np.full((H,W),255,dtype="u1")
    surface = sk.Surface.MakeRasterDirect(shape,pixels,W)
    g = surface.getCanvas()
    g.scale(W/1600., H/900.)
    # The standalone diagrams have longer captions. Keep the central circuit
    # and put this film's current action and result in fixed positions.
    g.clipRect(sk.Rect.MakeLTRB(0,110,1600,712))
    page = Diagram(g, book, k, diagram_phase(shot,local)*TOPICS[k].seconds)
    getattr(page,page.topic.name)()
    surface.flushAndSubmit()
    return cv2.cvtColor(cv2.subtract(255,pixels), cv2.COLOR_GRAY2RGB).clip(PAPER,245)


def caption(p,shot):
    k,j = shot.chapter,shot.index
    action,result = NOTES[k][j]
    p.text(64,64,TOPICS[k].title,49,"strong",246,"left",1040)
    p.text(1856,64,f"{j+1} / {len(NOTES[k])}    {action}",43,"strong",GOLD,"right",691)
    p.path([(64,123),(1856,123)],120,1.6)
    p.text(W/2,898,result,44,"strong",245,maxw=1780)


def track(p,k,phase):
    p.box(0,953,W,127,PAPER)
    p.path([(65,963),(1855,963)],94,1.6)
    step=1790/len(LABELS)
    for i,text in enumerate(LABELS,1):
        cx=65+(i-.5)*step
        selected = i==k
        tone = 248 if selected else 173
        width = p.fonts.width(text,"strong",33)
        x = cx-width/2-13
        p.circle(x,1019,22,245 if selected else PAPER,tone,1.8)
        p.text(x,1019,i,31,"bold",PAPER if selected else tone)
        p.text(x+37,1019,text,33,"strong",tone,"left")
        if selected:
            p.box(cx-.5*step,961,step*phase,4,246)


@lru_cache(maxsize=48)
def frame_refs(depth,event):
    return passage("six" if depth==6 else "seven",event)


def paired(book,raw,shot,local):
    k,index = shot.chapter,shot.index
    phase = motion(shot,local)
    chips = np.full((H,W,3),PAPER,dtype="u1")
    placements=[]
    for x,r in ((63,run(6)),(997,run(7))):
        part=frame_refs(r.depth,index)
        number=part.offset+round(phase*(part.length-1))
        png=raw/part.shot/f"{number:04d}.png"
        xy=np.asarray(json.loads(png.with_suffix(".json").read_text(encoding="utf-8"))[str(r.depth)])
        # Each die is viewed at a different magnification. No point is
        # individually moved to make the two placements appear alike.
        x0,y0=656,70
        width,height=1240,952
        with Image.open(png) as im:
            if im.size != (W,H):
                raise ValueError(png)
            region = im.crop((x0,y0,x0+width,y0+height))
            px = region.resize((860,660),Image.Resampling.LANCZOS).convert("RGB")
        chips[189:849,x:x+860]=np.asarray(px)
        xy[:,0] = ((xy[:,0]*W-x0)*860/width+x)/W
        xy[:,1] = ((xy[:,1]*H-y0)*660/height+189)/H
        if not (np.all(xy[:,0]*W>x+20) and np.all(xy[:,0]*W<x+840)
                and np.all(xy[:,1]*H>203) and np.all(xy[:,1]*H<837)):
            raise ValueError(("Chip outside the dual view",k,local,r.depth))
        placements.append((x,r,xy))
    rgba,surface=raster(chips)
    p=Drawing(surface.getCanvas(),book)
    title=run(6).titles[index]
    if k==1 and index==1:
        title="指令存储器的字下标"
    if k==3:
        title="指令存储器的返回字"
    p.text(63,58,"版图  ·  "+title,47,"title",248,"left",785)
    p.text(1857,58,run(6).values[index],42,"code",GOLD,"right")
    p.path([(63,105),(1857,105)],126,1.6)
    for x,r,xy in placements:
        e=r.events[index]
        paths(p,r,xy,index,phase)
        p.text(x,147,f"{r.name}   ·   {e['stage']}   ·   第 {e['cycle']} 拍",35,"strong",238,"left")
        p.text(x+860,147,f"{r.process}   /   {r.side:.3f} μm",31,"roman",211,"right")
        p.text(x,900,e["signal"],33,"mono",241,"left")
        p.text(x+860,900,sec_label(e["time_ps"]),33,"roman",231,"right")
    for center,color,label in ((899,ICE,0),(1021,GOLD,1)):
        p.path([(center-39,58),(center,58)],color,6)
        p.text(center+26,58,label,35,"mono",255)
    surface.flushAndSubmit()
    return np.ascontiguousarray(rgba[:,:,:3])


def draw(film, number):
    shot,i=timepoint(number)
    k,what=shot.chapter,shot.kind
    if what == "diagram":
        pixels=circuit(film.fonts,shot,i)
    elif what=="compare":
        pixels=paired(film.fonts,film.folder,shot,i)
    else:
        part,=[p for p in TIMELINE if p.shot==what]
        pixels=film.frame(part,round(motion(shot,i)*(part.length-1)))
    light=body_light(shot,i)
    if light<1:
        y0,y1=(182,850) if what=="compare" else ((136,853) if what=="diagram" else (0,H))
        level = PAPER if what=="diagram" else 0
        pixels[y0:y1]=cv2.convertScaleAbs(pixels[y0:y1],alpha=light,beta=level*(1-light))
    if k==0 or what=="pair":
        return pixels
    rgba,surface=raster(pixels)
    if what=="diagram":
        caption(Drawing(surface.getCanvas(),film.fonts),shot)
    phase = (number/FPS-START[k])/(min(OUTRO,START[k+1])-START[k])
    track(Drawing(surface.getCanvas(),film.fonts),k,phase)
    surface.flushAndSubmit()
    return np.ascontiguousarray(rgba[:,:,:3])


def frames(book,shots,dest,chapters,stills):
    film=Film(book,shots)
    for k in chapters:
        start,end=START[k]*FPS,START[k+1]*FPS
        for i in range(start,end):
            if stills and i%24!=12:
                continue
            pic=Image.fromarray(draw(film,i))
            if stills:
                pic=pic.resize((960,540),Image.Resampling.LANCZOS)
            pic.save(dest/f"{i:04d}.png",compress_level=1)
        print("Rendered",k,start,end,flush=True)


def movie(folder,out):
    raw=folder/"unmarked.mp4"
    with stream(raw,W,FPS,quality=21) as video:
        for i in range(TOTAL):
            video.write(read(folder,i,W))
    command=[ff.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-nostdin","-y",
             "-i",str(raw),"-f","ffmetadata","-i",str(HERE/"story.ffmeta"),
             "-map","0:v:0","-an","-map_metadata","1","-map_chapters","1","-c:v","copy",
             "-movflags","+faststart",str(out/"story.mp4")]
    subprocess.run(command,check=True)


def web(folder,out,kind):
    width,fps=(896,6) if kind=="webp" else (576,3)
    # All formats share the MP4 timeline. Only the sampling frequency changes.
    name=out/("story."+kind)
    with stream(name,width,fps,quality=58) as video:
        for frame in range(0,TOTAL,FPS//fps):
            video.write(read(folder,frame,width))
    print(name.name,name.stat().st_size,flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=("frames","stills","movie","webp","gif"))
    cli.add_argument("folder",type=Path,help="Uncompressed story frames")
    cli.add_argument("--fonts",type=Path)
    cli.add_argument("--shots",type=Path)
    cli.add_argument("--out",type=Path,default=HERE/"media")
    cli.add_argument("--chapters",nargs="+",type=int,choices=range(10),default=list(range(10)))
    a=cli.parse_args()
    if a.action in ("frames","stills"):
        if not a.fonts or not a.shots:
            cli.error("Specify --fonts and --shots")
        a.folder.mkdir(parents=True,exist_ok=True)
        frames(a.fonts,a.shots,a.folder,a.chapters,a.action=="stills")
    elif a.action=="movie":
        movie(a.folder,a.out)
    else:
        web(a.folder,a.out,a.action)
