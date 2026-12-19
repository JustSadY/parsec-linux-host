"""Check live video options after applying, without exposing other settings."""
import os
from pathlib import Path
import runpy
import socket
import struct

helper=runpy.run_path(str(Path(__file__).with_name("sun_settings.py")))
uid=os.getuid()
with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as sock:
    sock.settimeout(2)
    sock.connect(f"/run/user/{uid}/parsec-moonlight.sock")
    if struct.unpack("3i",sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]!=uid:
        raise SystemExit("Unexpected transport owner")
    sock.sendall(b"V")
    msg=sock.recv(4096).decode().splitlines()
if not msg or msg[0]!="V1":
    raise SystemExit("No video options received")
active=dict(line.split("=",1) for line in msg[1:])
text=(Path.home()/".config/sunshine/sunshine.conf").read_text()
keys=set("""nvenc_preset nvenc_vbv_increase nvenc_twopass nvenc_spatial_aq
nvenc_h264_cavlc vaapi_blbrc vaapi_strict_rc_buffer kms_vblank_capture encoder
max_bitrate min_threads qp minimum_fps_target max_stream_resolution adapter_name
output_name sw_preset sw_tune vaapi_quality vaapi_rc vk_tune vk_rc_mode vk_quality""".split())
expected={}
for key,(_,a,b) in helper["parse"](text).items():
    if key not in keys:
        continue
    value=text[a:b].strip()
    if not value:
        continue
    try:
        helper["validate"](key,value)
    except ValueError:
        continue
    expected[key]=value
if not set(active)<=keys or any(active.get(key)!=value for key,value in expected.items()):
    raise SystemExit("Engine profile differs from saved settings. Apply the profile first.")
print(f"Engine profile matches {len(expected)} configured video options.")
