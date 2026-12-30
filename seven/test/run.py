import argparse
import os
from pathlib import Path
from subprocess import run, STDOUT

from vectors import generate


def invoke(cmd, log, marker):
    path = Path("build") / log
    with path.open("w", encoding="utf-8") as output:
        result = run(cmd, stdout=output, stderr=STDOUT)
    lines = path.read_text(encoding="utf-8").splitlines()
    if result.returncode or not any(line.startswith(marker) for line in lines):
        raise RuntimeError(f"{path}\n" + "\n".join(lines[-12:]))
    for line in lines:
        if line.startswith(("PASS ", "CONTROL ")):
            print(line, flush=True)


def require_same_writes(path):
    reference = Path("build/gold.hex").read_text().splitlines()
    actual = Path(path).read_text().splitlines()
    if actual != reference:
        raise ValueError(f"{path} differs from the Unicorn register writes")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--netlist", type=Path)
    parser.add_argument("--cells", type=Path)
    parser.add_argument("--vcd", action="store_true")
    args = parser.parse_args()
    if bool(args.netlist) != bool(args.cells):
        parser.error("Pass --netlist and --cells together")
    root = Path("build").resolve()
    root.mkdir(exist_ok=True)
    os.environ.update(TMP=str(root), TEMP=str(root), TMPDIR=str(root))
    runs = generate()
    if args.netlist:
        sources = ["-DNETLIST", args.cells, args.netlist]
        tag = args.netlist.stem
    else:
        for label, modules in [
            ("submission", ["legacy/riscv_singlefile.v"]),
            ("modules", ["-Irtl", *sorted(Path("rtl").glob("*.v"))]),
        ]:
            run(["iverilog", "-g2012", "-s", "tb_six", "-o", "build/six.vvp",
                 *modules, "sim/tb_six.sv"], check=True)
            invoke(["vvp", "build/six.vvp"], label + ".log", "PASS six")
            require_same_writes("build/six.hex")
        sources = sorted(Path("seven/rtl").glob("*.sv"))
        tag = "rtl"
    executable = f"build/{tag}.vvp"
    run(["iverilog", "-g2012", "-s", "tb_seven", "-o", executable,
         *sources, "seven/sim/riscv.sv", "seven/test/tb_seven.sv"], check=True)
    for name, count, accesses, stop, cause in runs:
        cmd = ["vvp", executable, f"+NAME={name}", f"+COUNT={count}",
               f"+ACCESSES={accesses}", f"+STOP={stop}", f"+CAUSE={cause}"]
        if name == "contest" and args.vcd:
            cmd.append("+VCD")
        invoke(cmd, f"{name}/{tag}.log", "PASS seven ")
        if name == "contest":
            require_same_writes("build/seven.hex")
    print(f"PASS {tag} programs={len(runs)} commits={sum(x[1] for x in runs)} "
          f"requests={sum(x[2] for x in runs)}")


if __name__ == "__main__":
    main()
