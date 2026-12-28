#!/usr/bin/env python3
"""Draw the 5 required graphs and the grouped report chart from results/comparison/summary.csv into results/comparison/."""
import sys
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "results") / "comparison"   # optional: results folder
df = pd.read_csv(OUT / "summary.csv")
SIZES = [s for s in ["small", "medium", "large"] if s in set(df["size"])]
COL = {"small": "tab:blue", "medium": "tab:orange", "large": "tab:green"}
NAME = {"small": "Original", "medium": "5x", "large": "10x"}      # workload names used in the report
H = df[df.config != "sequential"]
WORKERS = sorted(H.workers.unique())


def save(name):
    plt.tight_layout(); plt.savefig(OUT / name, dpi=200); plt.close()


# 1. Execution time vs worker count (dashed = sequential baseline)
plt.figure(figsize=(7, 4.5))
for s in SIZES:
    d = H[H["size"] == s].sort_values("workers")
    plt.errorbar(d.workers, d.avg_time_s, yerr=d.std_time_s, marker="o", capsize=3, color=COL[s], label=f"Hadoop - {NAME[s]}")
    sq = df[(df.config == "sequential") & (df["size"] == s)]
    if len(sq): plt.axhline(sq.avg_time_s.iloc[0], ls="--", color=COL[s], alpha=.6, label=f"Sequential - {NAME[s]}")
plt.xticks(WORKERS); plt.xlabel("Number of workers"); plt.ylabel("Average execution time (s)")
plt.title("Execution time vs worker count"); plt.legend(fontsize=7); plt.grid(alpha=.3); save("1_time_vs_workers.png")

# 2. Speedup vs worker count (left: vs sequential, right: Hadoop scalability vs 1 worker)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
for s in SIZES:
    d = H[H["size"] == s].sort_values("workers")
    ax[0].plot(d.workers, d.speedup_vs_seq, marker="o", color=COL[s], label=NAME[s])
    ax[1].plot(d.workers, d.hadoop_scalability, marker="o", color=COL[s], label=NAME[s])
ax[0].axhline(1, ls="--", color="grey"); ax[0].set_title("Speedup vs sequential ($T_{seq}/T_p$)")
ax[1].plot(WORKERS, WORKERS, ls="--", color="grey", label="ideal"); ax[1].set_title("Hadoop scalability ($T_{1}/T_p$)")
for a in ax: a.set_xticks(WORKERS); a.set_xlabel("Number of workers"); a.set_ylabel("Speedup"); a.legend(); a.grid(alpha=.3)
save("2_speedup_vs_workers.png")

# 3. Efficiency vs worker count
plt.figure(figsize=(7, 4.5))
for s in SIZES:
    d = H[H["size"] == s].sort_values("workers")
    plt.plot(d.workers, d.efficiency_pct, marker="o", color=COL[s], label=NAME[s])
plt.axhline(100, ls="--", color="grey", label="ideal (100%)")
plt.xticks(WORKERS); plt.xlabel("Number of workers"); plt.ylabel("Efficiency (%)")
plt.title("Worker scaling efficiency"); plt.legend(); plt.grid(alpha=.3); save("3_efficiency_vs_workers.png")

# 4. Throughput vs dataset size
plt.figure(figsize=(7, 4.5))
for c in df.config.unique():
    d = df[df.config == c].sort_values("size_mb")
    plt.plot(d.size_mb, d.throughput_mb_s, marker="o", label=c)
plt.xlabel("Dataset size (MB)"); plt.ylabel("Throughput (MB/s)")
plt.title("Throughput vs dataset size"); plt.legend(); plt.grid(alpha=.3); save("4_throughput_vs_size.png")

# 5. Memory consumption vs worker count
plt.figure(figsize=(7, 4.5))
for s in SIZES:
    d = H[H["size"] == s].sort_values("workers")
    plt.plot(d.workers, d.avg_peak_mem_mib, marker="o", color=COL[s], label=NAME[s])
plt.xticks(WORKERS); plt.xlabel("Number of workers"); plt.ylabel("Peak memory, all containers (MiB)")
plt.title("Memory consumption vs worker count"); plt.legend(); plt.grid(alpha=.3); save("5_memory_vs_workers.png")

# Report Figure 8.1: grouped bars, Hadoop scaling by workload
fig, ax = plt.subplots(figsize=(7, 3.6))
for i, (n, col) in enumerate(zip(WORKERS, ["#84b9f3", "#2370cd", "#0f4a96"])):
    v = [H[(H["size"] == s) & (H.workers == n)].hadoop_scalability.sum() for s in SIZES]
    x = [k + (i - (len(WORKERS) - 1) / 2) * 0.26 for k in range(len(SIZES))]
    b = ax.bar(x, v, 0.24, color=col, label=f"{n} worker{'s' if n > 1 else ''}")
    ax.bar_label(b, fmt="%.2f", padding=2, fontsize=9, color="#191919")
ax.set_xticks(range(len(SIZES)), [NAME[s] for s in SIZES]); ax.set_ylim(0, 4)
ax.set_xlabel("Workload"); ax.set_ylabel("Hadoop scaling, $T_1/T_p$ (times)")
ax.grid(axis="y", color="#e7e7e7"); ax.set_axisbelow(True); ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0)); save("6_scaling_grouped.png")
print("Saved 6 graphs in", OUT)
