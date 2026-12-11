#!/bin/sh
# Scan a slot range in resumable chunks. Each chunk file records its own
# skipped and failed counts, so completeness is auditable per chunk.
start=$1; end=$2; step=${3:-5000}
s=$start
while [ $s -le $end ]; do
  e=$((s+step-1)); [ $e -gt $end ] && e=$end
  f="scan/creations_${s}_${e}.json"
  [ -f "$f" ] || python3 scan/scan_v2.py $s $e >> scan/progress.log 2>&1
  s=$((e+1))
done
echo "RANGE DONE $start-$end" >> scan/progress.log
