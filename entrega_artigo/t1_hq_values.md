# T1: deterministic HI/HQ values of the co-exposure alerts

Source: table `coexposure_alert_log` of run `run_20261217T175150Z` (`db_coexposure_alert_log.csv`). These values come from the deterministic node "Calcular HI de Coexposição", not from the LLM. They replace Listing 1 of the article.

| phase | alert_id | predicate_fired | hq_laeq | hq_lcpeak | hq_voc | hq_co | hi_auditivo | wbgt_approx_c | noise_action_effective | ototoxic_modifier | laeq_value |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 ototoxic | coexp_1001_7f3a92 | {hi_auditivo_coexposicao} | 0.92 | 0.84 | 0.55 | 0.22 | 1.34 | 22.5 | 80.00 | t | 78.01 |
| 2 heat+noise | coexp_1797521904926841 | {calor_ruido_sinergia,atencao_nho01_abaixo_nr15} | 0.97 | 0.82 | 0.10 | 0.22 | 1.37 | 32.6 | 85.00 | f | 82.04 |

hq_laeq always divides LAeq by 85 dB(A) (`LIMIT.laeq_acao` in the node; 78.01/85 = 0.92). noise_action_effective is a separate limit: 80 dB(A) when ototoxic_modifier is on (hq_voc ≥ 0.5 or hq_co ≥ 0.5), otherwise 85 dB(A). Only the predicate ototoxicidade_ruido uses it; it does not change hq_laeq or hi_auditivo.

Note: the LLM text of the phase-1 alert says hq_laeq 0.92 is "against the effective acoustic limit lowered to 80 dB(A)". That is wrong: 0.92 is against 85 dB(A). The numbers in evidencias_brutas are correct.

## SQL

```sql
SELECT alert_id, predicate_fired, hq_laeq, hq_lcpeak, hq_voc, hq_co, hi_auditivo, wbgt_approx_c, noise_action_effective, ototoxic_modifier, laeq_value, created_at
FROM coexposure_alert_log
WHERE created_at >= '<run start>'
ORDER BY created_at;
```
