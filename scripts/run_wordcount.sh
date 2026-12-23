
#!/usr/bin/env bash

# CST435 Assignment 2
# Member 2 - Hadoop Streaming Word Count Execution

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Validate arguments
if [ "$#" -ne 2 ]; then
    echo "Usage: bash scripts/run_wordcount.sh <1|2|4> <small|medium|large>"
    exit 1
fi

WORKERS="$1"
DATASET="$2"

case "$WORKERS" in
    1|2|4) ;;
    *)
        echo "ERROR: Worker count must be 1, 2 or 4."
        exit 1
        ;;
esac

case "$DATASET" in
    small|medium|large) ;;
    *)
        echo "ERROR: Dataset must be small, medium or large."
        exit 1
        ;;
esac

PROJECT="wc${WORKERS}"
INPUT_HDFS="/user/hadoop/dickens/input/${DATASET}"
OUTPUT_HDFS="/user/hadoop/dickens/output/member2-${DATASET}"
OUTPUT_DIR="$ROOT/results/member2"
OUTPUT_LOCAL="$OUTPUT_DIR/hadoop_${DATASET}.tsv"

mkdir -p "$OUTPUT_DIR"

cd "$ROOT"

echo "============================================================"
echo "CST435 - HADOOP STREAMING WORD COUNT"
echo "============================================================"
echo "Cluster : $PROJECT"
echo "Workers : $WORKERS"
echo "Dataset : $DATASET"
echo "Input   : $INPUT_HDFS"
echo "Output  : $OUTPUT_HDFS"
echo "============================================================"

dc=(docker compose -f "$ROOT/docker/compose.yaml" -p "$PROJECT")

# Check that the NameNode is running
if ! "${dc[@]}" ps --status running namenode | grep -q namenode; then
    echo "ERROR: NameNode is not running."
    echo "Start the cluster before running this script."
    exit 1
fi

# Submit Hadoop Streaming job
"${dc[@]}" exec -T namenode bash -s -- \
    "$DATASET" "$INPUT_HDFS" "$OUTPUT_HDFS" "$WORKERS" <<'INNER'

set -euo pipefail

DATASET="$1"
INPUT_HDFS="$2"
OUTPUT_HDFS="$3"
WORKERS="$4"

echo ""
echo "Checking Hadoop cluster..."

hdfs dfsadmin -safemode get | grep -F "Safe mode is OFF"
hdfs dfsadmin -report | grep -F "Live datanodes ($WORKERS)"
yarn node -list | grep -E "Total Nodes:[[:space:]]*$WORKERS[[:space:]]*$"

# Check input dataset
if ! hdfs dfs -test -e "$INPUT_HDFS"; then
    echo "ERROR: HDFS input dataset not found: $INPUT_HDFS"
    echo "Run scripts/upload_datasets.sh first."
    exit 1
fi

echo "HDFS input dataset found."

# Locate Hadoop Streaming JAR
STREAMING_JAR=$(find "$HADOOP_HOME/share/hadoop/tools/lib" \
    -name 'hadoop-streaming-*.jar' | head -n 1)

if [ -z "$STREAMING_JAR" ]; then
    echo "ERROR: Hadoop Streaming JAR not found."
    exit 1
fi

echo "Streaming JAR: $STREAMING_JAR"

# Remove previous output if it exists
if hdfs dfs -test -e "$OUTPUT_HDFS"; then
    echo "Removing previous output directory..."
    hdfs dfs -rm -r "$OUTPUT_HDFS"
fi

echo ""
echo "Submitting Hadoop Streaming job..."

START=$(date +%s)

hadoop jar "$STREAMING_JAR" \
    -D mapreduce.job.name="member2-wordcount-${DATASET}-${WORKERS}workers" \
    -D mapreduce.job.reduces=1 \
    -D mapreduce.map.memory.mb=384 \
    -D mapreduce.map.java.opts=-Xmx256m \
    -D mapreduce.reduce.memory.mb=512 \
    -D mapreduce.reduce.java.opts=-Xmx384m \
    -files /project/src/mapreduce/mapper.py,/project/src/mapreduce/reducer.py \
    -mapper "python3 mapper.py" \
    -reducer "python3 reducer.py" \
    -input "$INPUT_HDFS" \
    -output "$OUTPUT_HDFS"

END=$(date +%s)
ELAPSED=$((END - START))

# Verify job output
if ! hdfs dfs -test -e "$OUTPUT_HDFS/_SUCCESS"; then
    echo "ERROR: Hadoop job did not produce _SUCCESS."
    exit 1
fi

echo ""
echo "PASS: Hadoop Streaming job completed."
echo "Execution time: ${ELAPSED} seconds"
echo "HDFS output: $OUTPUT_HDFS"

INNER

# Download Hadoop output to local results folder
"${dc[@]}" exec -T namenode \
    hdfs dfs -cat "${OUTPUT_HDFS}/part-*" > "$OUTPUT_LOCAL"

echo ""
echo "============================================================"
echo "PASS: Hadoop Word Count output retrieved."
echo "Local output: $OUTPUT_LOCAL"
echo "Unique words: $(wc -l < "$OUTPUT_LOCAL")"
echo "============================================================"
