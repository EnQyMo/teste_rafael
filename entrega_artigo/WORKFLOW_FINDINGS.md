# Findings: INSPIRE workflow (Sonometro_001.json) in the virtual factory

Date: 2026-12-16. Scope: problems in the original n8n workflow that turned up while
running the virtual factory (`factory/`). `Sonometro_001.json` is not edited: every
fix is a transformation in `build_workflow.py`, which writes our copy
(`n8n/workflow.json`). This file is kept out of git.

## 1. Air and noise alerts carry an invented `timestamp`

**Problem.** The air and noise alerts have timestamps that the LLM invents. In the
database, `alert_notifications.sent_at` comes from that field, so it is wrong too.

| Flow | Alerts | Wrong timestamp | Values seen |
|---|---|---|---|
| air | 6 | 4 | 2025-01-15, 2025-06-06, 2025-06-11, 2025-09-30 |
| noise | 3 | 3 | 2025-05-27, 2025-06-18, 2025-06-19 |
| co-exposure | 6 | 0 | (all correct) |

One air alert had the literal text `"timestamp":"{{ $now }}"`.

**How we found it.** The first alert of the smoke test (2026-12-15, `alert_482913`)
had `"timestamp": "2025-09-30T18:20:00Z"`. The first 4-phase run then delivered an
alert with `"timestamp": "{{ $now }}"`, which pointed at the expression.

**Root cause.** In n8n, a parameter is an expression only if its value starts with
`=`. In all 5 agents, the user prompt (`text`) starts with `=`, but the system
prompt (`options.systemMessage`) does not. The system prompts contain the
`{{ $now }}` placeholders (for `alert_id` and `timestamp`), so the model gets the
literal text `{{ $now }}` and makes up a date. The co-exposure alerts are correct
because their user message contains the real `timestamp` from the HI code node,
and the model copies it.

**Proposed fix.** Make the 5 system prompts expressions: add `=` at the start of
`options.systemMessage`. The only other `{{ }}` in them is
`{{ JSON.stringify($json.analisys) }}` in the 2 health-agent prompts ("A mensagem
esta em: ..."). It then resolves to the real data, which is what the prompt
already says it is. No literal `{{` text is in the prompts, so nothing else changes.

*Alternative, not chosen:* set `timestamp` (and `alert_id`) in the "Process ...
Analysis" code nodes after parsing, so that no ID or time comes from the LLM. This
is more robust, but it is a second change to the logic for a problem that the
missing `=` fully explains.

## 2. `coexposure_alert_log` sometimes has empty HQ columns

**Problem.** The deterministic values of a co-exposure alert (`hi_auditivo`,
`hq_laeq`, `hq_lcpeak`, `hq_voc`, `hq_co`, `wbgt_approx_c`, `laeq_value`,
`ototoxic_modifier`, `noise_action_effective`) are NULL in 1 of 6 rows (row 1,
`coexp_1797362904920`). In that row, the alert has the correct predicates, and the
HI values are in `payload`.

**How we found it.** We checked `coexposure_alert_log` while we diagnosed the failed
phase 1 of the 6-minute run (2026-12-15). The only row then had NULL in all HQ
columns. Later runs filled the columns, so the problem is intermittent.

**Root cause.** The "Save Coexposição Alert" node does not read the numbers from the
deterministic node ("Calcular HI de Coexposição"). It reads them back from the
LLM's output: `$json.analysis.alert[0].evidencias_brutas.<key>`. The agent prompt
tells the model to "repassar o objeto 'evidencias' recebido". In row 1, the model
copied the whole input object (`{dispara, zone_id, evidencias: {...}, predicados,
...}`), so the values are one level deeper and the expressions resolve to
`undefined`. `predicate_fired` and `zone_label` depend on the LLM in the same way.
This works against the design in rafael.pdf (sec. 2.5): the decision values are
deterministic and auditable, and the LLM only interprets.

**Proposed fix.** Map the log columns from the deterministic node through n8n's
paired items: `$('Calcular HI de Coexposição').item.json.evidencias.<key>`.
`predicate_fired` comes from `.predicados` and `zone_label` from `.zone_id`.
`alert_id` and `payload` still come from the agent's alert. The prompt does not
change.

## 3. With more than one zone, alerts are lost or go to the wrong zone

**Problem.** With one zone (all runs up to T5) every alert arrives. With several
zones, two things go wrong, with no error:

1. **Co-exposure.** The agent runs once for each zone with a fired predicate, but
   "Process Coexposição Analysis" reads only `$input.first()`. Only the first
   zone's alert is parsed, saved and published. The LLM calls for the other zones
   are paid for and thrown away.
2. **Air and noise.** The threshold agent (`AI_AGENT_AR`, `AI_AGENT_AUDIO`) gets the
   averages of all sensors in one prompt and correctly answers with a JSON array,
   one object per sensor. "Process Air/Audio Analysis 1" keeps only the first `{...}`
   it finds, so only the first sensor reaches the health agent and gets an alert.
   The other sensors' zones get nothing. Our first publish code also sent a
   multi-sensor alert under the first sensor's zone only.

**How we found it.** Co-exposure and the publish code: by reading the code before
the scale runs (2026-12-18). The threshold parse: in the first 3-zone scale run
(`results/run_20261218T143921Z/`). All 3 zones got their co-exposure alerts, but
only zone 1001 got air and noise alerts. The n8n executions show the query and
the threshold agent with all 3 sensors, and one item after "Process Air Analysis 1".

**Root cause.** The upstream parse nodes and our first publish code were written for
one sensor: they read `$input.first()`, or the first JSON object, and return one item.

**Fix (`build_workflow.py`).** Prompts and the HI rule do not change.
- `per_item()` runs the upstream code of the 5 parse nodes unchanged, once per input
  item, with each output paired with its item. A threshold agent's JSON array
  becomes one item per sensor. The health agent then runs once per sensor over a
  limit, and "Save Coexposição Alert" still reads its own zone's HI values.
- The 3 publish nodes publish every alert. An air or noise alert that lists several
  zones is split into one message per zone, with only that zone's sensors and the
  same `alert_id`. A sensor's zone comes from the rows of the 5-min query
  (`sensor_id` -> `zone_id`), then from the LLM's `zone_id`.
- With one sensor per path the output is the same as before. `test_glue.py` checks
  this on the upstream code.
- More LLM calls: with N sensors over a limit, the air or noise health agent runs
  N times per cycle (before: once).

**Limitation, not fixed.** When the predicate does not fire, "Algum Predicado
Disparou?" sends the item to "Stop — Sem Coexposição", which stops the whole
execution with an error. If one zone fires and another does not in the same cycle,
the stop can come before the fired zone's alert is sent. In the scale runs all zones
play the same timeline at the same time, so they fire together.

**Window parameter for the scale runs.** `WINDOW_MIN` (default 5) sets the
averaging window of the 5 queries and the interval of the 3 schedule triggers. The
scale runs use `WINDOW_MIN=1` and `PHASE_S=120` (2-min phases, to finish in one
day). This keeps the design rule phase = window + interval (600 s = 5 + 5 min), so
one cycle sees a window holding a single phase. Effects:
- The decision does not change: the HI node and the threshold tables read the
  averages, whatever the window length.
- The prompts still say "médias dos últimos 5 minutos" and "leitura isolada de 5
  min = curto_prazo". A 1-min reading is also isolated, so `curto_prazo` holds,
  but the alert text can say "5 minutos" for a 1-min average. The prompts are not
  changed, to stay comparable with T1.
- Each average holds about 6 readings instead of 30, so values near a limit can
  change from one cycle to the next.
- Detection latency is about 1.5 min instead of 7: do not compare it with T1.
- The LLM is called every minute. A call longer than 1 min (likely with many zones
  in one air or noise prompt) overlaps the next cycle.

## Other findings, not fixed

- **Original alert publishing.** The 3 Kafka nodes publish to `enqymo-air-alerts`,
  `enqymo-audio-alerts` and `enqymo-coexposure-alerts`, which no ContextNet
  component consumes. "Kafka (Ar)" has `sendInputData: false` and no `message`, so
  it would send an empty message. Our copy publishes to `GroupMessageTopic`
  (README, "Alert routing").
- **Tool name mismatch.** The co-exposure prompt refers to the tool
  `vector_base_audio_coexp`, but the node exposes the noise base as
  `vector_base_air` (its table is `audio_documents`). The model still finds it by
  its description.
- **VOC and CO units.** The HI code divides `AVG(gas)` by 1 ppm and `AVG(typps)` by
  9 ppm. On the real IAQ sensor, `gas` is a resistance in ohms and `TypPS` is a
  particle size. The simulation sends ppm (README, "Simulation conventions").
- **HI rule differs from the paper.** Listing 1 uses 80 dB(A) for HQ_noise (HI =
  1.48). The code uses 85 dB(A) and needs LAeq >= 80 for `ototoxicidade_ruido`, so
  the paper's case fires `hi_auditivo_coexposicao` instead.
- **Missing schemas.** No file defines the 8 tables the workflow reads. We authored
  them in `db/20_factory.sql` and `db/30_seeds.sql`.
- **LLM-made `alert_id`.** The IDs follow the prompt's example in different formats
  (`alert_482913`, `coexp_20261216-182824-7421`). Uniqueness is not guaranteed.
