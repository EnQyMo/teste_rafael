#!/bin/bash
# Copy the evidence of the last demo run to results/run_<start>/ (repo root).
#   factory/collect_run.sh <start ISO time, as printed by demo.sh>
# Never copies n8n's database (it holds the encrypted credentials): only this
# run's executions are extracted to n8n_executions.jsonl.
set -euo pipefail
cd "$(dirname "$0")"
START=$1
DIR=../results/run_$(echo "$START" | tr -d ':-')
mkdir -p "$DIR"
cp out/demo-run.log out/esp-*.log out/alerts*.jsonl out/sent-*.jsonl out/*_stats.jsonl "$DIR"/ 2>/dev/null || true
sed -n '/^alerts received\|^zone | alerts/,$p' out/demo-run.log > "$DIR/check_output.txt"
# A full read (and --since, or --tail larger than the log) stops at a log line truncated by a
# power cut; --tail 20000 reads from the end. Keep lines from START on (ISO, sorts as text) and
# check that the read reached back before START, so nothing of this run is missing.
for c in group-definer gateway n8n; do
  docker logs -t --tail 20000 "$c" > "$DIR/tmp.log" 2>&1
  [[ "$(head -c 20 "$DIR/tmp.log")" < "$START" ]] || echo "WARNING: $c log may not cover the whole run"
  awk -v s="$START" 'substr($1,1,20) >= s' "$DIR/tmp.log" > "$DIR/docker_$c.log"
done
rm -f "$DIR/tmp.log"

q() { docker exec pgvector psql -U inspire -d inspire -c "\\copy ($1) TO STDOUT WITH CSV HEADER" > "$DIR/$2.csv"; }
q "SELECT * FROM iot_sensor_data WHERE created_at >= '$START' ORDER BY id" db_iot_sensor_data
q "SELECT * FROM audio_sensor_data WHERE created_at >= '$START' ORDER BY id" db_audio_sensor_data
q "SELECT * FROM coexposure_alert_log WHERE created_at >= '$START' ORDER BY id" db_coexposure_alert_log
q "SELECT * FROM alert_notifications WHERE created_at >= '$START' ORDER BY id" db_alert_notifications

TMP=$(mktemp -d)
for f in database.sqlite database.sqlite-wal database.sqlite-shm; do docker cp -q "n8n:/home/node/.n8n/$f" "$TMP/" 2>/dev/null || true; done
python3 - "$TMP/database.sqlite" "$START" "$DIR/n8n_executions.jsonl" <<'EOF'
import json, sys
sys.path.insert(0, "../entrega_artigo/scripts")
import n8n_exec
db, start, out = sys.argv[1:]
since = start.replace("T", " ").replace("Z", "")
with open(out, "w") as f:
    for i, s, e, st, rd in n8n_exec.executions(db, since):
        f.write(json.dumps({"id": i, "startedAt": s, "stoppedAt": e, "status": st, "runData": rd},
                           ensure_ascii=False, default=str) + "\n")
EOF
rm -rf "$TMP"
# the key is read only into grep's memory (-f from a pipe); only file names are printed
if grep -o 'sk-[A-Za-z0-9]*' ../DEEPSEEK_API.md | grep -l -F -f - "$DIR"/*; then
  echo "SECRET FOUND in the files above, do not commit"; exit 1
fi
ls -la "$DIR"
