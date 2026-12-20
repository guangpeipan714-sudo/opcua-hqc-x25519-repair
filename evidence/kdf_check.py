#!/usr/bin/env python3
"""Compare the frozen Repair KDF with a Python reference on public test vectors.

Linux, Python 3.11+, no third-party Python dependencies. Run offline:
    python3 -I -B kdf_check.py --library /path/to/libopen62541.so.1.4.14 --output kdf_check.json

Only the shared object identified by PINNED_SHA256 is accepted. No certificate,
live key, session, network endpoint, or random input is used. This check covers
the master-secret and directional-key-block functions, not the handshake or the
library's construction of the context. The reference supplies CTX2 to both.
"""
import argparse
import ctypes as ct
import hashlib
import hmac
import json
import os
from pathlib import Path
import platform
import struct
import sys

try:
    from _sha3 import shake_256
except ImportError:
    from hashlib import shake_256

PINNED_SHA256 = "08c3bd67d0a6ee3dd65303e1e61432a68c623b741aea10968ecef11e42d6d78c"
MASTER = b"open62541-HQC128-X25519-master-v2"
BLOCK = b"open62541-HQC128-X25519-keyblock-v2"
C2S = b"open62541-hybrid-c2s-v2"
S2C = b"open62541-hybrid-s2c-v2"
PTR = ct.POINTER(ct.c_uint8)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def prefix(data):
    return struct.pack(">I", len(data)) + data


def encode(client_nonce, server_nonce, channel, token, generation, transcript):
    identifiers = struct.pack(">III", channel, token, generation)
    return b"HCX2" + prefix(client_nonce) + prefix(server_nonce) + identifiers + prefix(transcript)


def buffer(data):
    return (ct.c_uint8 * len(data)).from_buffer_copy(data)


def mapped(path):
    info = path.stat()
    for line in Path("/proc/self/maps").read_text(encoding="utf-8", errors="replace").splitlines():
        _, permissions, _, device, inode, *_ = line.split(maxsplit=5)
        major, minor = (int(s, 16) for s in device.split(":"))
        if ("x" in permissions and int(inode) == info.st_ino
                and os.makedev(major, minor) == info.st_dev):
            return True
    return False


def check(path):
    path = path.resolve(strict=True)
    if sha256(path.read_bytes()) != PINNED_SHA256:
        raise SystemExit("Library SHA-256 differs from the frozen build.")
    lib = ct.CDLL(str(path))
    if not mapped(path):
        raise SystemExit("The pinned shared object has no executable mapping.")
    master_func = lib.hybrid_master_secret
    master_func.argtypes = (PTR, ct.c_size_t, PTR, PTR)
    master_func.restype = ct.c_int
    block_func = lib.hybrid_derive_keyblock
    block_func.argtypes = (PTR, ct.c_char_p, PTR, ct.c_size_t, PTR)
    block_func.restype = ct.c_int

    # Fixed byte strings stand in for the two 32-byte secrets in Eq. (2).
    hqc, x25519 = bytes(range(32)), bytes(range(32, 64))
    master = (ct.c_uint8 * 32)()
    master_rc = master_func(buffer(hqc), len(hqc), buffer(x25519), master)
    ref_master = shake_256(MASTER + hqc + x25519).digest(32)
    master_match = hmac.compare_digest(bytes(master), ref_master)
    master_pass = master_rc == 1 and master_match

    # Reuse the original nine context cases, with the corrected master input.
    base = dict(client_nonce=bytes(range(32)), server_nonce=bytes(range(32, 64)),
                channel=42, token=101, generation=1, transcript=bytes(range(64, 96)))
    cases = [
        ("c2s_baseline", C2S, {}),
        ("s2c_same_context", S2C, {}),
        ("different_channel", C2S, {"channel": 43}),
        ("different_token", C2S, {"token": 102}),
        ("next_generation", C2S, {"generation": 2}),
        ("different_transcript", C2S, {"transcript": bytes(range(65, 97))}),
        ("different_client_nonce", C2S, {"client_nonce": bytes(range(1, 33))}),
        ("different_server_nonce", C2S, {"server_nonce": bytes(range(33, 65))}),
        ("repeat_same_inputs", C2S, {}),
    ]
    results = []
    baseline = None
    for name, label, change in cases:
        context = encode(**(base | change))
        if len(context) != 124:
            raise SystemExit("Unexpected CTX2 length.")
        block = (ct.c_uint8 * 80)()
        rc = block_func(master, label, buffer(context), len(context), block)
        # Eq. (5) uses the independently computed master for the reference.
        reference = shake_256(BLOCK + ref_master + prefix(label) + prefix(context)).digest(80)
        actual = bytes(block)
        matches = hmac.compare_digest(actual, reference)
        if baseline is None:
            baseline = actual
        same = hmac.compare_digest(actual, baseline)
        expected_same = name in ("c2s_baseline", "repeat_same_inputs")
        ok = rc == 1 and matches and same == expected_same
        results.append({
            "case": name, "return": rc, "reference_equal": matches,
            "keyblock_equal_to_c2s_baseline": same,
            "expected_equal_to_baseline": expected_same,
            "keyblock_size": len(actual), "public_output_sha256": sha256(actual),
            "result": "PASS" if ok else "FAIL",
        })
    if sha256(path.read_bytes()) != PINNED_SHA256 or not mapped(path):
        raise SystemExit("Library identity changed during the check.")
    passed = sum(item["result"] == "PASS" for item in results)
    return {
        "scope": "Offline public test vectors for Eqs. (2) and (5). Python encodes CTX2. No handshake, live keys or network traffic.",
        "library_sha256": PINNED_SHA256,
        "library_mapping_and_hash_verified": True,
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "python": platform.python_version(), "system": platform.system(),
        "kernel": platform.release(), "architecture": platform.machine(),
        "reference_shake_implementation": shake_256.__module__,
        "master_fixture": {
            "hqc_length_bytes": len(hqc), "x25519_length_bytes": len(x25519),
            "master_length_bytes": len(master), "return": master_rc,
            "reference_equal": master_match, "public_output_sha256": sha256(bytes(master)),
            "result": "PASS" if master_pass else "FAIL",
        },
        "context_length_bytes": 124,
        "keyblock_cases": results, "passed": passed, "total": len(results),
        "result": "PASS" if master_pass and passed == len(results) == 9 else "FAIL",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True, help="Frozen Linux shared object")
    parser.add_argument("--output", type=Path, help="New report file. The default is stdout.")
    args = parser.parse_args()
    report = check(args.library)
    text = json.dumps(report, indent=2) + "\n"
    if args.output is None:
        sys.stdout.write(text)
    else:
        with args.output.open("x", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(json.dumps({k: report[k] for k in ("master_fixture", "passed", "total", "result")}))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
