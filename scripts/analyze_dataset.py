import re
import csv
import json
from pathlib import Path

# Project paths
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "dataset" / "raw"
METADATA_DIR = ROOT / "dataset" / "metadata"

OUTPUT_FILE = METADATA_DIR / "member3_analysis.csv"

# Read original metadata
with open(METADATA_DIR / "dataset_summary.json",
          encoding="utf-8") as f:
    expected = json.load(f)

with open(METADATA_DIR / "dataset_statistics.csv",
          encoding="utf-8") as f:
    titles = {
        row["filename"]: row["title"]
        for row in csv.DictReader(f)
    }

# Locate all text files
files = sorted(RAW_DIR.glob("*.txt"))

if not files:
    raise SystemExit("ERROR: No dataset files found.")

results = []
all_unique_words = set()

print("=" * 65)
print("CST435 - MEMBER 3 DATASET ANALYSIS")
print("=" * 65)

# Analyse each book
for file in files:

    text = file.read_text(encoding="utf-8")

    tokens = re.findall(r"[a-z]+", text.lower())

    unique_words = set(tokens)
    all_unique_words.update(unique_words)

    result = {
        "filename": file.name,
        "title": titles.get(file.name, file.stem),
        "size_bytes": file.stat().st_size,
        "lines": len(text.splitlines()),
        "whitespace_words": len(text.split()),
        "alphabetic_tokens": len(tokens),
        "unique_words": len(unique_words)
    }

    results.append(result)

    print(
        f"{result['title']:<30}"
        f"{result['alphabetic_tokens']:>12,} tokens"
    )

# Calculate overall statistics
summary = {
    "total_files": len(results),
    "total_bytes": sum(r["size_bytes"] for r in results),
    "total_lines": sum(r["lines"] for r in results),
    "whitespace_words": sum(
        r["whitespace_words"] for r in results
    ),
    "alphabetic_tokens": sum(
        r["alphabetic_tokens"] for r in results
    )
}

print("\n" + "=" * 65)
print("OVERALL DATASET STATISTICS")
print("=" * 65)

for key, value in summary.items():
    print(f"{key:<22}: {value:,}")

print(f"{'unique_words':<22}: {len(all_unique_words):,}")

# Compare with original metadata
print("\n" + "=" * 65)
print("METADATA VALIDATION")
print("=" * 65)

all_pass = True

for key, actual in summary.items():

    expected_value = expected[key]
    passed = actual == expected_value

    if not passed:
        all_pass = False

    status = "PASS" if passed else "FAIL"

    print(
        f"{key:<22}: {status} "
        f"(Expected: {expected_value:,}, "
        f"Actual: {actual:,})"
    )

# Save analysis to CSV
with open(OUTPUT_FILE, "w", newline="",
          encoding="utf-8") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(results[0].keys())
    )

    writer.writeheader()
    writer.writerows(results)

print("\nAnalysis saved to:")
print(OUTPUT_FILE.relative_to(ROOT))

print("=" * 65)

if all_pass:
    print("PASS: All dataset statistics match.")
else:
    print("FAIL: Dataset statistics mismatch.")
    raise SystemExit(1)
