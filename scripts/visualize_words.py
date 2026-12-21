#!/usr/bin/env python3

"""
CST435 Assignment 2
Member 3 - Dataset Visualisation

Generate four graphs from the Charles Dickens corpus
and verified experimental dataset statistics.

Dependency: matplotlib
"""

import csv
import re
from collections import Counter
from pathlib import Path

import matplotlib

# Allow graph generation without a graphical desktop.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter


# --------------------------------------------------
# Project paths
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "dataset/raw"
METADATA_DIR = ROOT / "dataset/metadata"
OUTPUT_DIR = ROOT / "results/visualizations"

BOOK_STATS = METADATA_DIR / "member3_analysis.csv"

DATASET_STATS = (
    METADATA_DIR / "generated_dataset_statistics.csv"
)

TOKEN_PATTERN = re.compile(r"[a-z]+")

COLORS = ["#2563eb", "#0d9488", "#ea580c", "#7c3aed"]

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.labelsize": 11,
    "axes.spines.top": False,
    "axes.spines.right": False
})


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def read_csv(path):
    """Read metadata from a CSV file."""

    with path.open(
        "r", encoding="utf-8", newline=""
    ) as file:

        return list(csv.DictReader(file))


def save_graph(fig, filename):
    """Save a graph as a high-resolution PNG."""

    path = OUTPUT_DIR / filename

    fig.tight_layout()

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close(fig)

    print(f"PASS: Generated {filename}")


def count_words():
    """Count alphabetic tokens in the original corpus."""

    frequencies = Counter()

    files = sorted(RAW_DIR.glob("*.txt"))

    if len(files) != 14:
        raise ValueError(
            f"Expected 14 books, found {len(files)}"
        )

    for file in files:

        print(f"Reading: {file.name}")

        with file.open(
            "r", encoding="utf-8"
        ) as source:

            for line in source:

                tokens = TOKEN_PATTERN.findall(
                    line.lower()
                )

                frequencies.update(tokens)

    return frequencies


# --------------------------------------------------
# Graph 1: Top 20 most frequent words
# --------------------------------------------------

def plot_top20(frequencies):

    top20 = sorted(
        frequencies.items(),
        key=lambda item: (-item[1], item[0])
    )[:20]

    words = [word for word, count in top20]

    counts = [count for word, count in top20]

    fig, ax = plt.subplots(figsize=(10, 8))

    bars = ax.barh(
        words,
        counts,
        color=COLORS[0]
    )

    ax.invert_yaxis()

    ax.set_title(
        "Top 20 Most Frequent Words\n"
        "Charles Dickens Corpus"
    )

    ax.set_xlabel("Word Frequency")

    ax.xaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.bar_label(
        bars,
        labels=[f"{count:,}" for count in counts],
        padding=4,
        fontsize=9
    )

    ax.set_xlim(0, max(counts) * 1.20)

    ax.grid(
        axis="x",
        linestyle="--",
        alpha=0.3
    )

    ax.set_axisbelow(True)

    save_graph(fig, "top20_words.png")

    csv_path = OUTPUT_DIR / "top20_words.csv"

    with csv_path.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "rank", "word", "frequency"
        ])

        for rank, (word, count) in enumerate(
            top20, 1
        ):

            writer.writerow([
                rank, word, count
            ])

    print("PASS: Generated top20_words.csv")

    print("\nTop 20 most frequent words:")

    for rank, (word, count) in enumerate(
        top20, 1
    ):

        print(f"{rank:2}. {word:<15} {count:,}")


# --------------------------------------------------
# Graph 2: Word count per book
# --------------------------------------------------

def plot_book_counts(book_rows):

    rows = sorted(
        book_rows,
        key=lambda row: int(
            row["alphabetic_tokens"]
        ),
        reverse=True
    )

    titles = [
        row["title"] for row in rows
    ]

    counts = [
        int(row["alphabetic_tokens"])
        for row in rows
    ]

    fig, ax = plt.subplots(figsize=(12, 8))

    bars = ax.barh(
        titles,
        counts,
        color=COLORS[1]
    )

    ax.invert_yaxis()

    ax.set_title(
        "Alphabetic Token Count per Book"
    )

    ax.set_xlabel("Number of Tokens")

    ax.xaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.bar_label(
        bars,
        labels=[f"{count:,}" for count in counts],
        padding=4,
        fontsize=9
    )

    ax.set_xlim(0, max(counts) * 1.20)

    ax.grid(
        axis="x",
        linestyle="--",
        alpha=0.3
    )

    ax.set_axisbelow(True)

    save_graph(
        fig,
        "word_count_per_book.png"
    )


# --------------------------------------------------
# Graph 3: Dataset size comparison
# --------------------------------------------------

def plot_dataset_sizes(dataset_rows):

    rows = sorted(
        dataset_rows,
        key=lambda row: int(row["scale"])
    )

    labels = [
        f"{row['dataset'].title()}\n"
        f"({row['scale']}x)"
        for row in rows
    ]

    sizes = [
        int(row["size_bytes"]) / 1_000_000
        for row in rows
    ]

    fig, ax = plt.subplots(figsize=(8, 6))

    bars = ax.bar(
        labels,
        sizes,
        color=COLORS[:3],
        width=0.55
    )

    ax.set_title(
        "Experimental Dataset Size Comparison"
    )

    ax.set_ylabel("Dataset Size (MB)")

    ax.bar_label(
        bars,
        labels=[
            f"{size:.2f} MB"
            for size in sizes
        ],
        padding=5
    )

    ax.set_ylim(0, max(sizes) * 1.20)

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.3
    )

    ax.set_axisbelow(True)

    save_graph(
        fig,
        "dataset_size_comparison.png"
    )


# --------------------------------------------------
# Graph 4: Total token comparison
# --------------------------------------------------

def plot_token_counts(dataset_rows, original_total):

    rows = sorted(
        dataset_rows,
        key=lambda row: int(row["scale"])
    )

    labels = ["Original"] + [
        f"{row['dataset'].title()}\n"
        f"({row['scale']}x)"
        for row in rows
    ]

    counts = [original_total] + [
        int(row["alphabetic_tokens"])
        for row in rows
    ]

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        labels,
        counts,
        color=COLORS,
        width=0.55
    )

    ax.set_title(
        "Total Token Count Across Datasets"
    )

    ax.set_ylabel("Number of Tokens")

    ax.yaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.bar_label(
        bars,
        labels=[f"{count:,}" for count in counts],
        padding=5,
        fontsize=10
    )

    ax.set_ylim(0, max(counts) * 1.20)

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.3
    )

    ax.set_axisbelow(True)

    save_graph(
        fig,
        "dataset_token_comparison.png"
    )


# --------------------------------------------------
# Main program
# --------------------------------------------------

def main():

    print("=" * 60)
    print("CST435 - DATASET VISUALISATION")
    print("=" * 60)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    book_rows = read_csv(BOOK_STATS)

    dataset_rows = read_csv(DATASET_STATS)

    frequencies = count_words()

    total_tokens = sum(frequencies.values())

    unique_words = len(frequencies)

    print("\nOriginal dataset statistics:")

    print(f"Books        : {len(book_rows)}")

    print(f"Total tokens : {total_tokens:,}")

    print(f"Unique words : {unique_words:,}")

    # Verify actual frequencies against metadata.

    metadata_total = sum(
        int(row["alphabetic_tokens"])
        for row in book_rows
    )

    if total_tokens != metadata_total:
        raise ValueError(
            "Token count differs from metadata"
        )

    if len(book_rows) != 14:
        raise ValueError(
            "Expected 14 metadata records"
        )

    if total_tokens != 3355189:
        raise ValueError(
            "Unexpected original token count"
        )

    if unique_words != 35012:
        raise ValueError(
            "Unexpected unique word count"
        )

    if sorted(
        int(row["scale"]) for row in dataset_rows
    ) != [1, 5, 10]:

        raise ValueError(
            "Expected dataset scales 1, 5 and 10"
        )

    original_bytes = sum(
        int(row["size_bytes"])
        for row in book_rows
    )

    for row in dataset_rows:

        scale = int(row["scale"])

        if (
            row["validation"] != "PASS"
            or int(row["alphabetic_tokens"])
            != total_tokens * scale
            or int(row["unique_words"])
            != unique_words
            or int(row["files"]) != 14 * scale
            or int(row["size_bytes"])
            != original_bytes * scale
        ):

            raise ValueError(
                f"Invalid metadata: {row['dataset']}"
            )

    print("Metadata consistency: PASS")

    print("\nGenerating graphs...\n")

    plot_top20(frequencies)

    plot_book_counts(book_rows)

    plot_dataset_sizes(dataset_rows)

    plot_token_counts(
        dataset_rows,
        total_tokens
    )

    print("\n" + "=" * 60)

    print(
        "PASS: All visualisations "
        "generated successfully."
    )

    print(f"Output directory: {OUTPUT_DIR}")

    print("=" * 60)


if __name__ == "__main__":

    main()
