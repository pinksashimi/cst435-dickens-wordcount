# CST435 · Distributed Word Frequency Analysis
Use this repository root as the VS Code workspace. Keep one branch per task and open a pull request to main. Do not edit the smoke examples to implement the assignment.

## First day
Install Python 3 and Git. Clone the private repository and open its root. The small fixture in tests/ works offline. To obtain the full corpus, run from the root

    python3 scripts/download_dataset.py

On Windows use py -3 instead of python3. Use Git Bash or WSL for shell scripts. Check that the tracked metadata has no unexpected changes. On macOS verify the original manifest from the repository root after downloading

    git show HEAD:dataset/metadata/checksums.sha256 | (cd dataset/raw && shasum -a 256 -c -)

Source https://huggingface.co/datasets/contextlab/dickens-corpus
The pinned revision is in dataset/metadata/revision.txt. Expect 14 books, 18,205,497 bytes and 3,355,189 tokens under the proposed rule. Never commit raw books or repeat copies.

## Proposed shared interface
Use UTF-8 and re.findall(r"[a-z]+", line.lower()). Keep stopwords and split apostrophes and hyphens. Aggregate all books. Emit one lowercase word, a tab and the integer count per line. No headers. Keep diagnostic messages on stderr. Combine all part-* files before comparing. Ignore row order and reject duplicate output keys. HDFS input is /user/hadoop/dickens/input/original. Use a fresh output path under /user/hadoop/dickens/output for each run.

## Parallel tasks
- Member 1 owns docker/ and deployment. Run integration on the designated Mac, including a real single-container baseline, then support the recorded demo. Document environment and limitations.
- Member 2 owns src/sequential/wordcount.py (takes a directory, prints TSV), src/mapreduce/mapper.py and reducer.py (stdin to stdout), and scripts/run_wordcount.sh (worker count, HDFS input, fresh output). Implement and test with the fixture first. Report sections 1 and 5.
- Member 3 owns tests/, scripts/validate.py and optional workload generation. Add edge cases for punctuation, blank input, repeated keys and mixed case. Compare full per-word counts for sequential and all distributed outputs. Document any repeated corpora separately. Report sections 4 and 6.
- Member 4 owns benchmark/. Agree a timing boundary before running. Record configuration, trial, dataset bytes, elapsed seconds and validation status. Use repeated runs on one host, separate startup/upload from processing, and label baseline and worker scaling separately. Report sections 7–9.

## Local test after Member 2 adds code
Run from the root in Bash

    set -o pipefail
    python3 src/sequential/wordcount.py tests/input | LC_ALL=C sort | diff -u tests/expected.tsv -
    python3 src/mapreduce/mapper.py < tests/input/sample.txt | LC_ALL=C sort | python3 src/mapreduce/reducer.py | LC_ALL=C sort | diff -u tests/expected.tsv -

Both should exit 0 with no diff. These examples do not measure performance.

## Hadoop host only
Docker Desktop with Compose and Bash are required here. Docker volumes and HDFS do not transfer through Git. Aida already has the three clusters. Do not run deploy_dickens.sh on a new clone until all three Compose projects exist. It switches between projects and stops the others, so finish active jobs first. If the working folder changes, recreate the containers with the same project names and volumes to refresh the bind mount. Never use down -v. From docker/ on the designated host, with other configurations stopped, for the one-worker project

    docker compose -p wc1 up -d --no-build namenode resourcemanager worker1 history
    docker compose -p wc1 exec -T namenode ls /project/src
    docker compose -p wc1 exec -T namenode hdfs dfs -count /user/hadoop/dickens/input/original

Include worker2 for wc2 and worker2 worker3 worker4 for wc4. Wait for safe mode OFF and the expected active workers before submitting jobs. On fresh machines docker build -t cst435-hadoop:3.5.0 . is needed first. The original start_cluster.sh is supplied for reference and removes other projects' containers. The team does not need to run it for local Python development.
