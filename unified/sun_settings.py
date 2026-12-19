"""Native Parsec settings adapter for the pinned Sunshine config_tabs.json."""
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
import sys
import tempfile

SCHEMA = Path(__file__).with_name("config_tabs.json")
TABS = json.loads(SCHEMA.read_text(encoding="utf-8"))
GROUPS = {
    "general":"General", "input":"Input", "av":"Audio and video", "network":"Network",
    "files":"Files", "advanced":"Advanced", "nv":"NVIDIA NVENC", "vaapi":"VA-API",
    "vulkan":"Vulkan", "sw":"Software", "qsv":"Intel Quick Sync (Windows)",
    "amd":"AMD AMF (Windows)", "vt":"VideoToolbox (macOS)"
}
ENUMS = {
    "locale":"bg cs de en en_GB en_US es fr hu it ja ko pl pt pt_BR ru sv tr uk vi zh zh_TW",
    "min_log_level":"0 1 2 3 4 5 6", "gamepad":"auto generic x360 xone xseries ds4 ds5 switch",
    "address_family":"ipv4 both", "lan_encryption_mode":"0 1 2", "wan_encryption_mode":"0 1 2",
    "capture":"_ kms", "encoder":"_ nvenc vaapi vulkan software",
    "nvenc_preset":"1 2 3 4 5 6 7", "nvenc_twopass":"disabled quarter_res full_res",
    "sw_preset":"ultrafast superfast veryfast faster fast medium slow slower veryslow",
    "sw_tune":"film animation grain stillimage fastdecode zerolatency",
    "vaapi_rc":"auto avbr vbr cbr cqp icq qvbr", "vaapi_quality":"auto speed balanced quality",
    "vk_tune":"0 1 2 3", "vk_rc_mode":"0 1 2 4", "vk_quality":"speed balanced quality",
}
CAPTIONS = {
    "locale":"Bulgarian|Czech|German|English|English (UK)|English (US)|Spanish|French|Hungarian|Italian|Japanese|Korean|Polish|Portuguese|Portuguese (Brazil)|Russian|Swedish|Turkish|Ukrainian|Vietnamese|Chinese|Chinese (Traditional)",
    "min_log_level":"Verbose|Debug|Info|Warning|Error|Fatal|None",
    "gamepad":"Automatic|Generic|Xbox 360|Xbox One|Xbox Series|DualShock 4|DualSense|Nintendo Switch",
    "address_family":"IPv4|IPv4 and IPv6", "lan_encryption_mode":"Off|When supported|Required",
    "wan_encryption_mode":"Off|When supported|Required", "capture":"Automatic (KMS)|KMS",
    "encoder":"Automatic (NVENC)|NVIDIA NVENC|VA-API|Vulkan|Software (CPU)",
    "nvenc_preset":"P1 - Fastest|P2|P3|P4 - Balanced|P5|P6|P7 - Highest quality",
    "nvenc_twopass":"Disabled|Quarter resolution|Full resolution",
    "vk_tune":"Default|High quality|Low latency|Ultra low latency",
    "vk_rc_mode":"Automatic|CQP|CBR|VBR"
}
RANGES = {"port":(1029,65514), "back_button_timeout":(-1,2147483647),
          "ping_timeout":(-1,2147483647), "packetsize":(0,65535), "fec_percentage":(0,100),
          "qp":(0,51), "min_threads":(1,64), "max_bitrate":(0,1000000),
          "minimum_fps_target":(0,1000), "nvenc_vbv_increase":(0,400)}
LABELS = {
    "sunshine_name":"Moonlight host name","min_log_level":"Log level","locale":"Sunshine language",
    "global_prep_cmd":"Startup and exit commands","gamepad":"Emulated controller","keybindings":"Key mappings",
    "key_rightalt_to_key_win":"Right Alt as Windows key", "ds4_back_as_touchpad_click":"DS4 Back as touchpad click",
    "motion_as_ds4":"Motion as DS4", "touchpad_as_ds4":"Touchpad as DS4", "native_pen_touch":"Native pen and touch",
    "back_button_timeout":"Back button timeout (ms)", "audio_sink":"Audio device","output_name":"Display override",
    "adapter_name":"Render device", "max_bitrate":"Maximum bitrate (Kbps)", "max_stream_resolution":"Resolution limit",
    "minimum_fps_target":"Minimum FPS target","upnp":"UPnP","port":"Moonlight base port",
    "bind_address":"Listen address","external_ip":"External IP","packetsize":"Packet size (bytes)",
    "lan_encryption_mode":"LAN encryption","wan_encryption_mode":"WAN encryption","ping_timeout":"Ping timeout (ms)",
    "dscp_tagging":"DSCP tagging","file_apps":"Applications file","file_state":"Pairing state file",
    "pkey":"Private key path","cert":"Certificate path", "log_path":"Log file",
    "fec_percentage":"FEC percentage","qp":"Quantization parameter","min_threads":"Minimum CPU threads",
    "kms_vblank_capture":"KMS vblank capture","capture":"Screen capture","encoder":"Video encoder",
    "nvenc_preset":"Performance preset","nvenc_twopass":"Two-pass mode","nvenc_spatial_aq":"Spatial AQ",
    "nvenc_vbv_increase":"VBV buffer increase","nvenc_h264_cavlc":"H.264 CAVLC",
    "vaapi_blbrc":"Block-level rate control","vaapi_rc":"Rate control","vaapi_quality":"VA-API quality",
    "vaapi_strict_rc_buffer":"Strict rate control buffer","vk_rc_mode":"Vulkan rate control",
    "vk_quality":"Vulkan quality","vk_tune":"Vulkan tuning","sw_tune":"Software tuning","sw_preset":"Software preset"
}
HINTS = {
    "sunshine_name":"Name shown in Moonlight. Empty uses this computer's name.",
    "locale":"Sunshine messages. Parsec keeps its own interface language.",
    "global_prep_cmd":'JSON list of do and undo commands. Runs as your desktop user.',
    "keybindings":"Source and destination pairs, e.g. [0x10,0xA0].",
    "audio_sink":"PulseAudio or PipeWire sink. Leave empty for the default.",
    "output_name":"Example DP-3. Empty follows the Parsec display.",
    "adapter_name":"Example /dev/dri/renderD128. Empty selects automatically.",
    "max_bitrate":"Shared ceiling in Kbps. Zero uses the Parsec bandwidth limit.",
    "max_stream_resolution":"Both clients. Example 1920x1080. Empty uses native size.",
    "minimum_fps_target":"Refresh floor for a static desktop. Zero uses Sunshine defaults.",
    "port":"Default 47989. Also shifts the HTTPS and RTSP ports.",
    "bind_address":"Local IP. Empty listens on all configured interfaces.",
    "upnp":"Allow automatic router port mappings for Moonlight.",
    "packetsize":"Zero uses the size requested by the client.",
    "file_state":"Changing this location can hide previous pairings.",
    "pkey":"File path only. Key contents are never loaded here.",
    "capture":"The shared worker uses Linux KMS.",
    "encoder":"Both clients use H.264 SDR. Hardware support is required.",
    "nvenc_vbv_increase":"Extra buffer in percent. Range 0 to 400.",
    "nvenc_preset":"Higher presets favor compression over latency.",
    "nvenc_twopass":"Extra analysis before encoding. Higher modes use more GPU time.",
    "fec_percentage":"Extra packets for loss recovery. Range 0 to 100.",
    "qp":"Used by encoders in constant quality mode.",
}
LABELS.update({
    "virtualhid_randomize_mac":"Random controller address", "back_button_timeout":"Back button delay (ms)",
    "high_resolution_scrolling":"Precision scrolling", "stream_audio":"Stream audio",
    "nvenc_preset":"NVENC preset", "nvenc_spatial_aq":"Spatial adaptive quantization",
    "nvenc_h264_cavlc":"H.264 entropy coding", "sw_preset":"CPU preset",
})
HINTS.update({
    "min_log_level":"Record events at this severity or higher.",
    "controller":"Allow remote gamepads to control this computer.",
    "gamepad":"Controller type presented to games.",
    "motion_as_ds4":"Use a DualShock 4 for controllers with motion sensors.",
    "touchpad_as_ds4":"Use a DualShock 4 when a touchpad is available.",
    "ds4_back_as_touchpad_click":"Map Back to a DualShock touchpad click.",
    "virtualhid_randomize_mac":"Give each virtual controller a unique address.",
    "back_button_timeout":"Hold Back to press Home. Use -1 to disable.",
    "keyboard":"Accept keyboard input from Moonlight.",
    "key_rightalt_to_key_win":"Use Right Alt as the Windows key.",
    "mouse":"Accept mouse input from Moonlight.",
    "high_resolution_scrolling":"Keep the finer steps from precision scroll wheels.",
    "native_pen_touch":"Send pen and touch input to supported applications.",
    "stream_audio":"Send desktop sound to Moonlight.",
    "address_family":"Choose the IP versions used by Moonlight.",
    "external_ip":"Public address sent to clients. Leave empty for automatic detection.",
    "lan_encryption_mode":"Encryption for local network connections.",
    "wan_encryption_mode":"Encryption for connections over the internet.",
    "ping_timeout":"Time to wait for the client before disconnecting.",
    "dscp_tagging":"Mark streaming packets for network prioritization.",
    "file_apps":"Path to the JSON list of Moonlight applications.",
    "log_path":"Destination for Sunshine log messages.",
    "cert":"Path to the server certificate.",
    "min_threads":"Minimum number of CPU threads for software encoding.",
    "kms_vblank_capture":"Synchronize screen capture with display refresh.",
    "nvenc_spatial_aq":"Allocate more bits to visually sensitive regions.",
    "nvenc_h264_cavlc":"Use CAVLC instead of CABAC for H.264.",
    "vaapi_blbrc":"Control how bits are allocated inside each frame.",
    "vaapi_quality":"Balance encoding speed with picture quality.",
    "vaapi_rc":"Select how VA-API controls the bitrate.",
    "vaapi_strict_rc_buffer":"Limit the rate control buffer size.",
    "vk_tune":"Prioritize image quality or lower latency.",
    "vk_rc_mode":"Select how Vulkan controls the bitrate.",
    "vk_quality":"Balance GPU load with picture quality.",
    "sw_preset":"Faster presets use less CPU at the same resolution.",
    "sw_tune":"Optimize compression for your content.",
})
LOCKED = {}
for reason, names in [
    ("Windows only", "virtual_sink install_steam_audio_drivers external_audio fp16_sdr_gamma_encoded nvenc_realtime_hags nvenc_split_encode nvenc_latency_over_power nvenc_opengl_vulkan_on_dxgi key_repeat_delay key_repeat_frequency always_send_scancodes"),
    ("Driver selected by Linux", "gamepad_driver"),
    ("Web panel disabled", "origin_web_ui_allowed csrf_allowed_origins credentials_file"),
    ("Tray disabled in this build", "system_tray notify_pre_releases"),
    ("Shared stream uses H.264 SDR", "hevc_mode av1_mode mpeg2_mode h263p_mode")
]:
    LOCKED.update(dict.fromkeys(names.split(), reason))


def stringify(value):
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",",":"))


def fields():
    for group in GROUPS:
        options = next(t["options"] for t in TABS if t["id"] == group)
        for key, default in options.items():
            reason = LOCKED.get(key, "")
            if group in ("qsv","amd","vt") or key.startswith("dd_"):
                reason = "macOS only" if group == "vt" else "Windows only"
            choices = ENUMS.get(key, "disabled enabled" if default in ("disabled","enabled") else "")
            values = [s if s != "_" else "" for s in choices.split()]
            labels = CAPTIONS[key].split("|") if key in CAPTIONS else [s.replace("_"," ").capitalize() for s in values]
            hint = HINTS.get(key, key)
            if key in RANGES and key not in HINTS:
                lo, hi = RANGES[key]
                hint = f"{key}  /  {lo} to {hi}"
            yield key, dict(group=list(GROUPS).index(group)+1, key=key, title=LABELS.get(key,key.replace("_"," ").capitalize()),
                            hint=reason or hint, default=stringify(default), locked=bool(reason), choices=values, labels=labels)


FIELDS = dict(fields())


def parse(text):
    # Keep the original slices, including comments, unknown options and CRLF.
    entries = {}
    expr = re.compile(r"^[ \t]*([a-zA-Z0-9_]+)[ \t]*=[ \t]*", re.M)
    pos = 0
    while (match := expr.search(text, pos)):
        key = match.group(1)
        start = match.end()
        end = text.find("\n", start)
        if end < 0:
            end = len(text)
        if text[start:start+1] == "[":
            depth = 0
            for i in range(start, len(text)):
                depth += (text[i] == "[") - (text[i] == "]")
                if not depth:
                    end = i+1
                    break
            if depth:
                raise ValueError("Unclosed list in " + key)
        else:
            end = start + len(text[start:end].split("#",1)[0].rstrip())
        if key in FIELDS:
            if key in entries:
                raise ValueError("Duplicate setting in sunshine.conf / " + key)
            entries[key] = (match.start(),start,end)
        pos = max(end,match.end())
    return entries


def validate(key, value):
    field = FIELDS[key]
    if field["locked"] or not isinstance(value,str) or len(value.encode()) > 4095:
        raise ValueError("Unsupported value")
    if any(c in value for c in "\0\r\n#") or value != value.strip():
        raise ValueError("Use a single line without # or surrounding spaces")
    if field["choices"] and value not in field["choices"]:
        raise ValueError("Choose a listed value")
    if key in RANGES:
        lo, hi = RANGES[key]
        pattern = r"\d+(?:\.\d+)?" if key == "minimum_fps_target" else r"-?\d{1,10}"
        if not re.fullmatch(pattern,value) or not lo <= float(value) <= hi:
            raise ValueError(f"Expected {lo} to {hi}")
    if key in ("bind_address","external_ip") and value:
        ipaddress.ip_address(value)
    if key == "max_stream_resolution" and value:
        if not re.fullmatch(r"\d{1,5}x\d{1,5}",value) or not all(2<=int(x)<=16384 for x in value.split("x")):
            raise ValueError("Expected width x height, e.g. 1920x1080")
    if key == "output_name" and value and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",value):
        raise ValueError("Expected a KMS connector, e.g. DP-3")
    if key == "adapter_name" and value and not re.fullmatch(r"/dev/dri/renderD(?:12[89]|1[3-9]\d|2[0-4]\d|25[0-5])",value):
        raise ValueError("Expected /dev/dri/renderD128 or another render node")
    if key == "keybindings":
        if not value.startswith("[") or not value.endswith("]"):
            raise ValueError("Expected a list of key pairs")
        parts = [s.strip() for s in value[1:-1].split(",")] if value[1:-1].strip() else []
        if len(parts)%2 or any(not re.fullmatch(r"0[xX][0-9a-fA-F]{1,4}|\d{1,5}",s) or int(s,0)>65535 for s in parts):
            raise ValueError("Invalid key pair")
    elif key == "global_prep_cmd":
        commands=json.loads(value)
        if not isinstance(commands,list) or any(not isinstance(item,dict) or
                set(item)-{"do","undo","elevated"} or item.get("elevated",False) is not False or
                not all(isinstance(item.get(k,""),str) for k in ("do","undo")) for item in commands):
            raise ValueError("Expected a JSON list of do and undo commands")
        value=stringify(commands)
        depth=0
        for i,c in enumerate(value):
            depth += (c=="[")-(c=="]")
            if depth==0 and i+1<len(value):
                raise ValueError("Unbalanced brackets in command")
        if depth:
            raise ValueError("Unbalanced brackets in command")
    elif value.startswith("["):
        raise ValueError("Unexpected list")
    return value


def render(text, changes):
    entries = parse(text)
    edits=[]
    additions=[]
    for key, value in changes.items():
        if key not in FIELDS:
            raise ValueError("Unknown setting")
        try:
            value=validate(key,value)
        except (ValueError,TypeError,RecursionError) as exc:
            raise ValueError(f"{key} / {exc}") from None
        reset = value == FIELDS[key]["default"]
        if key in entries:
            line,start,end=entries[key]
            edits.append((line if reset else start,end,"" if reset else value))
        elif not reset:
            additions.append(f"{key} = {value}")
    for a,b,replacement in sorted(edits,reverse=True):
        text=text[:a]+replacement+text[b:]
    if additions:
        newline="\r\n" if "\r\n" in text else "\n"
        if text and not text.endswith("\n"):
            text += newline
        text += newline.join(additions)+newline
    parse(text)
    return text


def read_file(path):
    if not path.exists() and not path.is_symlink():
        return b""
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size>1048576:
        raise ValueError("Expected a regular configuration file owned by this user")
    return path.read_bytes()


def write_file(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".sunshine-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def snapshot(raw):
    text=raw.decode()
    entries=parse(text)
    rows=[]
    for key,field in FIELDS.items():
        value=field["default"]
        if key in entries:
            _,start,end=entries[key]
            value=text[start:end].strip()
            if key=="global_prep_cmd":
                try:
                    value=stringify(json.loads(value))
                except ValueError:
                    pass
            elif key=="keybindings":
                value="".join(value.split())
        row=dict(field,value=value)
        if len(value.encode())>4095 or "\n" in value:
            row.update(locked=True,hint="Edit this long value in sunshine.conf",value="Custom value")
        if row["choices"] and value not in row["choices"] and not row["locked"]:
            row["choices"] = row["choices"]+[value]
            row["labels"] = row["labels"]+["Current custom value"]
        rows.append(row)
    return dict(revision=hashlib.sha256(raw).hexdigest(),groups=list(GROUPS.values()),rows=rows)


def reload_transport():
    try:
        uid=os.getuid()
        with socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET) as s:
            s.settimeout(2)
            s.connect(f"/run/user/{uid}/parsec-moonlight.sock")
            _,peer,_=struct.unpack("3i",s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            if peer!=uid:
                raise OSError()
            s.sendall(b"R")
            reply=s.recv(32)
            if reply==b"BUSY":
                return "Saved. End Moonlight sessions or pending pairing and apply again."
            if reply==b"RELOAD":
                return "Saved. Moonlight is restarting. Video changes start with the next stream."
    except OSError:
        pass
    return "Saved. Restart hosting to apply."


def editable(data):
    # Keep the complete pinned schema for compatibility with older launchers.
    rows=[row for row in data["rows"] if not row["locked"]]
    visible=sorted({row["group"] for row in rows})
    data["groups"]=[data["groups"][i-1] for i in visible]
    for row in rows:
        row["group"]=visible.index(row["group"])+1
    data["rows"]=rows
    return data


def process(directory, request):
    path=directory/"sunshine.conf"
    backup=directory/"sunshine.conf.before-parsec"
    action=request.get("action","load")
    if action not in ("load","save","apply","restore"):
        raise ValueError("Unknown request")
    validation=""
    with directory_fd(directory) as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        raw=read_file(path)
        message="Settings loaded."
        if action!="load":
            if request.get("revision") != hashlib.sha256(raw).hexdigest():
                raise ValueError("Settings changed outside Parsec. Reopen Parsec to refresh.")
            if action=="restore":
                if not backup.exists():
                    raise ValueError("No settings backup available")
                data=read_file(backup)
                snapshot(data)
            else:
                changes=request["changes"]
                if request.get("editable") and action=="save":
                    accepted={}
                    for key,value in changes.items():
                        try:
                            accepted[key]=validate(key,value)
                        except (ValueError,TypeError,RecursionError):
                            field=FIELDS[key]
                            reason=field["hint"]
                            if key in RANGES:
                                lo,hi=RANGES[key]
                                reason=f"Enter a number from {lo} to {hi}."
                            validation=validation or (field["title"]+" / "+reason)
                    changes=accepted
                data=render(raw.decode(),changes).encode()
            if raw!=data:
                write_file(backup,raw)
                write_file(path,data)
            raw=data
            message="Previous settings restored. Apply when ready." if action=="restore" else "Saved. Apply when ready."
        result=snapshot(raw)
    if action=="apply":
        message=reload_transport()
    result.update(message=message,backup=backup.is_file(),validation=validation)
    return editable(result) if request.get("editable") else result


class directory_fd:
    def __init__(self, directory):
        self.directory=directory

    def __enter__(self):
        self.fd=os.open(self.directory,os.O_DIRECTORY|os.O_RDONLY)
        return self.fd

    def __exit__(self,*args):
        os.close(self.fd)


if __name__=="__main__":
    try:
        if not os.getuid() or os.geteuid()!=os.getuid():
            raise ValueError("Use the desktop account")
        print(json.dumps(process(Path.home()/".config/sunshine",json.load(sys.stdin))))
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        print(json.dumps(dict(error=str(exc)[:200])))
