# T7: trigger sensitivity to sound level meter error

Code under test: n8n node `Calcular HI de Coexposição`, run verbatim with node (`scripts/t7_hi_node__Calcular_HI_de_Coexposicao.js`, extracted by `scripts/t7_sensitivity.py`).
Inputs: phase means of `factory/esp/timeline.lua`; error δ added to LAeq and LCpeak; air unchanged; no kurtosis (`kurtosis_available=false`, as sent by the nodes). Full grid: `t7_sensitivity.csv`.

## Predicates fired per phase and δ (dB)

| Phase | -5 | -4 | -3 | -2 | -1 | +0 | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 baseline | – | – | – | – | – | – | – | – | – | – | – |
| 1 ototoxic | HI | HI | HI | HI | HI | HI | HI | HI+OTO | HI+OTO | HI+OTO | HI+OTO |
| 2 heat+noise | – | – | – | HEAT+NHO | HEAT+NHO | HEAT+NHO | HEAT+NHO | HEAT+NHO | HEAT | HEAT | HEAT |
| 3 air spike | – | – | – | – | – | – | – | – | – | – | – |

HI = `hi_auditivo_coexposicao`, OTO = `ototoxicidade_ruido`, HEAT = `calor_ruido_sinergia`, NHO = `atencao_nho01_abaixo_nr15`, – = no predicate (no LLM call).

## Stable range (δ grid −5…+5 dB in which the fired predicate set is the same as at δ = 0)

| Phase | Predicates at δ=0 | Stable δ range | hi_auditivo at δ=−5 / 0 / +5 | WBGT (°C) |
|---|---|---|---|---|
| 0 baseline | – | -5 … +5 dB | 1.1 / 1.18 / 1.26 | 22.5 |
| 1 ototoxic | hi_auditivo_coexposicao | -5 … +1 dB | 1.25 / 1.33 / 1.41 | 22.5 |
| 2 heat+noise | calor_ruido_sinergia|atencao_nho01_abaixo_nr15 | -2 … +2 dB | 1.29 / 1.36 / 1.44 | 32.6 |
| 3 air spike | – | -5 … +5 dB | 1.1 / 1.18 / 1.26 | 22.5 |

## Margins (0.1 dB sweep, −30…+15 dB)

| Phase | Event | First δ where it happens |
|---|---|---|
| 1 ototoxic | `hi_auditivo_coexposicao` stops firing | -21.5 dB |
| 1 ototoxic | no predicate fires (no alert) | -21.5 dB |
| 2 heat+noise | `calor_ruido_sinergia` stops firing | -2.1 dB |
| 2 heat+noise | no predicate fires (no alert) | -2.1 dB |
| 0 baseline | false alarm (any predicate fires) | 10.0 dB (atencao_nho01_abaixo_nr15) |
| 0 baseline | co-exposure false alarm (HI, OTO or HEAT) | none up to +15 dB |

## Reading

1. Phase 2 is the most sensitive: `calor_ruido_sinergia` stops at δ = -2.1 dB, because its LAeq (82 dB(A)) is close to the 80 dB(A) NHO-01 level that the predicate requires. Positive errors keep it firing.
2. Phase 1: `hi_auditivo_coexposicao` keeps firing down to δ = -21.5 dB. hi_auditivo is already above 1 at baseline sound levels (1.18 in phase 0), so in this scenario the predicate is decided by the "two HQs ≥ 0.5" condition, that is by hq_voc = 0.55, not by the sound level. From δ = +2.0 dB, `ototoxicidade_ruido` also fires.
3. Phase 0: no co-exposure false alarm (HI, OTO, HEAT) for any δ up to +15 dB; only the informative `atencao_nho01_abaixo_nr15` fires from δ = +10.0 dB (LAeq reaches 80 dB(A)). Phase 3 (air only) does not change in −5…+5 dB.

Limitation: the workflow uses MAX(lcpeak) over the 5-min window; with the nodes' ±2 % jitter the real input is up to 2 % above the phase mean used here (hq_lcpeak enters hi_auditivo with weight 0.5).
