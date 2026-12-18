#!/bin/bash
# Scale run: ZONES zones (1001, 1002, ...), each with one air (IAQ_<zone>) and one sound
# (SLM_<zone>) virtual sensor, all playing the 4-phase scenario at the same time.
# One air + one sound sensor per zone because the HI node pairs one of each per zone.
#   ZONES=5 ./scale.sh > out/demo-run.log 2>&1      (~50 min with PHASE_S=600)
# Every 30 s it samples docker stats (out/docker_stats.jsonl) and the host
# (out/host_stats.jsonl: load, CPU of the virtual sensors, free memory); then scale_check.py.
set -euo pipefail
cd "$(dirname "$0")"
Z=${ZONES:?set ZONES, e.g. ZONES=5 ./scale.sh}
./up.sh
rm -f out/alerts*.jsonl out/sent-*.jsonl out/esp-*.log out/docker_stats.jsonl out/host_stats.jsonl
START=$(date -u +%FT%TZ)
pids=()
for i in $(seq 0 $((Z - 1))); do
  zone=$((1001 + i))
  lua5.3 esp/node.lua air $zone > out/esp-air-$zone.log 2>&1 & pids+=($!)
  lua5.3 esp/node.lua audio $zone > out/esp-audio-$zone.log 2>&1 & pids+=($!)
done
echo "$((2 * Z)) sensors in $Z zones running since $START (logs: out/esp-{air,audio}-<zone>.log)"

sample() {
  while :; do
    t=$(date -u +%FT%TZ)
    docker stats --no-stream --format '{{json .}}' | sed "s/^{/{\"t\":\"$t\",/" >> out/docker_stats.jsonl
    printf '{"t":"%s","load1":%s,"lua_cpu_pct":%s,"mem_available_kb":%s}\n' "$t" \
      "$(cut -d' ' -f1 /proc/loadavg)" "$(ps -C lua5.3 -o %cpu= | awk '{s+=$1} END {print s+0}')" \
      "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" >> out/host_stats.jsonl
    sleep 30
  done
}
sample & sampler=$!
wait "${pids[@]}"
kill "$sampler"
python3 scale_check.py "$START" "$Z" "${PHASE_S:-600}"
