import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

# Project paths
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "dataset" / "raw"
PROCESSED_DIR = ROOT / "dataset" / "processed"
METADATA_DIR = ROOT / "dataset" / "metadata"

# Experimental workload configurations
SCALES = {
    "small": 1,
    "medium": 5,
    "large": 10
}

# Read original dataset statistics
with open(METADATA_DIR / "dataset_summary.json",
          encoding="utf-8") as f:
    original = json.load(f)

source_files = sorted(RAW_DIR.glob("*.txt"))

if len(source_files) != original["total_files"]:
    raise SystemExit("ERROR: Original dataset is incomplete.")


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Record original checksums
original_hashes = {
    file.name: checksum(file)
    for file in source_files
}

# Prevent accidental overwriting
for name in SCALES:
    folder = PROCESSED_DIR / name

    if folder.exists() and any(folder.iterdir()):
        raise SystemExit(
            f"ERROR: {folder} is not empty."
        )

results = []

print("=" * 65)
print("CST435 - EXPERIMENTAL DATASET GENERATION")
print("=" * 65)

# Generate each dataset
for name, scale in SCALES.items():

    output_dir = PROCESSED_DIR / name
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nGenerating {name.upper()} dataset ({scale}x)")

    copies_valid = True

    # Copy each original book
    for repetition in range(1, scale + 1):

        for source in source_files:

            filename = f"rep{repetition:02d}_{source.name}"
            destination = output_dir / filename

            shutil.copyfile(source, destination)

            if checksum(destination) != original_hashes[source.name]:
                copies_valid = False

    # Independently verify generated dataset
    generated_files = sorted(output_dir.glob("*.txt"))

    total_bytes = 0
    total_tokens = 0
    unique_words = set()

    for file in generated_files:

        total_bytes += file.stat().st_size

        text = file.read_text(encoding="utf-8")

        tokens = re.findall(r"[a-z]+", text.lower())

        total_tokens += len(tokens)
        unique_words.update(tokens)

    expected_files = original["total_files"] * scale
    expected_bytes = original["total_bytes"] * scale
    expected_tokens = original["alphabetic_tokens"] * scale

    passed = (
        len(generated_files) == expected_files
        and total_bytes == expected_bytes
        and total_tokens == expected_tokens
        and len(unique_words) == 35012
        and copies_valid
    )

    status = "PASS" if passed else "FAIL"

    result = {
        "dataset": name,
        "scale": scale,
        "files": len(generated_files),
        "size_bytes": total_bytes,
        "size_mb": round(total_bytes / 1000000, 4),
        "alphabetic_tokens": total_tokens,
        "unique_words": len(unique_words),
        "validation": status
    }

    results.append(result)

    print(f"Files        : {len(generated_files):,}")
    print(f"Size (bytes) : {total_bytes:,}")
    print(f"Size (MB)    : {total_bytes / 1000000:.4f}")
    print(f"Total tokens : {total_tokens:,}")
    print(f"Unique words : {len(unique_words):,}")
    print(f"Validation   : {status}")

# Verify original files remain unchanged
original_unchanged = all(
    checksum(file) == original_hashes[file.name]
    for file in source_files
)

# Save generated dataset metadata
output_csv = METADATA_DIR / "generated_dataset_statistics.csv"

with open(output_csv, "w", newline="",
          encoding="utf-8") as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(results[0].keys())
    )

    writer.writeheader()
    writer.writerows(results)

print("\n" + "=" * 65)
print("FINAL VERIFICATION")
print("=" * 65)

print(
    "Original dataset unchanged:",
    "PASS" if original_unchanged else "FAIL"
)

print(f"Metadata saved: {output_csv.relative_to(ROOT)}")

if original_unchanged and all(
    r["validation"] == "PASS" for r in results
):
    print("PASS: All experimental datasets generated successfully.")
else:
    print("FAIL: Dataset validation failed.")
    raise SystemExit(1)
