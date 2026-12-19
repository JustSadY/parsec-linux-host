"""Check the same unit, local pairing socket, Moonlight discovery and UI port."""
import http.client
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys
import xml.etree.ElementTree as ET


def check():
    uid = os.getuid()
    if not uid:
        return False
    cgroup = Path("/sys/fs/cgroup/system.slice/parsec-host.service/cgroup.procs")
    pids = cgroup.read_text().split()
    for sub in cgroup.parent.glob("*/cgroup.procs"):
        pids.extend(sub.read_text().split())
    executables = {}
    for pid in pids:
        try:
            executables[int(pid)] = os.readlink(f"/proc/{pid}/exe")
        except OSError:
            pass
    lib = "/usr/lib/parsec-sunshine/"
    if lib+"lowlatd" not in executables.values():
        return False
    path = f"/run/user/{uid}/parsec-moonlight.sock"
    st = os.lstat(path)
    if st.st_uid != uid or not stat.S_ISSOCK(st.st_mode) or stat.S_IMODE(st.st_mode) != 0o600:
        return False
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as local:
        local.settimeout(2)
        local.connect(path)
        import struct
        pid, peer, _ = struct.unpack("3i", local.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if peer != uid or executables.get(pid) != lib+"sunshine":
            return False
        local.sendall(b"S")
        state = json.loads(local.recv(512))
        if not all(type(state.get(k)) is int for k in ("paired", "waiting")):
            return False
    conf = (Path.home()/".config/sunshine/sunshine.conf").read_text()
    match = re.search(r"^\s*port\s*=\s*(\d+)", conf, re.M)
    port = int(match[1]) if match else 47989
    with socket.socket() as test:
        test.settimeout(1)
        if test.connect_ex(("127.0.0.1", port+1)) == 0:
            return False
    for num in (port-5, port+21):
        with socket.create_connection(("127.0.0.1", num), timeout=1):
            pass
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        conn.request("GET", "/serverinfo")
        response = conn.getresponse()
        root = ET.fromstring(response.read(65536))
        return response.status == 200 and root.attrib.get("status_code") == "200" and bool(int(root.findtext("ServerCodecModeSupport","0")) & 1)
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        sys.exit(0 if check() else 1)
    except (ValueError, OSError, ET.ParseError, http.client.HTTPException):
        sys.exit(1)
