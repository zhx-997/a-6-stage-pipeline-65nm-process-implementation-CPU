from functools import lru_cache
from math import atan2, cos, dist, sin
from pathlib import Path

import numpy as np
import skia as sk


def limit(value):
    return min(1., max(0., value))


def ramp(t, lo, hi):
    u = limit((t-lo)/(hi-lo))
    return u*u*(3-2*u)


def point(path, t):
    lengths = [dist(a, b) for a, b in zip(path, path[1:])]
    travel = sum(lengths)*limit(t)
    for i, length in enumerate(lengths):
        if travel <= length and length > 0:
            a, b = path[i], path[i+1]
            f = travel/length
            return (a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)
        travel -= length
    return path[-1]


class Fonts:
    def __init__(self, path):
        folder = Path(path)
        self.faces = {}
        for face, filename in {"title":"STZHONGS.TTF", "roman":"times.ttf", "italic":"timesi.ttf",
                               "bold":"timesbd.ttf", "mono":"consola.ttf", "code":"consolab.ttf",
                               "serif":"NotoSerifSC-VF.ttf"}.items():
            self.faces[face] = sk.Typeface.MakeFromFile(str(folder/filename))
            if not self.faces[face]:
                raise FileNotFoundError(filename)
        var = sk.FontArguments.VariationPosition
        for face, weight in (("cn", 515), ("strong", 680)):
            axes = var.Coordinates([var.Coordinate(0x77676874, weight)])
            args = sk.FontArguments().setVariationDesignPosition(var(axes))
            self.faces[face] = self.faces["serif"].makeClone(args)

    @lru_cache(maxsize=768)
    def font(self, face, size):
        f = sk.Font(self.faces[face], size)
        f.setSubpixel(True)
        f.setLinearMetrics(True)
        f.setHinting(sk.FontHinting.kNone)
        f.setEdging(sk.Font.Edging.kAntiAlias)
        return f

    @lru_cache(maxsize=8192)
    def width(self, s, face, size):
        f = self.font(face, size)
        if 0 in f.textToGlyphs(s):
            raise ValueError(("Missing glyph", s, face))
        return f.measureText(s)


@lru_cache(maxsize=2048)
def brush(color, width=0, dash=False):
    if isinstance(color, int):
        color = (color, color, color)
    pen = sk.Paint(AntiAlias=True, Color=sk.Color(*color))
    if width:
        pen.setStyle(sk.Paint.kStroke_Style)
        pen.setStrokeWidth(width)
        pen.setStrokeJoin(sk.Paint.kRound_Join)
        pen.setStrokeCap(sk.Paint.kRound_Cap)
    if dash:
        pen.setPathEffect(sk.DashPathEffect.Make([9, 8], 0))
    return pen


class Drawing:
    def __init__(self, canvas, fonts):
        self.g = canvas
        self.fonts = fonts

    def text(self, x, y, s, size, face="cn", ink=18, align="center", maxw=None):
        s = str(s)
        length = self.fonts.width(s, face, size)
        if maxw and length > maxw:
            size = round(size*maxw/length, 1)
            length = self.fonts.width(s, face, size)
        x -= {"left": 0, "center": .5, "right": 1}[align]*length
        base = y+(.345 if face in ("cn", "strong", "title") else .318)*size
        self.g.drawString(s, x, base, self.fonts.font(face, size), brush(ink))
        return length

    def box(self, x, y, w, h, fill=None, edge=None, size=2):
        rect = sk.Rect.MakeXYWH(x, y, w, h)
        if fill is not None:
            self.g.drawRect(rect, brush(fill))
        if edge is not None:
            self.g.drawRect(rect, brush(edge, size))

    def circle(self, x, y, r, fill, edge=None, size=2):
        if fill is not None:
            self.g.drawCircle(x, y, r, brush(fill))
        if edge is not None:
            self.g.drawCircle(x, y, r, brush(edge, size))

    def path(self, pts, ink=18, width=2, dash=False, tip=0, fill=None):
        p = sk.Path()
        p.moveTo(*pts[0])
        for pt in pts[1:]:
            p.lineTo(*pt)
        if fill is not None:
            p.close()
            self.g.drawPath(p, brush(fill))
        if ink is not None:
            self.g.drawPath(p, brush(ink, width, dash))
        if tip:
            x, y = pts[-1]
            a, b = pts[-2]
            angle = atan2(y-b, x-a)
            dx, dy = tip*cos(angle), tip*sin(angle)
            self.path([(x, y), (x-dx-.39*dy, y-dy+.39*dx), (x-.80*dx, y-.80*dy),
                       (x-dx+.39*dy, y-dy-.39*dx)], ink=None, fill=ink)

    def dot_on(self, line, u, color, radius=8, border=255):
        x, y = point(line, u)
        self.circle(x, y, radius, color, border, 2.5)


def raster(rgb):
    h, w = rgb.shape[:2]
    rgba = np.empty((h, w, 4), dtype="u1")
    rgba[:, :, :3] = rgb
    rgba[:, :, 3] = 255
    info = sk.ImageInfo.Make(w, h, sk.ColorType.kRGBA_8888_ColorType, sk.AlphaType.kPremul_AlphaType)
    return rgba, sk.Surface.MakeRasterDirect(info, rgba, 4*w)
