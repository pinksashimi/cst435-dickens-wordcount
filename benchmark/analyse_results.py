#!/usr/bin/env python3
"""Turn results/raw_results.csv into results/comparison/summary.csv (avg, std, speedup, efficiency, throughput)."""
import pandas as pd
from pathlib import Path

RAW, OUT = Path("results/raw_results.csv"), Path("results/comparison")
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW)
measured = df[df.phase == "measured"]
failed = measured[measured.status != "ok"].groupby(["config", "size"]).size().rename("failed_runs")
ok = measured[measured.status == "ok"]

g = ok.groupby(["config", "workers", "size"]).agg(
    size_mb=("size_mb", "first"), runs=("time_s", "count"),
    avg_time_s=("time_s", "mean"), std_time_s=("time_s", "std"),
    avg_peak_cpu_pct=("peak_cpu_pct", "mean"), avg_peak_mem_mb=("peak_mem_mb", "mean"),
    map_tasks=("map_tasks", "mean"), reduce_tasks=("reduce_tasks", "mean"),
    failed_tasks=("failed_tasks", "sum")).reset_index()
g = g.merge(failed.reset_index(), on=["config", "size"], how="left").fillna({"failed_runs": 0})

seq = g[g.config == "sequential"].set_index("size")["avg_time_s"]
h1 = g[g.config == "hadoop_1"].set_index("size")["avg_time_s"]
is_h = g.config != "sequential"

g["speedup_vs_seq"] = g["size"].map(seq) / g["avg_time_s"]                       # S_p = T_seq / T_p
g["hadoop_scalability"] = (g["size"].map(h1) / g["avg_time_s"]).where(is_h)       # T_1worker / T_p workers
g["efficiency_pct"] = (g["hadoop_scalability"] / g["workers"] * 100).where(is_h)  # S_p^Hadoop / p * 100
g["throughput_mb_s"] = g["size_mb"] / g["avg_time_s"]                             # MB / s

order = {"sequential": 0, "hadoop_1": 1, "hadoop_2": 2, "hadoop_4": 3}
sizes = {"small": 0, "medium": 1, "large": 2}
g = g.sort_values(by=["size", "config"], key=lambda s: s.map(order if s.name == "config" else sizes)).round(3)
g.to_csv(OUT / "summary.csv", index=False)
print(g.to_string(index=False))
print(f"\nSaved {OUT / 'summary.csv'}")
