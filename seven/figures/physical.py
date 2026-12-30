from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json

import numpy as np
from matplotlib import colormaps
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.collections import PolyCollection

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
OUT = HERE/"build"
CELL_COLORS = {"seq": "#0072B2", "logic": "#E69F00", "tap": "#009E73"}
PDF_META = {"Creator": None, "CreationDate": None, "Producer": None}


def extract(gds):
    import gdstk

    meta = json.loads((HERE.parent/"results/rv32i/metrics.json").read_text(encoding="utf-8"))
    if sha256(gds.read_bytes()).hexdigest() != meta["sha256"]["6_final.gds"]:
        raise ValueError("GDS and archived analysis do not match")
    lib = gdstk.read_gds(str(gds))
    top, = lib.top_level()
    assert top.name == meta["top"]
    (x0,y0),(x1,y1) = top.bounding_box()
    assert x0 == y0 == 0 and [round(x1,3),round(y1,3)] == meta["die_um"]
    counts,area,placed = Counter(),Counter(),[]
    for ref in top.references:
        if not ref.cell_name.startswith("sky130_fd_sc_hd__"):
            continue
        fn = ref.cell_name.removeprefix("sky130_fd_sc_hd__").rsplit("_",1)[0]
        key = {"dfxtp":"seq","edfxtp":"seq","tapvpwrvgnd":"tap","diode":"tap","fill":"fill"}.get(fn,"logic")
        counts[key] += 1
        if key == "fill":
            continue
        # Merge coincident 81/4 boundaries of this instance before measuring.
        rect, = gdstk.boolean(ref.get_polygons(layer=81,datatype=4),[],"or",precision=.001)
        (x,y),(r,b) = rect.bounding_box()
        assert abs(rect.area()-(r-x)*(b-y)) < 1e-6
        area[key] += rect.area()
        placed.append((key,round(x,3),round(y,3),round(r,3),round(b,3)))
    assert sum(counts.values()) == meta["gds_standard_cell_instances"]
    assert counts["fill"] == meta["fill_instances"]
    assert abs(sum(area.values())-meta["nonfill_area_um2"]) < 1
    assert counts == {"seq":2213,"tap":3558,"logic":5964,"fill":23302}
    print(counts,area)
    with (DATA/"cells.csv").open("w",encoding="ascii",newline="") as dest:
        writer=csv.writer(dest,lineterminator="\n")
        writer.writerow(["kind","x0","y0","x1","y1"])
        writer.writerows(sorted(placed))

    def rail(net):
        folder = gds.parents[4]/"reports/sky130hd/cpu117/base/readback"
        with (folder/(net+".csv")).open(encoding="utf-8",newline="") as fd:
            rows=list(csv.DictReader(fd))
        values={r["Instance"]:(float(r["Voltage"]),float(r["X location"]),float(r["Y location"])) for r in rows}
        assert len(values)==len(rows)==sum(counts.values())
        return values

    vdd,vss=rail("VDD"),rail("VSS")
    assert vdd.keys()==vss.keys()
    values=np.array([(round(1e6*(1.8-a[0]+vss[k][0])),(a[1]+vss[k][1])/2,(a[2]+vss[k][2])/2)
                     for k,a in vdd.items()])
    bins=np.full((40,40),-1,dtype=int)
    for uv,x,y in values:
        i,j=int(40*y/y1),int(40*x/x1)
        bins[i,j]=max(bins[i,j],int(uv))
    assert bins.min()>=0 and round(1.8-bins.max()/1e6,6)==meta["min_supply_V"]
    assert np.allclose(np.percentile(values[:,0],[50,95,100]), [30,86,250])
    peaks = values[values[:,0] == bins.max(), 1:]
    assert peaks.shape == (2, 2)
    assert np.allclose(peaks[peaks[:,0].argsort()], [[144.90,360.40], [441.14,422.96]])
    np.savetxt(DATA/"drop.csv",bins,delimiter=",",fmt="%d")


def underlays():
    # The maps and their legends share the same colours. TikZ sets the labels.
    OUT.mkdir(exist_ok=True)
    with (DATA/"cells.csv").open(encoding="ascii",newline="") as src:
        rows=list(csv.DictReader(src))
    assert len(rows)==11735
    for kind, color in CELL_COLORS.items():
        key = Figure(figsize=(.5,.5), facecolor=color)
        key.savefig(OUT/f"key-{kind}.pdf", facecolor=color, metadata=PDF_META)
    shapes,inks=[],[]
    for c in rows:
        x,y,r,b=[float(c[key]) for key in ("x0","y0","x1","y1")]
        shapes.append([(x,y),(r,y),(r,b),(x,b)])
        inks.append(CELL_COLORS[c["kind"]])
    fig=Figure(figsize=(4,4))
    ax=fig.add_axes([0,0,1,1])
    ax.set(xlim=(0,517.985), ylim=(0,517.985))
    ax.set_axis_off()
    ax.add_collection(PolyCollection(shapes,facecolors=inks,edgecolors="none",linewidths=0))
    fig.savefig(OUT/"cells.pdf",metadata=PDF_META)
    data=np.loadtxt(DATA/"drop.csv",delimiter=",",dtype=int)
    assert data.shape==(40,40) and data.min()>=0 and data.max()==250
    norm = Normalize(vmin=0, vmax=250)
    cmap = colormaps["viridis"]
    # Sample each colour interval at its midpoint, on the same linear µV scale.
    scale = norm.inverse((np.arange(cmap.N)+.5) / cmap.N)[None,:]
    for filename, values, size in (("drop",data,(4,4)), ("drop-scale",scale,(6,.25))):
        fig = Figure(figsize=size)
        ax = fig.add_axes([0,0,1,1])
        ax.set_axis_off()
        # A matching underlay prevents white seams between adjacent vector fills.
        for width in (1, 0):
            ax.pcolormesh(values, cmap=cmap, norm=norm, shading="flat",
                          rasterized=False, edgecolors="face" if width else "none",
                          linewidth=width)
        fig.savefig(OUT/f"{filename}.pdf", metadata=PDF_META)


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--gds",type=Path,help="Re-extract placements and voltages from the original ORFS tree")
    gds=cli.parse_args().gds
    if gds is not None:
        DATA.mkdir(exist_ok=True)
        extract(gds.resolve())
    underlays()
