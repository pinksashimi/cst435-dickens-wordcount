#!/usr/bin/env python3

import sys
import re


def tokenize(line):
    """Convert text to lowercase and extract alphabetic words."""
    return re.findall(r"[a-z]+", line.lower())


def main():
    """Read input and emit word-count pairs."""

    for line in sys.stdin:
        words = tokenize(line)

        for word in words:
            print(f"{word}\t1")


if __name__ == "__main__":
    main()