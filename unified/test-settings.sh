#!/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .cache
python3 -IB tests/sun_settings.py
cc -std=c11 -O2 -Wall -Wextra -Iruntime -ffunction-sections -Wl,--gc-sections \
  -DSUN_SETTINGS_SCRIPT="\"$PWD/unified/sun_settings.py\"" tests/sun_bridge.c \
  runtime/sun_settings.c runtime/common.c -ljansson -o .cache/test-sun-bridge
# The adapter requires a desktop user, including in the root CI container.
if (( EUID == 0 )); then
    runuser -u nobody -- .cache/test-sun-bridge "$@"
else
    .cache/test-sun-bridge "$@"
fi
