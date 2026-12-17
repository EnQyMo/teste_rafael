#!/bin/bash
# Full run: stack up, ESP-A/ESP-B play the 4-phase scenario in zone 1001,
# ESP-C listens in zone 1002 (should receive nothing)
# (~50 min with the default PHASE_S=600), then check.py prints PASS/FAIL.
set -euo pipefail
cd "$(dirname "$0")"
./up.sh
rm -f out/alerts.jsonl out/alerts-c.jsonl out/sent-a.jsonl out/sent-b.jsonl
START=$(date -u +%FT%TZ)
lua5.3 esp/node.lua a > out/esp-a.log 2>&1 &
lua5.3 esp/node.lua b > out/esp-b.log 2>&1 &
lua5.3 esp/node.lua c > out/esp-c.log 2>&1 &
echo "ESP-A, ESP-B, ESP-C running since $START (logs: out/esp-{a,b,c}.log)"
wait
python3 check.py "$START" "${PHASE_S:-600}"
