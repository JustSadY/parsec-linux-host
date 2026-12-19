#!/usr/bin/bash
# Build the two patched upstreams without altering the installed system.
set -euo pipefail
[[ $EUID != 0 ]] || { echo "Build as a normal user"; exit 1; }
project=$(cd "$(dirname "$0")/.." && pwd)
out=${UNIFIED_BUILD_DIR:-"$project/.cache/unified-sunshine"}
mkdir -p "$out"
out=$(cd "$out" && pwd)
make -C "$project" native test
cd "$out"
engine=1d2bb76d3cab31ab73dbd88ca07d2e071683a7bb
sun=0ed8e057611873a73e74a2e8653c4405a074b518
jobs=${JOBS:-6}
archive=lowlat-$engine.tar.gz
if [[ ! -f $archive ]]; then
    if [[ -f $project/$archive ]]; then
        cp "$project/$archive" "$archive"
    else
        curl -fL --retry 3 -o "$archive" "https://codeload.github.com/nomi-san/lowlat/tar.gz/$engine"
    fi
fi
echo "e30b4af9f4030b698bd814588fa5e8c3687b12efe823fb47f1ab78c1eb1bb55d  $archive" | sha256sum -c -
# A fresh source tree makes repeated builds independent of earlier patches.
src=$(mktemp -d "$out/lowlat.XXXXXX")
tar -xf "$archive" --strip-components=1 -C "$src"
for p in "$project"/patches/000[1-7]-*.patch; do
    patch --batch --fuzz=0 -d "$src" -Np1 -i "$p"
done
export CARGO_TARGET_DIR="$out/target"
(cd "$src" && cargo build --release --locked -p lowlatd --bin lowlatd)
if [[ ! -d sunshine/.git ]]; then
    git clone --depth 1 --branch v2026.1214.917 https://github.com/SunshineStream/Sunshine.git sunshine
fi
[[ $(git -C sunshine rev-parse HEAD) == "$sun" ]]
git -C sunshine submodule update --init --depth 1 third-party/lizardbyte-common
if ! git -C sunshine apply --reverse --check "$project/patches/sunshine-lowlat.patch" 2>/dev/null; then
    git -C sunshine apply "$project/patches/sunshine-lowlat.patch"
fi
cmp "$project/unified/config_tabs.json" sunshine/src_assets/common/assets/web/configs/config_tabs.json
cmake -S sunshine -B build-sun -G Ninja -DCMAKE_INSTALL_PREFIX=/usr \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE='-O2 -DNDEBUG' \
    -DSUNSHINE_ASSETS_DIR=share/sunshine -DSUNSHINE_LOWLAT=ON \
    -DBUILD_DOCS=OFF -DBUILD_TESTS=OFF -DSUNSHINE_ENABLE_TRAY=OFF \
    -DSUNSHINE_ENABLE_CUDA=ON -DCMAKE_CUDA_COMPILER=/opt/cuda/bin/nvcc -DSUNSHINE_ENABLE_KWIN=OFF \
    -DSUNSHINE_ENABLE_PORTAL=OFF -DSUNSHINE_ENABLE_DRM=ON \
    -DSUNSHINE_ENABLE_VAAPI=ON -DSUNSHINE_ENABLE_WAYLAND=ON \
    -DSUNSHINE_ENABLE_X11=ON -DSUNSHINE_ENABLE_VULKAN=ON -DSUNSHINE_SYSTEM_VULKAN_HEADERS=ON \
    -DGLAD_SKIP_PIP_INSTALL=ON -DPython_EXECUTABLE=/usr/bin/python3 \
    -DPYTHON_EXECUTABLE=/usr/bin/python3 -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build build-sun -j"$jobs" --target sunshine
mkdir -p stage/vendor
install -m755 target/release/lowlatd stage/lowlatd
install -m755 build-sun/sunshine stage/sunshine
install -m755 "$project"/.cache/runtime/parsec-linux-host "$project"/unified/{switch.sh,upgrade.sh,update-ui.sh} stage/
strip --strip-debug stage/sunshine stage/parsec-linux-host
install -m644 "$project"/.cache/native/{appdata.json,parsecd-150-105c.so} stage/vendor/
install -m644 "$project"/unified/{desktop.py,sun_settings.py,config_tabs.json,check-options.py,probe.py,check-video.py,check-ready.py,launcher,90-unified.conf.in} stage/
ffmpeg -y -loglevel error -f lavfi -i testsrc2=size=320x240:rate=30 -frames:v 1 \
    -c:v libx264 -tune zerolatency -pix_fmt yuv420p -f h264 fixture.h264
(cd "$src" && LL_TEST_FRAME="$out/fixture.h264" LL_TEST_PACKET="$out/frame.llv" \
    cargo test --locked -p lowlat-host --lib moonlight_and_parsec_receive_one_publication)
g++ -O2 -std=c++23 -Wall -Wextra -Werror -pthread -Isunshine/src \
    "$project/unified/check-feed.cpp" -o check-feed
./check-feed frame.llv > received.h264
cmp fixture.h264 received.h264
ffmpeg -v error -xerror -i received.h264 -f null -
(cd stage && sha256sum 90-unified.conf.in launcher sun_settings.py config_tabs.json check-options.py check-ready.py check-video.py probe.py desktop.py lowlatd sunshine parsec-linux-host vendor/{appdata.json,parsecd-150-105c.so} switch.sh upgrade.sh update-ui.sh > SHA256SUMS)
echo "Verified shared engine installer: $out/stage/switch.sh"
