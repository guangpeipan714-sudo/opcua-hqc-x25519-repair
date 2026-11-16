# Loopback performance benchmarks

The ordinary client and server measurements are based on the frozen four-policy harness. The server binds to `127.0.0.1:4870` and trusts the generated client certificate. The client trusts the generated server certificate. All four measured endpoints use `SignAndEncrypt`.

Build the matching Repair open62541 library first using the repository instructions. On Linux from the repository root, configure and build the benchmarks with:

```sh
cmake -S benchmarks -B build/benchmarks -DCMAKE_BUILD_TYPE=Release
cmake --build build/benchmarks --parallel 2
python3 benchmarks/generate_test_certs.py build/benchmarks/certs
```

For a custom layout, set `OPEN62541_HYBRID_INSTALL`, `OPEN62541_SOURCE`, and `OPEN62541_BINARY` as CMake cache paths. The binary tree supplies generated internal headers for the renewal and stability clients. Set `BENCHMARK_CERT_DIR` if the generated certificate directory differs from `build/benchmarks/certs`. Keep generated private keys local.

Start the server in a terminal. Its replay file lives in a fresh private directory for the duration of the process.

```sh
run_dir="$(mktemp -d)"
UA_HYBRID_REPLAY_CACHE_FILE="$run_dir/replay.db" build/benchmarks/benchmark_server
```

In another terminal, run the ordinary Read/Write benchmark and a one-cycle explicit renewal for each policy:

```sh
for policy in Basic256Sha256 Aes128_Sha256_RsaOaep Aes256_Sha256_RsaPss Hybrid; do
    build/benchmarks/benchmark_client "$policy" 1000 128 65536 || break
    build/benchmarks/renewal_benchmark_client "$policy" 1 1000 || break
done
```

`Hybrid` selects Repair. The overall benchmark parameters are ordinary Read iterations, Write iterations, and Write payload bytes. The renewal parameters are cycles and requested token lifetime in milliseconds. To replicate independent units, restart the server with a fresh private replay directory per unit. Stop the benchmark server with Ctrl+C.

Optional measurements exercise ByteString payload size or normal automatic renewal:

```sh
build/benchmarks/payload_sweep_client Hybrid 65536 128
build/benchmarks/stability_client Hybrid 30 1000 50
```

The automatic renewal parameters are duration in seconds, requested token lifetime in milliseconds, and Read interval in milliseconds. The tools print timing and measurement records to standard output. These commands demonstrate the normal measurement entry points. The paper also specifies repeat counts, execution order, workload and aggregation.
