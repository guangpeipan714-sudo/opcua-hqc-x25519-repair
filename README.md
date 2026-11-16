# HQC-128 and X25519 for OPC UA SecureChannel

Research artifact for the Repair security policy. Repair integrates HQC-128 and X25519 into OPC UA SecureChannel establishment and token renewal on open62541 1.4.14. It uses the OPC UA RSA certificate infrastructure for peer authentication, and it binds derived keys to the channel, token, and handshake generation.

| Directory | Contents |
| --- | --- |
| [source](source/) | Frozen Repair library build inputs and upstream license notices |
| [benchmarks](benchmarks/) | Local four-policy performance harness and test certificate generator |
| [formal](formal/) | ProVerif 2.05 models, query runner and measured verification results |
| [figures](figures/) | Editable figures, plotted measurements and protocol diagram generator |

## Build Repair on Linux or WSL

Install a C compiler, CMake, Python 3, OpenSSL development headers and Git. The paper used GCC 15.2.0, OpenSSL 3.5.5 and liboqs 0.16 at commit `fd44469daeffe6b28f031f54f9bb66cbae69a572`. Build liboqs with HQC enabled.

```bash
git clone https://github.com/open-quantum-safe/liboqs.git deps/liboqs
git -C deps/liboqs checkout fd44469daeffe6b28f031f54f9bb66cbae69a572
cmake -S deps/liboqs -B build/liboqs \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DCMAKE_INSTALL_PREFIX="$PWD/build/oqs-install" -DBUILD_SHARED_LIBS=OFF
cmake --build build/liboqs --parallel 2
cmake --install build/liboqs
OQS_PREFIX="$PWD/build/oqs-install" bash scripts/build_open62541.sh
```

For an existing liboqs build, provide `OQS_INCLUDE_DIR` and `OQS_LIBRARY` to the same script. It builds the library into `build/open62541/` and installs it into `build/install/`. [source-files.json](source-files.json) records the SHA-256 of the distributed build inputs and the archived paper build's library hash.

See [benchmarks/README.md](benchmarks/README.md) for the loopback commands. Those runs generate fresh, mutually trusted test certificates. See [figures/README.md](figures/README.md) for figure inputs and commands.

## Formal verification

The measured runs recorded 12 safety-query passes, two renewal reachability passes and three inconclusive queries. Q07–Q09 reached the 5500 MiB working-set limit. Q16 and Q17 provide witnesses of successful renewal for the client and server in the model. See [formal/README.md](formal/README.md) for the model assumptions, exact inputs and reproduction steps.

## Upstream licenses

The open62541 files in `source/` retain their upstream notices. See [MPL 2.0](source/LICENSE) and [CC0](source/LICENSE-CC0).
