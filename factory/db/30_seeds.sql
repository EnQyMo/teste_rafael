-- Seed configuration for the simulation. Authored for this project (no
-- original dump exists): air bands from INSPIRE/README.md, noise and
-- co-exposure rules from rafael.pdf (sec. 2.4, Tables 1-2).
-- Simulation convention: VOC and CO are in ppm (sensor fields G and TypPS),
-- matching the 1 ppm / 9 ppm limits of the co-exposure HI code.

INSERT INTO pollutant_thresholds (config_value, description) VALUES ($${
"metricas": [
 {"nome":"CO2","unidade":"ppm","independente":true,"referencia":"ANVISA RE 9/2003 / ASHRAE 62.1",
  "thresholds":{"low":{"min":0,"max":1000},"moderate":{"min":1001,"max":1500},"high":{"min":1501,"max":2000},"critical":{"min":2001,"max":null}}},
 {"nome":"PM2.5","unidade":"µg/m³","independente":true,"referencia":"EPA AQI / OMS 2021",
  "thresholds":{"low":{"min":0,"max":12},"moderate":{"min":12.1,"max":35.4},"high":{"min":35.5,"max":55.4},"critical":{"min":55.5,"max":null}}},
 {"nome":"PM10","unidade":"µg/m³","independente":true,"referencia":"EPA AQI / OMS 2021",
  "thresholds":{"low":{"min":0,"max":54},"moderate":{"min":55,"max":154},"high":{"min":155,"max":254},"critical":{"min":255,"max":null}}},
 {"nome":"VOC","unidade":"ppm","independente":true,"referencia":"Limite de tolerancia simulado de 1 ppm (mesmo valor do calculo de HI de coexposicao)",
  "thresholds":{"low":{"min":0,"max":0.99},"moderate":{"min":1,"max":2.99},"high":{"min":3,"max":9.99},"critical":{"min":10,"max":null}}},
 {"nome":"CO","unidade":"ppm","independente":true,"referencia":"EPA AQI",
  "thresholds":{"low":{"min":0,"max":9},"moderate":{"min":9.1,"max":35},"high":{"min":35.1,"max":100},"critical":{"min":100.1,"max":null}}}
]}$$, 'Limiares de qualidade do ar (simulacao)');

INSERT INTO pollutant_disease_mappings (config_value, description) VALUES ($${
"metricas": [
 {"nome":"CO2","tempo_exposicao":{
   "curto_prazo":{"doencas":["dor de cabeca leve","dificuldade de concentracao","fadiga"],"gravidade":"leve","intervalo":"minutos a 7 dias","ref":"ANVISA RE 9/2003; Cedeno Laurent et al. 2021"},
   "medio_prazo":{"doencas":["queda de desempenho cognitivo","sintomas de edificio doente"],"gravidade":"moderada","intervalo":"semanas","ref":"Cedeno Laurent et al. 2021"},
   "longo_prazo":{"doencas":["evidencia limitada para efeitos cronicos em niveis internos"],"gravidade":"indeterminada","intervalo":"meses a anos","ref":"OMS 2010 (diretrizes de qualidade do ar interior)"}}},
 {"nome":"PM2.5","tempo_exposicao":{
   "curto_prazo":{"doencas":["asma","bronquite","irritacao respiratoria"],"gravidade":"moderada","intervalo":"minutos a 7 dias","ref":"OMS 2021; EPA AQI"},
   "medio_prazo":{"doencas":["exacerbacao de DPOC","inflamacao sistemica"],"gravidade":"moderada","intervalo":"semanas a meses","ref":"OMS 2021"},
   "longo_prazo":{"doencas":["doenca cardiovascular","DPOC","cancer de pulmao"],"gravidade":"grave","intervalo":"anos","ref":"OMS 2021"}}},
 {"nome":"PM10","tempo_exposicao":{
   "curto_prazo":{"doencas":["asma","bronquite","irritacao respiratoria"],"gravidade":"moderada","intervalo":"minutos a 7 dias","ref":"OMS 2021; EPA AQI"},
   "medio_prazo":{"doencas":["exacerbacao de doencas respiratorias cronicas"],"gravidade":"moderada","intervalo":"semanas a meses","ref":"OMS 2021"},
   "longo_prazo":{"doencas":["reducao da funcao pulmonar","doenca respiratoria cronica"],"gravidade":"grave","intervalo":"anos","ref":"OMS 2021"}}},
 {"nome":"VOC","tempo_exposicao":{
   "curto_prazo":{"doencas":["irritacao de olhos, nariz e garganta","dor de cabeca","tontura"],"gravidade":"leve a moderada","intervalo":"minutos a horas","ref":"OMS 2010 (diretrizes de qualidade do ar interior)"},
   "medio_prazo":{"doencas":["efeito ototoxico (potencializa perda auditiva quando ha ruido)"],"gravidade":"moderada","intervalo":"semanas a meses","ref":"OSHA/NIOSH SHIB 03-08-2018; EU-OSHA 2009"},
   "longo_prazo":{"doencas":["perda auditiva","efeitos neurologicos","efeitos hepaticos"],"gravidade":"grave","intervalo":"anos","ref":"ACGIH 2019 (notacao OTO); Morata et al. 1994"}}},
 {"nome":"CO","tempo_exposicao":{
   "curto_prazo":{"doencas":["dor de cabeca","nauseas","confusao mental","fadiga"],"gravidade":"moderada a grave","intervalo":"minutos a poucas horas","ref":"EPA; OMS 2010"},
   "medio_prazo":{"doencas":["efeito ototoxico (potencializa perda auditiva quando ha ruido)"],"gravidade":"moderada","intervalo":"semanas a meses","ref":"OSHA/NIOSH SHIB 03-08-2018"},
   "longo_prazo":{"doencas":["sequelas neurologicas","doenca cardiovascular"],"gravidade":"grave","intervalo":"anos","ref":"OMS 2010"}}}
]}$$, 'Mapeamento poluente -> doencas (simulacao)');

INSERT INTO noise_thresholds (config_value, description) VALUES ($${
"metricas": [
 {"nome":"LAeq","unidade":"dB(A)","independente":true,"referencia":"NHO-01 (nivel de acao 80) / NR-15 (85 por 8 h)",
  "thresholds":{"low":{"min":0,"max":79.9},"moderate":{"min":80,"max":84.9},"high":{"min":85,"max":89.9},"critical":{"min":90,"max":null}}},
 {"nome":"LCpeak","unidade":"dB(C)","independente":true,"referencia":"NR-15 Anexo 2 / OSHA (140 dB de pico)",
  "thresholds":{"low":{"min":0,"max":134.9},"moderate":{"min":135,"max":139.9},"high":{"min":140,"max":144.9},"critical":{"min":145,"max":null}}},
 {"nome":"Kurtosis","unidade":"adimensional","independente":true,"referencia":"Qiu et al. 2020 (ruido complexo)",
  "thresholds":{"low":{"min":0,"max":10},"moderate":{"min":10.1,"max":50},"high":{"min":50.1,"max":75},"critical":{"min":75.1,"max":null}}},
 {"nome":"KI","unidade":"dB","independente":false,"referencia":"DIN 45645 (acrescimo por impulsividade)",
  "thresholds":{"modificador_relevante":{"min":3}}},
 {"nome":"C_menos_A","unidade":"dB","independente":false,"referencia":"Triagem de ruido de baixa frequencia (C-A)",
  "thresholds":{"flag_triagem_lfn":{"min":20}}}
]}$$, 'Limiares acusticos (simulacao)');

INSERT INTO noise_disease_mappings (config_value, description) VALUES ($${
"metricas": [
 {"nome":"LAeq","tempo_exposicao":{
   "curto_prazo":{"doencas":["mudanca temporaria de limiar auditivo","zumbido temporario","estresse","irritabilidade"],"gravidade":"moderada","intervalo":"minutos a horas","ref":"NIOSH 1998; OMS 2018"},
   "medio_prazo":{"doencas":["disturbios do sono","hipertensao arterial"],"gravidade":"moderada","intervalo":"semanas a meses","ref":"OMS 2018 (Environmental Noise Guidelines)"},
   "longo_prazo":{"doencas":["perda auditiva induzida por ruido (PAIR)","zumbido persistente","doenca cardiaca isquemica"],"gravidade":"grave","intervalo":"anos","ref":"NIOSH 1998; OMS 2018"}}},
 {"nome":"LCpeak","tempo_exposicao":{
   "curto_prazo":{"doencas":["trauma acustico","zumbido"],"gravidade":"grave","intervalo":"imediato","ref":"NR-15 Anexo 2; OSHA"},
   "medio_prazo":{"doencas":["perda auditiva permanente apos eventos repetidos"],"gravidade":"grave","intervalo":"semanas a meses","ref":"NIOSH 1998"},
   "longo_prazo":{"doencas":["PAIR"],"gravidade":"grave","intervalo":"anos","ref":"NIOSH 1998"}}},
 {"nome":"Kurtosis","tempo_exposicao":{
   "curto_prazo":{"doencas":["mudanca temporaria de limiar auditivo"],"gravidade":"moderada","intervalo":"horas","ref":"Qiu et al. 2020"},
   "medio_prazo":{"doencas":["PAIR acelerada por ruido impulsivo"],"gravidade":"moderada a grave","intervalo":"meses","ref":"Qiu et al. 2020"},
   "longo_prazo":{"doencas":["PAIR acelerada por ruido impulsivo"],"gravidade":"grave","intervalo":"anos","ref":"Qiu et al. 2020"}}}
]}$$, 'Mapeamento metrica acustica -> doencas (simulacao)');

INSERT INTO coexposure_disease_mappings (combinacao, predicado, grupo_desfecho, tempo_exposicao, evidencia, nota_legal) VALUES
('Multiplos fatores acusticos', 'hi_auditivo_coexposicao', 'Auditivo', $${
  "curto_prazo":{"doencas":["mudanca temporaria de limiar auditivo","zumbido"],"gravidade":"moderada","intervalo":"horas","ref":"US EPA 1986; ATSDR 2004 (indice de perigo)"},
  "medio_prazo":{"doencas":["PAIR em agentes abaixo dos limites isolados"],"gravidade":"moderada a grave","intervalo":"meses","ref":"OSHA/NIOSH SHIB 03-08-2018"},
  "longo_prazo":{"doencas":["PAIR","zumbido persistente"],"gravidade":"grave","intervalo":"anos","ref":"OSHA/NIOSH SHIB 03-08-2018; EU-OSHA 2009"}}$$,
 'Soma de quocientes de perigo do mesmo desfecho (HI >= 1) mesmo com cada agente abaixo do seu limite', NULL),
('VOC / CO + ruido', 'ototoxicidade_ruido', 'Auditivo', $${
  "curto_prazo":{"doencas":["zumbido","mudanca temporaria de limiar auditivo"],"gravidade":"moderada","intervalo":"horas","ref":"OSHA/NIOSH SHIB 03-08-2018"},
  "medio_prazo":{"doencas":["perda auditiva com exposicao quimica abaixo do PEL e ruido abaixo do limite legal"],"gravidade":"grave","intervalo":"meses","ref":"OSHA/NIOSH SHIB 03-08-2018; EU-OSHA 2009"},
  "longo_prazo":{"doencas":["perda auditiva induzida por ruido e ototoxicos","zumbido persistente"],"gravidade":"grave","intervalo":"anos","ref":"ACGIH 2019 (notacao OTO); Morata et al. 1994"}}$$,
 'Sinergia reconhecida por OSHA/NIOSH e EU-OSHA; ACGIH notacao OTO desde 2019; limite de ruido rebaixado de 85 para 80 dB(A) com HQ do ototoxico >= 0,5', NULL),
('Calor + ruido', 'calor_ruido_sinergia', 'Cardiovascular / Hepatico e metabolico', $${
  "curto_prazo":{"doencas":["elevacao aguda da pressao arterial","aumento do cortisol salivar"],"gravidade":"moderada","intervalo":"horas","ref":"Jafari et al. 2021"},
  "medio_prazo":{"doencas":["alteracoes de ECG (OR 1,81)","disfuncao hepatica (OR 1,58)"],"gravidade":"moderada a grave","intervalo":"meses","ref":"Li et al. 2025 (BMC Public Health)"},
  "longo_prazo":{"doencas":["hipertensao (OR 1,94; IC95% 1,61-2,36)"],"gravidade":"grave","intervalo":"anos","ref":"Li et al. 2025 (BMC Public Health)"}}$$,
 'WBGT >= 25 C com ruido >= 80 dB(A): OR 1,94 para hipertensao em 10.275 trabalhadores, interacao p < 0,001', NULL),
('Dose entre NHO-01 e NR-15', 'atencao_nho01_abaixo_nr15', 'Auditivo', $${
  "curto_prazo":{"doencas":["fadiga auditiva"],"gravidade":"leve","intervalo":"horas","ref":"NHO-01 (Fundacentro 2001)"},
  "medio_prazo":{"doencas":["risco aumentado de PAIR com exposicao continuada"],"gravidade":"moderada","intervalo":"meses","ref":"NHO-01; NIOSH 1998"},
  "longo_prazo":{"doencas":["PAIR"],"gravidade":"moderada a grave","intervalo":"anos","ref":"NIOSH 1998"}}$$,
 'Nivel entre o nivel de acao da NHO-01 (80 dB(A)) e o limite da NR-15 (85 dB(A))',
 'Nivel entre 80 e 85 dB(A): acima do nivel de acao da NHO-01, mas abaixo do limite de tolerancia da NR-15. E uma medida preventiva, NAO uma nao-conformidade legal.');
