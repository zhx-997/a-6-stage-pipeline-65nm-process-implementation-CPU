import argparse
from bisect import bisect_right
from functools import lru_cache
import json
from pathlib import Path
import subprocess

import cv2
import imageio_ffmpeg as ff
import numpy as np
from PIL import Image
import skia as sk

from chapters import FPS
from drawing import Fonts, Drawing, raster
from film import Film, paths, GOLD, ICE, H, W
from logic import TOPICS, Diagram, run
from render import stream, read
from sequence import TIMELINE, sec_label


HERE = Path(__file__).resolve().parent
LABELS = ("取址", "取指", "译码", "读寄存器", "执行", "访存", "前递", "写回", "写入")
START = (0, 4, 12, 20, 28, 36, 44, 55, 66, 74, 85)
TOTAL = START[-1]*FPS
PAPER = 14
LINE = 226
SECTIONS = {2: "fetch", 6: "address", 7: "return"}


def passage(shot, event):
    part, = [p for p in TIMELINE if p.shot == shot and p.event == event]
    return part


def timepoint(frame):
    if not 0 <= frame < TOTAL:
        raise ValueError(frame)
    k = bisect_right(START, frame/FPS)-1
    local = frame-START[k]*FPS
    if k == 0:
        return 0, "stage", local, FPS*4
    if frame >= 82*FPS:
        return 9, "pair", frame-82*FPS, FPS*3
    # In every chapter one schematic is followed by its physical observation.
    # The close-ups use exactly the three camera moves from the layout film.
    if k in SECTIONS and frame >= (START[k+1]-3)*FPS:
        return k, SECTIONS[k], frame-(START[k+1]-3)*FPS, 3*FPS
    n = (8*FPS-passage("six",k-1).length) if k in (3,8,9) else 5*FPS
    if local < n:
        return k, "diagram", local, n
    return k, "compare", local-n, 8*FPS-n


class Page(Diagram):
    def banner(self):
        self.g.clear(sk.ColorWHITE)
        self.text(55, 57, self.topic.title, 44, "strong", align="left", maxw=992)
        self.text(1545, 58, self.a.assembly, 34, "mono", align="right")
        self.path([(55,111),(1545,111)],100,1.5)

    def footer(self):
        pass


def circuit(book,k,phase):
    shape = sk.ImageInfo.Make(W,H,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType)
    pixels = np.empty((H,W), dtype="u1")
    surface = sk.Surface.MakeRasterDirect(shape,pixels,W)
    g = surface.getCanvas()
    g.scale(W/1600., H/900.)
    Page(g, book, k, phase*TOPICS[k].seconds).draw()
    surface.flushAndSubmit()
    # The diagram consists only of type and vector strokes. Use a dark paper
    # palette on film, while the separate engineering figures use white paper.
    return cv2.cvtColor(cv2.subtract(255,pixels), cv2.COLOR_GRAY2RGB).clip(PAPER,245)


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


def paired(book, raw, k, local, length):
    index = k-1
    phase = local/(length-1)
    if k == 1:
        # PC and the address are two views of the same IF request.
        index = int(local >= length//2)
        phase = (local % (length//2))/(length//2-1)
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
    p.text(63,58,title,51,"title",248,"left")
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
    k,what,i,count=timepoint(number)
    if what == "diagram":
        pixels=circuit(film.fonts,k,i/(count-1))
    elif what=="compare":
        pixels=paired(film.fonts,film.folder,k,i,count)
    else:
        part,=[p for p in TIMELINE if p.shot==what]
        pixels=film.frame(part,i)
    if k==0 or what=="pair":
        return pixels
    rgba,surface=raster(pixels)
    phase = (number/FPS-START[k])/(min(82,START[k+1])-START[k])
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
    width,fps=(896,10) if kind=="webp" else (640,5)
    # Preserve the first and last frames of each chapter in the preview.
    name=out/("story."+kind)
    with stream(name,width,fps,quality=62) as video:
        for k,(lo,hi) in enumerate(zip(START[:-1],START[1:],strict=True)):
            n=round(fps*(hi-lo)/2.5)
            for frame in np.rint(np.linspace(lo*FPS,hi*FPS-1,n)).astype(int):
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
