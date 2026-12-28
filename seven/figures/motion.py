# Vector drawing and indexed GIF export for the CPU117 README figures.
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from matplotlib import font_manager
from PIL import Image, ImageColor
import resvg_py
import svgwrite

HERE = Path(__file__).resolve().parent
WIDTH = 1080
SCALE = 1.5
TEXT = "Noto Sans SC"
ROMAN = "STIXGeneral"
MONO = "DejaVu Sans Mono"
INK = "#16232F"
MUTE = "#485969"
RULE = "#C5CFD7"
BLUE = "#075CA9"
RUST = "#B14818"
RED = "#BB3030"
WHITE = "#FFFFFF"


@lru_cache(maxsize=1)
def fonts():
    faces = []
    for family in (TEXT, ROMAN, MONO):
        for weight in ("normal", "bold"):
            prop = font_manager.FontProperties(family=[family], weight=weight)
            path = font_manager.findfont(prop, fallback_to_default=False)
            faces.append(Path(path).read_bytes())
    return faces


class Plate:
    def __init__(self, height, background=WHITE, width=WIDTH):
        self.width=width
        self.doc = svgwrite.Drawing(size=(width, height), debug=False)
        self.doc.viewbox(0, 0, width, height)
        self.box(0, 0, width, height, background)

    def box(self, x, y, w, h, fill, edge="none", stroke=1, **attr):
        self.doc.add(self.doc.rect((x,y), (w,h), fill=fill, stroke=edge,
                                   stroke_width=stroke, **attr))

    def line(self, points, ink=INK, width=1.5, dash=None, **attr):
        if dash:
            attr["stroke_dasharray"] = dash
        self.doc.add(self.doc.polyline(points, stroke=ink, fill="none",
                                       stroke_width=width, **attr))

    def polygon(self, points, fill, edge="none", width=1, **attr):
        self.doc.add(self.doc.polygon(points, fill=fill, stroke=edge,
                                      stroke_width=width, **attr))

    def dot(self, x, y, r, fill, edge="none", stroke=1):
        self.doc.add(self.doc.circle((x,y), r, fill=fill, stroke=edge, stroke_width=stroke))

    def text(self, x, y, s, size, ink=INK, face=TEXT, anchor="middle", bold=False):
        # y is the optical centre for the three font families in the figure.
        shift = {TEXT: .36, ROMAN: .31, MONO: .34}[face]
        self.doc.add(self.doc.text(str(s), insert=(x, y+size*shift), fill=ink,
                     font_size=size, font_family=face, text_anchor=anchor,
                     font_weight="bold" if bold else "normal"))

    def arrow(self, route, ink=INK, width=1.45, dash=None, length=7):
        x,y = route[-1]
        a,b = route[-2]
        dx,dy = x-a,y-b
        d = (dx*dx+dy*dy)**.5
        dx,dy = dx/d,dy/d
        u,v = x-length*dx,y-length*dy
        z = length*.37
        self.line([*route[:-1],(u+dx,v+dy)], ink, width, dash)
        self.polygon([(x,y),(u-dy*z,v+dx*z),(u+dx*1.6,v+dy*1.6),(u+dy*z,v-dx*z)],ink)

    def svg(self):
        return self.doc.tostring()

    def png(self, scale=SCALE):
        return resvg_py.svg_to_bytes(svg_string=self.svg(),width=round(self.width*scale),
                                     skip_system_fonts=True,font_data=fonts())

    def render(self, scale=SCALE):
        return Image.open(BytesIO(self.png(scale))).convert("RGB")


def ease(t):
    return t*t*(3-2*t)


def export(name, frames, keys_only=False, reserved=()):
    """Keep one palette for the whole loop, including anti-aliased text."""
    directory = HERE/"build"/name
    directory.mkdir(parents=True, exist_ok=True)
    entries=[]
    keys=[]
    for drawing,ms,key in frames:
        if key is not None:
            (directory/f"{key}.svg").write_text(drawing.svg(),encoding="utf-8")
            keys.append(len(entries))
        if keys_only and key is None:
            continue
        # Keep frames compressed until their shared palette is ready.
        png=drawing.png()
        if key is not None:
            page=Image.open(BytesIO(png)).convert("RGB")
            w=min(drawing.width,900)
            page.resize((w,round(w*page.height/page.width)),Image.Resampling.LANCZOS).save(directory/f"{key}.png")
        if ms<=0 or ms%10:
            raise ValueError("GIF durations must be positive multiples of 10 ms")
        entries.append((png,ms))
    if keys_only:
        return
    swatches = Image.new("RGB",(540,144*len(keys)),WHITE)
    for j,i in enumerate(keys):
        page=Image.open(BytesIO(entries[i][0])).convert("RGB")
        swatches.paste(page.resize((540,144),Image.Resampling.NEAREST),(0,j*144))
    slots=256-len(reserved)
    palette=swatches.quantize(colors=slots,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    # Preserve the paper white and reserve an evenly sampled scale on the IR map.
    rgb=palette.getpalette()[:3*slots]
    for i in range(0,len(rgb),3):
        if min(rgb[i:i+3])>246:
            rgb[i:i+3]=[255,255,255]
    palette.putpalette(rgb+[v for color in reserved for v in ImageColor.getrgb(color)])
    indexed=[Image.open(BytesIO(png)).convert("RGB").quantize(palette=palette,dither=Image.Dither.NONE)
             for png,_ in entries]
    delays=[ms for _,ms in entries]
    path=HERE/f"{name}.gif"
    indexed[0].save(path,save_all=True,append_images=indexed[1:],duration=delays,
                    loop=0,disposal=1,optimize=True)
    with Image.open(path) as gif:
        if gif.n_frames<2 or gif.info["loop"]!=0:
            raise ValueError(path)
        print(path.name,gif.size,gif.n_frames,"frames",sum(delays),"ms",path.stat().st_size,"bytes")
