# Scale runs: 2 to 20 virtual sensors

Table: `scale_runs.md` (data: `scale_runs.csv`, `scale_runs.json`). Script:
`scripts/scale_metrics.py`. Raw files: `results/run_<start>/` (see the list below).

## Setup

- One air sensor (`IAQ_<zone>`) and one sound sensor (`SLM_<zone>`) per zone. The HI
  node pairs one air and one sound sensor per zone. More sensors in one zone would need
  a change to the HI logic, so the runs add zones.
- 1, 3, 5 and 10 zones = 2, 6, 10 and 20 sensors. A 15-zone run (30 sensors) was
  cancelled to limit DeepSeek cost.
- All zones play the same 4-phase scenario at the same time: `factory/scale.sh`,
  checked per zone by `factory/scale_check.py`.
- Phases of 2 min (`PHASE_S=120`), and an averaging window and schedule interval of
  1 min (`WINDOW_MIN=1`), to finish in one day. T1 used 10-min phases and 5-min
  windows: do not compare latencies with T1. See `WORKFLOW_FINDINGS.md` #3.
- Before these runs, the workflow lost alerts with more than one zone. Fixed in the
  glue code only; prompts and HI rule unchanged (`WORKFLOW_FINDINGS.md` #3).

## Results

- **Delivery works at every size.** Every zone detected all 3 phases. No zone
  received an alert about another zone. No reading was lost (94 to 940 sent).
- **Latency grows with the number of sensors.** Delivery median 11 s (2 sensors)
  to 35 s (20 sensors); maximum 14 s to 114 s. Detection of phases 1 and 2 goes from
  about 1.5 min to about 2.8 min.
- **The LLM is the bottleneck, not the PC.** n8n stays at about 1.2 CPU cores and
  0.75 GiB at every size; host load stays under 1.5; the virtual sensors use almost
  no CPU. Cycles take longer because the agents run once per zone or sensor over a
  limit: from 10 sensors on, some cycles last longer than the 1-min interval (1 at
  10 sensors, 7 at 20).
- **LLM cost grows with zones.** Tokens per run: 0.24 M (2 sensors), 0.60 M (6),
  1.03 M (10), 1.62 M (20). Total for the 4 runs: about 3.5 M.

## Anomalies

- **Invented timestamp (10 sensors, zone 1004).** One noise alert has
  `2026-02-19T14:32:10.123Z` instead of the real time, so that zone failed the
  timestamp check (7/8). Same cause as `WORKFLOW_FINDINGS.md` #1: the LLM writes
  the field. More LLM calls give more chances for it. The latency columns leave out
  such alerts and count them.
- **Zones 1004 and 1007 (20 sensors) got 6 alerts instead of 8.** In the last cycle
  of phase 2 (15:28:55), the 1-min window held a few readings of phase 3. The
  sensors' 10-s timers are not aligned across zones, so these two zones' averages
  were just under the limits. They had already received their phase-2 alerts, and
  both pass all checks.
- **"Stop — Sem Coexposição" ran in that same cycle** (8 zones fired, 2 did not;
  execution status `error`). n8n ran the fired branch first, so no alert was lost.
  The limitation in `WORKFLOW_FINDINGS.md` #3 stays.

## Runs

| Sensors | Zones | Folder |
|---|---|---|
| 2 | 1 | `results/run_20261218T150154Z/` |
| 6 | 3 | `results/run_20261218T145125Z/` |
| 10 | 5 | `results/run_20261218T151229Z/` |
| 20 | 10 | `results/run_20261218T152253Z/` |

`results/run_20261218T143921Z/` is the first 3-zone run, before the threshold-parse
fix. It is kept as evidence of the bug (`SUPERSEDED.txt`) and is not in the table.
