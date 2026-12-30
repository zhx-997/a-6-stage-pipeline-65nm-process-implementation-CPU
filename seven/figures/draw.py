import argparse
import csv
from itertools import groupby
from pathlib import Path
import shutil
import subprocess

from vcdvcd import VCDVCD

HERE = Path(__file__).resolve().parent


class Capture:
    def __init__(self, path):
        self.name = path.stem
        record = VCDVCD(str(path))
        assert float(record.timescale["timescale"]) == 1e-12
        scope = "tb_seven.board.U_Core."
        self.signals = {s[len(scope):].partition("[")[0]: record[s] for s in record.signals
                        if s.startswith(scope) and "." not in s[len(scope):]}
        release, level = self.signals["rst"].tv[-1]
        assert level == "0"
        self.ticks = [t for t, b in self.signals["clk"].tv if b == "0" and t > release]
        assert all(b-a == 12500 for a,b in zip(self.ticks, self.ticks[1:]))

    def read(self, signal, cycle):
        bits = self.signals[signal][self.ticks[cycle - 1]]
        return None if set(bits) - {"0", "1"} else int(bits, 2)

    def expect(self, cycle, **values):
        for s, expected in values.items():
            observed = self.read(s, cycle)
            if observed != expected:
                raise ValueError((self.name, cycle, s, observed, expected))


def display(capture, signal, fmt, guard, c):
    if guard and not any(all(capture.read(s,c) == 1 for s in group.split("&"))
                         for group in guard.split("|")):
        return "NA"
    x = capture.read(signal,c)
    if x is None:
        return "X"
    if fmt == "d":
        return str(x)
    if fmt == "s":
        return str(x - 2**32 if x >= 2**31 else x)
    if fmt == "sel":
        return f"{x:04b}"
    return f"{x:0{int(fmt)}X}"


def wave(capture, name, first, count, signals):
    # Coordinates in the data files use half cycles, with the falling edge at 1,3,5,...
    ticks = range(first, first+count)
    with (HERE/"data"/(name+".csv")).open("w",encoding="ascii",newline="") as handle:
        out = csv.writer(handle,lineterminator="\n")
        out.writerow(["lane","name","kind","start","stop","value"])
        for lane,item in enumerate(["clk"]+signals):
            field, _, guard = item.partition("@")
            signal, _, fmt = field.partition(":")
            kind = "bus"
            step = 2
            if signal == "clk":
                kind,step = "bit",1
                values = [int(capture.signals["clk"][capture.ticks[c-1]+offset],2)
                          for c in ticks for offset in (-1,0)]
                assert values == [1,0]*count
            elif int(capture.signals[signal].size) == 1:
                kind = "bit"
                values = [capture.read(signal,c) for c in ticks]
                assert set(values) <= {0,1}
            else:
                values = [display(capture,signal,fmt,guard,c) for c in ticks]
            pos = 0
            for value, span in groupby(values):
                end = pos + step * len(list(span))
                out.writerow([lane,signal,kind,pos,end,value])
                pos = end
            assert pos == 2*count


def waveforms(root):
    (HERE/"data").mkdir(exist_ok=True)
    t = Capture(root / "contest.vcd")
    t.expect(1,pc=0x2004, f_pc=0x2000, im_data=0x07b06b93, d_valid=0)
    t.expect(2,d_pc=0x2000, insn=0x07b06b93, f_pc=0x2004)
    t.expect(6,retire_rd=23, retire_data=123)
    t.expect(8,x_pc=0x2014, a=12, b=8, result=20)
    t.expect(11,retire_rd=11, retire_data=20)
    for n,addr,data in [(21,1,4),(22,0,12),(23,1,0),(574,20,171)]:
        t.expect(n,dm_write=1,dm_addr=addr,dm_wdata=data)
    t.expect(26,retire_rd=5,retire_data=12)
    t.expect(27,retire_rd=5,retire_data=192)
    t.expect(567,x_pc=0x2060,x_pred=0x2058,actual=0x2064,taken=0)
    t.expect(574,x_pc=0x2070,m_pc=0x206c,redirect=1,actual=0x2080)
    t.expect(578,stall=1,d_pc=0x2084,x_pc=0x2080)
    t.expect(579,x_valid=0,x_pc=0x2084,dm_read=1,dm_addr=20)
    t.expect(580,x_valid=1,x_pc=0x2084,a=171,b=171,sel_b=2,m2_value=171,redirect=1)
    t.expect(581,retire_valid=1,retire_data=171,retire_rd=28)
    t.expect(582,retire_valid=0)
    t.expect(583,retire_valid=1,retire_pc=0x2084,retire_rd=0)
    t.expect(587,fault=1,retire_pc=0x2094)
    assert [c for c in range(1,584) if t.read("redirect",c)] == [27,567,574,580]
    assert [c for c in range(1,584) if t.read("stall",c)] == [578]
    assert sum(t.read("retire_valid",c) for c in range(1,584)) == 568
    wave(t,"fetch",1,6,["pc:4","f_pc:4@f_valid","im_data:8@f_valid","d_valid","d_pc:4@d_valid",
                        "insn:8@d_valid","retire_valid","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"add",6,6,["x_pc:4@x_valid","a:d@x_valid","b:d@x_valid","result:d@x_valid",
                      "retire_pc:4@retire_valid","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"stores",21,7,["m_pc:4@m_valid","dm_write","dm_read","dm_addr:d@dm_read|dm_write",
                           "dm_wdata:d@dm_write","stall","retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"exit",565,7,["x_valid","x_pc:4@x_valid","x_pred:4@control","actual:4@control",
                          "redirect","im_read","pc:4","d_valid","f_valid"])
    wave(t,"jump",572,6,["x_pc:4@x_valid","redirect","actual:4@control","im_read",
                          "m_pc:4@m_valid","dm_write","dm_addr:d@dm_write","dm_wdata:d@dm_write"])
    wave(t,"load-branch",578,6,["stall","x_pc:4","x_valid","dm_read","m2_value:d@q_valid&q_load",
                                "a:d@x_valid","b:d@x_valid","redirect","retire_valid","retire_pc:4@retire_valid",
                                "retire_rd:d@retire_valid","retire_data:d@retire_valid"])
    wave(t,"drain",582,6,["x_pc:4@x_valid","trap","im_read","stopping","retire_valid",
                           "retire_pc:4@retire_valid|fault","fault"])
    u = Capture(root/"bypass.vcd")
    u.expect(6,x_pc=0x200c,b=0xfffffffd,sel_b=1)
    u.expect(7,dm_addr=3,dm_write=1,dm_wdata=0xfffffffd)
    wave(u,"bypass",4,6,["x_pc:4@x_valid","m_result:s@m_valid","m2_value:s@q_valid","w_data:s@w_valid",
                          "sel_b:sel@x_valid","b:s@x_valid","dm_write","dm_wdata:s@dm_write"])
    v = Capture(root/"retarget.vcd")
    v.expect(6,x_pc=0x200c,actual=0x2018)
    v.expect(14,x_pc=0x200c,x_pred=0x2018,actual=0x2028,redirect=1)
    v.expect(15,pc=0x2028,im_read=1)
    wave(v,"retarget",13,6,["pc:4","d_pc:4@d_valid","x_valid","x_pc:4@x_valid","x_pred:4@control",
                            "actual:4@control","redirect","im_read"])
    q = Capture(root/"immediate.vcd")
    assert not any(q.read("stall",c) for c in range(1,12))
    wave(q,"immediate",3,6,["d_pc:4@d_valid","rs2:d@d_valid","use_b","x_pc:4@x_valid","x_rd:d@x_valid",
                            "x_load","stall","retire_data:d@retire_valid"])


def capture():
    build = Path("build").resolve()
    root = build / "waveforms"
    for name, commits, accesses, stop in [
        ("contest",568,6,0x2094), ("immediate",6,3,0x2018),
        ("bypass",17,8,0x2044), ("retarget",9,2,0x2030)
    ]:
        job = root / name
        dest = job / "build" / name
        dest.mkdir(exist_ok=True, parents=True)
        for item in ("im", "dm", "trace", "bus"):
            shutil.copyfile(build/name/(item+".hex"),dest/(item+".hex"))
        subprocess.run(["vvp",build/"rtl.vvp",f"+NAME={name}",f"+COUNT={commits}",
                        f"+ACCESSES={accesses}",f"+STOP={stop}","+CAUSE=2","+VCD"],cwd=job,check=True)
        shutil.copyfile(job/"build/contest.vcd",root/(name+".vcd"))
    return root


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--vcd-dir", type=Path, help="Use existing waveforms instead of invoking Icarus")
    folder = cli.parse_args().vcd_dir
    waveforms(capture() if folder is None else folder)
