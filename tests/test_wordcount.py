#!/usr/bin/env python3

"""
CST435 Assignment 2
Member 3 - Functional and Edge-Case Testing

Tests sequential Word Count and the local
Mapper-Sort-Reducer pipeline.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SEQUENTIAL = ROOT / "src/sequential/wordcount.py"
MAPPER = ROOT / "src/mapreduce/mapper.py"
REDUCER = ROOT / "src/mapreduce/reducer.py"

sys.path.insert(0, str(ROOT / "scripts"))

from validate import read_output


# --------------------------------------------------
# Functional test cases and independent answers
# --------------------------------------------------

TEST_CASES = [
    (
        "TC01_empty_input",
        [""],
        {}
    ),
    (
        "TC02_single_word",
        ["cloud"],
        {"cloud": 1}
    ),
    (
        "TC03_repeated_words",
        ["cloud cloud cloud"],
        {"cloud": 3}
    ),
    (
        "TC04_case_insensitive",
        ["Cloud CLOUD cloud"],
        {"cloud": 3}
    ),
    (
        "TC05_punctuation",
        ["Hello, hello!"],
        {"hello": 2}
    ),
    (
        "TC06_numbers_excluded",
        ["cloud 123 456"],
        {"cloud": 1}
    ),
    (
        "TC07_apostrophes",
        ["Dickens's"],
        {"dickens": 1, "s": 1}
    ),
    (
        "TC08_hyphenated_words",
        ["cloud-computing"],
        {"cloud": 1, "computing": 1}
    ),
    (
        "TC09_whitespace",
        ["cloud   cloud\tcloud\nhadoop"],
        {"cloud": 3, "hadoop": 1}
    ),
    (
        "TC10_multiple_files",
        ["cloud", "cloud hadoop"],
        {"cloud": 2, "hadoop": 1}
    ),
    (
        "TC11_stopwords",
        ["the and the"],
        {"the": 2, "and": 1}
    ),
    (
        "TC12_embedded_numbers",
        ["cloud123cloud"],
        {"cloud": 2}
    ),
    (
        "TC13_existing_sample",
        None,
        {
            "cloud": 3,
            "computing": 1,
            "dickens": 1,
            "hadoop": 1,
            "s": 1
        }
    )
]


def run_program(script, arguments=None, input_text=None):
    """Execute a Python program and capture its output."""

    command = [sys.executable, str(script)]

    if arguments:
        command.extend(str(arg) for arg in arguments)

    result = subprocess.run(
        command,
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{script.name} failed:\n{result.stderr}"
        )

    return result.stdout


def create_input_files(directory, contents):
    """Create isolated temporary input files."""

    directory.mkdir(parents=True, exist_ok=True)

    if contents is None:
        contents = [
            (ROOT / "tests/input/sample.txt").read_text(
                encoding="utf-8"
            )
        ]

    for index, content in enumerate(contents, 1):

        file = directory / f"input_{index}.txt"

        file.write_text(
            content,
            encoding="utf-8"
        )


def run_sequential(input_directory):
    """Execute the sequential Word Count program."""

    return run_program(
        SEQUENTIAL,
        arguments=[input_directory]
    )


def run_mapreduce(input_directory):
    """Simulate MapReduce locally using real programs."""

    mapped_lines = []

    for file in sorted(input_directory.glob("*.txt")):

        content = file.read_text(encoding="utf-8")

        mapped_output = run_program(
            MAPPER,
            input_text=content
        )

        mapped_lines.extend(
            mapped_output.splitlines()
        )

    # Simulate Hadoop shuffle and sort.
    mapped_lines.sort()

    sorted_output = "\n".join(mapped_lines)

    if mapped_lines:
        sorted_output += "\n"

    return run_program(
        REDUCER,
        input_text=sorted_output
    )


class TestWordCount(unittest.TestCase):

    def check_case(self, mode, contents, expected):

        with tempfile.TemporaryDirectory() as temp:

            temp_directory = Path(temp)

            input_directory = temp_directory / "input"

            create_input_files(
                input_directory,
                contents
            )

            if mode == "sequential":

                if not SEQUENTIAL.is_file():
                    self.skipTest(
                        "Member 2 sequential implementation "
                        "not available"
                    )

                output = run_sequential(
                    input_directory
                )

            else:

                if not MAPPER.is_file() or not REDUCER.is_file():
                    self.skipTest(
                        "Member 2 mapper/reducer implementation "
                        "not available"
                    )

                output = run_mapreduce(
                    input_directory
                )

            output_file = temp_directory / "output.tsv"

            output_file.write_text(
                output,
                encoding="utf-8"
            )

            actual, _ = read_output(output_file)

            self.assertEqual(
                actual,
                expected,
                msg=f"{mode} word frequencies differ"
            )


def make_test(mode, contents, expected):
    """Generate an individual unittest test method."""

    def test(self):

        self.check_case(
            mode,
            contents,
            expected
        )

    return test


# Generate 13 sequential and 13 MapReduce tests.

for case_name, contents, expected in TEST_CASES:

    for mode in ("sequential", "mapreduce"):

        test_name = f"test_{case_name}_{mode}"

        setattr(
            TestWordCount,
            test_name,
            make_test(mode, contents, expected)
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
