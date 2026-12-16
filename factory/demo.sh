#!/bin/bash
# Full run: stack up, both virtual ESP32s play the 4-phase scenario
# (~50 min with the default PHASE_S=600), then check.py prints PASS/FAIL.
set -euo pipefail
cd "$(dirname "$0")"
./up.sh
rm -f out/alerts.jsonl
START=$(date -u +%FT%TZ)
lua5.3 esp/node.lua a > out/esp-a.log 2>&1 &
lua5.3 esp/node.lua b > out/esp-b.log 2>&1 &
echo "ESP-A and ESP-B running since $START (logs: out/esp-a.log, out/esp-b.log)"
wait
python3 check.py "$START" "${PHASE_S:-600}"
