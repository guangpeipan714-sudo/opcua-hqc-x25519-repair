#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
if [[ "$(uname -s)" != Linux ]]; then
    printf '%s\n' 'Use Linux or WSL for the persistent replay implementation.' >&2
    exit 1
fi

if [[ -n "${OQS_PREFIX:-}" ]]; then
    OQS_INCLUDE_DIR=${OQS_INCLUDE_DIR:-"$OQS_PREFIX/include"}
    if [[ -z "${OQS_LIBRARY:-}" ]]; then
        for libdir in lib lib64; do
            if [[ -f "$OQS_PREFIX/$libdir/liboqs.a" ]]; then
                OQS_LIBRARY="$OQS_PREFIX/$libdir/liboqs.a"
                break
            fi
        done
    fi
fi
: "${OQS_INCLUDE_DIR:?Set OQS_PREFIX or OQS_INCLUDE_DIR and OQS_LIBRARY}"
: "${OQS_LIBRARY:?Set OQS_LIBRARY to the static liboqs archive}"
if [[ ! -f "$OQS_INCLUDE_DIR/oqs/oqs.h" || ! -f "$OQS_LIBRARY" ]]; then
    printf '%s\n' 'liboqs headers or static library are missing.' >&2
    exit 1
fi

cmake -S "$repo/source" -B "$repo/build/open62541" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$repo/build/install" \
    -DOPEN62541_VERSION=v1.4.14 \
    -DBUILD_SHARED_LIBS=ON \
    -DUA_ENABLE_ENCRYPTION=OPENSSL \
    -DUA_ENABLE_HYBRID_SECURITYPOLICY=ON \
    -DUA_NAMESPACE_ZERO=REDUCED \
    -DUA_MULTITHREADING=100 \
    -DUA_LOGLEVEL=100 \
    -DUA_BUILD_EXAMPLES=OFF \
    -DUA_BUILD_UNIT_TESTS=OFF \
    -DOQS_INCLUDE_DIR="$OQS_INCLUDE_DIR" \
    -DOQS_LIBRARY="$OQS_LIBRARY" \
    '-DCMAKE_C_FLAGS=-DUA_HYBRID_REPLAY_PERSISTENCE=1 -DUA_HYBRID_REPLAY_DIAGNOSTICS=1'
cmake --build "$repo/build/open62541" --parallel "${BUILD_JOBS:-2}"
cmake --install "$repo/build/open62541"
