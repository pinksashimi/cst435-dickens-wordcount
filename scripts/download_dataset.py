from pathlib import Path
from urllib.request import Request, urlopen
import csv
import hashlib
import json
import re
import time

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "dataset" / "raw"
META = ROOT / "dataset" / "metadata"

RAW.mkdir(parents=True, exist_ok=True)
META.mkdir(parents=True, exist_ok=True)

REPO = "contextlab/dickens-corpus"

BOOKS = {
    "1023.txt": "Bleak House",
    "1400.txt": "Great Expectations",
    "24022.txt": "A Christmas Carol",
    "580.txt": "The Pickwick Papers",
    "675.txt": "American Notes",
    "700.txt": "The Old Curiosity Shop",
    "730.txt": "Oliver Twist",
    "766.txt": "David Copperfield",
    "786.txt": "Hard Times",
    "821.txt": "Dombey and Son",
    "963.txt": "Little Dorrit",
    "967.txt": "Nicholas Nickleby",
    "968.txt": "Martin Chuzzlewit",
    "98.txt": "A Tale of Two Cities"
}

def fetch(url):
    for attempt in range(3):
        try:
            request = Request(
                url,
                headers={"User-Agent": "CST435-Dataset-Downloader"}
            )
            with urlopen(request, timeout=90) as response:
                return response.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3)

print("=" * 60)
print("CST435 - Dickens Corpus Dataset Preparation")
print("=" * 60)

revision_file = META / "revision.txt"

if revision_file.exists():
    revision = revision_file.read_text().strip()
else:
    info = json.loads(
        fetch(f"https://huggingface.co/api/datasets/{REPO}")
    )
    revision = info["sha"]
    revision_file.write_text(revision + "\n")

print("Dataset revision:", revision)

rows = []

for index, (filename, title) in enumerate(BOOKS.items(), 1):

    path = RAW / filename
    url = (
        f"https://huggingface.co/datasets/{REPO}"
        f"/resolve/{revision}/{filename}"
    )

    print(f"[{index}/14] Downloading {title}...")

    data = fetch(url)
    text = data.decode("utf-8-sig")

    if len(data) < 100000:
        raise ValueError(f"Unexpected file size: {filename}")

    if text.lstrip().lower().startswith(("<html", "<!doctype")):
        raise ValueError(f"Invalid HTML response: {filename}")

    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Existing file differs: {filename}")

    path.write_bytes(data)

    rows.append({
        "filename": filename,
        "title": title,
        "size_bytes": len(data),
        "size_mb": round(len(data) / 1_000_000, 4),
        "lines": len(text.splitlines()),
        "whitespace_words": len(text.split()),
        "alphabetic_tokens": len(re.findall(r"[a-z]+", text.lower())),
        "sha256": hashlib.sha256(data).hexdigest(),
        "source": url
    })

    print(f"    Saved {len(data):,} bytes")

if {p.name for p in RAW.glob("*.txt")} != set(BOOKS):
    raise ValueError("Unexpected or missing text files in dataset/raw")

if len({row["sha256"] for row in rows}) != len(BOOKS):
    raise ValueError("Duplicate book contents detected")

with (META / "dataset_statistics.csv").open(
    "w", encoding="utf-8", newline=""
) as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

total_bytes = sum(row["size_bytes"] for row in rows)
total_words = sum(row["whitespace_words"] for row in rows)
total_lines = sum(row["lines"] for row in rows)
total_tokens = sum(row["alphabetic_tokens"] for row in rows)

summary = {
    "dataset": REPO,
    "revision": revision,
    "total_files": len(rows),
    "total_bytes": total_bytes,
    "total_size_mb": round(total_bytes / 1_000_000, 4),
    "total_lines": total_lines,
    "whitespace_words": total_words,
    "alphabetic_tokens": total_tokens
}

(META / "dataset_summary.json").write_text(
    json.dumps(summary, indent=4) + "\n"
)

with (META / "checksums.sha256").open("w") as file:
    for row in rows:
        file.write(
            f'{row["sha256"]}  {row["filename"]}\n'
        )

print()
print("=" * 60)
print("DATASET SUMMARY")
print("=" * 60)
print(f"Total files       : {len(rows)}")
print(f"Total size        : {total_bytes / 1_000_000:.4f} MB")
print(f"Total lines       : {total_lines:,}")
print(f"Whitespace words  : {total_words:,}")
print(f"Alphabetic tokens : {total_tokens:,}")
print("=" * 60)
print("PASS: All 14 books downloaded and validated.")
