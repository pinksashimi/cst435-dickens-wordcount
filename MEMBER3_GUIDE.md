# Member 3 — Dataset Preparation and Validation

## CST435 Assignment 2
Distributed Word Frequency Analysis Using Hadoop MapReduce

## 1. Responsibilities

Member 3 is responsible for:

- Dataset analysis and integrity verification.
- Experimental workload generation.
- HDFS dataset upload and verification.
- Automated word frequency validation.
- Functional and edge-case testing.
- Dataset visualisation.

## 2. Dataset Information

Source: https://huggingface.co/datasets/contextlab/dickens-corpus

The original dataset consists of 14 Charles Dickens books in plain text format.

| Property | Value |
|---|---:|
| Number of files | 14 |
| Total bytes | 18,205,497 |
| Dataset size | 18.2055 MB |
| Total lines | 69,380 |
| Alphabetic tokens | 3,355,189 |
| Unique words | 35,012 |

The dataset revision is recorded in `dataset/metadata/revision.txt`.

## 3. Tokenisation Rules

All implementations should follow the shared tokenisation rule:

`re.findall(r"[a-z]+", line.lower())`

- Convert text to lowercase.
- Extract alphabetic sequences.
- Exclude numeric characters and punctuation.
- Split apostrophes and hyphenated words.
- Retain stopwords.
- Aggregate frequencies across all input files.

## 4. Dataset Preparation

Run the following commands from the repository root.

Download the original dataset:

    python3 scripts/download_dataset.py

Perform independent dataset analysis:

    python3 scripts/analyze_dataset.py

Generate experimental workloads:

    python3 scripts/generate_datasets.py

The generation script should be run when the target processed dataset directories are absent or empty.

## 5. Experimental Workloads

| Dataset | Scale | Files | Size (MB) | Tokens | Unique words |
|---|---:|---:|---:|---:|---:|
| Small | 1x | 14 | 18.2055 | 3,355,189 | 35,012 |
| Medium | 5x | 70 | 91.0275 | 16,775,945 | 35,012 |
| Large | 10x | 140 | 182.0550 | 33,551,890 | 35,012 |

The experimental datasets are generated through deterministic file replication. The original corpus remains unchanged.

These datasets represent synthetic workload scaling rather than additional independent books.

## 6. HDFS Upload

This step must be performed on the designated Hadoop host with the appropriate Docker Compose cluster running.

Generate the experimental datasets locally before uploading.

For the one-worker cluster:

    bash scripts/upload_datasets.sh 1

For the two-worker cluster:

    bash scripts/upload_datasets.sh 2

For the four-worker cluster:

    bash scripts/upload_datasets.sh 4

Run only the command corresponding to the currently active cluster.

HDFS input directories:

    /user/hadoop/dickens/input/original
    /user/hadoop/dickens/input/small
    /user/hadoop/dickens/input/medium
    /user/hadoop/dickens/input/large

The upload script verifies file counts, byte sizes, checksums and HDFS health.

Actual HDFS integration requires coordination with Member 1.

## 7. Automated Correctness Validation

The validator compares complete word-frequency outputs independently of row order.

Example usage:

    python3 scripts/validate.py reference.tsv hadoop_output/

Multiple outputs can be validated together:

    python3 scripts/validate.py reference.tsv output_wc1/ output_wc2/ output_wc4/

For the original or small dataset:

    python3 scripts/validate.py reference.tsv hadoop_output/ --expected-tokens 3355189 --expected-unique 35012

The reference must correspond to the same dataset as the distributed output.

Expected token counts:

- Original and Small: 3,355,189
- Medium: 16,775,945
- Large: 33,551,890

The validator checks:

- Individual word frequencies.
- Total token count.
- Unique word count.
- Missing words.
- Unexpected words.
- Duplicate output keys.
- Invalid output formatting.

Exit code 0 indicates successful validation. Exit code 1 indicates validation failure.

## 8. Functional Testing

Run:

    python3 tests/test_wordcount.py

The test suite contains 13 test scenarios for each implementation, resulting in 26 tests.

Test scenarios include empty input, repeated words, case insensitivity, punctuation, numbers, apostrophes, hyphens, whitespace, multiple input files and stopwords.

The following implementation files are required:

    src/sequential/wordcount.py
    src/mapreduce/mapper.py
    src/mapreduce/reducer.py

Tests are skipped when the required implementation files are unavailable.

Skipped tests must not be reported as passed tests.

The local MapReduce pipeline tests do not replace actual Hadoop integration testing.

## 9. Dataset Visualisation

Create and activate a Python virtual environment:

    python3 -m venv .venv
    source .venv/bin/activate

Install the required dependency:

    python -m pip install -r requirements-member3.txt

Generate visualisations:

    python scripts/visualize_words.py

Generated files are stored in `results/visualizations/`:

- top20_words.png
- word_count_per_book.png
- dataset_size_comparison.png
- dataset_token_comparison.png
- top20_words.csv

The graphs represent independent corpus analysis and experimental dataset statistics, not Hadoop execution performance.

## 10. Repository Management

Do not commit:

- Original dataset files.
- Generated experimental dataset copies.
- Python virtual environments.
- Temporary validation outputs.
- Generated visualisation outputs.

These files can be regenerated using the provided scripts.

## 11. Current Implementation Status

Status as of 20 December 2026:

| Task | Status |
|---|---|
| Original dataset verification | Completed |
| Independent dataset analysis | Completed |
| Experimental workload generation | Completed |
| HDFS upload script development | Completed |
| Local upload script checks | Completed |
| Actual HDFS integration | Pending |
| Automated validator development | Completed |
| Simulated validator testing | Completed |
| Functional test suite development | Completed |
| Actual functional testing | Pending Member 2 implementation |
| Actual distributed output validation | Pending integration |
| Dataset visualisation | Completed |

The pending integration tasks must be completed before final correctness claims are made in the assignment report.
