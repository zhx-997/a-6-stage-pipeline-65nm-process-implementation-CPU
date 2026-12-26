from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import csv
import json
from pathlib import Path

import gdstk
import numpy as np

from draw import Figure, HERE, INK, BLUE, TEAL, ORANGE, MUTED, LINE, WHITE


def placement(file, meta):
    # Retain the instance orientation and the SKY130 cell outlines (81/4).
    assert sha256(file.read_bytes()).hexdigest() == meta["sha256"]["6_final.gds"]
    lib = gdstk.read_gds(str(file))
    top, = lib.top_level()
    assert top.name == meta["top"]
    (x0,y0),(x1,y1) = top.bounding_box()
    assert x0 == y0 == 0 and [round(x1,3),round(y1,3)] == meta["die_um"]
    side = 552
    scale = side / x1
    parts = defaultdict(list)
    counts = Counter()
    area = Counter()
    for inst in top.references:
        if not inst.cell_name.startswith("sky130_fd_sc_hd__"):
            continue
        fn = inst.cell_name.removeprefix("sky130_fd_sc_hd__").rsplit("_",1)[0]
        kind = {"dfxtp":"seq", "edfxtp":"seq", "tapvpwrvgnd":"tap", "diode":"tap",
                "fill":"fill"}.get(fn, "logic")
        counts[kind] += 1
        if kind == "fill":
            continue
        # Some library cells contain coincident outlines. Union within each instance.
        polygons = gdstk.boolean(inst.get_polygons(layer=81,datatype=4), [], "or", precision=0.001)
        assert len(polygons) == 1
        p = polygons[0]
        area[kind] += p.area()
        (x,y),(r,b) = p.bounding_box()
        assert abs((r-x)*(b-y)-p.area()) < 1e-6
        parts[kind].append(f"M{25+x*scale:.3f} {25+(y1-b)*scale:.3f}h{(r-x)*scale:.3f}v{(b-y)*scale:.3f}h{(x-r)*scale:.3f}Z")
    assert sum(counts.values()) == meta["gds_standard_cell_instances"]
    assert counts["fill"] == meta["fill_instances"]
    assert abs(sum(area.values()) - meta["nonfill_area_um2"]) < 1
    f = Figure("placement", 640, "从七级核心最终 GDS 的标准单元边界读回布局")
    f.box(25,25,side,side,"#f0f4f7",INK,0,2)
    for key, color in (("logic","#7795b1"),("tap","#cf762d"),("seq",TEAL)):
        for j in range(0,len(parts[key]),250):
            f.d.add(f.d.path(d="".join(parts[key][j:j+250]),fill=color,stroke="none"))
    f.text(301,605,"506.695 µm × 506.695 µm",26,INK,True)
    f.text(624,48,"布线后的标准单元分布",33,INK,True,False,"start")
    f.text(624,99,"riscv7   /   SKY130HD   /   GDS",24,MUTED,False,True,"start")
    f.wire([(624,131),(1234,131)],LINE,2,False)
    f.text(624,165,"类型",23,MUTED,True,False,"start")
    f.text(1040,165,"数量",23,MUTED,True,False,"end")
    f.text(1234,165,"面积 (µm²)",23,MUTED,True,False,"end")
    for j,(key,name,color) in enumerate([("seq","时序单元",TEAL),("logic","组合逻辑与缓冲器","#7795b1"),
                                           ("tap","接触与天线保护单元","#cf762d")]):
        y = 226+j*67
        f.box(624,y-11,22,22,color,color,2,0)
        f.text(664,y,name,24,INK,True,False,"start")
        f.text(1040,y,f"{counts[key]:,}",26,INK,False,True,"end")
        f.text(1234,y,f"{area[key]:,.1f}",26,INK,False,True,"end")
    f.wire([(624,404),(1234,404)],LINE,2,False)
    f.text(624,448,"非填充单元合计",25,INK,True,False,"start")
    f.text(1040,448,f"{sum(counts.values())-counts['fill']:,}",27,INK,True,True,"end")
    f.text(1234,448,f"{sum(area.values()):,.1f}",27,INK,True,True,"end")
    f.text(624,521,"按版图坐标绘制，每个着色矩形对应一个单元。",23,MUTED,False,False,"start")
    f.text(624,565,"图中省略填充单元、金属走线和过孔。",23,MUTED,False,False,"start")
    f.text(624,606,"左下角为原点，横向和纵向比例相同。",23,MUTED,False,False,"start")
    f.save()
    print(counts,area)


def timing(meta):
    # Budget from flow/core.sdc and the archived load.rpt, in ns.
    assert (meta["setup"]["from"],meta["setup"]["to"]) == ("dm_rdata[28]","im_read")
    period, out, unc, ext = 12.50, 1.00, 0.25, 2.00
    required = period - out - unc
    arrival = round(required-meta["setup"]["slack_ns"],5)
    assert arrival == 9.75457
    f = Figure("timing",423,"最差建立路径的到达时间、要求时间和裕量")
    x = lambda v: 56 + v * 92
    f.text(32,38,"数据返回至取指使能",30,INK,True,False,"start")
    f.text(1224,38,"dm_rdata[28]  →  im_read",25,MUTED,True,True,"end")
    f.wire([(30,71),(1230,71)],LINE,2,False)
    f.text(x(arrival)-22,114,"到达时间  9.75457 ns",25,BLUE,True,False,"end")
    f.wire([(x(arrival)-13,113),(x(arrival),113),(x(arrival),165)],BLUE,3)
    f.text(1226,114,"要求时间  11.25 ns",25,TEAL,True,False,"end")
    f.wire([(x(required),134),(x(required),165)],TEAL,3)
    for a,b,col,label in [(0,ext,"#526e86","输入 2.00"),(ext,arrival,BLUE,"核内路径 7.75457"),
                          (arrival,required,TEAL,"裕量"),(required,period,ORANGE,"预留")]:
        f.box(x(a),166,x(b)-x(a),66,col,WHITE,0,1)
        f.text((x(a)+x(b))/2,198,label,25,WHITE,True)
    for t in (0,2,4,6,8,10,12.5):
        f.wire([(x(t),233),(x(t),244)],INK,2,False)
        f.text(x(t),267,f"{t:g}",24,INK,False,True)
    f.text(56,316,"时间 (ns)",23,MUTED,False,False,"start")
    f.box(38,349,1184,62,"#f0f6f9",LINE,6,1)
    f.text(65,379,"预留 1.25 ns = 输出延迟 1.00 ns + 时钟不确定度 0.25 ns",23,INK,False,False,"start")
    f.text(1196,379,"建立裕量 +1.49543 ns",25,TEAL,True,False,"end")
    f.save()


def supply(folder,meta):
    def rail(label):
        with (folder / (label+".csv")).open(encoding="utf-8",newline="") as handle:
            records = list(csv.DictReader(handle))
        values = {r["Instance"]:(float(r["Voltage"]),float(r["X location"]),float(r["Y location"])) for r in records}
        assert len(values) == len(records) == meta["gds_standard_cell_instances"]
        return values
    vdd, vss = rail("VDD"),rail("VSS")
    assert vdd.keys() == vss.keys()
    samples = np.array([(round(1e6*(1.8-v[0]+vss[i][0])),(v[1]+vss[i][1])/2,(v[2]+vss[i][2])/2)
                        for i,v in vdd.items()])
    maximum,x,y = samples[samples[:,0].argmax()]
    assert round(1.8-maximum/1e6,6) == meta["min_supply_V"]
    n,side = 40,meta["die_um"][0]
    bins = np.full((n,n),-1,dtype=int)
    for v,xp,yp in samples:
        r,c = int(n*yp/side),int(n*xp/side)
        bins[r,c] = max(bins[r,c],int(v))
    assert bins.min() >= 0 and bins.max() == maximum == 333
    f = Figure("supply",630,"按实例配对供电端和地端，计算每格最大静态压降")
    colors = ["#edf8fb","#ccece6","#99d8c9","#66c2a4","#3593a6","#226193","#183d79","#101f4d"]
    for r,c in np.ndindex(bins.shape):
        color = colors[min(bins[r,c]//45,7)]
        f.box(40+13*c,30+13*(n-1-r),13,13,color,color,0,0.5)
    f.box(40,30,520,520,"none",MUTED,0,1.8)
    f.text(300,590,"506.695 µm × 506.695 µm",24,INK,True)
    f.d.add(f.d.circle(center=(40+x*520/side,550-y*520/side),r=14,fill="none",stroke=WHITE,stroke_width=3))
    f.text(605,46,"各区域的最大静态压降",32,INK,True,False,"start")
    f.text(605,104,"VDD、VSS 按同一个单元配对",24,MUTED,False,False,"start")
    for k,col in enumerate(colors):
        f.box(613+73*k,154,73,28,col,col,0,0.4)
        if k%2 == 0:
            f.text(613+73*k,205,str(k*45),23,INK,False,True)
    f.text(1196,205,"360",23,INK,False,True)
    f.text(605,246,"色阶单位为 µV，每档 45 µV。",22,MUTED,False,False,"start")
    for j,(tag,num) in enumerate([("单元压降中位数",np.median(samples[:,0])),
                                  ("第 95 百分位",np.percentile(samples[:,0],95)),("最大压降",maximum)]):
        yy = 307+j*60
        f.text(608,yy,tag,25,INK,True,False,"start")
        f.text(1205,yy,f"{num:.0f} µV",27,TEAL,True,False,"end")
    f.wire([(606,475),(1210,475)],LINE,2,False)
    f.text(608,518,"白圈标出最大值所在的单元。",24,INK,False,False,"start")
    f.text(608,568,f"端口中点坐标为 ({x:.2f}, {y:.2f}) µm。",24,MUTED,False,False,"start")
    f.save()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("gds",type=Path)
    m = json.loads((HERE.parent/"results/metrics.json").read_text(encoding="utf-8"))
    gds = p.parse_args().gds
    placement(gds,m)
    timing(m)
    supply(gds.parents[4]/"reports"/"sky130hd"/"cpu117"/"base"/"readback",m)
