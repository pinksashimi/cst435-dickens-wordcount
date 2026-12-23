
# CST435 Assignment 2 - Word Count Implementation

## Member 2: Sequential and Hadoop MapReduce Implementation

This module implements Word Count using two approaches:

1. Sequential Word Count
2. Parallel Word Count using Hadoop Streaming

Both implementations use the same tokenization rules to ensure that their results can be compared fairly.

## 1. Project Structure

```text
src/
├── README.md
├── sequential/
│   └── wordcount.py
└── mapreduce/
    ├── mapper.py
    └── reducer.py
```

## 2. Tokenization Rules

All implementations follow the same tokenization rules:

- Convert all text to lowercase.
- Extract alphabetic words using the regular expression `[a-z]+`.
- Exclude numbers and punctuation.
- Split contractions and hyphenated words into separate tokens.
- Retain stopwords.
- Count word frequencies across all input files.

These rules ensure consistency between sequential and Hadoop MapReduce results.

## 3. Sequential Implementation

File: `src/sequential/wordcount.py`

The sequential implementation uses Python's `Counter` to calculate word frequencies.

### Algorithm

1. Read the input file or all `.txt` files in the input directory.
2. Process each line of text.
3. Convert the text to lowercase.
4. Extract alphabetic words using regular expressions.
5. Update word frequencies using `Counter`.
6. Sort words alphabetically.
7. Output each word and its frequency in tab-separated format.

### Execution

From the project root:

```bash
bash scripts/run_sequential.sh small
bash scripts/run_sequential.sh medium
bash scripts/run_sequential.sh large
```

Results are saved in:

```text
results/member2/
├── sequential_small.tsv
├── sequential_medium.tsv
└── sequential_large.tsv
```

## 4. Hadoop MapReduce Implementation

Files:
- `src/mapreduce/mapper.py`
- `src/mapreduce/reducer.py`

The Hadoop Streaming implementation consists of two stages.

### Mapper

The mapper:

1. Reads input text from standard input.
2. Converts text to lowercase.
3. Extracts alphabetic words.
4. Emits each word with a count of 1.

Output format:

```text
word    1
```

### Shuffle and Sort

Hadoop automatically groups and sorts mapper output by word before passing it to the reducer.

### Reducer

The reducer:

1. Reads mapper output from standard input.
2. Extracts each word and its count.
3. Aggregates frequencies using a dictionary.
4. Sorts words alphabetically.
5. Outputs each word and its total frequency.

Output format:

```text
word    total_count
```

## 5. Hadoop Execution

The Hadoop execution script is:

```text
scripts/run_wordcount.sh
```

Before executing the Hadoop job:

1. Start the Hadoop cluster.
2. Upload the experimental datasets to HDFS.

Upload datasets:

```bash
bash scripts/upload_datasets.sh 1
```

Execute Hadoop Word Count:

```bash
bash scripts/run_wordcount.sh 1 small
bash scripts/run_wordcount.sh 2 medium
bash scripts/run_wordcount.sh 4 large
```

The first argument specifies the number of workers (1, 2 or 4).

The second argument specifies the dataset (small, medium or large).

Hadoop output is saved in:

```text
results/member2/
├── hadoop_small.tsv
├── hadoop_medium.tsv
└── hadoop_large.tsv
```

## 6. Output Validation

Sequential and Hadoop outputs should contain identical word frequencies.

The output files are sorted alphabetically and use tab-separated values.

To compare results:

```bash
diff -u results/member2/sequential_small.tsv results/member2/hadoop_small.tsv
```

Repeat the comparison for medium and large datasets.

No differences indicate that both implementations produce identical word counts.

## 7. Dependencies

- Python 3
- Hadoop 3.5.0
- Hadoop Streaming
- Docker and Docker Compose
- Bash

## 8. Notes

- The sequential implementation runs locally.
- The MapReduce implementation runs through Hadoop Streaming.
- The mapper and reducer use the same tokenization rules as the sequential implementation.
- Hadoop input and output directories are stored in HDFS.
- Execution results are stored locally in `results/member2/`.
