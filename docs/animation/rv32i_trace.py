# Capture one real pipeline passage per RV32I mnemonic and the directed tests.
from pathlib import Path
import json
import shutil
import subprocess
import sys

from riscvmodel.code import decode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT/"seven"/s) for s in ("figures", "test")]
from draw import Capture, wave
from vectors import BASE, ISA, cases, generate

PASSES = ("copy", "short", "ordered", "base", "lanes", "compare", "upper",
          "fence", "ecall", "ebreak", "contest", "bypass", "retarget", "rv32i0", "rv32i1")
COMPUTE = "ADD SUB AND OR XOR SLL SRL SRA SLT SLTU"
ORDER = (COMPUTE+" ADDI ANDI ORI XORI SLLI SRLI SRAI SLTI SLTIU LUI AUIPC "
         "LB LBU LH LHU LW SB SH SW BEQ BNE BLT BGE BLTU BGEU JAL JALR FENCE ECALL EBREAK").split()
PRIORITY = {"ADD": "contest", "ORI": "contest", "SW": "contest", "BNE": "contest",
            "JAL": "contest", "JALR": "retarget", "LW": "contest", "BEQ": "short",
            "SLT": "compare", "SLTU": "compare", "SLTI": "compare", "SLTIU": "compare"}


def replay(name, count, accesses, stop, cause):
    # Keep independent VCDs away from the post-route power trace.
    folder = ROOT/"build"/"rv32i"/name
    dest = folder/"build"/name
    dest.mkdir(parents=True, exist_ok=True)
    for part in ("im", "trace", "bus", "dm"):
        shutil.copyfile(ROOT/"build"/name/(part+".hex"), dest/(part+".hex"))
    cmd = ["vvp", ROOT/"build"/"rtl.vvp", f"+NAME={name}", f"+COUNT={count}",
           f"+ACCESSES={accesses}", f"+STOP={stop}", f"+CAUSE={cause}", "+VCD"]
    subprocess.run(cmd, cwd=folder, check=True)
    return Capture(folder/"build"/"contest.vcd")


def identify(signal, word, t):
    # riscv-model 0.6.6 groups both SYSTEM encodings under the same mnemonic.
    if signal.read("x_ecall",t) or signal.read("x_ebreak",t):
        key={0x00000073:"ECALL",0x00100073:"EBREAK"}[word]
        signal.expect(t, x_ecall=int(key=="ECALL"), x_ebreak=int(key=="EBREAK"))
        return key, key.lower()
    op=decode(word)
    if op.mnemonic=="fence":
        return "FENCE", {0x0ff0000f:"fence iorw, iorw", 0x0330000f:"fence rw, rw", 0x0000000f:"fence 0, 0"}[word]
    return op.mnemonic.upper(), str(op).strip()


def extract(name, signal, code, t):
    def read(key, dt=0):
        return signal.read(key,t+dt)
    pc=read("x_pc")
    word=code[(pc-BASE)//4]
    key,asm=identify(signal,word,t)
    halt=key in ("ECALL", "EBREAK")
    signal.expect(t-1,insn=word,d_pc=pc,d_valid=1)
    signal.expect(t+3,retire_pc=pc,retire_valid=int(not halt),fault=int(halt))
    if halt:
        signal.expect(t+3,fault_cause=11 if key=="ECALL" else 3)
    wb={s:read(s,3) for s in ("retire_rd","retire_data","fault_cause")}
    bus={s:read(s,1) for s in ("dm_read","dm_write","dm_wstrb")}
    if bus["dm_read"] or bus["dm_write"]:
        bus["dm_addr"]=read("dm_addr",1)
        if bus["dm_read"]:
            bus["dm_rdata"]=read("dm_rdata",2)
            bus["extended"]=read("load_value",2)
        else:
            bus["dm_wdata"]=read("dm_wdata",1)
            bus["late"]=read("m_late_data",1)
    control={s:read(s) for s in ("a","b","x_imm","result","taken","actual","x_pred","redirect","refetch","keep_if2")}
    timeline=[]
    for c in range(max(t-3,1),t+4):
        timeline.append([c,*[signal.read(p,c) if signal.read(v,c) else None for p,v in
                          (("pc","im_read"),("f_pc","f_valid"),("d_pc","d_valid"),
                           ("x_pc","x_valid"),("m_pc","m_valid"),("q_pc","q_valid"),
                           ("retire_pc","retire_valid"))]])
    return dict(name=key, test=name, pc=pc, code=word, asm=asm, ex=t,
                wb=wb, bus=bus, inputs=control, timeline=timeline)


def main():
    if Path.cwd()!=ROOT:
        raise ValueError("Run at the CPU117 repository root")
    inputs={name:code+[stop] for name,code,(stop,_) in cases()}
    plans={r[0]:r for r in generate()}
    saved={}
    shapes={}
    for name in PASSES:
        cap=replay(*plans[name])
        shapes[name]=cap
        for t in range(2,len(cap.ticks)-2):
            if not cap.read("x_valid",t) or not cap.read("x_legal",t):
                continue
            pc=cap.read("x_pc",t)
            word=inputs[name][(pc-BASE)//4]
            key,_=identify(cap,word,t)
            if key in saved or PRIORITY.get(key,name)!=name:
                continue
            if key=="LW" and pc!=0x2080:
                continue
            if key=="JALR" and t!=14:
                continue
            if key=="BNE" and t!=567:
                continue
            if key in ISA and key not in "SB SH SW BEQ BNE BLT BGE BLTU BGEU JAL JALR FENCE".split() and not cap.read("x_rd",t):
                continue
            saved[key]=extract(name,cap,inputs[name],t)
    if set(saved)!=set(ORDER) or len(ORDER)!=40:
        raise ValueError(set(ORDER)^set(saved))
    (HERE/"geometry"/"rv32i.json").write_text(json.dumps(
        [saved[key] for key in ORDER],indent=1,ensure_ascii=False)+"\n",encoding="utf8")
    wave(shapes["contest"],"ori",1,6,["f_pc:4@f_valid","d_pc:4@d_valid","x_pc:4@x_valid",
         "a:d@x_valid","x_imm:d@x_valid","result:d@x_valid","retire_valid","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(shapes["copy"],"copy",6,6,["x_pc:4@x_valid","stall","dm_read","dm_write","dm_addr:d@dm_read|dm_write",
         "m_late_data","dm_wstrb:sel","load_value:8@q_load&q_valid","dm_wdata:8@dm_write"])
    wave(shapes["short"],"short",4,7,["x_pc:4@x_valid","redirect","actual:4@control","f_pc:4@f_valid",
         "pc:4","im_read","refetch","x_valid","dm_write"])
    for name in ("ecall","ebreak"):
        wave(shapes[name],name,5,6,["x_pc:4@x_valid","trap","im_read","dm_write","retire_pc:4@retire_valid|fault",
             "retire_valid","retire_data:d@retire_valid","fault","fault_cause:d@fault"])
    print("Captured", len(saved), "instructions")


if __name__=="__main__":
    main()
