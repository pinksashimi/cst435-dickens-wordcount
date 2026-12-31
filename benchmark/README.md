# Benchmark (Member 4)

Compares sequential vs Hadoop MapReduce with 1, 2 and 4 workers on Small / Medium / Large datasets.
Run everything from the repo root. On macOS or Linux use `python3` instead of `python`.

## Before the first run
- `python -m pip install -r benchmark/requirements.txt`
- `src/sequential/wordcount.py`, `src/mapreduce/mapper.py` and `src/mapreduce/reducer.py` must exist.
- The image `cst435-hadoop:3.5.0` must be built.
- The datasets must be generated and uploaded to each cluster (`bash scripts/upload_datasets.sh <1|2|4>`).

## 1. Test the scripts (fake word counter, no Hadoop needed)
    python benchmark/benchmark.py --fake --runs 2                 # writes to results/fake

## 2. Pilot
    python benchmark/benchmark.py --sizes small --runs 1 --warmups 0 --results results/pilot

Also try one large run before a full session, because memory problems may only appear on Large:

    python benchmark/benchmark.py --configs sequential hadoop_1 --sizes large --runs 1 --warmups 0 --results results/pilot

## 3. Official runs (one computer only)
    python benchmark/benchmark.py --results results/official      # 12 combos x (1 warm-up + 5 measured)

The reported results were measured on one Windows 11 laptop (Intel i5-12500H, 16 GB RAM, Docker Desktop with WSL 2) and took about 4.5 hours. Keep the computer plugged in, stop it from sleeping and close other apps. If the run is interrupted, use the same command again: finished runs are skipped.

## 4. Analyse and plot
    python benchmark/analyse_results.py results/official
    python benchmark/plot_results.py results/official

## What benchmark.py does
- Switches clusters itself: it stops the other `wcN` projects (volumes are kept), starts the one it needs and waits until it is ready. Do not run other Hadoop jobs at the same time.
- Runs the sequential program in a standalone container (same image, no network, project mounted read-only).
- Times only the word-count command. Cluster start-up, fetching the output and validation are not timed.
- Shuffles the measured trials within each configuration (`--seed 435`; `--no-shuffle` to disable).
- Validates every output with `scripts/validate.py` against the first sequential output of the same size.
- Samples CPU and memory of the running containers with `docker stats` (`--stats host` = whole machine). 100% CPU = one core.
- Uses the same Hadoop job settings for every worker count (`JOB_SETTINGS` in `benchmark.py`). The reducer shuffle buffer is 30% of the heap, because the default 70% ran out of memory on Large.

## Outputs (in the `--results` folder, not committed)
- `raw_results.csv` - every run
- `raw/<config>_<size>_<phase><n>/` - `output/part-00000`, `job.log`, `validation.log`
- `reference/<size>.tsv` - sequential reference counts
- `comparison/summary.csv` and 6 graphs (PNG)
