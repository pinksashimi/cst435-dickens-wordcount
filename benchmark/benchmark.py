#!/usr/bin/env python3
"""
Benchmark: sequential vs Hadoop MapReduce (1, 2, 4 workers) on Small/Medium/Large data.
Run from the repo root (on the Mac use python3):
    python benchmark/benchmark.py --fake --runs 2                               # test pipeline -> results/fake
    python benchmark/benchmark.py --sizes small --runs 1 --results results/pilot   # pilot
    python benchmark/benchmark.py                                               # official runs -> results/
Only the processing command is timed. Cluster start-up, fetching output from HDFS and validation are NOT timed.
Finished runs are skipped, so after an interruption just run the same command again.
"""
import argparse, csv, os, random, re, shutil, subprocess, sys, threading, time
from datetime import datetime
from pathlib import Path

# ======================= EDIT THIS SECTION =======================
# size -> local folder (scripts/generate_datasets.py) + HDFS folder (scripts/upload_datasets.sh)
DATASETS = {
    "small":  {"local": "dataset/processed/small",  "hdfs": "/user/hadoop/dickens/input/small"},
    "medium": {"local": "dataset/processed/medium", "hdfs": "/user/hadoop/dickens/input/medium"},
    "large":  {"local": "dataset/processed/large",  "hdfs": "/user/hadoop/dickens/input/large"},
}
IMAGE = "cst435-hadoop:3.5.0"
SEQ_CONTAINER = "wcseq"            # standalone container for the sequential baseline (created automatically)

# Placeholders {input} {output} {hdfs_input} {hdfs_output} {container} are filled automatically.
# Use double quotes only: single quotes break in Windows cmd.
# Both programs start through "docker exec", so both pay the same Docker overhead.
SEQ_CMD = 'docker exec {container} python3 /project/src/sequential/wordcount.py "/project/{input}" > "{output}"'
# Job settings = Member 1's controlled test (docker/smoke_test_controlled.sh). Same for every worker count.
JOB_SETTINGS = {
    "mapreduce.job.reduces": 2,
    "mapreduce.map.memory.mb": 256,    "mapreduce.map.java.opts": "-Xmx160m",
    "mapreduce.reduce.memory.mb": 256, "mapreduce.reduce.java.opts": "-Xmx160m",
    "mapreduce.task.io.sort.mb": 16,
    "mapreduce.reduce.shuffle.input.buffer.percent": "0.30",   # default 0.70 ran out of heap on Large
    "mapreduce.job.running.map.limit": 4,        # per JOB, so for the whole cluster (not per worker)
    "mapreduce.job.running.reduce.limit": 2,
    "mapreduce.map.speculative": "false", "mapreduce.reduce.speculative": "false",
    "mapreduce.job.reduce.slowstart.completedmaps": "1.0",
}
HADOOP_CMD = ('docker exec {container} hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.5.0.jar '
              + " ".join(f"-D {k}={v}" for k, v in JOB_SETTINGS.items()) +
              ' -files /project/src/mapreduce/mapper.py,/project/src/mapreduce/reducer.py '
              '-mapper "python3 mapper.py" -reducer "python3 reducer.py" '
              '-input {hdfs_input} -output {hdfs_output}')
# Untimed step: copy the HDFS result to a local file so it can be validated.
HADOOP_FETCH = 'docker exec {container} hdfs dfs -cat "{hdfs_output}/part-*" > "{output}"'
# =================================================================

CONFIGS = {"sequential": 0, "hadoop_1": 1, "hadoop_2": 2, "hadoop_4": 4}   # name -> workers
FIELDS = ["timestamp", "order", "config", "workers", "size", "input_bytes", "file_count", "size_mb", "phase", "run",
          "time_s", "status", "application_id", "validation", "stats_source", "avg_cpu_pct", "peak_cpu_pct", "peak_mem_mib",
          "map_tasks", "reduce_tasks", "failed_tasks", "output_file"]
VALIDATE = Path("scripts/validate.py")                 # Member 3's validator
EXPECTED_TOKENS = {"small": 3355189, "medium": 16775945, "large": 33551890}
EXPECTED_UNIQUE = 35012
COMPOSE = ["docker", "compose", "-f", "docker/compose.yaml"]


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


class HostSampler(threading.Thread):
    """Whole-machine CPU% and memory growth (psutil). Used by --fake and --stats host."""
    def __init__(self):
        super().__init__(daemon=True)
        import psutil
        self.ps, self.stop_flag = psutil, threading.Event()
        self.base_mem = psutil.virtual_memory().used
        self.cpu, self.mem = [], []
        self.start()

    def run(self):
        while not self.stop_flag.is_set():
            self.cpu.append(self.ps.cpu_percent(interval=0.5))
            self.mem.append((self.ps.virtual_memory().used - self.base_mem) / 1048576)

    def begin(self):
        self.cpu.clear(); self.mem.clear()

    def stop(self):
        self.stop_flag.set(); self.join()


class DockerSampler(threading.Thread):
    """CPU% and memory summed over the given containers, about once a second (docker stats).
    100% CPU = one full core. Memory is total use, including the idle Hadoop daemons."""
    UNITS = {"B": 1 / 1048576, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024}

    def __init__(self, names):
        super().__init__(daemon=True)
        self.names, self.latest, self.cpu, self.mem = set(names), {}, [], []
        self.ready = threading.Event()
        self.proc = subprocess.Popen(
            ["docker", "stats", "--format", "{{.Name}};{{.CPUPerc}};{{.MemUsage}}", *names],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        self.start()

    def run(self):
        for line in self.proc.stdout:
            m = re.search(r"([\w.-]+);([\d.]+)%;([\d.]+)([KMG]?i?B)", re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line))
            if not m:
                continue
            self.latest[m[1]] = (float(m[2]), float(m[3]) * self.UNITS.get(m[4], 0))
            if self.names <= set(self.latest):             # one full round: every container reported
                self.cpu.append(sum(c for c, _ in self.latest.values()))
                self.mem.append(sum(x for _, x in self.latest.values()))
                self.latest = {}
                self.ready.set()

    def begin(self):
        """Wait (untimed) until docker stats is delivering, then forget the idle samples."""
        self.ready.wait(15)
        self.cpu.clear(); self.mem.clear()

    def stop(self):
        self.proc.terminate(); self.proc.wait(); self.join()


def sh(cmd):
    """Run a command (string = through the shell, list = directly) and capture its text output."""
    return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def must(cmd, what):
    r = sh(cmd)
    if r.returncode != 0:
        sys.exit(f"ERROR: {what}\n{r.stdout}{r.stderr}")
    return r.stdout


def container_for(workers):
    """1 -> wc1-namenode-1, 2 -> wc2-namenode-1, 4 -> wc4-namenode-1, 0 -> the sequential container."""
    return f"wc{workers}-namenode-1" if workers else SEQ_CONTAINER


def running(prefix):
    return [n for n in must(["docker", "ps", "--format", "{{.Names}}"], "Docker is not running").split()
            if n.startswith(prefix)]


def cluster_ready(workers):
    c = container_for(workers)
    # quick checks first; each hdfs/yarn command takes a few seconds
    return (f"Live datanodes ({workers})" in sh(["docker", "exec", c, "hdfs", "dfsadmin", "-report"]).stdout
            and re.search(rf"Total Nodes:\s*{workers}\s", sh(["docker", "exec", c, "yarn", "node", "-list"]).stdout)
            and "Safe mode is OFF" in sh(["docker", "exec", c, "hdfs", "dfsadmin", "-safemode", "get"]).stdout)


def setup(workers, sizes):
    """UNTIMED. Leave only the containers this configuration needs running. HDFS volumes are never deleted."""
    print(f"[setup] {'cluster wc' + str(workers) if workers else 'sequential container'} ...", flush=True)
    for n in (1, 2, 4):
        if n != workers and running(f"wc{n}-"):
            must([*COMPOSE, "-p", f"wc{n}", "down"], f"could not stop wc{n}")
    sh(["docker", "rm", "-f", SEQ_CONTAINER])
    c = container_for(workers)
    if not workers:
        must(["docker", "run", "-d", "--init", "--name", c, "--network", "none", "-v", f"{Path.cwd()}:/project:ro",
              IMAGE, "sleep infinity"], "could not start the sequential container")
        must(["docker", "exec", c, "test", "-f", "/project/src/sequential/wordcount.py"], "wordcount.py is missing")
        return
    services = ["namenode", "resourcemanager", *(f"worker{i}" for i in range(1, workers + 1)), "history"]
    must([*COMPOSE, "-p", f"wc{workers}", "up", "-d", "--no-build", *services], f"could not start wc{workers}")
    deadline = time.time() + 240
    while not cluster_ready(workers):
        if time.time() > deadline:
            sys.exit(f"ERROR: wc{workers} not ready after 4 minutes. Check: docker compose -p wc{workers} logs")
        time.sleep(3)
    for f in ("mapper.py", "reducer.py"):
        must(["docker", "exec", c, "test", "-f", f"/project/src/mapreduce/{f}"], f"src/mapreduce/{f} is missing")
    for size in sizes:                                 # the HDFS copy must match the local dataset
        files = input_files(DATASETS[size]["local"])
        got = must(["docker", "exec", c, "hdfs", "dfs", "-count", DATASETS[size]["hdfs"]],
                   f"{size} is not in HDFS. Run: bash scripts/upload_datasets.sh {workers}").split()
        if got[1:3] != [str(len(files)), str(sum(f.stat().st_size for f in files))]:
            sys.exit(f"ERROR: {size} in HDFS differs from the local dataset. "
                     f"Run: bash scripts/upload_datasets.sh {workers}")


def counter(text, name):
    m = re.search(rf"{name}=(\d+)", text)
    return int(m.group(1)) if m else 0


def one_run(config, workers, size, phase, run_no, fake, order, results, stats):
    ds = DATASETS[size]
    tag = f"{config}_{size}_{phase}{run_no}"
    out_dir = results / "raw" / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "output").mkdir(exist_ok=True)
    local_out = out_dir / "output" / "part-00000"      # Member 3: validate.py reference.tsv <this "output" folder>
    local_out.unlink(missing_ok=True)                   # an old output must never hide a failed run
    hdfs_out = f"/user/hadoop/dickens/output/bench_{tag}_{int(time.time())}"      # unique HDFS dir every run
    files = input_files(ds["local"])
    input_bytes = sum(f.stat().st_size for f in files)
    size_mb = input_bytes / 1_000_000                    # MB = 10^6 bytes, as in the report
    py = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
    fmt = dict(input=ds["local"], output=local_out, hdfs_input=ds["hdfs"], hdfs_output=hdfs_out,
               container=container_for(workers))

    if fake:
        cmd = f'{py} --fake-count "{ds["local"]}" "{local_out}" {workers}'
    elif config == "sequential":
        cmd = SEQ_CMD.format(**fmt)
    else:
        cmd = HADOOP_CMD.format(**fmt)

    if stats == "docker":
        sampler = DockerSampler(running(f"wc{workers}-") if workers else [SEQ_CONTAINER])
    else:
        sampler = HostSampler()
    sampler.begin()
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

    # Untimed correctness check of THIS run's output (reference = first good sequential output for this size)
    validation = "not_run"
    ref = results / "reference" / f"{size}.tsv"
    if status == "ok" and config == "sequential" and not ref.exists():
        ref.parent.mkdir(parents=True, exist_ok=True); shutil.copy(local_out, ref)
    if status == "ok" and VALIDATE.exists() and ref.exists():
        vcmd = (f'"{sys.executable}" "{VALIDATE}" "{ref}" "{out_dir / "output"}" '
                f'--expected-tokens {EXPECTED_TOKENS[size]} --expected-unique {EXPECTED_UNIQUE}')
        v = sh(vcmd)
        validation = "pass" if v.returncode == 0 else "fail"
        (out_dir / "validation.log").write_text(v.stdout + v.stderr, encoding="utf-8")
    m = re.search(r"application_\d+_\d+", log)

    return {"timestamp": datetime.now().isoformat(timespec="seconds"), "order": order, "config": config,
            "workers": workers, "size": size, "input_bytes": input_bytes, "file_count": len(files),
            "size_mb": round(size_mb, 3), "phase": phase, "run": run_no,
            "time_s": round(elapsed, 3), "status": status,
            "application_id": m.group(0) if m else "", "validation": validation,
            "stats_source": stats,
            "avg_cpu_pct": round(sum(sampler.cpu) / len(sampler.cpu), 1) if sampler.cpu else "",
            "peak_cpu_pct": round(max(sampler.cpu), 1) if sampler.cpu else "",
            "peak_mem_mib": round(max(sampler.mem), 1) if sampler.mem else "",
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
    ap.add_argument("--no-shuffle", action="store_true", help="keep a fixed trial order (default: shuffled)")
    ap.add_argument("--seed", type=int, default=435, help="seed for the shuffled order (recorded for the report)")
    ap.add_argument("--stats", choices=["docker", "host"], default="docker",
                    help="docker = per-container docker stats (default), host = whole machine via psutil")
    ap.add_argument("--results", type=Path, help="output folder (default: results, or results/fake with --fake)")
    a = ap.parse_args()
    results = a.results or Path("results/fake" if a.fake else "results")
    stats = "host" if a.fake else a.stats

    results.mkdir(parents=True, exist_ok=True)
    csv_path = results / "raw_results.csv"
    done = set()
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = csv.DictReader(f)
            if rows.fieldnames != FIELDS:
                sys.exit(f"ERROR: {csv_path} has old columns. Move it away or use --results.")
            done = {(r["config"], r["size"], r["phase"], int(r["run"])) for r in rows
                    if r["status"] == "ok" and r["validation"] != "fail"}
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        if f.tell() == 0: w.writeheader(); f.flush()
        for config in a.configs:
            workers = CONFIGS[config]
            # one warm-up per dataset first, then the measured trials of all datasets in shuffled order
            plan = [(size, "warmup", i) for size in a.sizes for i in range(1, a.warmups + 1)]
            measured = [(size, "measured", i) for size in a.sizes for i in range(1, a.runs + 1)]
            if not a.no_shuffle:
                random.Random(f"{a.seed}-{config}").shuffle(measured)      # same order if run again
            todo = [(n, t) for n, t in enumerate(plan + measured, 1) if (config, *t) not in done]
            if len(todo) < len(plan + measured):
                print(f"{config}: skipping {len(plan + measured) - len(todo)} finished run(s) in {csv_path}")
            if not todo:
                continue
            if not a.fake:
                setup(workers, a.sizes)
            for order, (size, phase, i) in todo:                           # order = position in this session
                r = one_run(config, workers, size, phase, i, a.fake, order, results, stats)
                w.writerow(r); f.flush()
                print(f"{config:11s} {size:6s} {phase:8s} #{i}  {r['time_s']:8.2f}s  {r['status']}  "
                      f"valid={r['validation']}", flush=True)
    if not a.fake:
        sh(["docker", "rm", "-f", SEQ_CONTAINER])

if __name__ == "__main__":
    main()
