from collections import Counter
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import klayout.db as db


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rail(path):
    with path.open(newline="", encoding="utf-8") as src:
        rows = list(csv.DictReader(src))
    data = {row["Instance"]: float(row["Voltage"]) for row in rows}
    require(len(data) == len(rows), f"Duplicate instances in {path}")
    return data


def main():
    work = Path(os.environ.get("WORK_HOME", "build/orfs"))
    base = Path("sky130hd/cpu117/base")
    results = work / "results" / base
    reports = work / "reports" / base
    logs = work / "logs" / base
    readback = reports / "readback"
    final = load(logs / "6_report.json")
    # OpenROAD writes a new set of routing metrics after antenna repair.
    # json.loads keeps the last value of each duplicate key.
    routed = load(logs / "5_2_route.json")
    for key in ("timing__setup__tns", "timing__hold__tns",
                "timing__drv__setup_violation_count", "timing__drv__hold_violation_count",
                "timing__drv__max_slew", "timing__drv__max_cap", "flow__errors__count"):
        require(final["finish__" + key] == 0, key)
    for key in ("route__drc_errors", "antenna__violating__nets", "antenna__violating__pins",
                "flow__errors__count"):
        require(routed["detailedroute__" + key] == 0, key)
    require((readback / "constraints.rpt").stat().st_size == 0, "Check constraint coverage")
    for stage in ("4_rsz", "6_final"):
        proof = (logs / f"{stage}_lec_check.log").read_text()
        require("Circuits are IDENTICAL" in proof and "Found difference" not in proof, stage)
    drc = ET.parse(reports / "6_drc.lyrdb")
    require(drc.findtext("top-cell") == "riscv7" and drc.find("items") is not None, "DRC top")
    require(len(drc.findall(".//item")) == 0, "KLayout violations")
    require("Netlists match" in (logs / "6_lvs.log").read_text(), "LVS")
    lvs = db.LayoutVsSchematic()
    lvs.read(str(results / "6_lvs.lvsdb"))
    xref = lvs.xref()
    require(xref.circuit_count() > 0 and all(pair.status() == db.NetlistCrossReference.Match
            for pair in xref.each_circuit_pair()), "LVS database mismatch")
    runs = []
    for stage in ("rtl-test", "gate-synth", "gate-route"):
        lines = (Path("build") / f"{stage}.log").read_text(encoding="utf-8").splitlines()
        runs.append([line for line in lines if line.startswith("PASS seven ")])
        require(lines[-1].endswith("programs=51 commits=9631 requests=2373"), stage)
    require(len(runs[0]) == len(set(runs[0])) == 51 and runs[0] == runs[1] == runs[2],
            "Gate / RTL timing mismatch")

    layout = db.Layout()
    layout.read(str(results / "6_final.gds"))
    top = layout.top_cell()
    require(top.name == "riscv7" and not any(c.is_empty() for c in layout.each_cell()), "GDS hierarchy")
    cells = Counter(i.cell.name for i in top.each_inst() if i.cell.name.startswith("sky130_fd_sc_hd__"))
    instances = final["finish__design__instance__count"]
    require(sum(cells.values()) == instances, "GDS / OpenROAD cell count mismatch")
    bounds = top.dbbox()
    require(abs(bounds.area() - final["finish__design__die__area"]) < 1, "Die area mismatch")

    data = {
        "top": top.name, "platform": "sky130hd", "corner": "tt_025C_1v80",
        "die_um": [round(bounds.width(), 3), round(bounds.height(), 3)],
        "gds_standard_cell_instances": instances,
        "programs_per_stage": len(runs[0]), "lvs_matched_pairs": xref.circuit_count(),
        "fill_instances": final["finish__design__instance__count__class:fill_cell"],
        "nonfill_area_um2": final["finish__design__instance__area"],
        "utilization": final["finish__design__instance__utilization"],
        "wire_um": routed["detailedroute__route__wirelength"],
        "vias": routed["detailedroute__route__vias"],
        "drc_categories": len(drc.findall(".//category")),
        "route_violations": routed["detailedroute__route__drc_errors"],
        "antenna_violations": routed["detailedroute__antenna__violating__nets"],
        "drc_violations": len(drc.findall(".//item")), "lvs": "match", "lec": "identical",
    }
    for kind in ("setup", "hold"):
        slack = final[f"finish__timing__{kind}__ws"]
        path = load(readback / f"{kind}.json")["checks"][0]
        require(slack >= 0 and math.isclose(slack, path["slack"] * 1e9, rel_tol=0.005),
                f"{kind} slack mismatch")
        data[kind] = {"slack_ns": slack, "tns_ns": final[f"finish__timing__{kind}__tns"],
                      "from": path["startpoint"], "to": path["endpoint"]}

    vdd, vss = rail(readback / "VDD.csv"), rail(readback / "VSS.csv")
    require(vdd.keys() == vss.keys() and len(vdd) == instances, "Power grid coverage")
    data["min_supply_V"] = round(min(vdd[i] - vss[i] for i in vdd), 6)
    data["contest_power_mW"] = round(load(readback / "power.json")["Total"]["total"] * 1000, 6)
    data["sha256"] = {}
    for name in ("1_2_yosys.v", "6_final.v", "6_final.gds", "6_final.def",
                 "6_final.sdc", "6_final.sdf", "6_final.spef", "6_final.odb"):
        path = results / name
        require(path.stat().st_size > 0, name)
        data["sha256"][name] = sha256(path.read_bytes()).hexdigest()
    for path in sorted(Path("seven/rtl").glob("*.sv")) + [Path("seven/flow/core.sdc")]:
        data["sha256"][path.as_posix()] = sha256(path.read_bytes()).hexdigest()
    out = json.dumps(data, indent=2) + "\n"
    (readback / "metrics.json").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
