#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
n=${1:-1}
case "$n" in 1|2|4) ;; *) exit 1;; esac
docker compose -p "wc$n" exec -T namenode bash -s <<'INNER'
set -euo pipefail
base="/user/hadoop/smoke-$(date +%s)-$$"
hdfs dfs -mkdir -p "$base/input"
for i in 1 2 3 4 5 6 7 8; do
  printf 'Cloud computing cloud\nHadoop computing\n' | hdfs dfs -put - "$base/input/part-$i.txt"
done
jar=$(find "$HADOOP_HOME/share/hadoop/tools/lib" -name 'hadoop-streaming-*.jar' | head -n 1)
test -n "$jar"
hadoop jar "$jar" -D mapreduce.job.name=member1-smoke -D mapreduce.job.reduces=2 -D mapreduce.task.io.sort.mb=16 -D mapreduce.job.running.map.limit=4 -D mapreduce.job.running.reduce.limit=2 -D mapreduce.map.speculative=false -D mapreduce.reduce.speculative=false -D mapreduce.job.reduce.slowstart.completedmaps=1.0 \
 -files /project/docker/smoke/mapper.py,/project/docker/smoke/reducer.py \
 -mapper 'python3 mapper.py' -reducer 'python3 reducer.py' \
 -input "$base/input" -output "$base/output"
hdfs dfs -test -e "$base/output/_SUCCESS"
actual=$(hdfs dfs -cat "$base/output/part-*" | LC_ALL=C sort)
expected=$(printf 'cloud\t16\ncomputing\t16\nhadoop\t8')
printf '%s\n' "$actual"
if [ "$actual" != "$expected" ]; then echo 'FAIL: unexpected result'; exit 1; fi
echo "PASS: Hadoop Streaming output matches expected counts. HDFS path: $base/output"
INNER
