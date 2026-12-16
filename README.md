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
