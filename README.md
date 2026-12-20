# HQC-128 and X25519 for OPC UA SecureChannel

Repair is a research implementation of a private security policy for open62541 1.4.14. It combines HQC-128 and ephemeral X25519 when a channel opens and when a token is renewed. Both peers must implement the policy. Authentication still uses RSA certificates. The benchmark programs call this policy `Hybrid`, and the measured liboqs build calls HQC-128 `HQC-1`.

## Check the recorded results

Run from the repository root with Python 3.11 or later and assertions enabled. The checks use the standard library and the files in this checkout. They work offline without a server or compiler.

```sh
python3 -B scripts/verify_artifact.py
```

This checks file hashes, pairs each model with its recorded output and runs both statistical checks. It reads the existing solver logs without rerunning ProVerif. To inspect the two analyses separately, run the following commands.

```sh
python3 -B evidence/verify_pairs.py
python3 -B evidence/verify_measurements.py
```

The first comparison used 15 pairs. The second used all 24 orders of four configurations. HQC-128 renewals took an average of 9.663 ms and 9.835 ms longer than ML-KEM-512 in the respective batches. Only ML-KEM-512 targets the same security category. In the two hour-long runs, reads spanning a token switch contributed 0.283 and 0.287 ms per read to the overall mean difference. Both runs sampled Basic first on the same loopback host.

| Paper result | Where to look |
| --- | --- |
| Protocol and token handling | [Implementation](source/), [source and model mapping](formal/SOURCE_MODEL_REVIEW.md) |
| Table 4 and Appendix C | [17 queries and solver logs](evidence/replicated/), [conditional Q08 check](evidence/composition/), [solver instructions](formal/) |
| Tables 8 and 9 | [15 pairs](evidence/category1/), [96 observations](evidence/parameter_sweep/) |
| Table 12 and Equation (6) | [Paired reads from both runs](evidence/figures/data/onehour.csv) |
| Key derivation | [Offline test inputs](evidence/kdf_check.py), [nine recorded comparisons](evidence/kdf_check.json) |
| Storage checks | [Separate indexed extension](extensions/indexed_replay/), [recorded checks](evidence/indexed/) |
| Figures 1–13 | [Figure index and editable sources](figures/), [plot inputs](evidence/plotdata/) |

## Build and run on Linux or WSL

Use Git, CMake, a C compiler, Python 3.11+, OpenSSL and its development headers. The measured system used GCC 15.2.0 and OpenSSL 3.5.5. Use a static [liboqs](https://github.com/open-quantum-safe/liboqs) build from commit `fd44469daeffe6b28f031f54f9bb66cbae69a572` with HQC-1, ML-KEM-512, ML-KEM-768 and ML-KEM-1024. The reported version string 0.16.0 alone does not identify that revision.

```sh
oqs="$HOME/liboqs/build"
git -C "$oqs/.." rev-parse HEAD
OQS_INCLUDE_DIR="$oqs/include" OQS_LIBRARY="$oqs/lib/liboqs.a" bash scripts/build_open62541.sh
```

For an installed static library, set `OQS_PREFIX` instead. The build script writes to `build/open62541/` and `build/install/`. Follow the [benchmark instructions](benchmarks/) to create disposable certificates and run the local server, clients and paired experiments. Keep private keys and replay files out of Git.

## Scope of the evidence

- The concurrent model established 14 of 15 security properties directly. Both renewal events were reachable. Direct Q08 remained inconclusive. The conditional proof assumes unique insertion of each replay key, with a hand-checked mapping between the storage and protocol models.
- The timing experiments used a store limited to 4,096 records. The indexed extension was tested separately for contention, capacity and restart behavior. It retains every key and needs an intact history protected against rollback.
- [SHA256SUMS.txt](SHA256SUMS.txt) covers the measured inputs, evidence files, current SVGs and Mermaid sources. [Source provenance](source-files.json) identifies the exact source inputs and original binary digests. Local builds may produce different binaries.

## Upstream licenses

The source tree retains the upstream notices for [MPL 2.0](source/LICENSE) and [CC0](source/LICENSE-CC0).
