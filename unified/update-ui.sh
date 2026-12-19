#!/usr/bin/bash
# Replace only the native client components. Leave all running processes alone.
set -euo pipefail
export PATH=/usr/bin:/bin
umask 022
base=/usr/lib/parsec-sunshine
prev=$base/before-autosave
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
cmp -s "$base/unit.conf" /etc/systemd/system/parsec-host.service.d/90-unified.conf || fail 'Enable the shared Sunshine host first'
[[ -f $base/config_tabs.json && -f $base/sun_settings.py ]] || fail 'This update needs the Sunshine settings build.'
files=(sun_settings.py vendor/parsecd-150-105c.so vendor/appdata.json parsec-linux-host)
replace() {
    local dir=$1 name=$2 mode=644
    case $name in parsec-linux-host|update-ui.sh) mode=755;; esac
    install -m "$mode" "$dir/$name" "$base/$name.next"
    mv -fT "$base/$name.next" "$base/$name"
}
verify_backup() {
    (cd "$prev" && sha256sum -c --quiet SHA256SUMS)
}
restore() {
    verify_backup
    for name in "${files[@]}"; do replace "$prev" "$name"; done
    (cd "$base" && sha256sum -c --quiet "$prev/SHA256SUMS")
    echo 'Previous native UI restored. Reopen Parsec.'
}
case ${1:-} in
    restore) restore; exit 0;;
    install) ;;
    *) fail 'Specify install or restore.';;
esac
cd -- "$(dirname -- "$0")"
sha256sum -c --quiet SHA256SUMS
cmp config_tabs.json "$base/config_tabs.json"
cmp sunshine "$base/sunshine"
if [[ ! -e $prev ]]; then
    snap=$(mktemp -d "$base/snapshot.XXXXXX")
    install -d -m755 "$snap/vendor"
    for name in "${files[@]}"; do cp -p "$base/$name" "$snap/$name"; done
    (cd "$snap" && sha256sum "${files[@]}" > SHA256SUMS)
    mv -T "$snap" "$prev"
fi
verify_backup
trap 'status=$?; trap - EXIT; if ((status)); then restore; fi; exit "$status"' EXIT
for name in "${files[@]}" update-ui.sh; do
    replace "$PWD" "$name"
    cmp "$name" "$base/$name"
done
owner /usr/local/bin/parsec-linux-host --help
owner python3 -ISB "$base/sun_settings.py" <<<'{"editable":true}' |
    jq -e '(.rows|length)>0 and (.groups|length)==10 and all(.rows[]; .locked==false)' >/dev/null
trap - EXIT
echo 'Autosave installed and backup verified. Reopen Parsec. No service was restarted.'
