#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
n=${1:-1}
case "$n" in 1|2|4) ;; *) echo 'Usage: bash start_cluster.sh 1|2|4'; exit 1;; esac
# Each configuration has its own HDFS volumes. Stop other configurations first.
for other in 1 2 4; do
  if [ "$other" != "$n" ]; then docker compose -p "wc$other" down; fi
done
services=(namenode resourcemanager)
for ((i=1;i<=n;i++)); do services+=("worker$i"); done
dc=(docker compose -p "wc$n")
"${dc[@]}" up -d --no-build "${services[@]}"
ready=0
for ((i=0;i<60;i++)); do
  if "${dc[@]}" exec -T namenode hdfs dfsadmin -report 2>/dev/null | grep -q "Live datanodes ($n)" && \
     "${dc[@]}" exec -T namenode yarn node -list 2>/dev/null | grep -Eq "Total Nodes:[[:space:]]*$n([[:space:]]|$)" && \
     "${dc[@]}" exec -T namenode hdfs dfsadmin -safemode get 2>/dev/null | grep -q 'Safe mode is OFF'; then
    ready=1; break
  fi
  sleep 3
done
if [ "$ready" != 1 ]; then echo 'Cluster not ready. Inspect docker compose logs.' >&2; exit 1; fi
"${dc[@]}" exec -T namenode hdfs dfs -mkdir -p /user/hadoop /mr-history/tmp /mr-history/done /tmp
"${dc[@]}" exec -T namenode hdfs dfs -chmod 1777 /tmp /mr-history/tmp
"${dc[@]}" up -d --no-build history
"${dc[@]}" ps
"${dc[@]}" exec -T namenode hdfs dfsadmin -report
"${dc[@]}" exec -T namenode yarn node -list
