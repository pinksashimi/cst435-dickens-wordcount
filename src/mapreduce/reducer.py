#!/usr/bin/env python3

import sys
from collections import defaultdict


def main():
    """Aggregate word frequencies from mapper output."""

    word_counts = defaultdict(int)

    for line in sys.stdin:
        line = line.strip()

        if not line:
            continue

        try:
            word, count = line.rsplit("\t", 1)
            word_counts[word] += int(count)

        except ValueError:
            print(
                f"Invalid input: {line}",
                file=sys.stderr
            )

    for word in sorted(word_counts):
        print(f"{word}\t{word_counts[word]}")


if __name__ == "__main__":
    main()