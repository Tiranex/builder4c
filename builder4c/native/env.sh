#!/usr/bin/env bash
# Imprime los export para usar las dependencias de build_deps.sh:
#   source <(./native/env.sh)
PMT_HOME="${PMT_HOME:-$HOME/pmt}"
DEPS="$PMT_HOME/deps"
cat <<EOF
export PMT_HOME="$PMT_HOME"
export PATH="$DEPS/bin:\$PATH"
export CMAKE_PREFIX_PATH="$DEPS\${CMAKE_PREFIX_PATH:+:\$CMAKE_PREFIX_PATH}"
export PKG_CONFIG_PATH="$DEPS/lib/pkgconfig\${PKG_CONFIG_PATH:+:\$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$DEPS/lib\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export PMT_CMOCKA_PRELOAD="$DEPS/lib/libcmocka_filter.so"
# sin core dumps (apport/systemd-coredump retrasan ~1 s cada crash y los
# EXC acaban como TIME): ver docker/nodump.c
export LD_PRELOAD="$DEPS/lib/libpmt_nodump.so\${LD_PRELOAD:+ \$LD_PRELOAD}"
EOF
