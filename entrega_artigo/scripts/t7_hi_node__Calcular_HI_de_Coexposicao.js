

const airRows   = ($('Postgres AVG Ar 5min (Coexp)').first().json.sensors) || [];
const soundRows = ($('Postgres AVG Som 5min (Coexp)').first().json.sensors) || [];

const byZone = {};
for (const a of airRows) {
  const match = soundRows.find(s => s.zone_id === a.zone_id);
  if (match) byZone[a.zone_id] = { zone: a.zone_id, air: a, sound: match };
}

const zones = Object.values(byZone);

const LIMIT = {
  laeq_acao: 85,            // NR-15 Anexo 1 / NIOSH REL (q=5)
  laeq_acao_nho01: 80,      // NHO-01 (q=3) — mais protetor
  lcpeak: 140,               // NR-15 Anexo 2 / OSHA impulsivo
  voc_ppm: 1,                // ajuste ao sensor real do IAQ 3R-01 (gas/VOC) — placeholder documentado
  co_ppm: 9,                 // EPA "low" superior — ver pollutant_thresholds do AirFlow
  wbgt_c: 25,                // Li et al. 2025 (BMC Public Health) — WBGT>=25C + LEX,8h>=80dB(A)
};

function hq(value, limit) {
  if (value === null || value === undefined || !isFinite(value) || !limit) return 0;
  return value / limit;
}

function wbgtApprox(tempC, rh) {
  if (tempC === null || rh === null || tempC === undefined || rh === undefined) return null;
  const e = (rh / 100) * 6.105 * Math.exp((17.27 * tempC) / (237.7 + tempC));
  return 0.567 * tempC + 0.393 * e + 3.94;
}

const results = [];

for (const z of zones) {
  const laeq = z.sound.avg_laeq;
  const lcpeak = z.sound.max_lcpeak;
  const kurtosis = z.sound.kurtosis_available ? z.sound.avg_kurtosis : null;
  const voc = z.air.avg_voc;
  const co = z.air.avg_co;
  const temp = z.air.avg_temperature;
  const rh = z.air.avg_humidity;

  const hqLaeq = hq(laeq, LIMIT.laeq_acao);
  const hqLcpeak = hq(lcpeak, LIMIT.lcpeak);
  const hqVoc = hq(voc, LIMIT.voc_ppm);
  const hqCo = hq(co, LIMIT.co_ppm);
  const wbgt = wbgtApprox(temp, rh);

  // ---- Regra 1: HI auditivo aditivo (mesmo desfecho-alvo: PAIR/estresse) --
  // Curtose entra como multiplicador do HQ do LAeq (Goley et al. 2011),
  // nao como HQ independente somado — evita dupla contagem da mesma via.
  const kurtosisMultiplier = (kurtosis !== null && kurtosis > 10)
    ? 1 + Math.min(kurtosis, 75) / 75  // ate 2x quando kurtosis>=75
    : 1;
  const hiAuditivo = (hqLaeq * kurtosisMultiplier) + (hqLcpeak * 0.5);

  const acimaDeMetade = [hqLaeq, hqVoc, hqCo].filter(v => v >= 0.5).length;

  // ---- Regra 2: rebaixamento por ototoxicidade (NIOSH/OSHA, EU-OSHA) -----
  const ototoxicModifier = (hqVoc >= 0.5 || hqCo >= 0.5);
  const limiteAcusticoEfetivo = ototoxicModifier ? LIMIT.laeq_acao_nho01 : LIMIT.laeq_acao;

  // ---- Regra 3: calor + ruido (Li et al. 2025 — OR=1.94, RERI=0.26) ------
  const calorRuidoSinergia = (wbgt !== null && wbgt >= LIMIT.wbgt_c && laeq >= LIMIT.laeq_acao_nho01);

  const predicados = [];
  if (acimaDeMetade >= 2 && hiAuditivo > 1) predicados.push('hi_auditivo_coexposicao');
  if (ototoxicModifier && laeq >= limiteAcusticoEfetivo) predicados.push('ototoxicidade_ruido');
  if (calorRuidoSinergia) predicados.push('calor_ruido_sinergia');

  if (!ototoxicModifier && laeq >= LIMIT.laeq_acao_nho01 && laeq < LIMIT.laeq_acao) {
    predicados.push('atencao_nho01_abaixo_nr15'); // dose entre NHO-01 e NR-15 — informativo
  }

  results.push({
    json: {
      zone_id: z.zone,
      sensor_id_ar: z.air.sensor_id,
      sensor_id_som: z.sound.sensor_id,
      predicados,
      dispara: predicados.length > 0,
      evidencias: {
        laeq, lcpeak, kurtosis, kurtosis_available: z.sound.kurtosis_available,
        voc, co, temp, rh,
        wbgt_aproximado_c: wbgt !== null ? Math.round(wbgt * 10) / 10 : null,
        hq_laeq: Math.round(hqLaeq * 100) / 100,
        hq_lcpeak: Math.round(hqLcpeak * 100) / 100,
        hq_voc: Math.round(hqVoc * 100) / 100,
        hq_co: Math.round(hqCo * 100) / 100,
        hi_auditivo: Math.round(hiAuditivo * 100) / 100,
        ototoxic_modifier: ototoxicModifier,
        limite_acustico_efetivo_dbA: limiteAcusticoEfetivo,
      },
      timestamp: new Date().toISOString(),
    }
  });
}

return results.length ? results : [{ json: { dispara: false, predicados: [], zonas_avaliadas: 0 } }];
