
#!/usr/bin/env bash
# CST435 Assignment 2 - Member 2
# Execute the sequential Word Count implementation.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "$#" -ne 1 ]; then
    echo "Usage: bash scripts/run_sequential.sh <small|medium|large>"
    exit 1
fi

DATASET="$1"

case "$DATASET" in
    small|medium|large) ;;
    *)
        echo "ERROR: Dataset must be small, medium or large."
        exit 1
        ;;
esac

INPUT="$ROOT/dataset/processed/$DATASET"
OUTPUT_DIR="$ROOT/results/member2"
OUTPUT="$OUTPUT_DIR/sequential_${DATASET}.tsv"

if [ ! -d "$INPUT" ]; then
    echo "ERROR: Dataset directory not found: $INPUT"
    exit 1
fi

mkdir -p "$OUTPUT_DIR"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "ERROR: Python interpreter not found: $PYTHON"
    exit 1
fi

echo "============================================================"
echo "CST435 - SEQUENTIAL WORD COUNT"
echo "Dataset : $DATASET"
echo "Input   : $INPUT"
echo "Output  : $OUTPUT"
echo "============================================================"

START=$(date +%s)

"$PYTHON" src/sequential/wordcount.py "$INPUT" > "$OUTPUT"

END=$(date +%s)
ELAPSED=$((END - START))

echo ""
echo "PASS: Sequential Word Count completed."
echo "Execution time: ${ELAPSED} seconds"
echo "Output saved to: $OUTPUT"
echo "Unique words: $(wc -l < "$OUTPUT")"
