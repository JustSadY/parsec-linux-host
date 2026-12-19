"""Local two-seat hardware smoke test. Run on an otherwise idle NVIDIA GPU."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import runpy
import subprocess
import time

feed = runpy.run_path(str(Path(__file__).with_name('check-video.py')))


def sessions():
    counts = subprocess.check_output(["nvidia-smi", "--query-gpu=encoder.stats.sessionCount",
                                      "--format=csv,noheader,nounits"], text=True, timeout=4)
    return sum(int(n) for n in counts.splitlines() if n.strip().isdigit())


def consume(sock):
    frames = set()
    keys = 0
    with sock.makefile("rb") as source:
        start = time.monotonic()
        sent = False
        while time.monotonic()-start < 3.5:
            w, h, key, payload = feed['get_frame'](source)
            keys += key
            frames.add(hashlib.sha256(payload).digest())
            if not sent and time.monotonic()-start > 1.8:
                sock.sendall(b"I")
                sent = True
    return frames, keys, (w, h)


def run():
    if sessions():
        raise SystemExit("Run on an idle GPU")
    with feed["open_feed"]() as a, feed["open_feed"]() as b, ThreadPoolExecutor(2) as workers:
        left, right = workers.submit(consume, a), workers.submit(consume, b)
        time.sleep(1)
        live = sessions()
        procs = subprocess.check_output(["ps", "-C", "sunshine", "-o", "pid=,uid=,ppid="], text=True)
        engines = [row.split()[0] for row in procs.splitlines() if row.split()[1]=="0"]
        if live != 1 or len(engines) != 1:
            raise RuntimeError(f"NVENC={live}, Sunshine workers={len(engines)}")
        print(f"NVENC sessions with two consumers: {live}. Sunshine capture PID {engines[0]}",flush=True)
        af, ak, shape = left.result()
        bf, bk, other = right.result()
        if len(af & bf)<5 or min(ak,bk)<2 or shape != other:
            raise RuntimeError("Missing shared frames or refresh")
        print(f"{len(af & bf)} matching encoded frames, {min(ak,bk)} keyframes, {shape[0]}x{shape[1]}")
    time.sleep(1)
    if sessions():
        raise RuntimeError("Encoder still busy after disconnect")
    print("Idle NVENC sessions after disconnect: 0")


if __name__ == "__main__":
    run()
