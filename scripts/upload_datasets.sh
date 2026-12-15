#!/usr/bin/env bash

# CST435 Assignment 2
# Member 3 - Experimental Dataset HDFS Upload
# Run on the designated Hadoop host only.

set -euo pipefail

# Locate project root
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Validate worker count argument
if [ "$#" -ne 1 ]; then
    echo "Usage: bash scripts/upload_datasets.sh <1|2|4>"
    exit 1
fi

WORKERS="$1"

case "$WORKERS" in
    1|2|4) ;;
    *)
        echo "ERROR: Worker count must be 1, 2 or 4."
        exit 1
        ;;
esac

PROJECT="wc${WORKERS}"

# Check local datasets
for name in small medium large; do
    if [ ! -d "$ROOT/dataset/processed/$name" ]; then
        echo "ERROR: Missing dataset: $name"
        echo "Run generate_datasets.py first."
        exit 1
    fi
done

cd "$ROOT/docker"

echo "============================================================"
echo "CST435 - HDFS EXPERIMENTAL DATASET UPLOAD"
echo "Cluster: $PROJECT"
echo "============================================================"

dc=(docker compose -p "$PROJECT")

# Execute inside the running NameNode container
"${dc[@]}" exec -T namenode bash -s -- "$WORKERS" <<'INNER'

set -euo pipefail

WORKERS="$1"
BASE="/user/hadoop/dickens/input"

# Check cluster readiness
echo "Checking Hadoop cluster readiness..."

hdfs dfsadmin -safemode get |
    grep -F "Safe mode is OFF"

hdfs dfsadmin -report |
    grep -F "Live datanodes ($WORKERS)"

yarn node -list |
    grep -E "Total Nodes:[[:space:]]*$WORKERS[[:space:]]*$"

# Temporary directory for downloaded verification files
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT

for NAME in small medium large; do

    case "$NAME" in
        small)
            EXPECTED_FILES=14
            EXPECTED_BYTES=18205497
            ;;
        medium)
            EXPECTED_FILES=70
            EXPECTED_BYTES=91027485
            ;;
        large)
            EXPECTED_FILES=140
            EXPECTED_BYTES=182054970
            ;;
    esac

    LOCAL="/project/dataset/processed/$NAME"
    DEST="$BASE/$NAME"

    echo ""
    echo "------------------------------------------------------------"
    echo "Processing dataset: $NAME"
    echo "------------------------------------------------------------"

    # Verify local file count and size
    LOCAL_FILES=$(find "$LOCAL" -maxdepth 1 \
        -type f -name "*.txt" | wc -l)

    LOCAL_BYTES=$(find "$LOCAL" -maxdepth 1 \
        -type f -name "*.txt" -printf '%s\n' |
        awk '{sum+=$1} END {print sum+0}')

    if [ "$LOCAL_FILES" -ne "$EXPECTED_FILES" ] ||
       [ "$LOCAL_BYTES" -ne "$EXPECTED_BYTES" ]; then
        echo "FAIL: Local dataset statistics mismatch."
        exit 1
    fi

    echo "Local dataset statistics: PASS"

    # Verify each local copy against original manifest
    python3 - "$LOCAL" "$NAME" <<'PYTHON'
import hashlib
import pathlib
import sys

folder = pathlib.Path(sys.argv[1])
name = sys.argv[2]

scales = {"small": 1, "medium": 5, "large": 10}

manifest = pathlib.Path(
    "/project/dataset/metadata/checksums.sha256"
)

expected = {}

for line in manifest.read_text().splitlines():
    digest, filename = line.split()
    expected[filename] = digest

copies = {
    f"rep{rep:02d}_{filename}": digest
    for rep in range(1, scales[name] + 1)
    for filename, digest in expected.items()
}

actual = {f.name: f for f in folder.iterdir()}

if set(actual) != set(copies):
    raise SystemExit("FAIL: Unexpected local dataset files.")

for filename, digest in copies.items():
    calculated = hashlib.sha256(
        actual[filename].read_bytes()
    ).hexdigest()

    if calculated != digest:
        raise SystemExit(
            f"FAIL: Local checksum mismatch: {filename}"
        )

print("Local dataset checksums: PASS")
PYTHON

    # Create destination directory
    hdfs dfs -mkdir -p "$DEST"

    # Upload only missing files
    LIST=$(hdfs dfs -ls -C "$DEST")
    MISSING=()

    for FILE in "$LOCAL"/*.txt; do
        if ! grep -Fxq "$DEST/${FILE##*/}" <<< "$LIST"; then
            MISSING+=("$FILE")
        fi
    done

    if [ "${#MISSING[@]}" -gt 0 ]; then
        hdfs dfs -put "${MISSING[@]}" "$DEST/"
        echo "Missing files uploaded."
    else
        echo "Files already exist. Verifying contents."
    fi

    # Verify HDFS statistics
    COUNTS=$(hdfs dfs -count "$DEST")

    read -r DIRS FILES BYTES PATH_NAME <<< "$COUNTS"

    echo "HDFS files : $FILES"
    echo "HDFS bytes : $BYTES"

    if [ "$DIRS" -ne 1 ] ||
       [ "$FILES" -ne "$EXPECTED_FILES" ] ||
       [ "$BYTES" -ne "$EXPECTED_BYTES" ]; then
        echo "FAIL: HDFS dataset statistics mismatch."
        exit 1
    fi

    echo "HDFS file count and size: PASS"

    # Download a temporary copy for checksum verification
    hdfs dfs -get "$DEST" "$TMP/$NAME"

    # Compare local and HDFS files
    (
        cd "$LOCAL"
        sha256sum -- *.txt
    ) > "$TMP/$NAME.sha256"

    (
        cd "$TMP/$NAME"
        sha256sum -c "$TMP/$NAME.sha256"
    )

    echo "HDFS checksum verification: PASS"

    # Check HDFS health
    hdfs fsck "$DEST" | grep -F "is HEALTHY"

    echo "PASS: $NAME dataset verified in HDFS."

done

echo ""
echo "============================================================"
echo "PASS: All experimental datasets uploaded and verified."
echo "============================================================"

INNER
