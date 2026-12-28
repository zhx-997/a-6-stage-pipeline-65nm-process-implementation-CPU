# Run with the KLayout Python module installed by OpenROAD-flow-scripts.
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import gzip
import json
import os

import klayout.db as db


def wires(root, depth, folder):
    tech = "nangate45" if depth == 6 else "sky130hd"
    expected = "riscv6_view" if depth == 6 else "riscv7"
    lef = root/"flow"/"platforms"/tech/"lef"
    libs = (("NangateOpenCellLibrary.tech.lef", "NangateOpenCellLibrary.macro.mod.lef")
            if depth == 6 else ("sky130_fd_sc_hd.tlef", "sky130_fd_sc_hd_merged.lef"))
    mask = db.Layout()
    mask.read(str(folder/"6_final.gds"))
    if mask.top_cell().name != expected:
        raise ValueError("Unexpected GDS top")
    opts = db.LoadLayoutOptions()
    cfg = opts.lefdef_config
    cfg.dbu = .0005 if depth == 6 else .001
    cfg.lef_files = [str(lef/name) for name in libs]
    cfg.net_property_name = "net"
    cfg.instance_property_name = "inst"
    cfg.pin_property_name = "pin"
    cfg.routing_suffix = ".route"
    cfg.routing_datatype = 77
    cfg.special_routing_datatype = 76
    cfg.via_geometry_datatype = 75
    cfg.produce_lef_labels = False
    cfg.produce_obstructions = False
    layout = db.Layout()
    layout.read(str(folder/"6_final.def"), opts)
    top = layout.top_cell()
    die = mask.top_cell().dbbox()
    if (top.name != expected or abs(die.width()-top.dbbox().width()) > .002
            or abs(die.width()-die.height()) > .002):
        raise ValueError("GDS and DEF disagree")
    by_net = defaultdict(list)
    anchors = {}
    registers = {}
    for inst in top.each_inst():
        instance = inst.property("inst")
        if not instance or "DFF" not in instance:
            continue
        # Use the actual transformed GDS master extent, including mirrored rows.
        placed = mask.cell(inst.cell.name).dbbox().transformed(inst.dtrans)
        pt = placed.center()
        registers[instance] = [round(pt.x,5),round(pt.y,5)]
    layers = {}
    for i in layout.layer_indices():
        info = layout.get_info(i)
        if info.name.endswith(".PIN"):
            for s in top.shapes(i).each():
                pin=s.property("pin")
                if pin and pin not in ("VDD","VSS"):
                    pt=s.dbbox().center()
                    anchors[pin]=[round(pt.x,5),round(pt.y,5)]
        if not info.name.endswith(".route"):
            continue
        level = int(info.name.removesuffix(".route").removeprefix("metal" if depth == 6 else "met"))
        layers[level] = info.name
        for s in top.shapes(i).each():
            net = s.property("net")
            if not net:
                raise ValueError((expected, info.name, net, s.to_s()[:120]))
            if s.is_path():
                pts = [[pt.x,pt.y] for pt in s.path.each_point()]
                by_net[net].append([level, s.path.width, pts])
            elif s.is_box() or s.is_polygon():
                polygon = db.Polygon(s.box) if s.is_box() else s.polygon
                if polygon.holes():
                    raise ValueError("Unexpected hole in a routing patch")
                by_net[net].append([level, 0, [[pt.x,pt.y] for pt in polygon.each_point_hull()]])
            else:
                raise ValueError(s.to_s()[:120])
    if not by_net or not layers:
        raise ValueError("No physical signal nets found")
    stamp = {ext:sha256((folder/f"6_final.{ext}").read_bytes()).hexdigest()
             for ext in ("v","gds","def")}
    board = {"top":expected, "platform":tech, "files":stamp, "dbu":layout.dbu,
             "side_um":round(die.width(),3), "routing":by_net,
             "pins":anchors, "registers":registers}
    print(expected,layout.dbu,board["side_um"],layers,len(by_net),
          sum(len(routes) for routes in by_net.values()),"routed paths",len(anchors),
          "pins",len(registers),"registers")
    return board


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("depth",type=int,choices=(6,7))
    cli.add_argument("results",type=Path,help="ORFS directory holding the final GDS, DEF and netlist")
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    board=wires(Path(os.environ["ORFS_ROOT"]),args.depth,args.results)
    with gzip.open(args.output,"wt",encoding="utf-8") as out:
        json.dump(board,out,separators=(",",":"))
