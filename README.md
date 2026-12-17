# simular_ambiente: virtual factory floor for EnQyMo / INSPIRE

This folder holds a simulated factory floor where two virtual ESP32 nodes send air and noise readings through the ContextNet middleware. INSPIRE, the n8n engine from [rafael.pdf](rafael.pdf), turns those readings into real health alerts and sends them back to the worker's node. The earlier work in `Teste-de-Escalonamento/` used mocked alerts. Here, every alert comes from the real workflow and an LLM (DeepSeek).

```
ESP-A (air) ─┐                                                    ┌─> ESP-B receives the alert
ESP-B (noise)┴─> ContextNet gateway ─> Kafka ─> INSPIRE (n8n + DeepSeek + RAG) ─> Kafka ─> gateway
```

## Contents

| Path | What it is | In git |
|---|---|---|
| [`factory/`](factory/README.md) | **The simulation.** Virtual ESP32s, the n8n/Postgres/Ollama stack, scripts, the scenario and the acceptance check. Start here. | yes |
| `rafael.pdf` | The reference paper: co-exposure to air pollutants, noise and heat, the Hazard Index trigger, and the INSPIRE flows. | yes |
| `Sonometro_001.json` | The n8n export of INSPIRE from the paper: air, noise and co-exposure flows. `factory/build_workflow.py` builds the running workflow from it. It is not edited. | yes |
| `INSPIRE/` | Clone of [EnQyMo/INSPIRE](https://github.com/EnQyMo/INSPIRE): the older AirFlow2 workflow, the DB schema and the air knowledge base. Used for the air-reading ingest, the schema and the RAG documents. | no (own repo) |
| `Teste-de-Escalonamento/` | Clone of the earlier ContextNet stress-test project. Its gateway, Kafka, ZooKeeper and GroupDefiner run the transport. Its processing node is not used. | no (own repo) |
| `MHub-package/` | Clone of `EnQyMo/MHub-package` (branch `main`): the Mobile Hub Flutter plugin and the example app APKs used on the phone. Not modified. | no (own repo) |
| `entrega_artigo/` | Data, tables and scripts for the evaluation section of the paper (tests T1–T7). | yes |
| `results/` | Evidence of each demo run (`run_<start>/`), saved by `factory/collect_run.sh`. | yes |
| `DEEPSEEK_API.md` | The DeepSeek API key, alone in the file. `factory/up.sh` reads it into n8n's encrypted credentials. | **no, secret** |

The virtual ESP32s run the real firmware Lua (`cn`, `mrudp`, `codec`) from `../update_oldclient_lib/clientlib_esp32` on the PC, so that folder must be present.

## Quick start

Requirements: Docker, Java 17 and Maven, `lua5.3` with LuaSocket, `pdftotext`, Python 3.

```sh
sudo systemctl start docker     # if the daemon is not running
cd factory
./demo.sh                       # stack up, 4-phase scenario, PASS/FAIL report (~55 min)
./down.sh                       # stop all containers (data is kept)
```

Use `./up.sh` alone to start the stack without the scenario. n8n is then at http://127.0.0.1:5678. See [`factory/README.md`](factory/README.md) for the scenario, how to run the nodes by hand, and the simulation conventions.

## Status (2026-12-16)

- The full 4-phase scenario passes all its checks. ESP-B receives real co-exposure, noise and air alerts, each in the phase where it is expected.
- Two problems in the original workflow (invented alert timestamps, sometimes-empty values in `coexposure_alert_log`) are fixed in `factory/build_workflow.py`. They are described in `factory/WORKFLOW_FINDINGS.md`, a local file kept out of git. **The test run with these fixes has not finished yet**: it was stopped before a power cut. Run `./demo.sh` again to verify them.
- Shut the stack down with `./down.sh` before a power cut or reboot. After an unclean shutdown, Kafka can fail to start. `up.sh` recovers from that by starting it again.

## Additional notes

### Where the LLM is called

The claim "the LLM is called only when a deterministic predicate fires" is true **only for the co-exposure flow**. The noise and air flows come from INSPIRE. In these flows, an LLM agent (`AI_AGENT_AUDIO`, `AI_AGENT_AR`) does the threshold check itself, so DeepSeek is called in every 5-min cycle. In the run of 2026-12-16 (11 cycles per flow):

| Flow | Cycles with an LLM call |
|---|---|
| Noise (threshold agent) | 11 of 11 |
| Air (threshold agent) | 11 of 11 |
| Co-exposure (agent after the HI predicate) | 4 of 11 (the other 7 stopped at "no predicate") |

Test T5 (`entrega_artigo/t5_metrics.md`) gives these counts and the tokens for the current run. The workflow logic is not changed.

### The HI condition alone does not separate the phases

With the scenario values, `hi_auditivo` is already above 1 at the baseline sound levels (1.18, mostly from the LCpeak term). In phase 1, the predicate `hi_auditivo_coexposicao` is decided by its other condition, "two HQs ≥ 0.5", which here is the VOC HQ (0.55). See `entrega_artigo/t7_sensitivity.md`.

### Effects of a power cut

- The Docker daemon can be off after the reboot. Start it with `sudo systemctl start docker`.
- Kafka can exit at start because ZooKeeper keeps a stale broker node. The gateway still accepts readings, but they are lost, and the run gets 0 alerts. `up.sh` waits for Kafka and starts it again.
- The unclean shutdown left a cut log line in the Docker logs of `group-definer` and `gateway`. `docker logs` stops reading at that line (2026-12-15), and `--since` returns nothing. `collect_run.sh` reads with `--tail 20000`, keeps the lines from the run start, and warns if the read does not cover the whole run. A recreated container gets a clean log.

### Other notes

- n8n runs in UTC (`GENERIC_TIMEZONE=UTC` in `factory/compose.yml`), so `alert.timestamp` is in UTC. All time columns in the database are `timestamptz`, so the 5-min windows do not change.
- n8n's `database.sqlite` holds the encrypted DeepSeek credential. Do not copy it into the repo. `collect_run.sh` extracts only the executions of the run.
- The Mobile Hub example app (v4 APK) does not keep the gateway IP: it goes back to `192.168.0.154` each time the hub screen opens. It also loses the received messages when you leave that screen, and it keeps sending old beacons while it is in background. See `entrega_artigo/t3_smartphone/notas_mhub.md`.
