#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
n=${1:-1}
case "$n" in 1|2|4) ;; *) exit 1;; esac
docker compose -p "wc$n" down
