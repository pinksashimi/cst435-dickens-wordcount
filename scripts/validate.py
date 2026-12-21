#!/usr/bin/env python3

"""
CST435 Assignment 2
Member 3 - Automated Word Count Validation

Compare sequential and Hadoop MapReduce outputs.
"""

import argparse
import re
from pathlib import Path


def read_output(path):
    """Read a TSV file or multiple Hadoop part-* files."""

    path = Path(path)

    if path.is_file():
        files = [path]

    elif path.is_dir():
        files = sorted(
            f for f in path.glob("part-*")
            if f.is_file()
        )

        if not files:
            raise ValueError(
                f"No part-* files found in {path}"
            )

    else:
        raise ValueError(f"Path does not exist: {path}")

    counts = {}

    for file in files:

        with file.open(encoding="utf-8") as f:

            for line_number, line in enumerate(f, 1):

                line = line.rstrip("\r\n")
                fields = line.split("\t")

                if len(fields) != 2:
                    raise ValueError(
                        f"{file}:{line_number}: "
                        "Invalid TSV format"
                    )

                word, count_text = fields

                # Validate word format
                if not re.fullmatch(r"[a-z]+", word):
                    raise ValueError(
                        f"{file}:{line_number}: "
                        f"Invalid word: {word!r}"
                    )

                # Validate frequency format
                if not re.fullmatch(r"[0-9]+", count_text):
                    raise ValueError(
                        f"{file}:{line_number}: "
                        f"Invalid frequency: {count_text!r}"
                    )

                count = int(count_text)

                if count <= 0:
                    raise ValueError(
                        f"{file}:{line_number}: "
                        "Frequency must be positive"
                    )

                # Reject duplicate keys across all files
                if word in counts:
                    raise ValueError(
                        f"{file}:{line_number}: "
                        f"Duplicate output key: {word}"
                    )

                counts[word] = count

    return counts, len(files)


def compare_outputs(reference, actual):

    reference_words = set(reference)
    actual_words = set(actual)

    missing = sorted(reference_words - actual_words)

    unexpected = sorted(actual_words - reference_words)

    mismatches = sorted(
        word
        for word in reference_words & actual_words
        if reference[word] != actual[word]
    )

    reference_total = sum(reference.values())
    actual_total = sum(actual.values())

    print("\nVALIDATION SUMMARY")
    print("-" * 60)

    print(f"Reference total tokens : {reference_total:,}")
    print(f"Actual total tokens    : {actual_total:,}")

    print(f"Reference unique words : {len(reference):,}")
    print(f"Actual unique words    : {len(actual):,}")

    print(f"Missing words          : {len(missing):,}")
    print(f"Unexpected words       : {len(unexpected):,}")
    print(f"Frequency mismatches   : {len(mismatches):,}")

    if missing:
        print("\nMissing word examples:")

        for word in missing[:10]:
            print(f"  {word}: expected {reference[word]}")

    if unexpected:
        print("\nUnexpected word examples:")

        for word in unexpected[:10]:
            print(f"  {word}: actual {actual[word]}")

    if mismatches:
        print("\nFrequency mismatch examples:")

        for word in mismatches[:10]:
            print(
                f"  {word}: expected {reference[word]}, "
                f"actual {actual[word]}"
            )

    passed = (
        reference_total == actual_total
        and len(reference) == len(actual)
        and not missing
        and not unexpected
        and not mismatches
    )

    return passed


def main():

    parser = argparse.ArgumentParser(
        description="Validate Word Count output correctness"
    )

    parser.add_argument(
        "reference",
        help="Sequential or expected TSV output"
    )

    parser.add_argument(
        "outputs",
        nargs="+",
        help="One or more output files or Hadoop directories"
    )

    parser.add_argument(
        "--expected-tokens",
        type=int,
        default=None,
        help="Expected total token count"
    )

    parser.add_argument(
        "--expected-unique",
        type=int,
        default=None,
        help="Expected unique word count"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("CST435 - AUTOMATED WORD COUNT VALIDATION")
    print("=" * 60)

    # Load reference output
    try:
        reference, reference_files = read_output(
            args.reference
        )

    except (OSError, ValueError) as error:
        print(f"FAIL: Invalid reference output: {error}")
        return 1

    print(f"Reference: {args.reference}")
    print(f"Reference files: {reference_files}")

    # Independent dataset statistics checks
    if args.expected_tokens is not None:

        actual_tokens = sum(reference.values())

        if actual_tokens != args.expected_tokens:
            print("FAIL: Reference token count mismatch.")
            print(f"Expected: {args.expected_tokens:,}")
            print(f"Actual: {actual_tokens:,}")
            return 1

        print("Reference expected token count: PASS")

    if args.expected_unique is not None:

        if len(reference) != args.expected_unique:
            print("FAIL: Reference unique word count mismatch.")
            print(f"Expected: {args.expected_unique:,}")
            print(f"Actual: {len(reference):,}")
            return 1

        print("Reference expected unique words: PASS")

    all_passed = True
    passed_count = 0

    # Validate each output
    for output in args.outputs:

        print("\n" + "=" * 60)
        print(f"VALIDATING: {output}")
        print("=" * 60)

        try:

            actual, number_of_files = read_output(output)

            print(f"Output files read: {number_of_files}")
            print("Output format: PASS")
            print("Duplicate key check: PASS")

            passed = compare_outputs(reference, actual)

        except (OSError, ValueError) as error:

            print(f"FAIL: {error}")
            passed = False

        if passed:
            print("\nRESULT: PASS")
            passed_count += 1

        else:
            print("\nRESULT: FAIL")
            all_passed = False

    print("\n" + "=" * 60)
    print("FINAL VALIDATION RESULT")
    print("=" * 60)

    print(
        f"Outputs passed: "
        f"{passed_count}/{len(args.outputs)}"
    )

    if all_passed:
        print("PASS: All outputs match the reference.")
        return 0

    print("FAIL: One or more outputs failed validation.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
