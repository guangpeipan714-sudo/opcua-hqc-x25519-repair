# Indexed replay history for Repair on Linux

The timing results use the original Repair sources. This extension adds a second, testable build for the capacity and restart checks in Sections 4.5 and 6.6. It checks the SHA-256 of the measured C source, copies the source tree to a fresh work directory and replaces the persistent store only in that copy. The original build and the nonpersistent fallback retain their existing limits.

## Reproduce from the project root in WSL

Use a Linux filesystem, Python 3, a C toolchain, CMake, OpenSSL development files, the project's source and benchmarks, and the existing static liboqs build. The check starts a temporary server on loopback. Both output directories must be new. Run with the service account's own permissions.

```bash
repo="$PWD"
ext="$repo/extensions/indexed_replay"
work="$repo/build/indexed-repeat"
python3 -B "$ext/build.py" --repo "$repo" --work "$work" --oqs-build "$HOME/liboqs/build"
python3 -B "$ext/checks.py" --repo "$repo" --work "$work" --output "$work/run"
```

[Recorded checks](../../evidence/indexed/checks.json) cover the indexed build. The new shared library is under `$work/install/lib`. The run directory contains the two loopback logs, digest inputs indexed by block, individual reservation outcomes and the hashes in `checks.json`.

## State and limits

The file retains the 16-byte HQCRK2 header and one 32-byte record per reservation. An in-memory open-addressed index compares complete keys. Each writer takes the thread lock and exclusive file lock, reads any intervening appends and acknowledges a new reservation only after a full write and a successful fsync. A fresh process rebuilds the index from the file. No key ages out.

The file must stay intact at a stable, private, rollback-protected local path. Stop old writers before switching builds. The measured build cannot handle more than 4,096 records. The index does not detect arbitrary in-place rewrites of a previously read prefix. Replacing or truncating the file invalidates the protection of past requests. There is no automatic pruning or recovery from rollback.

Disk use is 16 + 32n bytes. Memory per process and restart work scale with the number of records. Available storage, address space and synchronization errors can still prevent a reservation. The million-record case preloads synthetic records. It measures neither a million network renewals nor long-term latency.
