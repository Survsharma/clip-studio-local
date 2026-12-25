"""Create a one-minute synthetic recording entirely on the local computer."""
import subprocess

from engine import ffmpeg


def make_demo(src):
    """Present a single visible and audible cue at second 40."""
    subprocess.run([
        ffmpeg(), "-loglevel", "error", "-f", "lavfi", "-i",
        "color=0x142538:s=320x180:r=10:d=60,"
        "drawbox=x=120:y=50:w=80:h=80:color=0x50ecc4:t=fill:enable='between(t,40,40.9)'",
        "-f", "lavfi", "-i",
        "sine=frequency=440:duration=1,volume=0.25,adelay=40000:all=1,apad=whole_dur=60",
        "-c:v", "libx264", "-c:a", "aac", str(src)
    ], check=True)
