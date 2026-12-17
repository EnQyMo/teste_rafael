# T2: single-threshold monitor vs HI-based trigger

Run started 2026-12-17T17:51:50+00:00, phases of 600 s. Script: `scripts/t2_baseline.py`.

| Phase | Single-threshold alarm? (parameter) | HI-based trigger? (predicate, HI) | Detected only by co-exposure? | Single-threshold with LAeq ≥ 80 instead of 85? | Alerts received by ESP-B |
|---|---|---|---|---|---|
| 0 baseline | no | no | no | no | none |
| 1 ototoxic | no | yes (hi_auditivo_coexposicao; HI 1.34) | yes | no | co_exposure×1 |
| 2 heat+noise | no | yes (calor_ruido_sinergia,atencao_nho01_abaixo_nr15; HI 1.37) | yes | yes | air*×1, co_exposure×1, noise×1 |
| 3 air spike | yes (CO2, PM10, PM2.5) | no | no | yes | air×1, air*×1 |

## Isolated limits of the single-threshold monitor

| Parameter | Limit | Source |
|---|---|---|
| LAeq | ≥ 85 dB(A) | NR-15 Annex 1 (85 dB(A), 8 h); LIMIT.laeq_acao in the HI node |
| LCpeak | ≥ 140 dB(C) | NR-15 Annex 2 / OSHA impulse peak; LIMIT.lcpeak in the HI node |
| VOC | ≥ 1 ppm | LIMIT.voc_ppm in the HI node; simulated limit, the node calls it a documented placeholder (no standard) |
| CO | ≥ 9 ppm | LIMIT.co_ppm in the HI node (EPA); also top of the 'low' CO band, db/30_seeds.sql (EPA AQI) |
| PM2.5 | ≥ 12.1 µg/m³ | start of the 'moderate' PM2.5 band, db/30_seeds.sql (EPA AQI / WHO 2021); the most sensitive band edge |
| PM10 | ≥ 55 µg/m³ | start of the 'moderate' PM10 band, db/30_seeds.sql (EPA AQI / WHO 2021) |
| CO2 | ≥ 1001 ppm | start of the 'moderate' CO2 band, db/30_seeds.sql (ANVISA RE 9/2003 / ASHRAE 62.1) |

Variant column: LAeq ≥ 80 dB(A) (NHO-01 action level; also the start of the 'moderate' LAeq band in db/30_seeds.sql, used by the system's own noise path).

## 5-min windows (means of the readings sent; LCpeak = max)

| # | Start (UTC) | Phase | n A/B | LAeq | LCpeak | VOC | CO | PM2.5 | PM10 | CO2 | Single alarm | LAeq ≥ 80 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 17:51:50 | 0 baseline | 29/29 | 70.07 | 101.55 | 0.1 | 2.0 | 7.98 | 14.95 | 598.95 | – | False |
| 1 | 17:56:50 | 0 baseline | 30/30 | 69.92 | 101.88 | 0.1 | 2.01 | 8.02 | 14.95 | 600.09 | – | False |
| 2 | 18:01:50 | 1 ototoxic | 30/30 | 78.12 | 117.22 | 0.55 | 2.0 | 8.01 | 15.04 | 599.51 | – | False |
| 3 | 18:06:50 | 1 ototoxic | 30/30 | 77.92 | 117.22 | 0.55 | 1.99 | 7.98 | 15.03 | 600.72 | – | False |
| 4 | 18:11:50 | 2 heat+noise | 30/30 | 81.97 | 114.21 | 0.1 | 2.0 | 7.98 | 14.96 | 600.73 | – | True |
| 5 | 18:16:50 | 2 heat+noise | 30/30 | 82.09 | 114.15 | 0.1 | 2.01 | 8.0 | 14.96 | 600.68 | – | True |
| 6 | 18:21:50 | 3 air spike | 30/30 | 69.85 | 101.95 | 0.1 | 2.0 | 44.94 | 70.12 | 1605.98 | PM2.5+PM10+CO2 | False |
| 7 | 18:26:50 | 3 air spike | 30/30 | 70.08 | 101.95 | 0.1 | 2.0 | 45.09 | 69.95 | 1601.44 | PM2.5+PM10+CO2 | False |

Attribution: a coexposure_alert_log row or received alert at time t reflects the window [t − 5 min, t]; it is counted in the phase of t − 2.5 min. Rows whose window crosses a phase boundary are counted in `hi_rows_window_crosses_boundary` of the CSV; received alerts whose window crosses a phase boundary are marked with `*` (e.g. `air*`: the window also holds readings of the next phase).
