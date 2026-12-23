
#!/usr/bin/env python3

import argparse
import re
from collections import Counter
from pathlib import Path


def tokenize(line):
    """Convert text to lowercase and extract alphabetic words."""
    return re.findall(r"[a-z]+", line.lower())


def count_words(input_path):
    """Count word frequencies across all input text files."""

    input_path = Path(input_path)
    word_counts = Counter()

    if input_path.is_file():
        files = [input_path]
    elif input_path.is_dir():
        files = sorted(input_path.rglob("*.txt"))
    else:
        raise FileNotFoundError(
            f"Input path does not exist: {input_path}"
        )

    for file_path in files:
        with file_path.open("r", encoding="utf-8") as file:
            for line in file:
                words = tokenize(line)
                word_counts.update(words)

    return word_counts


def main():
    parser = argparse.ArgumentParser(
        description="Sequential Word Frequency Counter"
    )

    parser.add_argument(
        "input",
        help="Input text file or directory"
    )

    args = parser.parse_args()

    word_counts = count_words(args.input)

    for word in sorted(word_counts):
        print(f"{word}\t{word_counts[word]}")


if __name__ == "__main__":
    main()
