# T1: end-to-end scenario, per phase

Run `run_20261217T175150Z`, started 2026-12-17T17:51:50+00:00, 4 phases of 600 s. Script: `scripts/t1_tables.py`.

| phase | VOC ppm | CO ppm | T °C | RH % | PM2.5 µg/m³ | PM10 µg/m³ | CO2 ppm | LAeq dB(A) | LCpeak dB(C) | n_sent A/B | expected (check.py) | alerts received by ESP-B | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 baseline | 0.1 | 2.0 | 23.02 | 49.97 | 8.0 | 14.95 | 599.53 | 69.99 | 99.84 | 59/59 | no alert | none | PASS |
| 1 ototoxic | 0.55 | 2.0 | 23.0 | 49.98 | 8.0 | 15.04 | 600.12 | 78.02 | 114.93 | 60/60 | co_exposure: hi_auditivo_coexposicao | co_exposure (hi_auditivo_coexposicao) | PASS |
| 2 heat+noise | 0.1 | 2.01 | 30.0 | 69.93 | 7.99 | 14.96 | 600.71 | 82.03 | 112.13 | 60/60 | co_exposure: calor_ruido_sinergia | noise (LAeq); co_exposure (calor_ruido_sinergia, atencao_nho01_abaixo_nr15); air (PM2.5)* | PASS |
| 3 air spike | 0.1 | 2.0 | 22.94 | 50.01 | 45.01 | 70.04 | 1603.71 | 69.96 | 100.09 | 60/60 | air: PM2.5 or CO2 | air (CO2, PM10, PM2.5); air (CO2, PM10, PM2.5)* | PASS |

Means are over every reading the node sent in the phase (ESP-A air, ESP-B noise; ±2% jitter around the phase means of `factory/esp/timeline.lua`). Simulation convention: field G = VOC in ppm, TypPS = CO in ppm.

A received alert at time t reflects the 5-min window [t − 5 min, t]; it is counted in the phase of t − 2.5 min. `*` marks an alert whose window crosses a phase boundary (it also holds readings of the next phase).

## Full check.py output

```
alerts received by ESP-B: 6 {'co_exposure': 2, 'noise': 1, 'air': 3}
PASS 0 baseline: no alert
PASS 1 ototoxic: hi_auditivo_coexposicao
PASS 2 heat+noise: calor_ruido_sinergia
PASS 3 air spike: air alert on PM2.5/CO2
PASS delivery: alerts stored in alert_notifications
PASS timestamps: every alert's timestamp is real
PASS HI log: co-exposure rows have their HQ values
```
