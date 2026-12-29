import argparse
from contextlib import contextmanager
from pathlib import Path
from subprocess import Popen, PIPE, CalledProcessError

import imageio_ffmpeg as ff
import numpy as np
from PIL import Image

from chapters import FPS
from drawing import Fonts
from film import Film, W, H
from logic import TOPICS, grayscale, vector
from sequence import TIMELINE, schedule


@contextmanager
def stream(path, width, fps, *, gray=False, quality=18, height=None):
    h = height if height is not None else width*9//16
    cmd = [ff.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
           "-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-s", f"{width}x{h}",
           "-r", str(fps), "-i", "pipe:0", "-an", "-map_metadata", "-1"]
    if path.suffix == ".mp4":
        cmd.extend(["-c:v", "libx264", "-preset", "slow", "-threads", "4",
                    "-crf", str(quality), "-g", str(fps),
                    "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
                    "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
                    "-movflags", "+faststart"])
    elif path.suffix == ".webp":
        cmd.extend(["-c:v", "libwebp_anim", "-compression_level", "5", "-quality", str(quality),
                    "-loop", "0"])
    elif path.suffix == ".gif":
        if gray:
            cmd.extend(["-pix_fmt", "gray"])
        else:
            graph = ("[0:v]split[f][s];[s]palettegen=max_colors=80:stats_mode=full[p];"
                     "[f][p]paletteuse=dither=none:diff_mode=rectangle")
            cmd.extend(["-filter_complex_threads", "1", "-filter_complex", graph])
        cmd.extend(["-c:v", "gif", "-gifflags", "+offsetting+transdiff", "-loop", "0"])
    else:
        raise ValueError(path)
    cmd.append(str(path))
    with Popen(cmd, stdin=PIPE) as proc:
        try:
            yield proc.stdin
        finally:
            proc.stdin.close()
        status = proc.wait()
        if status:
            raise CalledProcessError(status, cmd)


def diagrams(fonts, out):
    book = Fonts(fonts)
    levels = np.rint(255*np.rint(np.arange(256)*48/255)/48).astype("u1")
    for k, item in enumerate(TOPICS):
        sample = (13.1, 7.1, 7.3, 5.6, 4.5, 4.7, 7.8, 7.7, 7.6, 8.)[k]
        vector(book, k, sample, out/f"{item.name}.svg")
        path = out/f"{item.name}.gif"
        with stream(path, 1120, 20, gray=True) as video:
            for i in range(20*item.seconds):
                video.write(levels[grayscale(book, k, i/20, 1120)])
        print(path.name, path.stat().st_size, flush=True)


def lessons(fonts, out):
    book = Fonts(fonts)
    with stream(out/"execution.mp4", W, FPS, gray=True, quality=15) as video:
        for k, item in enumerate(TOPICS):
            for i in range(FPS*item.seconds):
                video.write(grayscale(book, k, i/FPS, W))
            print("Chapter", k, item.title, item.seconds, flush=True)


def composite(fonts, folder, frames, parts):
    film = Film(fonts, folder)
    for k, info in enumerate(schedule()):
        if parts is not None and k not in parts:
            continue
        part = TIMELINE[k]
        for i in range(part.length):
            num = round(info["start"]*FPS)+i
            frame = film.frame(part, i)
            Image.fromarray(frame).save(frames/f"{num:04}.png", compress_level=1)
        print("Composited", k, part.shot, part.length, flush=True)


def read(directory, number, width):
    with Image.open(directory/f"{number:04}.png") as image:
        if image.size != (W, H) or image.mode != "RGB":
            raise ValueError((number, image.size, image.mode))
        return np.asarray(image.resize((width, width*9//16), Image.Resampling.LANCZOS))


def movie(frames, out, quality):
    count = sum(p.length for p in TIMELINE)
    with stream(out/"chip.mp4", W, FPS, quality=quality) as video:
        for i in range(count):
            video.write(read(frames, i, W))
            if i%120 == 0:
                print(i, "/", count, flush=True)
    Image.fromarray(read(frames, 39, 1440)).save(out/"chip.png")


def preview(frames, out, fmt, width, fps, speed, quality):
    # Uniform time compression retains both complete loads, including both writes.
    path = out/("chip."+fmt)
    total = sum(p.length for p in TIMELINE)
    count = round(total*fps/(speed*FPS))
    picks = np.rint(np.linspace(0, total-1, count)).astype(int)
    for k, item in enumerate(schedule()):
        a = round(item["start"]*FPS)
        if np.count_nonzero((picks >= a) & (picks < a+TIMELINE[k].length)) < 3:
            raise ValueError("Preview omits a data transfer")
    with stream(path, width, fps, quality=quality) as video:
        for i in picks:
            video.write(read(frames, i, width))
    print(path.name, count, path.stat().st_size, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("diagrams", "lessons", "composite", "movie", "webp", "gif"))
    p.add_argument("out", type=Path)
    p.add_argument("--fonts", type=Path)
    p.add_argument("--shots", type=Path)
    p.add_argument("--frames", type=Path)
    p.add_argument("--parts", type=int, nargs="+")
    p.add_argument("--width", type=int)
    p.add_argument("--fps", type=float)
    p.add_argument("--speed", type=float)
    p.add_argument("--quality", type=int)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.action in ("diagrams", "lessons", "composite") and not a.fonts:
        p.error("--fonts is required for text rendering")
    if a.action in ("movie", "webp", "gif") and not a.frames:
        p.error("--frames is required for film assembly")
    if a.action == "diagrams":
        diagrams(a.fonts, a.out)
    elif a.action == "lessons":
        lessons(a.fonts, a.out)
    elif a.action == "composite":
        if not a.shots:
            p.error("--shots is required for composition")
        composite(a.fonts, a.shots, a.out, a.parts)
    elif a.action == "movie":
        movie(a.frames, a.out, a.quality or 23)
    elif a.action == "webp":
        preview(a.frames, a.out, "webp", a.width or 896, a.fps or 10, a.speed or 2, a.quality or 58)
    else:
        preview(a.frames, a.out, "gif", a.width or 624, a.fps or 5, a.speed or 3, 0)
