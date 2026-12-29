import argparse
import hashlib
import json
from pathlib import Path

import klayout.db as db
import numpy as np
from PIL import Image, ImageDraw

from chapters import CUTS


# Bottom height and metal thickness in µm. See README for the two process sources.
STACK = {
    6: ((.37, .13), (.62, .14), (.88, .14), (1.14, .28), (1.71, .28), (2.28, .28)),
    7: ((1.3761, .36), (2.0061, .36), (2.7861, .845), (4.0211, .845), (5.3711, 1.26)),
}
GDS_LAYERS = {
    6: [(n, 0) for n in range(11, 22)],
    7: [(n, dt) for n in range(68, 73) for dt in (20, 44)][:-1],
}


def interconnect(layout, top, name, cut, output):
    u = layout.dbu
    x, y, r = cut.x, cut.y, cut.radius
    box = db.DBox(x-r, y-r, x+r, y+r).to_itype(u)
    boundary = db.Region(box)
    layers = []
    heights = []
    # Remove layers above the observed trace so the top view and the sectional
    # view refer to the same contact. Keep every polygon in the lower layers.
    for j in range(2*cut.metal-1):
        layer = layout.find_layer(*GDS_LAYERS[cut.depth][j])
        data = db.Region(top.begin_shapes_rec_overlapping(layer, box)) & boundary
        layers.append(data.merged())
        z, h = STACK[cut.depth][j//2]
        if j % 2 == 1:
            z = z+h
            h = STACK[cut.depth][j//2+1][0]-z
        heights.append((z, h))
    seed = db.Region(db.DBox(x-.01, y-.01, x+.01, y+.01).to_itype(u))
    active = [db.Region() for _ in layers]
    active[-1] = layers[-1].overlapping(seed)
    if active[-1].is_empty() or layers[-2].overlapping(seed).is_empty():
        raise ValueError(("No metal/via stack at selected endpoint", name))
    # Adjacent entries alternate metal and via. Crossing wires only connect
    # where both metal polygons overlap a physical via polygon.
    while True:
        areas = [s.area() for s in active]
        for i, metal in enumerate(layers):
            adjacent = db.Region()
            if i:
                adjacent += active[i-1]
            if i+1 < len(layers):
                adjacent += active[i+1]
            active[i] = (active[i] + metal.overlapping(adjacent)).merged()
        if areas == [s.area() for s in active]:
            break
    boxes = []
    for i, (metal, selected) in enumerate(zip(layers, active, strict=True)):
        z, h = heights[i]
        for on, part in enumerate((metal-selected, selected)):
            pieces = part.decompose_trapezoids_to_region()
            pieces.merged_semantics = False
            area = 0
            for polygon in pieces.each():
                if not polygon.is_box():
                    raise ValueError(("Non-rectangular component", name, i))
                q = polygon.bbox()
                area += q.area()
                boxes.append([q.left*u-x, q.bottom*u-y, z, q.width()*u, q.height()*u, h, i, on])
            if area != part.area():
                raise ValueError(("Mask area changed during decomposition", i))
    rects = np.asarray(boxes, dtype="<f4")
    np.savez_compressed(output/f"{name}.npz", boxes=rects, center=np.array([x, y], dtype="<f8"))
    print(name, len(boxes), "rectangles, illuminated levels",
          [i for i, s in enumerate(active) if not s.is_empty()], flush=True)
    print(rects[rects[:, 7] == 1][:24], flush=True)


def projection(layout, top, side, depth, dest):
    # A top projection for the material shader. The brightness identifies the
    # uppermost visible mask, not a signal value or a measured reflectivity.
    size = 4096
    scale = 2*size*layout.dbu/side
    image = Image.new("L", (2*size, 2*size), 8)
    draw = ImageDraw.Draw(image)
    grays = (53, 106, 157, 194, 225, 248) if depth == 6 else (49, 103, 156, 205, 248)
    for (layer, dt), shade in zip(GDS_LAYERS[depth][::2], grays, strict=True):
        index = layout.find_layer(layer, dt)
        region = db.Region(top.begin_shapes_rec(index))
        # GDS text objects are excluded by Region. Paths are polygonized by KLayout.
        for polygon in region.each():
            if polygon.holes():
                polygon = polygon.resolved_holes()
            draw.polygon([(p.x*scale, 2*size-p.y*scale) for p in polygon.each_point_hull()], shade)
    image.resize((size, size), Image.Resampling.LANCZOS).save(dest/f"surface{depth}.png")


def export(gds, depth, dest):
    routes = json.loads((dest/f"routes{depth}.json").read_text(encoding="utf-8"))
    with gds.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != routes["sha256"]["gds"]:
            raise ValueError("The GDS does not match the routed netlist")
    layout = db.Layout()
    layout.read(str(gds))
    top = layout.top_cell()
    b = top.dbbox()
    if top.name != routes["top"] or not np.allclose(
            [b.left, b.bottom, b.right, b.top], [0, 0, routes["side"], routes["side"]], rtol=0, atol=1e-6):
        raise ValueError((top.name, b))
    for name, cut in CUTS.items():
        if cut.depth == depth:
            interconnect(layout, top, name, cut, dest)
    projection(layout, top, routes["side"], depth, dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("six", type=Path)
    p.add_argument("seven", type=Path)
    p.add_argument("--out", type=Path, default=Path(__file__).parent/"geometry")
    a = p.parse_args()
    export(a.six, 6, a.out)
    export(a.seven, 7, a.out)
