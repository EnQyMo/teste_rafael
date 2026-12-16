-- Tables that Sonometro_001.json uses but no schema file defines.
-- Columns come from the workflow's insert mappings and agent prompts.

-- The air queries group by zone_id (Sonometro); AirFlow2's schema lacks it.
ALTER TABLE public.iot_sensor_data ADD COLUMN zone_id varchar(100);

CREATE TABLE public.audio_sensor_data (
  id serial PRIMARY KEY,
  sensor_id varchar(100) NOT NULL,
  zone_id varchar(100),
  "timestamp" timestamptz NOT NULL,
  tipo varchar(50),
  laeq numeric(6,2), lceq numeric(6,2), lzeq numeric(6,2), lcpeak numeric(6,2),
  lafmax numeric(6,2), lafmin numeric(6,2), lasmax numeric(6,2), lasmin numeric(6,2),
  laimax numeric(6,2), laimin numeric(6,2), lait numeric(6,2), laf5t numeric(6,2),
  ki numeric(6,2), kurtosis numeric(8,2), kurtosis_available boolean DEFAULT false,
  c_minus_a numeric(6,2),
  nc text, nr text, octave_bands text, percentiles text,
  duration_seconds numeric(10,2),
  risk_level varchar(20),
  validation_status varchar(20) DEFAULT 'valid',
  processed_at timestamptz DEFAULT now(),
  created_at timestamptz DEFAULT now()
);
CREATE INDEX ON public.audio_sensor_data ("timestamp");

-- One row each; the agents read config_value (see their prompts).
CREATE TABLE public.pollutant_thresholds       (id serial PRIMARY KEY, config_value jsonb NOT NULL, description text);
CREATE TABLE public.pollutant_disease_mappings (id serial PRIMARY KEY, config_value jsonb NOT NULL, description text);
CREATE TABLE public.noise_thresholds           (id serial PRIMARY KEY, config_value jsonb NOT NULL, description text);
CREATE TABLE public.noise_disease_mappings     (id serial PRIMARY KEY, config_value jsonb NOT NULL, description text);

-- One row per combination; the co-exposure agent matches 'combinacao'.
CREATE TABLE public.coexposure_disease_mappings (
  id serial PRIMARY KEY,
  combinacao text NOT NULL UNIQUE,
  predicado text NOT NULL,
  grupo_desfecho text,
  tempo_exposicao jsonb NOT NULL,
  evidencia text,
  nota_legal text
);

CREATE TABLE public.coexposure_alert_log (
  id serial PRIMARY KEY,
  alert_id varchar(100) NOT NULL,
  zone_label varchar(100),
  predicate_fired text[],
  hi_auditivo numeric(8,2), hq_laeq numeric(8,2), hq_lcpeak numeric(8,2),
  hq_voc numeric(8,2), hq_co numeric(8,2), wbgt_approx_c numeric(5,1),
  laeq_value numeric(6,2),
  ototoxic_modifier boolean,
  noise_action_effective numeric(6,2),
  payload jsonb,
  created_at timestamptz DEFAULT now()
);

-- Noise knowledge base, same shape as documents (n8n PGVector node).
CREATE TABLE public.audio_documents (
  id uuid PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
  text text,
  metadata jsonb,
  embedding vector
);
