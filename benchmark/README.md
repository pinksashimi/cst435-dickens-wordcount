# Benchmark (Member 4)

Compares sequential vs Hadoop MapReduce with 1, 2 and 4 workers on Small / Medium / Large datasets.

## Setup
    pip install -r benchmark/requirements.txt

## 1. Edit the CONFIG section at the top of `benchmark.py`
Dataset paths, container name, `SEQ_CMD`, `HADOOP_CMD`, `HADOOP_FETCH`, `WORKER_SETUP`.

## 2. Test the pipeline (fake word counter, no Hadoop needed)
    python benchmark/benchmark.py --fake --runs 2

## 3. Real experiment (run from repo root, on the designated machine)
    python benchmark/benchmark.py --sizes small --runs 1     # pilot
    python benchmark/benchmark.py                            # 12 combos x (1 warm-up + 5 measured)

## 4. Analyse and plot
    python benchmark/analyse_results.py
    python benchmark/plot_results.py

## Outputs
- `results/raw_results.csv` - every run (time, status, CPU, memory, tasks)
- `results/raw/<config>_<size>_<phase><n>/output/part-00000` - word-count output of every run. Give Member 3 the `output` folder, e.g. `python3 scripts/validate.py reference.tsv results/raw/hadoop_2_small_measured1/output`
- `results/comparison/summary.csv` and 5 graphs (PNG)

Delete `results/` before the official run if it contains fake-mode data.
