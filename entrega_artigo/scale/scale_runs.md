# Scale runs: 1 air + 1 sound virtual sensor per zone

Phases of 120 s, averaging window and schedule interval of 60 s (WORKFLOW_FINDINGS.md #3). All zones play the same 4-phase scenario at the same time. Script: `scripts/scale_metrics.py`; data: `scale_runs.json`, `scale_runs.csv`.

| Sensors | Zones | Checks passed | Readings sent | Lost % | Alerts received | Invented timestamps | Delivery median / p95 / max (s) | Zones detecting phase 1 / 2 / 3 | Detection median, phase 1 / 2 / 3 (s) |
|---|---|---|---|---|---|---|---|---|---|
| 2 | 1 | 8/8 | 94 | 0.0 | 8 | 0 | 10.607 / 14.346 / 14.346 | 1 / 1 / 1 | 103.467 / 41.847 / 41.811 |
| 6 | 3 | 8/8 | 282 | 0.0 | 24 | 0 | 17.155 / 34.108 / 40.001 | 3 / 3 / 3 | 91.139 / 92.205 / 96.077 |
| 10 | 5 | 7/8 | 470 | 0.0 | 40 | 1 | 22.08 / 49.84 / 62.984 | 5 / 5 / 5 | 105.296 / 117.064 / 96.791 |
| 20 | 10 | 8/8 | 940 | 0.0 | 76 | 0 | 35.061 / 81.612 / 113.502 | 10 / 10 / 10 | 160.213 / 176.572 / 48.712 |

## n8n and the LLM

| Sensors | Ingest execution median / p95 (s) | Path | LLM calls | Tokens | Longest cycle (s) | Cycles longer than the interval |
|---|---|---|---|---|---|---|
| 2 | 0.032 / 0.058 | noise | 25 | 53237 | 14.311 | 0 |
| 2 | 0.032 / 0.058 | air | 26 | 129774 | 16.596 | 0 |
| 2 | 0.032 / 0.058 | co_exposure | 9 | 59728 | 14.382 | 0 |
| 6 | 0.072 / 0.104 | noise | 38 | 113526 | 33.88 | 0 |
| 6 | 0.072 / 0.104 | air | 34 | 236820 | 37.989 | 0 |
| 6 | 0.072 / 0.104 | co_exposure | 36 | 250210 | 40.036 | 0 |
| 10 | 0.112 / 0.151 | noise | 51 | 162024 | 47.077 | 0 |
| 10 | 0.112 / 0.151 | air | 44 | 357779 | 42.676 | 0 |
| 10 | 0.112 / 0.151 | co_exposure | 59 | 509972 | 63.055 | 1 |
| 20 | 0.213 / 0.27 | noise | 67 | 239279 | 71.365 | 2 |
| 20 | 0.213 / 0.27 | air | 83 | 769646 | 84.904 | 2 |
| 20 | 0.213 / 0.27 | co_exposure | 85 | 614643 | 113.578 | 3 |

## Resources (peaks over 30-s samples)

| Sensors | n8n CPU % | n8n memory (GiB) | Host load (1 min) | Virtual sensors CPU % (ps, 0 = under 0.1) | Min. free memory (GiB) |
|---|---|---|---|---|---|
| 2 | 118.87 | 0.73 | 0.73 | 0 | 9.47 |
| 6 | 105.77 | 0.76 | 0.6 | 0 | 9.39 |
| 10 | 118.67 | 0.77 | 1.45 | 0 | 8.73 |
| 20 | 128.95 | 0.75 | 1.41 | 0 | 8.52 |

Delivery latency: alert.timestamp (set when the LLM agent starts) to receipt at the zone's sound sensor; alerts with an invented timestamp (not 0 to 15 min before receipt) are left out and counted. Detection: phase start to the first alert of the expected flow and predicate in each zone. CPU % of a container can exceed 100 (one core = 100).
