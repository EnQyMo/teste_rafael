# T5: latency and LLM use

Run started 2026-12-17T17:51:50+00:00; phases of 600 s; 5-min window; n8n schedule every 5 min. Script: `scripts/t5_metrics.py`; data: `t5_metrics.json`.

## Delivery latency (alert.timestamp in n8n → received_at at ESP-B)

| Alerts | Flow | Median (s) | p95 (s) | Min (s) | Max (s) |
|---|---|---|---|---|---|
| 6 | all | 8.953 | 17.096 | 3.044 | 17.096 |
| 1 | noise | 8.377 | 8.377 | 8.377 | 8.377 |
| 3 | air | 8.469 | 9.436 | 3.044 | 9.436 |
| 2 | co_exposure | 16.288 | 17.096 | 15.48 | 17.096 |

`alert.timestamp` is `$now` in the agent's prompt, so it is set when the LLM agent starts: this latency holds the LLM/RAG work after that point, the Kafka producer, the gateway and the mrUDP hop to the node.

## Detection latency (phase start → first alert of the phase)

| Phase | Expected flow | Detection latency (s) |
|---|---|---|
| 1 | co_exposure | 410.4 |
| 2 | co_exposure | 412.0 |
| 3 | air | 105.2 |

Dominated by the 5-min averaging window and the 5-min schedule: the trigger fires only at a schedule tick whose window mean has crossed the predicate, so a step change is seen after up to one window plus one interval (≤ 10 min).

## n8n cycles and LLM calls (scenario period)

| Path | Cycles | Cycles with an LLM call | LLM calls | Agent runs | Prompt tokens | Completion tokens | Alerts received | Tokens per alert |
|---|---|---|---|---|---|---|---|---|
| noise | 10 | 10 | 23 | 11 | 42622 | 3172 | 1 | 45794 |
| air | 10 | 10 | 26 | 13 | 104320 | 6018 | 3 | 36779 |
| co_exposure | 10 | 2 | 6 | 2 | 41671 | 3814 | 2 | 22742 |

Co-exposure: 8 of 10 cycles stopped at the deterministic "no predicate" node, with no LLM call. The noise and air paths (from INSPIRE) call the LLM in every cycle, because their threshold check is itself an LLM agent. Ingest: 478 Kafka-triggered executions (one per reading), no LLM.
