#!/usr/bin/env python3
"""Generate a fresh pair of mutually trusted localhost benchmark identities."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def generate_identity(directory, role, application_uri):
    key = directory / f"{role}.pem"
    cert = directory / f"{role}_cert.der"
    server_names = ",DNS:localhost,IP:127.0.0.1" if role == "server" else ""
    subprocess.run(
        [
            "openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-x509",
            "-sha256", "-days", "30", "-subj", f"/CN=Repair benchmark {role}",
            "-addext", f"subjectAltName=URI:{application_uri}{server_names}",
            "-addext", "basicConstraints=critical,CA:FALSE",
            "-addext", "keyUsage=critical,digitalSignature,nonRepudiation,keyEncipherment,dataEncipherment",
            "-addext", f"extendedKeyUsage={role}Auth",
            "-keyout", str(key), "-outform", "DER", "-out", str(cert),
        ],
        check=True,
    )
    subprocess.run(
        [
            "openssl", "pkcs8", "-topk8", "-nocrypt", "-in", str(key),
            "-outform", "DER", "-out", str(directory / f"{role}_key.der"),
        ],
        check=True,
    )
    key.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    os.umask(0o077)
    with TemporaryDirectory(prefix=".repair-test-certs-", dir=output.parent) as temporary:
        staged = Path(temporary) / "certs"
        staged.mkdir()
        generate_identity(staged, "client", "urn:hqc:client")
        generate_identity(staged, "server", "urn:hqc-opcua-server")
        staged.rename(output)
    print(f"Created fresh benchmark identities in {output}")


if __name__ == "__main__":
    main()
