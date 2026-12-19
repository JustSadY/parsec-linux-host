#!/usr/bin/bash
# Upgrade an existing shared Sunshine installation. Package-owned binaries,
# systemd configuration, pairing state and user settings stay in place.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 022
base=/usr/lib/parsec-sunshine
prev=$base/before-settings
unit=parsec-host.service
fail() { echo "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || fail 'Run through Polkit or sudo'
uid=$(jq -er '.uid|numbers' /etc/parsec-host/owner.json)
[[ $uid =~ ^[0-9]+$ && $uid -ge 1000 && ${PKEXEC_UID:-${SUDO_UID:-$uid}} == "$uid" ]] || fail 'Desktop owner mismatch'
account=$(getent passwd "$uid")
user=${account%%:*}
home=$(cut -d: -f6 <<<"$account")
owner() {
    runuser -u "$user" -- env -i HOME="$home" PATH=/usr/local/bin:/usr/bin:/bin \
      XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" "$@"
}
cmp -s "$base/unit.conf" "/etc/systemd/system/$unit.d/90-unified.conf" || fail 'Enable the shared Sunshine host first'
systemctl is-active --quiet "$unit"
owner systemctl --user is-active --quiet graphical-session.target
common=(sunshine parsec-linux-host vendor/appdata.json vendor/parsecd-150-105c.so probe.py)
extra=(sun_settings.py config_tabs.json check-options.py)
replace() {
    local dir=$1 name=$2 mode=644
    case $name in sunshine|parsec-linux-host|upgrade.sh) mode=755;; esac
    install -m "$mode" "$dir/$name" "$base/$name.next"
    mv -fT "$base/$name.next" "$base/$name"
}
ready() {
    for n in {1..35}; do
        if systemctl is-active --quiet "$unit" && owner python3 -IB "$base/check-ready.py"; then return 0; fi
        sleep 1
    done
    return 1
}
restore() {
    (cd "$prev" && sha256sum -c --quiet SHA256SUMS)
    for name in "${common[@]}"; do replace "$prev" "$name"; done
    for name in "${extra[@]}"; do
        if [[ -f $prev/$name ]]; then replace "$prev" "$name"
        elif [[ -f $base/$name ]]; then unlink "$base/$name"; fi
    done
    systemctl restart "$unit"
    ready || fail 'Previous program restored. Check the service status.'
    echo 'Previous Sunshine and Parsec UI restored.'
}
idle() {
    # The previous version has an on-demand KMS worker only while streaming.
    if ps -C sunshine -o uid= | grep -qE '^[[:space:]]*0$'; then fail 'Streaming in progress. Retry after disconnecting.'; fi
}
case ${1:-} in
  restore) idle; restore; exit 0;;
  install) ;;
  *) fail 'Specify install or restore.';;
esac
cd -- "$(dirname -- "$0")"
sha256sum -c --quiet SHA256SUMS
idle
owner python3 -ISB "$PWD/sun_settings.py" <<<'{}' | jq -e '(.rows|length)==103 and (.groups|length)==13' >/dev/null
owner "$PWD/parsec-linux-host" --help
if [[ ! -e $prev ]]; then
    snap=$(mktemp -d "$base/snapshot.XXXXXX")
    install -d -m755 "$snap/vendor"
    for name in "${common[@]}" "${extra[@]}"; do
        if [[ -f $base/$name ]]; then cp -p "$base/$name" "$snap/$name"; fi
    done
    (cd "$snap" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
    mv -T "$snap" "$prev"
fi
(cd "$prev" && sha256sum -c --quiet SHA256SUMS)
idle
trap 'status=$?; trap - EXIT; if ((status)); then restore; fi; exit "$status"' EXIT
for name in "${extra[@]}" "${common[@]}" upgrade.sh; do replace "$PWD" "$name"; done
systemctl restart "$unit"
ready || fail 'Host did not start'
owner python3 -IB "$base/check-options.py"
owner python3 -IB "$base/check-video.py"
sleep 1
output=$(jq -er '.output | strings' /etc/parsec-host/settings.json)
[[ $output != auto ]] || output=
systemd-run --pipe --wait --collect --quiet -p NoNewPrivileges=yes -p PrivateNetwork=yes \
    -p PrivateTmp=yes -p ProtectSystem=strict -p ProtectHome=read-only -p RuntimeMaxSec=20 \
    -p 'CapabilityBoundingSet=CAP_SYS_ADMIN CAP_DAC_READ_SEARCH CAP_DAC_OVERRIDE' \
    /usr/bin/python3 -I -S -B "$base/probe.py" "$base/sunshine" "${output##*:}" | \
    owner ffmpeg -nostdin -v error -xerror -f h264 -i pipe:0 -frames:v 6 -f null -
owner python3 -IB "$base/check-ready.py"
owner /usr/local/bin/parsec-linux-host --help
trap - EXIT
echo 'Native Sunshine settings installed and video verified.'
