# Reveal actual SKY130 metal layers at the static supply minimum.
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import gdstk
from matplotlib import colormaps
from matplotlib.colors import to_hex
import numpy as np
import svgwrite

from motion import HERE, MONO, WHITE, Plate, ease, export

BG = "#0E1925"
FIELD = "#06101C"
LIGHT = "#CEDAE5"
METALS = ("#58A7EB","#49D3A0","#CA8AF9","#FF7D5A","#F7CF50")
LEFT, TOP, SIDE = 32, 73, 360
RIGHT, W = 448, 600
PX = 15  # SVG units per micrometre in the enlarged window


def source_data(gds):
    metrics=json.loads((HERE.parent/"results/rv32i/metrics.json").read_text(encoding="utf-8"))
    if sha256(gds.read_bytes()).hexdigest()!=metrics["sha256"]["6_final.gds"]:
        raise ValueError("Expected the archived seven-stage GDS")
    top,=gdstk.read_gds(str(gds)).top_level()
    (x0,y0),(x1,y1)=top.bounding_box()
    if top.name!=metrics["top"] or (x0,y0)!=(0,0) or [round(x1,3),round(y1,3)]!=metrics["die_um"]:
        raise ValueError("Unexpected die or top cell")
    readback=gds.parents[4]/"reports/sky130hd/cpu117/base/readback"

    def rail(name):
        with (readback/f"{name}.csv").open(encoding="utf-8",newline="") as fd:
            rows=list(csv.DictReader(fd))
        values={row["Instance"]:tuple(float(row[h]) for h in ("Voltage","X location","Y location"))
                for row in rows}
        if len(rows)!=len(values) or len(rows)!=metrics["gds_standard_cell_instances"]:
            raise ValueError(f"Incomplete or duplicate {name} measurements")
        return values

    vdd,vss=rail("VDD"),rail("VSS")
    if vdd.keys()!=vss.keys():
        raise ValueError("Mismatched supply instances")
    supply={k:value[0]-vss[k][0] for k,value in vdd.items()}
    # The two equal minima are reported to one microvolt. Show the western one.
    low=min(supply,key=lambda k:(round(supply[k],6),vdd[k][1]))
    peak=round((1.8-supply[low])*1e6)
    x,y=((a+b)/2 for a,b in zip(vdd[low][1:],vss[low][1:]))
    drop=np.loadtxt(HERE/"data/drop.csv",delimiter=",",dtype=int)
    measured=np.full((40,40),-1,dtype=int)
    for k,voltage in supply.items():
        px,py=((a+b)/2 for a,b in zip(vdd[k][1:],vss[k][1:]))
        i,j=int(40*py/y1),int(40*px/x1)
        measured[i,j]=max(measured[i,j],round((1.8-voltage)*1e6))
    if (not np.array_equal(drop,measured) or drop.min()<0 or peak!=drop[int(40*y/y1),int(40*x/x1)]
            or round(supply[low],6)!=metrics["min_supply_V"]):
        raise ValueError("Supply data do not match the saved grid")
    print("Peak",peak,"µV at",x,y,"µm")
    return top,drop,x1,x,y


def masks(top,x,y):
    # SKY130 GDS drawing layers, https://skywater-pdk.readthedocs.io/en/main/rules/layers.html
    x0,x1=x-W/(2*PX),x+W/(2*PX)
    y0,y1=y-SIDE/(2*PX),y+SIDE/(2*PX)
    region=gdstk.rectangle((x0,y0),(x1,y1))

    def plane(layer,datatype,ink,opacity):
        local=[]
        for poly in top.get_polygons(layer=layer,datatype=datatype):
            (a,b),(c,d)=poly.bounding_box()
            if a<x1 and b<y1 and c>x0 and d>y0:
                local.append(poly)
        clipped=gdstk.boolean(local,region,"and",precision=.001)
        if not clipped:
            raise ValueError(f"Empty layer {layer}/{datatype}")
        group=svgwrite.container.Group(fill=ink, opacity=opacity,debug=False)
        for polygon in clipped:
            points=[(round(RIGHT+PX*(u-x0),3),round(TOP+PX*(y1-v),3))
                    for u,v in polygon.points]
            group.add(svgwrite.shapes.Polygon(points,debug=False))
        return group

    groups=[]
    for i,ink in enumerate(METALS):
        group=svgwrite.container.Group(id=f"met{i+1}",debug=False)
        group.add(plane(68+i,20,ink,(.85,.82,.85,.83,.79)[i]))
        if i:
            group.add(plane(67+i,44,WHITE,1))
        groups.append(group)
    return groups


def overview(grid,die,x,y):
    doc=svgwrite.Drawing(debug=False)
    group=doc.g(id="supply")
    color=colormaps["viridis"]
    size=SIDE/40
    for (j,i),value in np.ndenumerate(grid):
        origin=(LEFT+i*size,TOP+(39-j)*size)
        group.add(doc.rect(origin,(size+.14,size+.14),fill=to_hex(color(value/250))))
    for i in range(256):
        group.add(doc.rect((LEFT+i*SIDE/256,TOP+SIDE+19),(SIDE/256+.6,12),
                           fill=to_hex(color((i+.5)/256))))
    center=(LEFT+SIDE*x/die,TOP+SIDE*(1-y/die))
    return group,center,(SIDE*W/(PX*die),SIDE*SIDE/(PX*die)),int(grid.max())


def layer_view(data,metal,level,progress):
    group,(cx,cy),(w,h),peak=data
    p=Plate(506,BG)
    p.text(LEFT,37,"静态压降  (µV)",24,WHITE,anchor="start",bold=True)
    p.text(LEFT+SIDE,37,f"峰值 {peak} µV",20,LIGHT,anchor="end")
    p.text(RIGHT,37,"峰值位置的局部布线",24,WHITE,anchor="start",bold=True)
    p.text(RIGHT+W,37,f"met1 – met{level}" if level>1 else "met1",
           21,METALS[level-1],MONO,"end",True)
    p.doc.add(group)
    p.box(LEFT,TOP,SIDE,SIDE,"none",LIGHT,1)
    for end_y,sy in [(TOP,cy-h/2),(TOP+SIDE,cy+h/2)]:
        ray=[(cx+w/2,sy),(RIGHT,end_y)]
        p.line(ray,BG,3.2)
        p.line(ray,LIGHT,1.3,"5 3")
    p.box(cx-w/2,cy-h/2,w,h,"none",BG,4)
    p.box(cx-w/2,cy-h/2,w,h,"none",WHITE,2)
    for i in range(6):
        px=LEFT+i*SIDE/5
        p.line([(px,TOP+SIDE+31),(px,TOP+SIDE+35)],LIGHT,1)
        p.text(px,TOP+SIDE+49,i*50,
               17,LIGHT,MONO,("start","middle","middle","middle","middle","end")[i])

    window(p,metal,level,progress,RIGHT,TOP,W)
    legend(p,level,RIGHT,470,104,18)
    return p


def window(p,metal,level,progress,x0,y0,width):
    scale=width/W
    height=SIDE*scale
    p.box(x0,y0,width,height,FIELD)
    geo=p.doc.g(transform=f"translate({x0} {y0}) scale({scale}) translate({-RIGHT} {-TOP})")
    p.doc.add(geo)
    for m in metal[:level-1]:
        geo.add(m)
    if progress==1:
        geo.add(metal[level-1])
    else:
        clip=p.doc.defs.add(p.doc.clipPath(id="reveal"))
        clip.add(p.doc.rect((RIGHT,TOP),(W*progress,SIDE)))
        visible=p.doc.g(clip_path="url(#reveal)")
        visible.add(metal[level-1])
        geo.add(visible)
        edge=x0+width*progress
        p.line([(edge,y0),(edge,y0+height)],WHITE,1.4)
    p.box(x0,y0,width,height,"none",LIGHT,1)
    # The crosshair is the midpoint of the paired rail contacts.
    a,b=x0+width/2,y0+height/2
    for tone,weight in [(FIELD,4.5),(WHITE,1.8)]:
        p.dot(a,b,10,"none",tone,weight)
        for dx,dy in [(1,0),(0,1),(-1,0),(0,-1)]:
            p.line([(a+dx*10,b+dy*10),(a+dx*20,b+dy*20)],tone,weight)
    bar=PX*5*scale
    u,v=x0+width-19-bar,y0+height-17
    p.box(u-10,v-38,bar+20,47,FIELD,opacity=.94)
    p.text(u+bar/2,v-21,"5 µm",17,WHITE,MONO)
    p.line([(u,v-6),(u,v),(u+bar,v),(u+bar,v-6)],WHITE,2.2)


def legend(p,level,x0,y,step,size):
    for i,ink in enumerate(METALS):
        x=x0+step*i
        active=i<level
        p.box(x,y-8,16,16,ink if active else BG,ink,1.5)
        p.text(x+23,y,f"met{i+1}",size,WHITE if active else "#96A8BB",MONO,"start",i==level-1)
    p.box(x0+5*step,y-8,16,16,WHITE if level>1 else BG,WHITE,1.5)
    p.text(x0+5*step+23,y,"过孔",size,WHITE,anchor="start")


def compact_view(data,metal,level,progress,x,y):
    group,(cx,cy),(w,h),peak=data
    p=Plate(712,BG,width=480)
    p.text(20,29,"静态压降  (µV)",22,WHITE,anchor="start",bold=True)
    p.text(460,29,"SKY130 HD",19,LIGHT,MONO,"end")
    inset=p.doc.g(transform=f"translate(20 57) scale({240/SIDE}) translate({-LEFT} {-TOP})")
    inset.add(group)
    p.doc.add(inset)
    p.box(20,57,240,240,"none",LIGHT)
    for ink,pen in [(BG,3.8),(WHITE,2)]:
        p.box(20+(cx-LEFT-w/2)*240/SIDE,57+(cy-TOP-h/2)*240/SIDE,
              w*240/SIDE,h*240/SIDE,"none",ink,pen)
    for i in range(6):
        p.text(20+i*48,335,50*i,16,LIGHT,MONO,("start","middle","middle","middle","middle","end")[i])
    p.text(286,80,"最大静态压降",18,LIGHT,anchor="start")
    p.text(286,118,f"{peak} µV",28,METALS[4],MONO,"start",True)
    p.line([(286,151),(458,151)],"#587181")
    p.text(286,178,"峰值坐标",18,LIGHT,anchor="start")
    p.text(286,210,f"x {x:.2f} µm",18,WHITE,MONO,"start")
    p.text(286,239,f"y {y:.2f} µm",18,WHITE,MONO,"start")
    p.text(286,283,"放大窗口",18,LIGHT,anchor="start")
    p.text(286,315,"40 × 24 µm",19,WHITE,MONO,"start")
    p.text(20,376,"局部金属互连",22,WHITE,anchor="start",bold=True)
    p.text(460,376,f"met1 – met{level}" if level>1 else "met1",
           19,METALS[level-1],MONO,"end",True)
    window(p,metal,level,progress,20,400,440)
    legend(p,level,20,688,76,16)
    return p


def sequence(data,layers,keys_only,compact,x,y):
    def frame(level,progress=1):
        if compact:
            return compact_view(data,layers,level,progress,x,y)
        return layer_view(data,layers,level,progress)

    # Decompose the final layout and then reassemble it. No changes to the grid.
    for level in range(5,0,-1):
        yield frame(level),1900 if level in (1,5) else 900,f"m{level}"
        if not keys_only and level>1:
            for k in range(1,12):
                yield frame(level,1-ease(k/12)),50,None
    if not keys_only:
        for level in range(2,6):
            for k in range(1,12):
                yield frame(level,ease(k/12)),50,None
            if level<5:
                yield frame(level),650,None


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--gds",type=Path,required=True,help="6_final.gds in the original ORFS results tree")
    cli.add_argument("--layout",choices=("wide","compact","both"),default="both")
    cli.add_argument("--keys-only",action="store_true")
    opts=cli.parse_args()
    top,grid,die,x,y=source_data(opts.gds.resolve())
    layers=masks(top,x,y)
    data=overview(grid,die,x,y)
    colors=[to_hex(colormaps["viridis"](v)) for v in np.linspace(0,1,96)]
    for variant in ("wide","compact"):
        if opts.layout not in ("both",variant):
            continue
        small=variant=="compact"
        name="metal-compact" if small else "metal"
        export(name,sequence(data,layers,opts.keys_only,small,x,y),opts.keys_only,
               [*colors,*METALS,WHITE,LIGHT,FIELD,BG])
