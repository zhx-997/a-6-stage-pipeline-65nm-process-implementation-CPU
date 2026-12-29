import argparse
from pathlib import Path
import json
import sys

from vcdvcd import VCDVCD

from chapters import CUTS


def snapshot(depth, vcd, events):
    six = depth == 6
    scope = "tb_route.dut." if six else "tb_seven.board.U_Core."
    pc = "PC" if six else "pc"
    wb = "WD" if six else "retire_data"
    rd = "WR_WB" if six else "retire_rd"
    valid = "RFWrite_WB" if six else "retire_valid"
    index = events[0][0].signal
    names = {f"{k}[{i}]": f"{scope}\\{k}[{i}]" for k, indices in
             ((pc, [0, 1, *range(12, 32)]), (events[-1][0].signal, range(32))) for i in indices}
    names.update({n: scope+n for n in ("clk", "rst", valid)})
    names.update({n: scope+f"{n}[{bits-1}:0]" for n, bits in ((rd, 5), (index, 10), (wb, 32))})
    data = VCDVCD(str(vcd), signals=list(names.values()))
    release, state = data[names["rst"]].tv[-1]
    edges = data[names["clk"]].tv
    falling = [t for t, v in edges if t > release and v == "0"]
    rising = [t for t, v in edges if t > release and v == "1"]
    first, last = events[0][0].cycle, events[-1][0].cycle
    req, commit = falling[first-1], falling[last-1]
    capture = min(t for t in rising if t > commit)
    if state != "0" or capture != commit+(5000 if six else 6250):
        raise ValueError("Unexpected clock or reset in the routed design")

    def at(key, t):
        return int(data[names[key]][t], 2)

    pc_bits = [f"{index}[{i-2}]" if 2 <= i <= 11 else f"{pc}[{i}]" for i in range(32)]
    address = at(index, req) << 2
    for i in [0, 1, *range(12, 32)]:
        address |= at(pc_bits[i], req) << i
    if address != 0x2080 or (at(valid, commit), at(rd, commit), at(wb, commit)) != (1, 28, 171):
        raise ValueError("Unexpected PC or WB")
    x = events[-1][0].signal
    before = "".join(data[names[f"{x}[{i}]"]][capture-1] for i in reversed(range(32)))
    times = {c: falling[c-1] for c in range(first, last+1)}
    return pc, pc_bits, address, wb, at(wb, commit), before, times, capture


def collect(depth, routes, netlist, vcd, dest):
    from chip import observe, connectivity
    board, events = observe(depth, routes, netlist, vcd)
    matched = connectivity(netlist, board)
    unit = board["dbu"]
    route_sets = {}
    for name, cut in CUTS.items():
        if cut.depth != depth:
            continue
        event, bits, _, _ = events[cut.event]
        bit = f"{event.signal}[{cut.bit}]"
        group, _ = matched[bit]
        if cut.net not in group or bits[-1-cut.bit] != "1":
            raise ValueError((bit, group, bits))
        paths = []
        anchor = False
        for net in sorted(group):
            for level, width, points in board["routing"][net]:
                if width == 0:
                    continue  # Patch polygons are part of the underlying GDS.
                xy = [[round(x*unit, 5), round(y*unit, 5)] for x, y in points]
                if net == cut.net and level == cut.metal and [cut.x, cut.y] in xy:
                    anchor = True
                paths.append([level, xy])
        if not anchor:
            raise ValueError(("No matching routed endpoint", name, cut))
        route_sets[name] = dict(signal=bit, cycle=event.cycle, value=event.value,
                                seed=[cut.x, cut.y, cut.metal], paths=paths)
    pc, pc_names, start, wd, result, previous, times, edge = snapshot(depth, vcd, events)
    frames = []

    def add(stage, cycle, signal, value, labels, markers, kind, instant):
        states = {}
        for i, label in enumerate(labels):
            bit = value >> i & 1
            nets = matched[label][0]
            if not nets:
                raise ValueError((stage, label))
            for net in nets:
                if states.setdefault(net, bit) != bit:
                    raise ValueError(("Conflicting levels", label, net))
        lines = []
        for net, val in sorted(states.items()):
            for layer, width, points in board["routing"][net]:
                xy = [[round(x*unit, 5), round(y*unit, 5)] for x, y in points]
                if not width:
                    xy.append(xy[0])
                lines.append([val, layer, xy])
        frames.append(dict(stage=stage, cycle=cycle, signal=signal, value=value, width=len(labels),
                           time_ps=instant, anchor=kind, markers=markers, paths=lines))
        print(depth, cycle, signal, value, instant, len(lines), len(markers))

    pc_reg = []
    for i, name in enumerate(pc_names):
        cell, = matched[name][1]["Q"]
        pc_reg.append([start >> i & 1, *board["registers"][cell]])
    first = events[0][0]
    add(first.stage, first.cycle, pc, start, pc_names, pc_reg, "Q", times[first.cycle])
    for event, bits, groups, markers in events:
        if event.captured:
            ports = [f"{wd}[{i}]" for i in range(32)]
            pins = [[result >> i & 1, *board["pins"][port]] for i, port in enumerate(ports)]
            add("WB", event.cycle, wd, result, ports, pins, "pin", times[event.cycle])
        anchors = "pin" if event.port else ("D" if event.stage == "EX" else "Q")
        add(event.stage, event.cycle, event.signal, int(bits, 2),
            [f"{event.signal}[{i}]" for i in range(event.bits)], markers, anchors,
            edge if event.captured else times[event.cycle])
    wb, bits, _, cells = events[-1]
    if len(cells) != 32 or len({(x, y) for _, x, y in cells}) != 32:
        raise ValueError("Expected 32 distinct storage cells for x28")
    print(depth, "before and after the write", previous, bits)
    record = dict(top=board["top"], side=board["side_um"], sha256=board["files"],
                  routes=route_sets, events=frames,
                  write=dict(bits=bits, previous=previous, cycle=wb.cycle, cells=cells))
    (dest / f"routes{depth}.json").write_text(json.dumps(record, separators=(",", ":"))+"\n",
                                              encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path, help="CPU117 checkout with the seven/figures tools")
    p.add_argument("--six", type=Path, nargs=3, required=True, metavar=("ROUTES", "NETLIST", "VCD"))
    p.add_argument("--seven", type=Path, nargs=3, required=True, metavar=("ROUTES", "NETLIST", "VCD"))
    p.add_argument("--out", type=Path, default=Path(__file__).parent / "geometry")
    a = p.parse_args()
    sys.path.insert(0, str(a.root / "seven" / "figures"))
    a.out.mkdir(exist_ok=True, parents=True)
    collect(6, *a.six, a.out)
    collect(7, *a.seven, a.out)
