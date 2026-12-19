"""Consume two simultaneous video-only seats. Never save or print desktop data."""
import hashlib
import socket
import struct
import subprocess
import time


def open_feed():
    conn = socket.socket(socket.AF_UNIX)
    conn.settimeout(15)
    conn.connect("/run/parsec-host/video.sock")
    return conn


def get_frame(stream):
    header = stream.read(16)
    if len(header) != 16:
        raise RuntimeError("Video feed closed before a frame arrived")
    magic, length, width, height, key = struct.unpack("<4sIHHI", header)
    if magic != b"LLV1" or not 0 < length <= 16777216 or not width or not height or key > 1:
        raise RuntimeError("Invalid video envelope")
    frame = stream.read(length)
    if len(frame) != length:
        raise RuntimeError("Truncated video frame")
    return width, height, key, frame


def main():
    with open_feed() as first, open_feed() as second:
        with first.makefile("rb") as a, second.makefile("rb") as b:
            seen = [set(), set()]
            until = time.monotonic() + 15
            a_key = None
            while time.monotonic() < until:
                for i, stream in enumerate((a, b)):
                    w, h, key, frame = get_frame(stream)
                    if key:
                        digest = hashlib.sha256(frame).digest()
                        seen[i].add(digest)
                        if digest in seen[1-i]:
                            print(f"Identical IDR on both video seats, {w}x{h}, {len(frame)} bytes")
                            return frame
                if not a_key or time.monotonic() - a_key > 1:
                    first.sendall(b"I")
                    a_key = time.monotonic()
            raise RuntimeError("No shared keyframe observed")


if __name__ == "__main__":
    image = main()
    subprocess.run(["/usr/bin/ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "h264",
                    "-i", "pipe:0", "-frames:v", "1", "-f", "null", "-"],
                   input=image, timeout=8, check=True)
    print("H.264 decode passed. No desktop media saved.")
