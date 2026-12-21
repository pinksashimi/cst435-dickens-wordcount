#!/usr/bin/env bash
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"

echo "Verifying original dataset checksums..."

git show HEAD:dataset/metadata/checksums.sha256 |
    (cd dataset/raw && shasum -a 256 -c -)

git diff --exit-code HEAD -- dataset/metadata/checksums.sha256

echo "Starting single-container verification..."

docker run --rm -i \
    --network none \
    --entrypoint python3 \
    -v "$ROOT:/project:ro" \
    -w /project \
    cst435-hadoop:3.5.0 - <<'PY'

from pathlib import Path
import hashlib
import sys

print("Python version:", sys.version.split()[0])

base = Path("dataset")
manifest = {}

for line in (base / "metadata/checksums.sha256").read_text().splitlines():
    digest, filename = line.split()
    manifest[filename] = digest

if len(manifest) != 14:
    sys.exit("FAIL: Expected 14 original books")

for label, scale in [("small", 1), ("medium", 5), ("large", 10)]:

    folder = base / "processed" / label

    expected = {
        f"rep{i:02d}_{name}": digest
        for i in range(1, scale + 1)
        for name, digest in manifest.items()
    }

    actual = {p.name for p in folder.glob("*.txt")}

    if actual != set(expected):
        sys.exit(f"FAIL: File mismatch in {folder}")

    size = 0

    for name, digest in expected.items():
        data = (folder / name).read_bytes()

        if hashlib.sha256(data).hexdigest() != digest:
            sys.exit(f"FAIL: Checksum mismatch for {name}")

        size += len(data)

    if size != 18205497 * scale:
        sys.exit(f"FAIL: Incorrect size for {label}")

    print(f"PASS {label}: {len(expected)} files, {size:,} bytes, all hashes match")

print("PASS: Single-container input verification completed.")

PY
