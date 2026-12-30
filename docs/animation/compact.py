import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import skia as sk

from chapters import CUTS, FPS
from drawing import Drawing, Fonts, raster, ramp
from film import W, H, GOLD, ICE, INK, WHITE, paths
from logic import TOPICS, run
from render import stream
from sequence import TIMELINE, sec_label


WIDTH, HEIGHT = 720, 960
SPAN = 1296
ZOOM = WIDTH/SPAN


def chain(p, r, i, u):
    labels = ("PC", r.im, "指令", "RF", "ALU", r.dm, "MEM2", "WB")
    coords = [(97, 784), (268, 784), (439, 784), (610, 784),
              (610, 880), (439, 880), (268, 880), (97, 880)]
    segments = [
        [(159,784), (206,784)], [(330,784), (377,784)], [(501,784), (548,784)],
        [(610,816), (610,848)], [(548,880), (501,880)], [(377,880), (330,880)],
        [(206,880), (159,880)], [(97,912), (97,939), (697,939), (697,784), (672,784)],
    ]
    for k, line in enumerate(segments, 1):
        active = i == k
        p.path(line, GOLD if active else (213 if k < i else 125), 3.3 if active else 2, k == 8, 12)
        if active and .04 < u < .85:
            p.dot_on(line, ramp(u, .04, .85), GOLD, 7.6, INK)
    p.path([(439,816), (439,832), (567,832), (567,848)], GOLD if i == 4 else 125, 2, tip=10)
    for j, (x, y) in enumerate(coords):
        current = j == i or (j == 3 and i == 8)
        tone = GOLD if current else (235 if i >= j else 165)
        p.box(x-62, y-32, 124, 64, tone if current else INK, tone, 2)
        p.text(x, y, labels[j], 31, "strong" if j == 2 else "bold", INK if current else tone)


def compact_frame(book, folder, index, local):
    part = TIMELINE[index]
    path = folder/part.shot/f"{part.offset+local:04d}.png"
    u = local/(part.length-1)
    image = np.full((HEIGHT, WIDTH, 3), INK, dtype="u1")
    with Image.open(path) as source:
        if source.size != (W, H):
            raise ValueError(source.size)
        if part.depth:
            x0 = (W-SPAN)//2 if part.shot in CUTS else W-SPAN
            region = source.crop((x0, 0, x0+SPAN, H))
            image[:600] = region.resize((WIDTH, 600), Image.Resampling.LANCZOS).convert("RGB")
        else:
            image[104:509] = source.resize((WIDTH, 405), Image.Resampling.LANCZOS).convert("RGB")
    if part.depth:
        y = np.arange(600)[:, None, None]
        fade = 1-.8*np.exp(-((y-19)/57)**2)-.85*np.exp(-((y-599)/42)**2)
        image[:600] = np.clip(image[:600]*fade, 0, 255).astype("u1")
    rgba, surface = raster(image)
    p = Drawing(surface.getCanvas(), book)
    if part.depth:
        i = part.event
        r = run(part.depth)
        event = r.events[i]
        title = r.titles[i]
        value = r.values[i]
        if part.shot not in CUTS:
            xy = np.asarray(json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))[str(r.depth)])
            xy[:, 0] -= x0/W
            targets = xy*np.array([W,H])*ZOOM
            if np.min(targets[:,0]) < 25 or np.max(targets[:,0]) > 695 or np.max(targets[:,1]) > 555:
                raise ValueError(("Core extends outside the mobile frame", path))
            p.g.save()
            p.g.scale(ZOOM, ZOOM)
            paths(p, r, xy, i, u)
            p.g.restore()
            signal = event["signal"]
            for k, x in enumerate((497, 607)):
                p.path([(x,574), (x+38,574)], (ICE, GOLD)[k], 5)
                p.text(x+59, 573, k, 30, "code", 250)
        else:
            cut = CUTS[part.shot]
            signal = f"M1 至 M{cut.metal} 局部互连"
            title = {"fetch":"取指字地址", "address":"数据字地址", "return":"读回数据"}[part.shot]
            value = r.core["routes"][part.shot]["signal"]+" = 1"
        p.text(29, 35, f"{r.name}  ·  {event['stage']}  ·  第 {event['cycle']} 拍",
               32, "strong", WHITE, "left", 420)
        p.text(691, 35, r.process, 30, "roman", WHITE, "right")
        p.text(29, 574, signal, 30, "strong" if part.shot in CUTS else "mono", WHITE, "left", 438)
        p.text(30, 640, title, 39, "title", WHITE, "left")
        p.text(690, 641, sec_label(event["time_ps"]), 30, "roman", 213, "right")
        p.text(30, 696, value, 38, "code", GOLD, "left")
        chain(p, r, i, u)
    else:
        r = run(6 if part.shot == "stage" else 7)
        heading, line, caption = {
            "stage": ("六级与七级流水线", "同一条加载指令", "右侧七级核心支持 40 条 RV32I 指令"),
            "transfer": ("七级同步取指", "IF1 发出取指请求", "IF2 将返回的指令字与 PC 配对"),
            "pair": ("两版写回结果", f"x{r.dst} = 0x{r.result:08X}", "第 7、5、3、1、0 位为 1"),
        }[part.shot]
        p.text(30, 52, "CPU117", 46, "bold", WHITE, "left")
        p.text(690, 52, heading, 35, "strong", WHITE, "right")
        p.text(30, 559, caption, 29, "cn", 216, "left")
        p.text(30, 631, line, 41, "code" if part.shot == "pair" else "title", WHITE, "left")
        p.text(30, 696, f"0x{r.pc:04X}   {r.assembly}", 36, "mono", GOLD, "left")
        chain(p, r, 8 if part.shot == "pair" else -1, u)
    surface.flushAndSubmit()
    return np.ascontiguousarray(rgba[:,:,:3])


def chart(p, t):
    a, b = run(6), run(7)
    n = min(7, int(t/3.5))
    amount = t/3.5-n
    p.g.clear(sk.ColorWHITE)
    p.text(30, 52, "逐拍对照", 42, "strong", align="left")
    p.text(689, 52, a.assembly, 31, "mono", align="right")
    p.path([(29,94), (691,94)], width=2.9)
    p.path([(29,101), (691,101)], width=1.3)
    for x, r in ((174,a), (526,b)):
        steps = list(r.cycles)
        done = n >= r.depth
        index = min(n,r.depth-1)
        cycle = r.cycles[steps[index]]
        p.text(x, 148, f"{r.name}   ·   第 {cycle} 拍", 32, "strong")
        values = {"IF":f"IM[{r.index}]", "IF1":f"0x{r.pc:04X}", "IF2":f"IM[{r.index}]",
                  "ID":f"x{r.src}={r.base}", "EX":f"{r.base}+{r.imm}={r.ea}",
                  "MEM1":f"DM[{r.addr}]", "MEM2":str(r.data), "WB":f"x{r.dst}={r.result}"}
        top, dy = 217, 88
        for j, label in enumerate(steps):
            y = top+dy*j
            on = not done and j == n
            shade = 16 if j <= n else 125
            if j < r.depth-1:
                pts = [(x,y+31), (x,y+dy-31)]
                p.path(pts, shade, 2.4, tip=12)
                if on and .08 < amount < .94:
                    p.dot_on(pts, ramp(amount,.08,.94), 16, 7)
            p.box(x-144, y-31, 288, 62, 17 if on else 255, shade, 2.1)
            p.text(x-124, y, label, 28, "bold", 255 if on else shade, "left")
            p.text(x+125, y, values[label], 29, "mono", 255 if on else shade, "right", 152)
        wb_y = top+dy*steps.index("WB")
        rf_y = top+dy*steps.index("ID")
        back = [(x+144,wb_y), (x+165,wb_y), (x+165,rf_y), (x+144,rf_y)]
        p.path(back, 19 if n>=r.depth-1 else 126, 2.1, True, 11)
        if n == r.depth-1 and .04 < amount < .98:
            p.dot_on(back, ramp(amount,.04,.98), 16, 7.8)
        if done:
            p.text(x, 818, f"x{r.dst} 已写入", 30, "strong")
        else:
            p.text(x, 818, f"周期 {sec_label(r.trace['period_ps'])}", 28, "cn", 85)
    for k in range(8):
        x = 29+k*84
        p.path([(x,866), (x+74,866)], 158, 1.7)
        w = 74*min(1.,max(0.,t/3.5-k))
        if w:
            p.box(x,862,w,7,16)
    line = ("六级读出指令，七级发出请求", "六级进入译码，七级接收指令",
            "六级计算地址，七级读出基址", "六级请求读数，七级计算地址",
            "六级读回 171，七级提交读地址", "六级进入写回，七级读回 171",
            "七级在上升沿写入 x28", "两版均写入 x28 = 171")[n]
    p.text(360, 913, line, 30, "strong", maxw=670)


def overview(book, out):
    # Vector companion for readers who request reduced motion.
    file = sk.FILEWStream(str(out/"system-compact.svg"))
    svg = sk.SVGCanvas.Make(sk.Rect.MakeWH(WIDTH,HEIGHT), file, sk.SVGCanvas.kConvertTextToPaths_Flag)
    chart(Drawing(svg,book), 13.1)
    del svg
    file.flush()
    gray = sk.ImageInfo.Make(WIDTH,HEIGHT,sk.ColorType.kGray_8_ColorType,sk.AlphaType.kOpaque_AlphaType)
    with stream(out/"system-compact.gif", WIDTH, 20, gray=True, height=HEIGHT) as sink:
        for i in range(TOPICS[0].seconds*20):
            data = np.empty((HEIGHT,WIDTH), "u1")
            surface = sk.Surface.MakeRasterDirect(gray, data, WIDTH)
            chart(Drawing(surface.getCanvas(),book), i/20)
            surface.flushAndSubmit()
            sink.write(data)


def playback(book, folder, out):
    starts = np.cumsum([0]+[part.length for part in TIMELINE])
    count = int(starts[-1]*8/(FPS*2))
    with stream(out/"chip-compact.webp", WIDTH, 8, height=HEIGHT, quality=56) as sink:
        for i, f in enumerate(np.rint(np.linspace(0, starts[-1]-1, count)).astype(int)):
            k = int(np.searchsorted(starts, f, side="right")-1)
            pic = compact_frame(book, folder, k, f-int(starts[k]))
            sink.write(pic)
            if i == 6:
                Image.fromarray(pic).save(out/"chip-compact.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fonts", type=Path)
    parser.add_argument("shots", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--stills", action="store_true")
    a = parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    fonts = Fonts(a.fonts)
    if a.stills:
        for j, part in enumerate(TIMELINE):
            picture = compact_frame(fonts, a.shots, j, part.length//2)
            Image.fromarray(picture).save(a.out/f"mobile-{j:02d}.png")
        for j in range(8):
            canvas, surface = raster(np.zeros((HEIGHT,WIDTH,3),"u1"))
            chart(Drawing(surface.getCanvas(), fonts), 3.5*j+1.75)
            surface.flushAndSubmit()
            Image.fromarray(canvas[:,:,:3]).save(a.out/f"comparison-{j}.png")
    else:
        overview(fonts, a.out)
        playback(fonts, a.shots, a.out)
