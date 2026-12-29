import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys


def preceding_store(t):
    six = t.depth == 6
    mem = t.start-1
    instruction = mem-2
    write, addr, data = ("U_DM.DMCtrl", "U_DM.Addr", "U_DM.WD") if six else (
        "dm_write", "dm_addr", "dm_wdata")
    pc = "U_ControlUnit.PC_ID" if six else "d_pc"
    ir = "out_ins" if six else "insn"

    def value(name, n):
        return t.at(name, t.ticks[n-1])

    # The six-stage load/store metadata holds PC+4. The seven-stage design holds PC.
    in_m1 = value("U_ControlUnit.PCA4_MEM", mem)-4 if six else value("m_pc", mem)
    record = dict(pc=value(pc, instruction), opcode=value(ir, instruction),
                  cycle=mem, edge_ps=t.edge(mem), enable=value(write, mem),
                  addr=value(addr, mem), data=value(data, mem))
    if (in_m1, record["pc"], record["opcode"], record["enable"], record["addr"], record["data"]) != (
            0x206C, 0x206C, 0x01BEA223, 1, 20, 171):
        raise ValueError(record)
    if any(value(write, c) for c in range(mem+1, t.cycle["MEM1"]+1)):
        raise ValueError("Intervening store")
    return record


def sample(path, depth, directory):
    from instruction import Trace
    t = Trace(path, depth)
    first = t.stages[0]
    control = "U_ControlUnit."
    obs = json.loads((directory/f"routes{depth}.json").read_text(encoding="utf-8"))["events"]
    if depth == 6:
        names = {
            "IF": ("PC", "U_IM.addr", "in_ins", "actual_IRWrite"),
            "ID": (control+"PC_ID", "out_ins", "rs1", "rd", "Imm32", "true_RD1"),
            "EX": ("PC_EX", "A", "B", "ALU_result", "load_use_stall", "out_ins",
                   "actual_IRWrite", "actual_PCWrite"),
            "MEM1": ("ALU_result_r", "U_DM.Addr", "DMCtrl_MEM", "PC_EX", control+"WR_MEM"),
            "MEM2": ("RD", "PC_EX", "forwardB_data", "A", "B", control+"correct_pc_EX"),
            "WB": ("WD", "WR_WB", "RFWrite_WB", "WDSel_WB", "DR_WB"),
        }
        selected = ((first, "PC"), (first, "U_IM.addr"), (first, "in_ins"),
                    ("ID", "true_RD1"), ("EX", "ALU_result"), ("MEM1", "U_DM.Addr"),
                    ("MEM2", "RD"), ("WB", "WD"))
        extra = {"out_ins": t.at("out_ins", t.edge(t.cycle["IF"])),
                 "x28": t.at("x28", t.edge(t.cycle["WB"]))}
    else:
        names = {
            "IF1": ("pc", "im_addr", "im_read", "predicted"),
            "IF2": ("f_pc", "f_valid", "im_data", "f_pred"),
            "ID": ("d_pc", "insn", "rs1", "rd", "imm", "rf_a", "load"),
            "EX": ("x_pc", "x_imm", "a", "result", "insn", "stall", "im_read"),
            "MEM1": ("m_result", "m_rd", "dm_addr", "dm_read", "dm_write", "x_valid"),
            "MEM2": ("dm_rdata", "m2_value", "sel_b", "a", "b", "x_pc", "redirect", "actual"),
            "WB": ("retire_pc", "retire_valid", "retire_rd", "retire_data", "rf.commit"),
        }
        selected = ((first, "pc"), (first, "im_addr"), ("IF2", "im_data"),
                    ("ID", "rf_a"), ("EX", "result"), ("MEM1", "dm_addr"),
                    ("MEM2", "dm_rdata"), ("WB", "retire_data"))
        extra = {"insn": t.at("insn", t.edge(t.cycle["IF2"])),
                 "written28": (t.at("rf.written", t.edge(t.cycle["WB"])) >> 27) & 1}
    values = {stage: {k: t.read(stage, k) for k in keys} for stage, keys in names.items()}
    for e, (stage, key) in zip(obs[:-1], selected, strict=True):
        if (stage, t.cycle[stage], values[stage][key], t.ticks[t.cycle[stage]-1]) != (
                e["stage"], e["cycle"], e["value"], e["time_ps"]):
            raise ValueError((depth, e["signal"], key))
    if obs[-1]["value"] != obs[-2]["value"] or t.edge(t.cycle["WB"]) != obs[-1]["time_ps"]:
        raise ValueError("Inconsistent write-back edge")
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    return dict(sha256=digest, cycles=t.cycle, period_ps=t.period, rtl=values, store=preceding_store(t),
                edge_ps={s: t.edge(t.cycle[s]) for s in t.stages}, latched=extra)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("six", type=Path)
    p.add_argument("seven", type=Path)
    p.add_argument("--out", type=Path, default=Path(__file__).parent/"geometry")
    a = p.parse_args()
    sys.path.insert(0, str(a.root/"seven"/"figures"))
    traces = {d: sample(f, d, a.out) for d, f in ((6, a.six), (7, a.seven))}
    (a.out/"trace.json").write_text(json.dumps(traces, indent=2)+"\n", encoding="utf-8")
    for d, trace in traces.items():
        print(d, trace["cycles"], trace["edge_ps"], trace["latched"])
