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
BASE_REG = ("ADD", "SUB", "XOR", "OR", "AND", "SLL", "SRL", "SRA")
SHIFTS = ("SLLI", "SRLI", "SRAI")
BASE_IMM = ("ADDI", "ORI", "XORI") + SHIFTS
REG_OPS = BASE_REG + ("SLT", "SLTU")
IMM_OPS = BASE_IMM + ("ANDI", "SLTI", "SLTIU")
LOADS = ("LB", "LH", "LW", "LBU", "LHU")
STORES = ("SB", "SH", "SW")
BRANCHES = ("BEQ", "BNE", "BLT", "BGE", "BLTU", "BGEU")
UPPER = ("LUI", "AUIPC")
ISA = set(REG_OPS + IMM_OPS + LOADS + STORES + BRANCHES + UPPER + ("JAL", "JALR", "FENCE"))
# The final word is intentionally outside the normal retirement trace.
END = (0, 2)


def op(name, *args):
    return getattr(rv, "Instruction" + name)(*args).encode()


def cases():
    words = np.loadtxt("sim/test_program.hex", dtype=np.uint32, comments="//",
                       converters=lambda field: int(field, 16)).tolist()
    assert len(words) == 37
    yield "contest", words, END
    # Only register operands may create a load dependency.
    yield "immediate", [
        op("LW", 7, 0, 0), op("ADDI", 4, 0, 7), op("LW", 5, 0, 0),
        op("SLLI", 6, 4, 5), op("BNE", 6, 6, 2), op("SW", 0, 6, 12)
    ], END
    # The JALR at word 3 first targets word 6, then word 10. A hit with
    # the old target must be corrected even though both jumps are taken.
    yield "retarget", [
        op("JAL", 1, 4), op("ADDI", 2, 1, 20), op("SW", 0, 2, 4),
        op("JALR", 3, 2, 0), op("SW", 0, 1, 12), 0,
        op("ADDI", 2, 1, 36), op("JAL", 0, -16), 0, 0,
        op("SW", 0, 3, 16), op("ADD", 4, 3, 2)
    ], END
    # The base register is loaded immediately before a jump back through it.
    yield "loadjump", [
        op("JAL", 1, 4), op("ADDI", 2, 1, 24), op("SW", 0, 2, 0),
        op("LW", 3, 0, 0), op("JALR", 3, 3, 0), op("SW", 0, 2, 4), 0,
        op("SW", 0, 3, 8), op("ADDI", 0, 3, 9)
    ], END
    # Cover link forwarding, an odd JALR target and stores on discarded paths.
    yield "jumps", [
        op("JAL", 1, 12), op("SW", 0, 1, 0), op("ADDI", 3, 0, 9),
        op("ADDI", 2, 1, 25), op("JALR", 5, 2, 0), op("SW", 0, 2, 4), 0,
        op("SW", 0, 5, 8), op("LW", 4, 0, 8), op("BEQ", 4, 5, 12),
        op("SW", 0, 5, 12), 0, op("XORI", 6, 4, -1)
    ], END
    # Two branches share PC[4:2]. Their directions train the same entry.
    yield "alias", [
        op("ADDI", 1, 0, 17), op("ADDI", 2, 0, 0), op("ADDI", 2, 2, 1),
        op("BNE", 2, 1, 12), op("JAL", 0, 32), 0,
        op("SLLI", 3, 2, 2), op("SW", 3, 2, -4), op("LW", 4, 3, -4),
        op("XOR", 5, 4, 2), op("ADDI", 6, 5, 0), op("BEQ", 5, 6, -36),
        op("ADDI", 7, 2, -17)
    ], END
    yield "bypass", [
        op("ADDI", 2, 0, -1), op("ADDI", 2, 2, -1), op("ADDI", 2, 2, -1),
        op("SW", 0, 2, 12), op("LW", 2, 0, 12), op("SW", 0, 2, 16),
        op("ADDI", 4, 0, 12), op("SW", 0, 4, 24), op("LW", 5, 0, 24),
        op("LW", 6, 5, 0), op("ADD", 6, 6, 6), op("LW", 0, 0, 12),
        op("ADD", 7, 0, 0), op("LW", 8, 0, 16), op("ADDI", 9, 0, 8),
        op("SRA", 10, 8, 9), op("SRAI", 11, 10, 31)
    ], END
    # The final word is deliberately rejected. All older effects must drain.
    prefix = [op("ADDI", 1, 0, 42), op("SW", 0, 1, 32), op("LW", 2, 0, 32)]
    for name, word, cause in [
        ("reserved", 0xffffffff, 2), ("badshift", 0x02001093, 2),
        ("badload", op("LW", 3, 0, 2), 4), ("badstore", op("SW", 0, 2, 1), 6),
        ("badjump", op("JAL", 3, 2), 0), ("badbranch", op("BEQ", 1, 2, 2), 0),
        ("badjalr", op("JALR", 3, 2, 0), 0), ("custom", 0x0000128b, 2)
    ]:
        yield name, prefix, (word, cause)
    # Preserve the original eight streams for cycle-by-cycle comparisons.
    for seed in range(8):
        ops = BASE_REG + BASE_IMM + ("LW", "SW", "LW", "SW", "BNE", "BEQ")
        yield f"random{seed}", mixed(117000 + seed, ops), END

    yield "compare", [
        op("LUI", 1, 0x80000), op("ADDI", 2, 1, -1), op("SLT", 3, 1, 2),
        op("SLTU", 4, 1, 2), op("SLTI", 5, 1, -2048), op("SLTIU", 6, 1, -1),
        op("ANDI", 7, 2, -2048), op("ADDI", 8, 0, -1), op("SLTIU", 9, 8, -1),
        op("SLT", 10, 8, 8), op("SLTU", 11, 2, 1), op("SLTI", 0, 1, 2047)
    ], END
    yield "upper", [
        op("LW", 7, 0, 0), op("LUI", 1, 0x80038), op("LW", 7, 0, 0),
        op("AUIPC", 2, 0xfffff), op("ADD", 3, 2, 1), op("AUIPC", 4, 0),
        op("JALR", 5, 4, 13), op("SH", 0, 3, 2), op("SUB", 6, 5, 4)
    ], END
    # A wrong-path store or trap must disappear, regardless of which fetch
    # stage already holds the correct target. The last jump requires refetch.
    yield "short", [
        op("ADDI", 1, 0, 1), op("BEQ", 1, 1, 8), op("SB", 0, 1, 0),
        op("BNE", 1, 0, 12), 0x00100073, op("SH", 0, 1, 2),
        op("JAL", 2, 16), 0, op("SW", 0, 1, 0), 0x00000073, op("ADDI", 3, 2, 4)
    ], END
    yield "ordered", [
        op("ADDI", 1, 0, -1), op("BLT", 1, 0, 8), 0, op("BLTU", 1, 0, 2),
        op("BGEU", 1, 0, 8), 0, op("BGE", 1, 0, 2), op("BLTU", 0, 1, 8), 0,
        op("BGE", 1, 1, 8), 0, op("BLT", 1, 1, 2), op("BGEU", 0, 1, 2),
        op("ADDI", 2, 2, 1), op("SLTI", 3, 2, 5), op("BLT", 0, 3, -8)
    ], END
    yield "lanes", [
        op("LUI", 1, 1), op("LUI", 2, 0x80ff8), op("ADDI", 2, 2, 0x701),
        op("SW", 1, 2, -4),
        *(op(name, 3, 1, offset) for name in ("LB", "LBU") for offset in range(-4, 0)),
        *(op(name, 4, 1, offset) for name in ("LH", "LHU") for offset in (-4, -2)),
        op("ADDI", 5, 0, -128),
        *(op("SB", 1, 5, offset) for offset in range(-4, 0)),
        op("LW", 6, 1, -4), op("SH", 1, 2, -2), op("SH", 1, 6, -4),
        op("LW", 7, 1, -4), op("LB", 0, 1, -1)
    ], END
    yield "copy", [
        op("ADDI", 1, 0, -128), op("SW", 0, 1, 0),
        op("LB", 2, 0, 0), op("SW", 0, 2, 4), op("LBU", 2, 0, 0), op("SH", 0, 2, 6),
        op("LH", 2, 0, 4), op("SB", 0, 2, 9), op("LHU", 2, 0, 4), op("SW", 0, 2, 12),
        op("LW", 2, 0, 4), op("SW", 0, 2, 16), op("LW", 0, 0, 0), op("SB", 0, 0, 11)
    ], END
    yield "base", [
        op("ADDI", 1, 0, 12), op("SB", 0, 1, 3), op("LBU", 2, 0, 3),
        op("SH", 2, 2, 2), op("LH", 3, 0, 14), op("SW", 3, 1, 8), op("LW", 4, 0, 20)
    ], END
    yield "fence", [
        op("ADDI", 1, 0, -7), op("SH", 0, 1, 2), op("FENCE", 0, 0, 0xff),
        op("LH", 2, 0, 2), op("FENCE", 0, 0, 0x33), op("SW", 0, 2, 4),
        op("FENCE", 0, 0, 0), op("LW", 3, 0, 4)
    ], END
    for name, word, cause in [
        ("ecall", 0x00000073, 11), ("ebreak", 0x00100073, 3),
        ("badlh", op("LH", 0, 0, 1), 4), ("badlhu", op("LHU", 1, 0, 3), 4),
        ("badsh", op("SH", 0, 1, 1), 6), ("badblt", op("BLT", 0, 1, 2), 0),
        ("badwidth", 0x00003003, 2), ("badstorewidth", 0x00003023, 2),
        ("badfunct7", 0x02002033, 2), ("badcondition", 0x00002063, 2),
        ("badfence", 0x0000100f, 2), ("badsystem", 0x001000f3, 2)
    ]:
        yield name, prefix, (word, cause)
    for seed in range(8):
        ops = REG_OPS + IMM_OPS + UPPER + LOADS + STORES + BRANCHES
        yield f"rv32i{seed}", mixed(117100 + seed, ops), END


def mixed(seed, ops):
    rng = Random(seed)
    code = [op("ADDI", rd, 0, rng.randrange(-2048, 2048)) for rd in range(1, 32)]
    for _ in range(480):
        name = rng.choice(ops)
        rd, a, b = (rng.randrange(32) for _ in range(3))
        if name in REG_OPS:
            code.append(op(name, rd, a, b))
        elif name in IMM_OPS:
            n = rng.randrange(32) if name in SHIFTS else rng.randrange(-2048, 2048)
            code.append(op(name, rd, a, n))
        elif name in UPPER:
            code.append(op(name, rd, rng.randrange(1 << 20)))
        elif name in LOADS + STORES:
            size = {"B": 1, "H": 2, "W": 4}[name[1]]
            offset = rng.randrange(0, 128, size)
            code.append(op(name, rd, 0, offset) if name in LOADS else op(name, 0, b, offset))
        else:
            code += [op(name, a, a if rng.getrandbits(1) else b, 8), op("SW", 0, a, 128)]
    return code


def gold(words):
    core = Uc(UC_ARCH_RISCV, UC_MODE_RISCV32)
    core.mem_map(BASE, 4096)
    core.mem_map(0, 4096)
    core.mem_write(BASE, np.asarray(words, dtype="<u4").tobytes())
    events, trace = [], []
    coverage = Counter()

    def access(cpu, kind, addr, size, data, _):
        assert size in (1, 2, 4) and 0 <= addr <= 4096 - size and addr % size == 0
        write = kind == UC_MEM_WRITE
        lane = addr % 4
        strobes = ((1 << size) - 1) << lane if write else 0
        if write:
            value = (data & ((1 << (8 * size)) - 1)) << (8 * lane)
        else:
            value = int.from_bytes(cpu.mem_read(addr - lane, 4), "little")
        events.append((int(write) << 46) | (strobes << 42) | ((addr // 4) << 32) | value)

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
    for name, code, (stop, cause) in cases():
        trace, events, memory, coverage = gold(code)
        counts.update(coverage)
        assert len(code) + 4 <= DEPTH
        image = code + [stop, op("SW", 0, 1, 64), op("ADDI", 3, 0, 123), op("SW", 0, 3, 68)]
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        write_hex(folder / "im.hex", image + [0] * (DEPTH - len(image)), 8)
        write_hex(folder / "trace.hex", trace, 18)
        write_hex(folder / "bus.hex", events, 12)
        write_hex(folder / "dm.hex", memory, 8)
        runs.append((name, len(trace), len(events), BASE + 4 * len(code), cause))
        if name == "contest":
            writes = [v & ((1 << 37) - 1) for v in trace if (v >> 32) & 31]
            assert len(writes) == 382 and len(events) == 6
            write_hex(OUT / "gold.hex", writes, 10)
    assert len(ISA) == 38 and set(counts) == ISA
    print("Unicorn instruction counts", dict(sorted(counts.items())))
    return runs


if __name__ == "__main__":
    print(generate())
