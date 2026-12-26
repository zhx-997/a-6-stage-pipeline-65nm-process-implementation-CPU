from collections import Counter
from pathlib import Path
from random import Random

import numpy as np
import riscvmodel.insn as rv
from riscvmodel.code import decode
from unicorn import Uc, UC_ARCH_RISCV, UC_MODE_RISCV32, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_WRITE
from unicorn.riscv_const import UC_RISCV_REG_PC, UC_RISCV_REG_X0

BASE = 0x2000
DEPTH = 1024
OUT = Path("build")
REG_OPS = ("ADD", "SUB", "XOR", "OR", "AND", "SLL", "SRL", "SRA")
IMM_OPS = ("ADDI", "ORI", "XORI", "SLLI", "SRLI", "SRAI")
ISA = set(REG_OPS + IMM_OPS + ("LW", "SW", "BEQ", "BNE", "JAL", "JALR"))


def op(name, *args):
    return getattr(rv, "Instruction" + name)(*args).encode()


def cases():
    words = np.loadtxt("sim/test_program.hex", dtype=np.uint32, comments="//",
                       converters=lambda field: int(field, 16)).tolist()
    assert len(words) == 37
    yield "contest", words, 0
    # Only register operands may create a load dependency.
    yield "immediate", [
        op("LW", 7, 0, 0), op("ADDI", 4, 0, 7), op("LW", 5, 0, 0),
        op("SLLI", 6, 4, 5), op("BNE", 6, 6, 2), op("SW", 0, 6, 12)
    ], 0
    # The JALR at word 3 first targets word 6, then word 10. A hit with
    # the old target must be corrected even though both jumps are taken.
    yield "retarget", [
        op("JAL", 1, 4), op("ADDI", 2, 1, 20), op("SW", 0, 2, 4),
        op("JALR", 3, 2, 0), op("SW", 0, 1, 12), 0,
        op("ADDI", 2, 1, 36), op("JAL", 0, -16), 0, 0,
        op("SW", 0, 3, 16), op("ADD", 4, 3, 2)
    ], 0
    # The base register is loaded immediately before a jump back through it.
    yield "loadjump", [
        op("JAL", 1, 4), op("ADDI", 2, 1, 24), op("SW", 0, 2, 0),
        op("LW", 3, 0, 0), op("JALR", 3, 3, 0), op("SW", 0, 2, 4), 0,
        op("SW", 0, 3, 8), op("ADDI", 0, 3, 9)
    ], 0
    # Cover link forwarding, an odd JALR target and stores on discarded paths.
    yield "jumps", [
        op("JAL", 1, 12), op("SW", 0, 1, 0), op("ADDI", 3, 0, 9),
        op("ADDI", 2, 1, 25), op("JALR", 5, 2, 0), op("SW", 0, 2, 4), 0,
        op("SW", 0, 5, 8), op("LW", 4, 0, 8), op("BEQ", 4, 5, 12),
        op("SW", 0, 5, 12), 0, op("XORI", 6, 4, -1)
    ], 0
    # Two branches share PC[4:2]. Their directions train the same entry.
    yield "alias", [
        op("ADDI", 1, 0, 17), op("ADDI", 2, 0, 0), op("ADDI", 2, 2, 1),
        op("BNE", 2, 1, 12), op("JAL", 0, 32), 0,
        op("SLLI", 3, 2, 2), op("SW", 3, 2, -4), op("LW", 4, 3, -4),
        op("XOR", 5, 4, 2), op("ADDI", 6, 5, 0), op("BEQ", 5, 6, -36),
        op("ADDI", 7, 2, -17)
    ], 0
    yield "bypass", [
        op("ADDI", 2, 0, -1), op("ADDI", 2, 2, -1), op("ADDI", 2, 2, -1),
        op("SW", 0, 2, 12), op("LW", 2, 0, 12), op("SW", 0, 2, 16),
        op("ADDI", 4, 0, 12), op("SW", 0, 4, 24), op("LW", 5, 0, 24),
        op("LW", 6, 5, 0), op("ADD", 6, 6, 6), op("LW", 0, 0, 12),
        op("ADD", 7, 0, 0), op("LW", 8, 0, 16), op("ADDI", 9, 0, 8),
        op("SRA", 10, 8, 9), op("SRAI", 11, 10, 31)
    ], 0
    # The final word is deliberately rejected. All older effects must drain.
    prefix = [op("ADDI", 1, 0, 42), op("SW", 0, 1, 32), op("LW", 2, 0, 32)]
    for name, word in [
        ("reserved", 0xffffffff), ("badshift", 0x02001093),
        ("badload", op("LW", 3, 0, 2)), ("badstore", op("SW", 0, 2, 1)),
        ("badjump", op("JAL", 3, 2)), ("badbranch", op("BEQ", 1, 2, 2)),
        ("badjalr", op("JALR", 3, 2, 0)), ("custom", 0x0000128b)
    ]:
        yield name, prefix, word
    for seed in range(8):
        rng = Random(117000 + seed)
        code = [op("ADDI", rd, 0, rng.randrange(-2048, 2048)) for rd in range(1, 32)]
        for _ in range(480):
            name = rng.choice(REG_OPS + IMM_OPS + ("LW", "SW", "LW", "SW", "BNE", "BEQ"))
            rd, a, b = (rng.randrange(32) for _ in range(3))
            if name in REG_OPS:
                code.append(op(name, rd, a, b))
            elif name in IMM_OPS:
                n = rng.randrange(32) if name.startswith("S") else rng.randrange(-2048, 2048)
                code.append(op(name, rd, a, n))
            elif name == "LW":
                code.append(op(name, rd, 0, 4 * rng.randrange(32)))
            elif name == "SW":
                code.append(op(name, 0, b, 4 * rng.randrange(32)))
            else:
                code += [op(name, a, a if rng.getrandbits(1) else b, 8), op("SW", 0, a, 128)]
        yield f"random{seed}", code, 0


def gold(words):
    core = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
    core.mem_map(BASE, 4096)
    core.mem_map(0, 4096)
    core.mem_write(BASE, np.asarray(words, dtype="<u4").tobytes())
    events, trace = [], []
    coverage = Counter()

    def access(cpu, kind, addr, size, data, _):
        assert size == 4 and 0 <= addr <= 4092 and addr % 4 == 0
        write = kind == UC_MEM_WRITE
        value = data & 0xffffffff if write else int.from_bytes(cpu.mem_read(addr, 4), "little")
        events.append((int(write) << 42) | ((addr // 4) << 32) | value)

    core.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, access)
    pc = BASE
    while pc != BASE + 4 * len(words):
        assert BASE <= pc < BASE + 4 * len(words) and pc % 4 == 0 and len(trace) < 4096
        insn = decode(words[(pc - BASE) // 4])
        name = insn.mnemonic.upper()
        assert name in ISA, (hex(pc), name)
        coverage[name] += 1
        core.emu_start(pc, BASE + 4096, count=1)
        rd = getattr(insn, "rd", 0)
        value = core.reg_read(UC_RISCV_REG_X0 + rd)
        trace.append((pc << 37) | (rd << 32) | value)
        pc = core.reg_read(UC_RISCV_REG_PC)
    memory = np.frombuffer(core.mem_read(0, 4096), dtype="<u4")
    return trace, events, memory, coverage


def write_hex(path, values, digits):
    path.write_text("".join(f"{int(v):0{digits}x}\n" for v in values), encoding="ascii")


def generate():
    counts = Counter()
    runs = []
    for name, code, stop in cases():
        trace, events, memory, coverage = gold(code)
        counts.update(coverage)
        assert len(code) + 4 <= DEPTH
        image = code + [stop, op("SW", 0, 1, 64), op("ADDI", 3, 0, 123), op("SW", 0, 3, 68)]
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        write_hex(folder / "im.hex", image + [0] * (DEPTH - len(image)), 8)
        write_hex(folder / "trace.hex", trace, 18)
        write_hex(folder / "bus.hex", events, 11)
        write_hex(folder / "dm.hex", memory, 8)
        runs.append((name, len(trace), len(events), BASE + 4 * len(code)))
        if name == "contest":
            writes = [v & ((1 << 37) - 1) for v in trace if (v >> 32) & 31]
            assert len(writes) == 382 and len(events) == 6
            write_hex(OUT / "gold.hex", writes, 10)
    assert set(counts) == ISA
    print("Unicorn instruction counts", dict(sorted(counts.items())))
    return runs


if __name__ == "__main__":
    print(generate())
