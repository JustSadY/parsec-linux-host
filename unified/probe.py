"""Check an on-demand Sunshine NVENC worker, without storing desktop data."""
import runpy
import socket
import subprocess
import sys
from pathlib import Path

get_frame = runpy.run_path(str(Path(__file__).with_name("check-video.py")))["get_frame"]
parent, child = socket.socketpair()
with parent, child:
    parent.settimeout(10)
    p = subprocess.Popen([sys.argv[1], "--shared-engine", sys.argv[2], "30", "100000"],
                         stdin=child, stdout=sys.stderr, cwd="/",
                         env={"PATH": "/usr/bin:/bin", "HOME": "/run/parsec-host"})
    child.close()
    try:
        with parent.makefile("rb") as f:
            width, height, key, data = get_frame(f)
            if not key:
                raise RuntimeError("Expected IDR")
            for i in range(5):
                w, h, _, part = get_frame(f)
                if (w, h) != (width, height):
                    raise RuntimeError("Unexpected mode change")
                data += part
            parent.sendall(b"I")
            for i in range(45):
                if get_frame(f)[2]:
                    break
            else:
                raise RuntimeError("Refresh request failed")
            print(f"Sunshine KMS + H.264 {width}x{height} and IDR request passed", file=sys.stderr)
            sys.stdout.buffer.write(data)
    finally:
        parent.close()
        try:
            p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
