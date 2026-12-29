from dataclasses import dataclass


@dataclass(frozen=True)
class Cut:
    depth: int
    event: int
    bit: int
    net: str
    metal: int
    x: float
    y: float
    radius: float


# Centers lie on routed paths. Coordinates, half-widths and heights are in µm.
CUTS = {
    "fetch": Cut(6, 0, 5, "U_IM_addr[5]", 6, 68.695, 176.190, 12.0),
    "address": Cut(7, 4, 4, "net70", 4, 251.620, 262.140, 24.0),
    "return": Cut(7, 5, 7, "net30", 3, 255.530, 13.940, 13.8),
}

FPS = 24
# Durations include the full camera moves. Each cut starts on a complete frame.
SHOTS = {"stage": 4, "six": 24, "fetch": 3, "transfer": 2, "seven": 24,
         "address": 3, "return": 3, "pair": 3}

# Cut only between observations. A macro insert pauses the logical timeline.
SECONDS = (2, 2.5, 2.5, 3, 3, 3, 3, 2.5, 2.5)
INSERT = {(6, 1): "fetch", (7, 5): "address", (7, 6): "return"}


@dataclass(frozen=True)
class Passage:
    shot: str
    offset: int
    length: int
    depth: int = 0
    event: int = -1


def sequence():
    yield Passage("stage", 0, FPS*SHOTS["stage"])
    for depth, shot in ((6, "six"), (7, "seven")):
        offset = 0
        for i, seconds in enumerate(SECONDS):
            count = round(seconds*FPS)
            yield Passage(shot, offset, count, depth, i)
            offset += count
            if (depth, i) in INSERT:
                name = INSERT[depth, i]
                yield Passage(name, 0, SHOTS[name]*FPS, depth, i)
        if offset != FPS*SHOTS[shot]:
            raise ValueError("Camera move and data timeline disagree")
        if depth == 6:
            yield Passage("transfer", 0, SHOTS["transfer"]*FPS)
    yield Passage("pair", 0, FPS*SHOTS["pair"])
