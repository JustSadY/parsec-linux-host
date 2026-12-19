"""Unprivileged main process of parsec-host.service, never a second unit."""
import os
import pwd
from pathlib import Path
import signal
import json
import subprocess
import sys
import time

LIB = "/usr/lib/parsec-sunshine"
VIDEO = Path("/run/parsec-host/video.sock")
PROGRAMS = {"session": [LIB + "/lowlatd", "session"],
            "moonlight": [LIB + "/sunshine"]}
KEYS = {"DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_SESSION_TYPE",
        "XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "LANG", "LC_ALL", "PULSE_SERVER"}
stopping = False


def stop(*_):
    global stopping
    stopping = True


def notify(message):
    print(message, flush=True)


def desktop():
    owner = pwd.getpwuid(os.getuid())
    runtime = f"/run/user/{owner.pw_uid}"
    if not Path(runtime, "bus").is_socket():
        return None
    env = {"HOME": owner.pw_dir, "USER": owner.pw_name, "LOGNAME": owner.pw_name,
           "PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": runtime,
           "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + runtime + "/bus"}
    try:
        def manager(*args):
            return subprocess.run(["/usr/bin/systemctl", "--user", *args], env=env, timeout=3,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        if manager("is-active", "--quiet", "graphical-session.target").returncode:
            return None
        result = manager("show-environment")
        if result.returncode:
            return None
        for line in result.stdout.splitlines():
            key, _, value = line.partition("=")
            if key in KEYS:
                env[key] = value
    except (OSError, subprocess.TimeoutExpired):
        return None
    return env if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY") else None


def terminate(children):
    for child in children.values():
        if child.poll() is None:
            child.terminate()
    for child in children.values():
        try:
            child.wait(timeout=4)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    children.clear()


def supervise():
    if os.getuid() < 1000 or os.geteuid() != os.getuid():
        raise SystemExit("Desktop worker must run as the registered user")
    owner = json.loads(Path("/etc/parsec-host/owner.json").read_text())
    if owner["uid"] != os.getuid() or owner["gid"] != os.getgid():
        raise SystemExit("Desktop owner changed. Regenerate the unified service override.")
    # The systemd control process returns. Its child remains in the same
    # cgroup for the lifetime of the main service, including on restart.
    if os.fork():
        return 0
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    children = {}
    current = last = None
    retry = {}
    try:
        while not stopping:
            ready = VIDEO.is_socket()
            env = desktop() if ready else None
            if env != current:
                terminate(children)
                retry.clear()
                current = env
            if env and not stopping:
                for name, cmd in PROGRAMS.items():
                    if name in children and children[name].poll() is not None:
                        code = children.pop(name).returncode
                        notify(f"{name} exited ({code}), retrying in 5s")
                        retry[name] = time.monotonic() + 5
                    if name not in children and time.monotonic() >= retry.get(name, 0):
                        try:
                            children[name] = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
                                                             cwd=env["HOME"])
                        except OSError as exc:
                            notify(f"{name} start failed ({exc.errno})")
                            retry[name] = time.monotonic() + 5
            if not ready:
                state = "Waiting for the video socket"
            elif not env:
                state = "Parsec ready, waiting for the graphical session"
            elif len(children) != len(PROGRAMS):
                state = "Desktop worker restarting"
            else:
                state = "Parsec + Moonlight | shared Sunshine KMS + NVENC"
            if last != state:
                notify(state)
                last = state
            time.sleep(2)
    finally:
        terminate(children)
    return 0


if __name__ == "__main__":
    sys.exit(supervise())
