#!/usr/bin/env bash
# Dependencias del batch en un Linux sin Docker y sin sudo (Ubuntu 24.04 con
# build-essential, cmake, ninja, git, python3, pkg-config y libssl/zlib):
# compila cmocka 1.1.7 (la de Ubuntu 24.04), pcre2 10.42 y los shims
# libcmocka_filter.so y libpmt_nodump.so en $PMT_HOME/deps. Las fuentes se
# borran al terminar.
#
#   PMT_HOME=~/pmt ./native/build_deps.sh
#   source <(./native/env.sh)        # variables para batch/verify
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PMT_HOME="${PMT_HOME:-$HOME/pmt}"
DEPS="$PMT_HOME/deps"
SRC="$PMT_HOME/deps-src"
JOBS="${JOBS:-4}"
mkdir -p "$SRC" "$DEPS"
cd "$SRC"

curl -fsSLO https://cmocka.org/files/1.1/cmocka-1.1.7.tar.xz
tar xf cmocka-1.1.7.tar.xz
cmake -S cmocka-1.1.7 -B cmocka-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_INSTALL_LIBDIR=lib \
    -DWITH_EXAMPLES=OFF -DUNIT_TESTING=OFF >/dev/null
ninja -C cmocka-build -j "$JOBS" >/dev/null
cmake --install cmocka-build >/dev/null

curl -fsSLO https://github.com/PCRE2Project/pcre2/releases/download/pcre2-10.42/pcre2-10.42.tar.gz
tar xf pcre2-10.42.tar.gz
cmake -S pcre2-10.42 -B pcre2-build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_INSTALL_LIBDIR=lib \
    -DBUILD_SHARED_LIBS=ON -DPCRE2_BUILD_TESTS=OFF -DPCRE2_BUILD_PCRE2GREP=OFF >/dev/null
ninja -C pcre2-build -j "$JOBS" >/dev/null
cmake --install pcre2-build >/dev/null

gcc -shared -fPIC -O2 -I"$DEPS/include" -o "$DEPS/lib/libcmocka_filter.so" \
    "$HERE/docker/cmocka_filter.c" -L"$DEPS/lib" -Wl,-rpath,"$DEPS/lib" -lcmocka -ldl

gcc -shared -fPIC -O2 -o "$DEPS/lib/libpmt_nodump.so" "$HERE/docker/nodump.c"

cd /
rm -rf "$SRC"
echo "dependencias en $DEPS:"
ls "$DEPS/lib" | grep -E "cmocka|pcre2-8\.so|nodump"
