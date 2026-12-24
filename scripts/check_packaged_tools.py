"""Check the actual PyInstaller output before publishing a release."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path("dist/FFmpegTools.app" if sys.platform == "darwin" else "dist/FFmpegTools")
suffix = ".exe" if sys.platform == "win32" else ""
if not root.is_dir():
    raise SystemExit(f"Missing application: {root}")

tools = {}
for name in ("ffmpeg", "ffprobe"):
    matches = {p.resolve() for p in root.rglob(name + suffix) if p.is_file()}
    expected = 1 if os.environ["FFMPEG_EDITION"] == "Bundled" else 0
    if len(matches) != expected:
        raise SystemExit(f"Expected {expected} copies of {name}, found {matches}")
    if matches:
        tools[name] = matches.pop()

if tools:
    with TemporaryDirectory() as temp:
        video = Path(temp) / "sample.mp4"
        subprocess.run(
            [
                tools["ffmpeg"],
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=s=64x48:d=1",
                "-c:v",
                "mpeg4",
                video,
            ],
            check=True,
            timeout=30,
        )
        data = subprocess.check_output(
            [
                tools["ffprobe"],
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                video,
            ],
            timeout=30,
        )
        info = json.loads(data)
        stream = info["streams"][0]
        if (stream["width"], stream["height"]) != (64, 48) or float(
            info["format"]["duration"]
        ) != 1:
            raise SystemExit("Invalid media metadata")
        print("Bundled FFmpeg and ffprobe passed the media test")
