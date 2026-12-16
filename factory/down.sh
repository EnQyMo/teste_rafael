#!/bin/bash
# Stops the virtual factory's containers. Data volumes are kept;
# `docker compose -p factory down -v` also deletes the DB, n8n and Ollama data.
set -euo pipefail
cd "$(dirname "$0")"
docker compose stop
docker compose -p contextnet -f ../Teste-de-Escalonamento/contextnet-stationary.yml stop group-definer
docker compose -p contextnet -f ../Teste-de-Escalonamento/start-gw.yml stop
