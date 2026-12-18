#!/bin/bash
# Brings the virtual factory up. Safe to run again.
#   1. ContextNet: gateway, Kafka, ZooKeeper, GroupDefiner (Teste-de-Escalonamento files).
#      Project name "contextnet": the same stack (identical files) in
#      update_oldclient_lib/ContextNet owns the fixed container names.
#   2. pgvector (schema + seeds on first start), Ollama, n8n.
#   3. Knowledge bases embedded with Ollama.
#   4. n8n credentials and workflow imported and published.
set -euo pipefail
cd "$(dirname "$0")"
TE=../Teste-de-Escalonamento

wait_for() { # wait_for <what> <command...>
  local what=$1; shift
  for _ in $(seq 120); do "$@" >/dev/null 2>&1 && return; sleep 2; done
  echo "timeout waiting for $what" >&2; exit 1
}

[ -f "$TE/group-definer/target/group-definer.jar" ] || (cd "$TE/utils" && mvn -q -o install -DskipTests && cd ../group-definer && mvn -q -o package -DskipTests)
docker compose -p contextnet -f "$TE/start-gw.yml" up -d
# After an unclean shutdown, ZooKeeper still holds the old broker session and
# Kafka exits at boot (NodeExists /brokers/ids/1). Starting it again works once
# that session expires. Without Kafka the gateway accepts the ESPs but drops
# every reading, so wait until the broker answers.
wait_for "kafka" sh -c 'docker start kafka1 && docker exec kafka1 kafka-broker-api-versions --bootstrap-server kafka1:6110'
FACTORY_DIR=$PWD docker compose -p contextnet -f "$TE/contextnet-stationary.yml" -f group-definer.override.yml \
  up -d --build group-definer

python3 build_workflow.py
mkdir -p out
docker compose up -d

# The seeds are the last init file, so this passes only after DB init is done.
wait_for "database init" docker exec pgvector psql -U inspire -d inspire -c "SELECT 1 FROM coexposure_disease_mappings LIMIT 1"
wait_for "ollama" curl -sf http://127.0.0.1:11434/api/version
python3 embed.py

wait_for "n8n" curl -sf http://127.0.0.1:5678/healthz
docker exec n8n n8n import:credentials --input=/import/credentials.json
rm -f n8n/credentials.json # it holds the DeepSeek key; n8n keeps it encrypted
docker exec n8n n8n import:workflow --input=/import/workflow.json
docker exec n8n n8n publish:workflow --id=factoryInspire01
docker restart n8n >/dev/null
wait_for "n8n restart" curl -sf http://127.0.0.1:5678/healthz
echo "factory up: n8n at http://127.0.0.1:5678"
