# CST435 – Distributed Word Frequency Analysis

A comparison of sequential word frequency counting and distributed Hadoop MapReduce processing using the Charles Dickens Corpus.

This project evaluates word-count processing across different execution environments and Hadoop cluster configurations. It includes a sequential Python implementation, a Hadoop Streaming implementation, dataset validation, and performance benchmarking.

## 1. Project Overview

The project compares:

- **Sequential processing:** A Python word-count program that processes the corpus locally.
- **Distributed processing:** A Python Mapper and Reducer executed through Hadoop Streaming.
- **Hadoop configurations:** Three Docker-based clusters with 1, 2, and 4 workers.
- **Performance evaluation:** Comparison of execution time across dataset sizes and processing configurations.

The project uses Apache Hadoop 3.5.0, Docker Compose, and Python 3.

## 2. Repository Structure

The repository is organised into the following main directories:

| Directory | Purpose |
|---|---|
| `docker/` | Dockerfiles and Hadoop cluster deployment configurations |
| `src/sequential/` | Sequential Python word-count implementation |
| `src/mapreduce/` | Hadoop Streaming Mapper and Reducer |
| `scripts/` | Dataset retrieval, workload generation, validation, and execution scripts |
| `tests/` | Test fixtures, expected outputs, and functional validation |
| `benchmark/` | Benchmarking scripts and performance results |
| `dataset/metadata/` | Dataset revision information and checksum manifest |

Use the repository root as the VS Code workspace. Keep one branch per task and submit a pull request before merging changes into `main`. Do not modify the smoke-test examples to implement the assignment.

## 3. Development Environment

### Software and tools

- Apache Hadoop 3.5.0
- Docker and Docker Compose
- Python 3
- Hadoop Streaming
- Git and GitHub
- Visual Studio Code

### Development and testing machines

The initial Hadoop infrastructure was developed on an Apple MacBook Pro M1 with 8 GB RAM. Docker Desktop was configured with 5 CPUs and approximately 4.297 GiB of memory.

Final integration, functional testing, and official benchmarking were conducted on the designated group benchmarking machine. Its environment was:

- ASUS Vivobook X1605ZA
- Intel Core i5-12500H
- 16 GB RAM
- Windows 11 with WSL2
- Docker Engine 29.10.2
- Docker allocation: 16 CPUs and approximately 7.6 GiB RAM

## 4. Dataset

The project uses the Charles Dickens Corpus from ContextLab on Hugging Face.

Dataset source:  
https://huggingface.co/datasets/contextlab/dickens-corpus

The pinned dataset revision is recorded in:

`dataset/metadata/revision.txt`

The original dataset contains 14 text files.

| Workload | Number of files | Dataset size |
|---|---:|---:|
| Small (1×) | 14 | 18,205,497 bytes |
| Medium (5×) | 70 | 91,027,485 bytes |
| Large (10×) | 140 | 182,054,970 bytes |

The proposed tokenisation rule produces approximately 3,355,189 tokens for the original corpus.

### Download the dataset

From the repository root, run:

```bash
python3 scripts/download_dataset.py
```

On Windows, use:

```bash
py -3 scripts/download_dataset.py
```

The original dataset checksum manifest is stored at:

`dataset/metadata/checksums.sha256`

On macOS, verify the downloaded original files from the repository root:

```bash
git show HEAD:dataset/metadata/checksums.sha256 | (cd dataset/raw && shasum -a 256 -c -)
```

Do not commit the raw books or repeated workload copies to Git.

## 5. Word-Count Processing Specification

Both implementations follow the same word-count rules to ensure a fair comparison.

### Tokenisation

```python
re.findall(r"[a-z]+", line.lower())
```

The rules are:

- Convert all words to lowercase.
- Extract alphabetic sequences using the specified regular expression.
- Keep stopwords.
- Split apostrophes and hyphens into separate alphabetic tokens.
- Aggregate word frequencies across all input books.

### Output format

Each output line contains:

```text
word<TAB>count
```

For example:

```text
cloud    16
computing    16
hadoop    8
```

There are no headers. Diagnostic messages must be written to stderr rather than stdout.

Before comparing results, combine all `part-*` output files. Ignore row ordering but reject duplicate output keys.

### HDFS paths

- Input: `/user/hadoop/dickens/input/original`
- Output: `/user/hadoop/dickens/output`

Use a fresh output directory for every Hadoop run because Hadoop does not allow an existing output directory to be reused.

## 6. Hadoop Cluster Configuration

The Hadoop environment uses Docker Compose and a custom Docker image:

`cst435-hadoop:3.5.0`

Three cluster configurations are provided:

| Configuration | Workers | Total containers |
|---|---:|---:|
| `wc1` | 1 | 4 |
| `wc2` | 2 | 5 |
| `wc4` | 4 | 7 |

Each configuration includes:

- NameNode for HDFS metadata management.
- DataNodes for distributed data storage.
- ResourceManager for YARN resource management.
- NodeManagers for worker resource management.
- JobHistory Server for completed job information.

The worker containers run both DataNode and NodeManager services.

### Important deployment notes

- Docker volumes and HDFS data are stored locally and are not transferred through Git.
- The three Compose projects must be created on the designated Hadoop host.
- Do not run `deploy_dickens.sh` on a new clone until all three Compose projects exist.
- The deployment script switches between projects and stops the other configurations. Finish active jobs before switching.
- If the working directory changes, recreate the containers with the same project names and volumes to refresh the bind mount.
- Never use `docker compose down -v`, as this removes the associated volumes.
- On a fresh machine, build the custom image before deployment.

```bash
cd docker
docker build -t cst435-hadoop:3.5.0 .
```

### Starting the one-worker cluster

From the `docker/` directory:

```bash
docker compose -p wc1 up -d --no-build namenode resourcemanager worker1 history
```

Check that the project source is mounted:

```bash
docker compose -p wc1 exec -T namenode ls /project/src
```

Check the original HDFS input:

```bash
docker compose -p wc1 exec -T namenode hdfs dfs -count /user/hadoop/dickens/input/original
```

For the two-worker cluster, include `worker2`:

```bash
docker compose -p wc2 up -d --no-build namenode resourcemanager worker1 worker2 history
```

For the four-worker cluster, include `worker2`, `worker3`, and `worker4`:

```bash
docker compose -p wc4 up -d --no-build namenode resourcemanager worker1 worker2 worker3 worker4 history
```

Before submitting jobs, wait until HDFS safe mode is OFF and the expected number of workers is active.

The original `start_cluster.sh` is retained for reference. It stops containers from other projects, so it is not required for local Python development.

## 7. Local Functional Testing

The small fixture in `tests/` can be used offline.

After the sequential and MapReduce implementations are available, run the following commands from the repository root in Bash:

```bash
set -o pipefail
python3 src/sequential/wordcount.py tests/input | LC_ALL=C sort | diff -u tests/expected.tsv -
```

Test the Mapper and Reducer:

```bash
python3 src/mapreduce/mapper.py < tests/input/sample.txt | LC_ALL=C sort | python3 src/mapreduce/reducer.py | LC_ALL=C sort | diff -u tests/expected.tsv -
```

Both commands should exit with status `0` and produce no differences.

These commands are functional tests only and must not be used as performance measurements.

## 8. Validation

Validation checks are performed to ensure the dataset and distributed processing results are reliable.

The validation process includes:

- Checking the expected number of input files.
- Verifying dataset byte counts.
- Checking SHA-256 checksums.
- Comparing sequential and distributed word-count outputs.
- Checking for missing or duplicate output keys.
- Confirming that the HDFS input is available before execution.

The infrastructure verification covers all nine combinations of the three dataset sizes and three Hadoop cluster configurations.

## 9. Benchmarking

Benchmarking compares the sequential implementation with the Hadoop MapReduce implementation using the small, medium, and large workloads.

The Hadoop configurations are evaluated using 1, 2, and 4 workers.

For fair comparison:

- Run repeated trials on the same designated host.
- Record the hardware and software configuration.
- Record dataset size and elapsed execution time.
- Separate startup and dataset upload time from processing time.
- Validate the output of each run.
- Report the sequential baseline separately from Hadoop worker scaling.

The results are used to evaluate the performance differences between local sequential processing and distributed MapReduce processing.

## 10. Team Responsibilities

| Member | Responsibility | Main contribution |
|---|---|---|
| Aida Nurdini | Cloud Infrastructure & Hadoop Deployment | Docker environment, Hadoop cluster configurations, deployment and infrastructure verification |
| Khairina Batrisyia | Algorithm & Implementation | Sequential word count, Mapper, Reducer and execution script |
| Syafina | Dataset & Functional Testing | Dataset preparation, workload generation and output validation |
| Nurhadfina | Benchmarking & Performance Analysis | Benchmark execution, timing analysis and performance comparison |

## 11. General Notes

- Use the repository root as the VS Code workspace.
- Keep task-related changes in separate branches.
- Open pull requests before merging into `main`.
- Do not commit raw dataset files, repeated corpus copies, private credentials, Docker volumes, or unnecessary logs.
- Use fresh HDFS output directories for every Hadoop execution.
- Ensure that both implementations follow the same tokenisation and output specifications.
- Validate output correctness before accepting benchmark results.
