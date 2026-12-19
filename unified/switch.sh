#!/usr/bin/bash
# Upgrade the single-service lowlat installation in place. Keep both trees
# intact, including the original package binaries and user pairing database.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 022
base=/usr/lib/parsec-sunshine
old=/usr/lib/parsec-moonlight
unit=parsec-host.service
file=/etc/systemd/system/parsec-host.service.d/90-unified.conf
links=(/usr/local/bin/parsec-linux-host /usr/local/bin/parsecd)
fail() { echo "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || fail 'Run through Polkit or sudo.'
uid=$(jq -er '.uid|numbers' /etc/parsec-host/owner.json)
gid=$(jq -er '.gid|numbers' /etc/parsec-host/owner.json)
[[ $uid =~ ^[0-9]+$ && $uid -ge 1000 && $uid -lt 4294967295 ]] || fail 'Invalid owner'
[[ ${PKEXEC_UID:-${SUDO_UID:-$uid}} == "$uid" ]] || fail 'Unexpected desktop owner'
entry=$(getent passwd "$uid")
user=${entry%%:*}
home=$(cut -d: -f6 <<<"$entry")
[[ $gid == "$(id -g "$user")" && $gid -gt 0 && $home =~ ^/home/[a-zA-Z0-9_.-]+$ ]] || fail 'Owner mismatch'
as_owner() {
    runuser -u "$user" -- env -i HOME="$home" PATH=/usr/local/bin:/usr/bin:/bin XDG_RUNTIME_DIR="/run/user/$uid" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" "$@"
}
activate() {
    install -m644 "$1" "$file.new"
    mv -fT "$file.new" "$file"
    systemctl daemon-reload
    systemctl restart "$unit"
}
restore() {
    echo 'Restoring the previous single-service host'
    cmp -s "$base/previous.conf" "$old/unit.conf" || fail 'Previous installation changed'
    for link in "${links[@]}"; do
        if [[ -L $link && $(readlink "$link") == "$base/launcher" ]]; then unlink "$link"; fi
    done
    activate "$base/previous.conf"
    for n in {1..35}; do
        if systemctl is-active --quiet "$unit" && as_owner python3 -I -B "$old/check-ready.py"; then
            echo 'Previous host and management panel ready'
            return
        fi
        sleep 1
    done
    fail 'Old override restored, check service status'
}
case ${1:-} in
    restore)
        cmp -s "$file" "$base/unit.conf" || fail 'No matching Sunshine installation'
        restore
        exit 0 ;;
    install|enable) ;;
    *) fail 'Specify install, enable or restore.' ;;
esac
cmp -s "$file" "$old/unit.conf" || fail 'Expected the previous single-service installation'
systemctl is-active --quiet "$unit"
as_owner systemctl --user is-active --quiet graphical-session.target
for name in app-dev.lizardbyte.app.Sunshine.service parsec-host-session.service; do
    [[ $(as_owner systemctl --user is-enabled "$name") == masked ]] || fail "Expected masked $name"
done
for link in "${links[@]}"; do
    [[ ! -e $link && ! -L $link ]] || fail "Existing launcher $link"
done
if [[ $1 == install ]]; then
    cd -- "$(dirname -- "$0")"
    sha256sum -c SHA256SUMS
    [[ ! -e $base || -f $base/previous.conf ]] || fail 'Unexpected installation directory'
    install -d -m755 "$base" "$base/vendor" /usr/local/bin
    install -m644 "$file" "$base/previous.conf"
    install -m755 lowlatd sunshine parsec-linux-host switch.sh "$base/"
    install -m644 desktop.py sun_settings.py config_tabs.json check-options.py check-ready.py check-video.py probe.py "$base/"
    install -m644 vendor/{appdata.json,parsecd-150-105c.so} "$base/vendor/"
    ln -sfn /usr/lib/parsec-linux-host/vendor/parsecd "$base/vendor/parsecd"
    engine=/usr/lib/parsec-linux-host/lowlatd
    if grep -qF ":$engine.real" "$file"; then engine="$engine.real"; fi
    sed "s|@UID@|$uid|;s|@GID@|$gid|;s|@ENGINE@|$engine|" 90-unified.conf.in >"$base/unit.conf"
    sed "s|@UID@|$uid|g" launcher >"$base/launcher"
    chmod 755 "$base/launcher"
    install -d -m700 /var/lib/parsec-sunshine
    if [[ ! -e /var/lib/parsec-sunshine/settings.before.json ]]; then
        install -m600 /etc/parsec-host/settings.json /var/lib/parsec-sunshine/settings.before.json
    fi
fi
cd "$base"
cmp -s "$base/previous.conf" "$file" || fail 'Backup does not match'
# No network or credentials, only the KMS permissions already used by the
# service. Decode as the desktop user. No screen data written to disk.
output=$(jq -er '.output | strings' /etc/parsec-host/settings.json)
[[ $output != auto ]] || output=
systemd-run --pipe --wait --collect --quiet -p NoNewPrivileges=yes -p PrivateNetwork=yes \
    -p PrivateTmp=yes -p ProtectSystem=strict -p ProtectHome=yes -p RuntimeMaxSec=20 \
    -p 'CapabilityBoundingSet=CAP_SYS_ADMIN CAP_DAC_READ_SEARCH CAP_DAC_OVERRIDE' \
    /usr/bin/python3 -I -S -B "$base/probe.py" "$base/sunshine" "${output##*:}" | \
    as_owner ffmpeg -nostdin -v error -xerror -f h264 -i pipe:0 -frames:v 6 -f null -
as_owner env PARSEC_HOST_VENDOR_DIR="$base/vendor" "$base/parsec-linux-host" --help
trap 'status=$?; trap - EXIT; if ((status)); then restore; fi; exit "$status"' EXIT
activate "$base/unit.conf"
for attempt in {1..35}; do
    if [[ -S /run/parsec-host/video.sock && -S /run/parsec-host/session ]] &&
       systemctl is-active --quiet "$unit" && as_owner python3 -I -B "$base/check-ready.py"; then
        as_owner python3 -I -B "$base/check-video.py"
        sleep 2
        as_owner python3 -I -B "$base/check-ready.py"
        for link in "${links[@]}"; do ln -s "$base/launcher" "$link"; done
        as_owner /usr/local/bin/parsec-linux-host --help
        trap - EXIT
        echo 'Sunshine shared video and native pairing ready'
        exit 0
    fi
    sleep 1
done
systemctl show "$unit" -p ActiveState -p Result -p StatusText -p NRestarts
fail 'Sunshine host readiness check failed.'
