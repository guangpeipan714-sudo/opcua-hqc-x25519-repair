# Loopback performance benchmarks

The C sources match the four-policy harness used for the 908 network runs in the revised paper. [Provenance](provenance.json) records the measured library and source hashes. The server binds to `127.0.0.1:15870` and trusts the generated client certificate. The client trusts the generated server certificate. All four measured endpoints use `SignAndEncrypt`.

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

The remaining clients measure payload-size effects, concurrent reads, automatic renewal, and connection timing.

```sh
build/benchmarks/payload_sweep_client Hybrid 65536 128
build/benchmarks/stability_client Hybrid 30 1000 50
build/benchmarks/concurrency_client Hybrid 3000 0
build/benchmarks/handshake_wire_client Hybrid opc.tcp://127.0.0.1:15870 1
```

The automatic renewal parameters are duration in seconds, requested token lifetime in milliseconds, and Read interval in milliseconds. The tools print timing and measurement records to standard output. These commands demonstrate the normal measurement entry points. The paper also specifies repeat counts, execution order, workload and aggregation.

The single-client concurrency example starts immediately. Launch clients with unique `BENCH_READY_FILE` paths and a shared `BENCH_START_FILE` to synchronize a group. After all clients report readiness, write the common future monotonic start time in milliseconds to the start file. The handshake client prints connection timings and accepts a loopback capture endpoint for wire measurements. The capture proxy sums the UA chunk lengths for the target OPN request and response.

## Collect new paired measurements

Use the liboqs Git checkout and static library described in the [repository build instructions](../README.md). Run from the repository root on Linux or WSL. The scripts build independent copies, generate temporary certificates and start their own loopback servers. Leave ports 15973 and 15974 free. Use a new output directory for each run.

```sh
export REPAIR_REPO="$PWD"
oqs="$HOME/liboqs/build"
python3 -B evidence/category1.py --oqs-build "$oqs" --output pairs
python3 -B evidence/parameter_sweep.py --oqs-build "$oqs" --output sweep
```

The first script measures HQC-128 and ML-KEM-512 in 15 pairs. The second runs all 24 permutations of HQC-128 and the three ML-KEM parameter sets. Each script discards two preliminary blocks. The two experiments use different certificates and order schedules, so report the results separately. The recorded [pairs](../evidence/category1/) and [four-configuration samples](../evidence/parameter_sweep/) are available without rebuilding.

## Earlier experiments

`same_framework_benchmark.py` reproduces the pilot comparison against ML-KEM-768. The primary category-1 comparison uses ML-KEM-512. The historical `reanalyse_frozen.py` reads the full acquisition workspace outside this checkout. Use [the offline checks](../README.md#check-the-recorded-results) to reanalyse the exported samples from a standalone clone.
