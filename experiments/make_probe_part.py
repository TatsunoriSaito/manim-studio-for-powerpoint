"""Build a part whose every frame carries a machine-readable code (needs the 'render' extra).

usage: python experiments/make_probe_part.py OUT_DIR [VARIANT]

VARIANT (a number) gives 1920x1080 clips with a different noise patch, so that no two parts share
a media file: PowerPoint stores identical files only once, which would defeat a stress test.

Code = step << 8 | frame, drawn as 12 black/white cells. The held end state of a step has frame
number 255 and the still has code 0xF02, so a screen capture shows exactly what was displayed.
"""

import sys
import tempfile
from pathlib import Path

import av
import numpy as np
from PIL import Image

from manim_studio.bundle import Bundle, Step
from manim_studio.worker import content_digest, finish_clip

WIDTH, HEIGHT, FPS, FRAMES, STEPS = 1280, 720, 30, 30, 3
VARIANT = int(sys.argv[2]) if len(sys.argv) > 2 else None
SCALE = 1.5 if VARIANT is not None else 1
COLOURS = [(0x58, 0xC4, 0xDD), (0xFC, 0x62, 0x55), (0x83, 0xC1, 0x67)]


def picture(code: int, colour: tuple) -> np.ndarray:
    image = np.full((HEIGHT, WIDTH, 3), colour, np.uint8)
    for bit in range(12):
        x = 40 + bit * 100
        image[40:200, x : x + 100] = 255 if code >> (11 - bit) & 1 else 0
    image[20:40, 40:1240] = (255, 0, 255)  # marker: "this is one of our pictures"
    if VARIANT is None:
        return image
    noise = np.random.default_rng([VARIANT, code]).integers(0, 256, (12, 40, 3), np.uint8)
    image[400:640, 240:1040] = noise.repeat(20, axis=0).repeat(20, axis=1)
    size = int(WIDTH * SCALE), int(HEIGHT * SCALE)
    return np.asarray(Image.fromarray(image).resize(size, Image.Resampling.NEAREST))


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    steps, digests = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for step in range(STEPS):
            raw = Path(tmp) / f"{step}.mp4"
            with av.open(str(raw), "w") as f:  # BT.601 and untagged, exactly as Manim does it
                stream = f.add_stream("libx264", rate=FPS, options={"crf": "12"})
                codec = stream.codec_context
                codec.width, codec.height = int(WIDTH * SCALE), int(HEIGHT * SCALE)
                codec.pix_fmt = "yuv420p"
                for n in range(FRAMES):
                    image = picture(step << 8 | n, COLOURS[step])
                    f.mux(stream.encode(av.VideoFrame.from_ndarray(image, format="rgb24")))
                f.mux(stream.encode())
            clip, poster = f"step_{step:02d}.mp4", f"step_{step:02d}.png"
            end = picture(step << 8 | 255, COLOURS[step])
            seconds, digest = finish_clip(raw, end, out / clip, out / poster)
            digests.append(digest)
            steps.append(Step(f"probe{step}", clip, poster, seconds))
    Image.fromarray(picture(0xF02, COLOURS[-1])).save(out / "final.png")
    Bundle(
        folder=out,
        id="playback-probe",
        scene="Probe",
        width=int(WIDTH * SCALE),
        height=int(HEIGHT * SCALE),
        steps=tuple(steps),
        still="final.png",
        content=content_digest(steps, digests, out / "final.png"),
        recipe={},
        inputs={},
    ).save()


if __name__ == "__main__":
    main()
