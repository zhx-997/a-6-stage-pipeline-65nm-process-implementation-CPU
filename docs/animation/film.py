import argparse
from functools import lru_cache
import json
from math import pi, sin
from pathlib import Path

import cv2
import numpy as np
import skia as sk
from PIL import Image

from chapters import CUTS, INSERT
from drawing import Drawing, Fonts, ramp, raster
from sequence import GEO, Run, TIMELINE, sec_label


W, H = 1920, 1080
GOLD = (255, 193, 93)
ICE = (83, 215, 255)
INK = (9, 12, 15)
WHITE = (252, 252, 252)
cv2.setNumThreads(2)


@lru_cache(maxsize=4)
def matte(kind):
    x, y = np.meshgrid(np.arange(W)/W, np.arange(H)/H)
    if kind == "core":
        left = np.clip((x-.274)/.17, 0., 1.)
        density = .89*(1-left*left*(3-2*left))
        grad = .78*np.exp(-((y-.992)/.102)**2)+.73*np.exp(-(np.maximum(0,y-.066)/.066)**2)
        v = (1-density)*(1-grad)*.90
    elif kind == "metal":
        q = np.maximum(0, x-.37)/.21
        v = 1-.83*np.exp(-(q**2+(np.maximum(0,y-.165)/.156)**2))
    else:
        q = np.maximum(0, x-.325)/.16
        v = 1-.78*np.exp(-(q**2+(np.maximum(0,y-.126)/.143)**2))
    return np.asarray(v[:, :, None], dtype="f4")


def finish(image, kind):
    light = cv2.subtract(image, (212, 212, 212, 0))
    small = cv2.resize(light, (W//4, H//4), interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(small, (0, 0), 3.1)
    frame = cv2.addWeighted(image, 1., cv2.resize(blur, (W, H)), .58, 0)
    return (frame*matte(kind)).astype("u1")


@lru_cache(maxsize=32)
def net_shapes(depth, step):
    event = Run(depth).events[step]
    result = []
    for value in (0, 1):
        shape = sk.Path()
        for state, _, xy in event["paths"]:
            if state == value:
                shape.moveTo(*xy[0])
                for q in xy[1:]:
                    shape.lineTo(*q)
        result.append(shape)
    return result


def project(run, corners):
    side = run.side
    origin = np.asarray([[0, 0], [side, 0], [side, side], [0, side]], dtype="f4")
    target = np.asarray(corners, dtype="f4")*np.array([[W, H]], dtype="f4")
    if not cv2.isContourConvex(target) or cv2.contourArea(target, oriented=True) >= 0:
        raise ValueError(("Unexpected die orientation", target))
    matrix = cv2.getPerspectiveTransform(origin, target)
    delta = cv2.perspectiveTransform(origin[None], matrix)[0]-target
    if np.max(np.abs(delta)) > .005:
        raise ValueError("Die projection is not aligned with the rendered corners")
    return sk.Matrix.MakeAll(*matrix.ravel().tolist()), target


def circuit(p, run, i, fraction):
    # A single walk around the datapath. The WB return terminates on the same
    # RF symbol that supplied the original base address.
    coords = [(205, 336), (507, 336), (507, 520), (205, 520),
              (205, 704), (507, 704), (507, 888), (205, 888)]
    modules = ("PC", run.im+"  核外", "指令字" if i < 3 else "指令译码", "寄存器堆", "ALU",
               run.dm+"  核外", "MEM2", "WB")
    lines = [[(313,336), (399,336)], [(507,394), (507,462)],
             [(399,520), (313,520)], [(205,578), (205,646)],
             [(313,704), (399,704)], [(507,762), (507,830)],
             [(399,888), (313,888)], [(97,888), (49,888), (49,520), (97,520)]]
    for target, pts in enumerate(lines, 1):
        active = i == target
        tone = GOLD if active else (205 if i > target else 115)
        p.path(pts, tone, 3.5 if active else 2.1, target == 8, 14)
        if active and fraction < .73:
            p.dot_on(pts, ramp(fraction, .02, .75), GOLD, 9, INK)
    imm_path = [(507,578), (507,611), (271,611), (271,646)]
    p.path(imm_path, GOLD if i == 4 else (195 if i > 4 else 115), 2.1, tip=13)
    if i == 4 and fraction < .73:
        p.dot_on(imm_path, ramp(fraction, .02, .75), GOLD, 9, INK)
    p.box(306, 578, 126, 29, (14, 15, 16, 229))
    p.text(369, 592, f"imm = {run.imm}" if i >= 3 else "imm", 26, "mono", GOLD if i == 4 else 208)
    for j, (x, y) in enumerate(coords):
        current = i == j or (i == 8 and j == 3)
        seen = i >= j
        stroke = GOLD if current else (202 if seen else 122)
        fg = INK if current else (252 if seen else 173)
        fill = GOLD if current else (16, 18, 20, 225)
        p.box(x-108, y-58, 216, 116, fill, stroke, 2.3 if current else 1.8)
        face = "bold" if j in (0, 4, 6, 7) else "strong"
        p.text(x, y-20 if seen else y, modules[j], 34 if face == "bold" else 31,
               face, fg, maxw=198)
        if seen:
            label = run.short[j]
            if j == 3 and i >= 7:
                label = run.short[8] if i == 8 else f"Q[{run.dst}] = X"
            if i == 6 and j == 6:
                label = f"{run.data} → EX"
            p.text(x, y+23, label, 30, "code" if current else "mono", fg, maxw=198)


def paths(p, run, corners, i, u):
    matrix, target = project(run, corners)
    p.path(target.tolist(), None, fill=(5, 9, 14, 104))
    event = run.events[i]
    shapes = net_shapes(run.depth, i)
    # A paused jump to the first frame of any chapter must show the whole bus.
    alpha = .90+.10*ramp(u, 0, .16)
    for value, (color, width) in enumerate(((ICE, 2.7), (GOLD, 4.7))):
        projected = sk.Path()
        shapes[value].transform(matrix, projected)
        for rgba, pen_width in ((INK+(round(192*alpha),), width+3),
                                (color+(round((180+70*value)*alpha),), width)):
            pen = sk.Paint(AntiAlias=True, Color=sk.Color(*rgba))
            pen.setStyle(sk.Paint.kStroke_Style)
            pen.setStrokeJoin(sk.Paint.kRound_Join)
            pen.setStrokeCap(sk.Paint.kRound_Cap)
            pen.setStrokeWidth(pen_width)
            p.g.drawPath(projected, pen)
    for value, px, py in sorted(event["markers"]):
        pt = matrix.mapXY(px, py)
        radius = (8 if value else 5.5)*(1+.16*sin(pi*ramp(u, 0, .28)))
        ink = GOLD if value else ICE
        if event["anchor"] == "pin":
            p.box(pt.x()-radius, pt.y()-radius, radius*2, radius*2, ink, INK, 2)
        else:
            p.circle(pt.x(), pt.y(), radius, ink, INK, 2)
        if value and i == 8:
            p.circle(pt.x(), pt.y(), radius+5+3*sin(pi*u), None, GOLD, 2.5)
    if (run.depth, i) in INSERT and u > .55:
        cut = CUTS[INSERT[run.depth, i]]
        pt = matrix.mapXY(cut.x, cut.y)
        focus = ramp(u, .55, .92)
        p.circle(pt.x(), pt.y(), 42-21*focus, None, INK, 6)
        p.circle(pt.x(), pt.y(), 42-21*focus, None, WHITE, 2.7)
        p.circle(pt.x(), pt.y(), 6, GOLD, INK, 2)


def die_frame(p, run, corners, passage, u):
    i = passage.event
    event = run.events[i]
    paths(p, run, corners, i, u)
    p.text(60, 66, f"{run.name}流水线   ·   {event['stage']}   ·   第 {event['cycle']} 拍",
           35, "strong", 239, "left", 570)
    p.text(60, 148, run.titles[i], 54, "title", WHITE, "left")
    p.text(62, 222, run.values[i], 40, "code", GOLD, "left", 568)
    circuit(p, run, i, u)
    p.text(1848, 65, f"{run.process}    /    {run.side:.3f} μm", 34, "roman", 249, "right")
    p.text(60, 1020, run.assembly, 34, "mono", 250, "left")
    p.text(704, 1020, event["signal"], 34, "code", 255, "left", 465)
    for k, x in enumerate([1230, 1345]):
        p.path([(x,1020), (x+43,1020)], (ICE, GOLD)[k], 6)
        p.text(x+66, 1020, k, 33, "code", 255)
    p.text(1848, 1019, ("写入沿  " if i == 8 else "波形取样  ")+sec_label(event["time_ps"]),
           32, "strong", 255, "right", 385)


@lru_cache(maxsize=2)
def inset(depth):
    with Image.open(GEO/f"surface{depth}.png") as frame:
        thumb = frame.resize((152, 152), Image.Resampling.LANCZOS).convert("RGBA")
        return sk.Image.fromarray(np.asarray(thumb), colorType=sk.ColorType.kRGBA_8888_ColorType)


def local_frame(p, run, shot):
    cut = CUTS[shot]
    route = run.core["routes"][shot]
    title = {"fetch":"取指字地址", "address":"数据字地址", "return":"读回数据"}[shot]
    p.g.drawImage(inset(run.depth), 62, 52)
    p.box(62, 52, 152, 152, None, WHITE)
    x = 62+152*cut.x/run.side
    y = 52+152*(1-cut.y/run.side)
    p.circle(x, y, 11, None, INK, 7)
    p.circle(x, y, 11, None, GOLD, 4)
    p.circle(x, y, 3.3, GOLD)
    p.text(251, 83, f"{run.name}  ·  {title}", 48, "title", WHITE, "left")
    p.text(252, 151, f"{route['signal']} = 1", 36, "code", GOLD, "left")
    p.text(252, 210, f"第 {route['cycle']} 拍    ·    M1 至 M{cut.metal} 局部互连",
           31, "strong", WHITE, "left")


def wide_frame(p, shot, run):
    if shot == "stage":
        title = "CPU117  ·  六级与七级流水线     /     七级 RV32I 40 条指令"
        sub = f"{run.assembly}    /    PC = 0x{run.pc:04X}"
    elif shot == "transfer":
        title = "七级流水线  ·  RV32I 40 条指令"
        sub = "IF1 发出请求，IF2 配对指令和 PC"
    elif shot == "pair":
        title = f"两版均写入 x{run.dst}"
        sub = f"x{run.dst} = 0x{run.result:08X}    /    {run.result}"
    else:
        raise ValueError(shot)
    p.text(64, 83, title, 51, "title", WHITE, "left")
    p.text(65, 154, sub, 35, "strong" if shot == "transfer" else "mono", 249, "left")


class Film:
    def __init__(self, fonts, folder):
        self.fonts = Fonts(fonts)
        self.runs = {d: Run(d) for d in (6, 7)}
        self.folder = folder

    def frame(self, passage, frame, source=None):
        shot = passage.shot
        directory = self.folder/shot
        number = passage.offset + frame if source is None else source
        path = directory/f"{number:04d}.png"
        with Image.open(path) as image:
            if source is None and image.size != (W, H):
                raise ValueError((path, image.size))
            px = np.asarray(image.convert("RGB").resize((W, H), Image.Resampling.LANCZOS))
        kind = "metal" if shot in CUTS else ("core" if passage.depth else "bench")
        rgba, surface = raster(finish(px, kind))
        p = Drawing(surface.getCanvas(), self.fonts)
        if shot in CUTS:
            local_frame(p, self.runs[passage.depth], shot)
        elif passage.depth:
            corners = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            die_frame(p, self.runs[passage.depth], corners[str(passage.depth)], passage,
                      frame/(passage.length-1))
        else:
            wide_frame(p, shot, self.runs[6])
        surface.flushAndSubmit()
        return np.ascontiguousarray(rgba[:, :, :3])

    def stills(self, directory, entries, t, number, width):
        for k in entries:
            part = TIMELINE[k]
            i = round(t*(part.length-1))
            data = self.frame(part, i, number)
            image = Image.fromarray(data).resize((width, width*9//16), Image.Resampling.LANCZOS)
            image.save(directory/f"{k:02d}-{part.shot}-{i:02d}.png")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("fonts", type=Path)
    cli.add_argument("shots", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--stills", type=int, nargs="+", required=True)
    cli.add_argument("--time", type=float, default=.72)
    cli.add_argument("--source", type=int, help="Use a selected camera-test frame for layout checks")
    cli.add_argument("--width", type=int, default=W)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    Film(args.fonts, args.shots).stills(args.out, args.stills, args.time, args.source, args.width)
