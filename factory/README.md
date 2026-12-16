# Virtual factory floor: ESP32 + ContextNet + INSPIRE

Two virtual ESP32s work in one factory zone. INSPIRE (n8n) turns their readings into real alerts, and the alerts come back to the worker's device through ContextNet.

```
ESP-A (air sensor) ─┐                                          ┌─> ESP-B: out/alerts.jsonl
ESP-B (noise meter)─┴─ MR-UDP ─> gateway ─> Kafka AppModel ─> n8n (INSPIRE) ─> Kafka GroupMessageTopic (key 1001) ─> gateway
```

| Part | What it is |
|---|---|
| `esp/node.lua` | A virtual ESP32. It runs the real clientlib (`update_oldclient_lib/clientlib_esp32`: `cn`, `mrudp`, `codec`) on the PC through `host_shim`. `a` = fixed IAQ sensor. `b` = the worker's device: a sound-level meter and the alert receiver. |
| `esp/timeline.lua` | The scenario: 4 phases of `PHASE_S` seconds (default 600). Edit the values here. |
| `build_workflow.py` | Builds `n8n/workflow.json` from `../Sonometro_001.json` (air, noise and co-exposure flows) plus the air ingest of `../INSPIRE/workflows/AirFlow2.json`. The script lists every change. The prompt text and the HI code are unchanged; two workflow problems are fixed (see `WORKFLOW_FINDINGS.md`, a local file kept out of git). |
| `db/` | `00_prelude.sql` (Supabase stand-in), `20_factory.sql` (the tables Sonometro uses but nothing defined), `30_seeds.sql` (thresholds and disease mappings). |
| `embed.py` | Re-embeds the INSPIRE air knowledge base with Ollama `nomic-embed-text`. Loads the 3 open-access noise sources cited in rafael.pdf into `audio_documents`. |
| `compose.yml` | pgvector, Ollama, n8n, on the `contextnet-net` network. |
| `up.sh` / `down.sh` | Start everything (idempotent) / stop only these containers. |
| `demo.sh` / `check.py` | A full run (~55 min), then PASS/FAIL for each phase, alert delivery, alert timestamps and the co-exposure log. |

## Run

Needs Docker, Java 17 + Maven (for the GroupDefiner jar), `lua5.3` + LuaSocket, `pdftotext` and Python 3. The DeepSeek key is read from `../DEEPSEEK_API.md` when `up.sh` runs and is stored only in n8n, encrypted.

```sh
./demo.sh                     # stack up + scenario + check
# or by hand:
./up.sh
lua5.3 esp/node.lua a &       # from factory/
lua5.3 esp/node.lua b &       # alerts -> out/alerts.jsonl
python3 check.py <start-time-ISO>
./down.sh
```

To check only the transport, use short phases: `PHASE_S=60 EVERY_S=5 lua5.3 esp/node.lua a`. INSPIRE's 5-minute windows won't line up with the phases then, so alerts don't map one-to-one to phases.

n8n UI: http://127.0.0.1:5678. Create the owner account on the first visit. The workflow is named **INSPIRE Factory**.

## Scenario and expected result

| Phase | ESP-A (air) | ESP-B (noise) | Expected |
|---|---|---|---|
| 0 baseline | CO2 600, PM2.5 8, VOC 0.1 ppm, CO 2 ppm, 23 °C / 50 % | 70 dB(A) | no alert |
| 1 ototoxic | VOC 0.55 ppm | 78 dB(A), peak 115 | co-exposure `hi_auditivo_coexposicao` |
| 2 heat + noise | 30 °C / 70 % (WBGT ≈ 32.6) | 82 dB(A) | co-exposure `calor_ruido_sinergia` (plus noise-only and `atencao_nho01_abaixo_nr15`) |
| 3 air spike | PM2.5 45, CO2 1600 | 70 dB(A) | air alert |

## Simulation conventions and known differences

- **VOC and CO units.** The co-exposure HI code divides `AVG(gas)` by 1 ppm and `AVG(typps)` by 9 ppm. In this simulation, the sensor field `G` carries VOC in ppm and `TypPS` carries CO in ppm. On the real IAQ sensor, `G` is a gas resistance in ohms, which would make HQ_voc huge and fire every predicate.
- **The code differs from the paper.** Listing 1 of rafael.pdf lowers the noise limit to 80 dB(A) and gets HI = 0.98 + 0.50 = 1.48. The HI code in Sonometro_001 computes `HQ_laeq` with 85 dB(A) and fires `ototoxicidade_ruido` only at LAeq ≥ 80. At 78 dB(A), the paper's case fires `hi_auditivo_coexposicao` instead (HQ_laeq 0.92 + 0.5·HQ_lcpeak 0.41 > 1, with two HQs ≥ 0.5). The code is kept as it is.
- **Seeds are authored.** No dump of the original configuration tables exists. `30_seeds.sql` takes the air bands from the INSPIRE README and the noise and co-exposure rules from the paper. The VOC bands use the same 1 ppm limit as the HI code.
- **Noise knowledge base.** NIOSH 2018-124, EU-OSHA 2009 (noise + ototoxic substances) and the WHO 2018 Environmental Noise Guidelines, all downloaded by `embed.py`.
- **Alert routing.** n8n publishes the alerts directly to `GroupMessageTopic` with key = zone (`1001`), as a SwapData `{"topic":"Alert","message":base64(alert)}`. The Teste-de-Escalonamento processing node isn't used. Each alert gets a `flow` field: `air`, `noise` or `co_exposure`.
- **Zone.** Both nodes send `zone_id: "1001"`, the ContextNet group of beacon `4a215260-…`. If an LLM drops `zone_id` from an air or noise alert, the alert falls back to zone `1001`.
- **LLM.** DeepSeek `deepseek-flash` for all 5 agents. Alert text is in pt-BR, as in the original prompts.
