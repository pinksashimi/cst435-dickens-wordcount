#!/usr/bin/env python3
"""
Benchmark: sequential vs Hadoop MapReduce (1, 2, 4 workers) on Small/Medium/Large data.
Run from the repo root:
    python benchmark/benchmark.py --fake --runs 2        # test the pipeline with a fake word counter
    python benchmark/benchmark.py                        # real experiment (after editing CONFIG below)
Only the processing command is timed. Cluster setup, fetching output from HDFS are NOT timed.
"""
import argparse, csv, os, re, subprocess, sys, threading, time
from datetime import datetime
from pathlib import Path

# ======================= EDIT THIS SECTION =======================
# size -> local FOLDER (made by scripts/generate_datasets.py) + HDFS folder (made by scripts/upload_datasets.sh)
# Check the real local folder names on your laptop (e.g. run: dir /s /b /ad dataset) and fix the "local" values.
DATASETS = {
    "small":  {"local": "dataset/processed/small",  "hdfs": "/user/hadoop/dickens/input/small"},
    "medium": {"local": "dataset/processed/medium", "hdfs": "/user/hadoop/dickens/input/medium"},
    "large":  {"local": "dataset/processed/large",  "hdfs": "/user/hadoop/dickens/input/large"},
}
CONTAINER = "hadoop-master"        # Member 1's master container name

# Placeholders {input} {output} {hdfs_input} {hdfs_output} {container} are filled automatically.
# Replace with the EXACT commands from Member 2.
SEQ_CMD = 'python src/sequential/wordcount.py "{input}" "{output}"'   # check Member 2\'s real arguments
HADOOP_CMD = ('docker exec {container} hadoop jar hadoop-streaming.jar '
              '-input {hdfs_input} -output {hdfs_output} '
              '-mapper mapper.py -reducer reducer.py -files mapper.py,reducer.py')
# Untimed step: copy the HDFS result to a local file so Member 3 can validate it.
HADOOP_FETCH = 'docker exec {container} hdfs dfs -cat {hdfs_output}/part-* > "{output}"'   # no single quotes: works on Windows cmd
# Untimed step run once when switching to a worker count (e.g. docker compose scale). "" = already set up.
WORKER_SETUP = {1: "", 2: "", 4: ""}
# =================================================================

CONFIGS = {"sequential": 0, "hadoop_1": 1, "hadoop_2": 2, "hadoop_4": 4}   # name -> workers
RAW_DIR = Path("results/raw")
CSV_PATH = Path("results/raw_results.csv")
FIELDS = ["timestamp", "config", "workers", "size", "size_mb", "phase", "run", "time_s", "status",
          "peak_cpu_pct", "peak_mem_mb", "map_tasks", "reduce_tasks", "failed_tasks", "output_file"]


def input_files(path):
    p = Path(path)
    return sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]


def fake_count(inp, out, workers):
    """Stand-in word counter used by --fake. Sleeps a bit to mimic Hadoop overhead / parallelism."""
    from collections import Counter
    c = Counter()
    for fp in input_files(inp):
        with open(fp, encoding="utf-8", errors="ignore") as f:
            for line in f:
                c.update(re.findall(r"[a-z]+", line.lower()))
    if workers:
        time.sleep(1.5 + 2.0 / workers)
    with open(out, "w", encoding="utf-8") as f:
        for w, n in sorted(c.items()):
            f.write(f"{w}\t{n}\n")


class Sampler(threading.Thread):
    """Samples machine-wide CPU% and memory growth while a run is going."""
    def __init__(self):
        super().__init__(daemon=True)
        import psutil
        self.ps, self.stop_flag = psutil, threading.Event()
        self.base_mem = psutil.virtual_memory().used
        self.peak_cpu, self.peak_mem = 0.0, 0.0

    def run(self):
        while not self.stop_flag.is_set():
            self.peak_cpu = max(self.peak_cpu, self.ps.cpu_percent(interval=0.5))
            self.peak_mem = max(self.peak_mem, (self.ps.virtual_memory().used - self.base_mem) / 1048576)

    def stop(self):
        self.stop_flag.set(); self.join()


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def counter(text, name):
    m = re.search(rf"{name}=(\d+)", text)
    return int(m.group(1)) if m else 0


def one_run(config, workers, size, phase, run_no, fake):
    ds = DATASETS[size]
    tag = f"{config}_{size}_{phase}{run_no}"
    out_dir = RAW_DIR / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "output").mkdir(exist_ok=True)
    local_out = out_dir / "output" / "part-00000"      # Member 3: validate.py reference.tsv <this "output" folder>
    hdfs_out = f"/output/{tag}_{int(time.time())}"      # unique HDFS dir every run
    size_mb = sum(f.stat().st_size for f in input_files(ds["local"])) / 1048576
    py = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
    fmt = dict(input=ds["local"], output=local_out, hdfs_input=ds["hdfs"], hdfs_output=hdfs_out, container=CONTAINER)

    if fake:
        cmd = f'{py} --fake-count "{ds["local"]}" "{local_out}" {workers}'
    elif config == "sequential":
        cmd = SEQ_CMD.format(**fmt)
    else:
        cmd = HADOOP_CMD.format(**fmt)

    sampler = Sampler(); sampler.start()
    t0 = time.perf_counter()
    res = sh(cmd)
    elapsed = time.perf_counter() - t0                   # <-- only the processing is timed
    sampler.stop()

    status = "ok" if res.returncode == 0 else "failed"
    log = res.stdout + res.stderr
    (out_dir / "job.log").write_text(log, encoding="utf-8")
    if status == "ok" and config != "sequential" and not fake:      # untimed: fetch result for validation
        if sh(HADOOP_FETCH.format(**fmt)).returncode != 0:
            status = "failed"
    if status == "ok" and not local_out.exists():
        status = "failed"

    return {"timestamp": datetime.now().isoformat(timespec="seconds"), "config": config, "workers": workers,
            "size": size, "size_mb": round(size_mb, 3), "phase": phase, "run": run_no,
            "time_s": round(elapsed, 3), "status": status,
            "peak_cpu_pct": round(sampler.peak_cpu, 1), "peak_mem_mb": round(sampler.peak_mem, 1),
            "map_tasks": counter(log, "Launched map tasks"), "reduce_tasks": counter(log, "Launched reduce tasks"),
            "failed_tasks": counter(log, "Failed map tasks") + counter(log, "Failed reduce tasks")
                            + counter(log, "Killed map tasks") + counter(log, "Killed reduce tasks"),
            "output_file": str(local_out)}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--fake-count":
        fake_count(sys.argv[2], sys.argv[3], int(sys.argv[4])); return
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS), choices=list(CONFIGS))
    ap.add_argument("--sizes", nargs="+", default=list(DATASETS), choices=list(DATASETS))
    ap.add_argument("--runs", type=int, default=5, help="measured runs per combination")
    ap.add_argument("--warmups", type=int, default=1)
    ap.add_argument("--fake", action="store_true", help="use a fake counter to test the pipeline")
    a = ap.parse_args()

    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    new_file = not CSV_PATH.exists()
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        if new_file: w.writeheader()
        for config in a.configs:
            workers = CONFIGS[config]
            if workers and WORKER_SETUP.get(workers) and not a.fake:
                print(f"[setup] {config}"); sh(WORKER_SETUP[workers])
            for size in a.sizes:
                for phase, n in (("warmup", a.warmups), ("measured", a.runs)):
                    for i in range(1, n + 1):
                        r = one_run(config, workers, size, phase, i, a.fake)
                        w.writerow(r); f.flush()
                        print(f"{config:11s} {size:6s} {phase:8s} #{i}  {r['time_s']:8.2f}s  {r['status']}")


if __name__ == "__main__":
    main()
