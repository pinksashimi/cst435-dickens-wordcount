#!/usr/bin/env bash
# Run from the project's docker directory with no active jobs.
set -euo pipefail
test -f compose.yaml || { echo "Run from the docker directory"; exit 1; }
python3 - <<'PY'
import hashlib, pathlib
p=pathlib.Path('../dataset')
files={f.name:f for f in (p/'raw').glob('*.txt')}
expected={line.split()[1]:line.split()[0] for line in (p/'metadata/checksums.sha256').read_text().splitlines()}
if set(files)!=set(expected) or len(files)!=14 or sum(f.stat().st_size for f in files.values())!=18205497:
    raise SystemExit("Check the local corpus and manifest")
for name,f in files.items():
    if hashlib.sha256(f.read_bytes()).hexdigest()!=expected[name]:
        raise SystemExit("Checksum mismatch "+name)
print("Local corpus verified")
PY
for n in 1 2 4; do
  echo "Checking wc$n"
  for other in 1 2 4; do
    if [ "$other" != "$n" ]; then docker compose -p "wc$other" stop; fi
  done
  dc=(docker compose -p "wc$n")
  "${dc[@]}" start
  "${dc[@]}" exec -T namenode bash -s -- "$n" <<'INNER'
set -euo pipefail
n=$1
ready=no
for i in {1..30}; do
  if hdfs dfsadmin -safemode get 2>/dev/null | grep -F 'Safe mode is OFF' &&
     hdfs dfsadmin -report 2>/dev/null | grep -F "Live datanodes ($n)" &&
     yarn node -list 2>/dev/null | grep -E "Total Nodes:[[:space:]]*$n[[:space:]]*$"; then
    ready=yes; break
  fi
  sleep 4
done
[ "$ready" = yes ] || { echo "wc$n not ready"; exit 1; }
d=/user/hadoop/dickens/input/original
hdfs dfs -mkdir -p "$d" /user/hadoop/dickens/output
list=$(hdfs dfs -ls -C "$d")
missing=()
for f in /project/dataset/raw/*.txt; do
  if ! grep -Fxq "$d/${f##*/}" <<< "$list"; then missing+=("$f"); fi
done
if [ "${#missing[@]}" -gt 0 ]; then hdfs dfs -put "${missing[@]}" "$d/"; fi
counts=$(hdfs dfs -count "$d")
echo "$counts"
read -r dirs files bytes path <<< "$counts"
[[ "$dirs" == 1 && "$files" == 14 && "$bytes" == 18205497 ]] || { echo "Unexpected HDFS contents"; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
hdfs dfs -get "$d" "$tmp/books"
(cd "$tmp/books" && sha256sum -c /project/dataset/metadata/checksums.sha256)
hdfs fsck "$d" | grep -F 'is HEALTHY'
echo "PASS wc$n — 14 books, 18205497 bytes, all hashes match"
INNER
done
echo "All clusters verified. wc4 remains running."
