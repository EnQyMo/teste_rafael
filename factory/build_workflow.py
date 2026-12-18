"""Builds the n8n workflow and credentials for the virtual factory.

Base: Sonometro_001.json (air, noise and co-exposure flows from rafael.pdf),
plus the air-reading ingest of INSPIRE/workflows/AirFlow2.json. Changes:
- both webhooks -> one Kafka Trigger on AppModel (readings come from the ESPs
  through the ContextNet gateway as SwapData JSON with a base64 message);
- Supabase nodes -> Postgres nodes (local pgvector);
- Gemini / OpenAI chat models -> DeepSeek (deepseek-flash);
- Gemini embeddings -> Ollama (nomic-embed-text);
- alerts -> GroupMessageTopic with key = zone, so the gateway groupcasts them.
- fixes from WORKFLOW_FINDINGS.md: agent system prompts made expressions
  (#1), co-exposure log columns read from the deterministic HI node (#2).
The prompt text and the co-exposure HI code are kept as they are.

Usage: python3 build_workflow.py  (writes n8n/workflow.json, n8n/credentials.json)
"""
import json
import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "n8n"
# Averaging window = schedule interval of the three alert flows, in minutes (upstream: 5).
# The scenario's PHASE_S should be 2 x this, so one cycle sees a window of a single phase.
WINDOW_MIN = int(os.environ.get("WINDOW_MIN", "5"))

CRED = {
    "postgres": {"id": "factoryPostgres1", "name": "Factory Postgres"},
    "deepSeekApi": {"id": "factoryDeepSeek1", "name": "Factory DeepSeek"},
    "ollamaApi": {"id": "factoryOllama001", "name": "Factory Ollama"},
    "kafka": {"id": "factoryKafka0001", "name": "Factory Kafka"},
}

DECODE = """// SwapData from the gateway: the ESP's bytes are in 'message', base64.
const out = [];
for (const item of $input.all()) {
  let r;
  try { r = JSON.parse(Buffer.from(item.json.message || '', 'base64').toString('utf8')); }
  catch (e) { continue; } // not a reading (e.g. a context or another app's record)
  if (r && (r.kind === 'air' || r.kind === 'audio')) out.push({ json: { kind: r.kind, body: r } });
}
return out;
"""

# Same output for the three alert flows: the Kafka node publishes value under key (the zone).
# Every input item is published, not only the first, and an air/noise alert, which lists the
# sensors of every zone, is split into one message per zone holding only that zone's sensors.
# A sensor's zone comes from the 5-min query rows (ground truth), then the LLM's zone_id
# (WORKFLOW_FINDINGS.md #3).
PUBLISH = """const zoneOf = {};
for (const s of (%(rows)s)) zoneOf[s.sensor_id] = String(s.zone_id);
const out = [];
const send = (zone, alert) => out.push({ json: { key: String(zone), value: JSON.stringify({ topic: 'Alert',
  message: Buffer.from(JSON.stringify({ flow: '%(flow)s', ...alert })).toString('base64') }) } });
for (const alert of (%(alerts)s)) {
  if (!alert) continue;
  if (!alert.sensores?.length) { send(alert.zone_id || '1001', alert); continue; }
  const byZone = {};
  for (const s of alert.sensores) (byZone[zoneOf[s.sensor_id] || s.zone_id || alert.zone_id || '1001'] ||= []).push(s);
  for (const [zone, sensores] of Object.entries(byZone)) send(zone, { ...alert, sensores });
}
return out;
"""
PUBLISH_FOR = {
    "Process Air Analysis 4 (Kafka)": PUBLISH % dict(
        flow="air", rows="$('Postgres AVG Ar 5min').first().json.sensors || []",
        alerts="$input.all().map(i => JSON.parse(i.json.message_content))"),
    "Process Audio Analysis 4 (Kafka)": PUBLISH % dict(
        flow="noise", rows="$('Postgres AVG Som 5min').first().json.sensors || []",
        alerts="$input.all().map(i => JSON.parse(i.json.message_content))"),
    "Prepare Kafka Payload (Coexp)": PUBLISH % dict(
        flow="co_exposure", rows="[]",
        alerts="$('If Coexposição Alert Exists').all().map(i => i.json.analysis.alert[0])"),
}

# The upstream parse nodes read only $input.first() and keep only the first JSON object, so with
# several sensors or zones only the first one goes on (WORKFLOW_FINDINGS.md #3). per_item() runs the
# upstream code unchanged once per input item, each output paired with its item; a threshold
# agent's JSON array (one object per sensor) becomes one item per sensor.
PER_ITEM = ["Process Air Analysis 1", "Process Audio Analysis 1",  # threshold agents
            "Process Air Analysis", "Process Audio Analysis", "Process Coexposição Analysis"]  # alert agents


def per_item(code):
    first = "$input.first().json.output"
    assert code.startswith("const aiResponse = " + first), "upstream parse code changed"
    code = code.replace(first, "item.json.output")
    for v in ("analysis", "analisys"):
        code = code.replace("return { json: { %s } };" % v, "return [{ json: { %s }, pairedItem: i }];" % v)
    code = code.replace("  const start = cleaned.indexOf('{');",
                        "  if (cleaned.startsWith('[')) "
                        "return JSON.parse(cleaned).map(a => ({ json: { analisys: a }, pairedItem: i }));\n"
                        "  const start = cleaned.indexOf('{');")
    assert "pairedItem: i }];" in code
    return "return $input.all().flatMap((item, i) => {\n" + code.rstrip() + "\n});\n"


# coexposure_alert_log columns read from the deterministic HI node, not from the
# LLM's echo of it (WORKFLOW_FINDINGS.md #2).
HI_LOG = {
    "zone_label": "zone_id", "predicate_fired": "predicados",
    **{c: "evidencias." + k for c, k in {
        "hi_auditivo": "hi_auditivo", "hq_laeq": "hq_laeq", "hq_lcpeak": "hq_lcpeak", "hq_voc": "hq_voc",
        "hq_co": "hq_co", "wbgt_approx_c": "wbgt_aproximado_c", "laeq_value": "laeq",
        "ototoxic_modifier": "ototoxic_modifier", "noise_action_effective": "limite_acustico_efetivo_dbA"}.items()},
}


def cred(kind):
    return {kind: CRED[kind]}


def to_postgres_insert(n):
    """Supabase 'create row' -> Postgres insert with the same column expressions."""
    p = n["parameters"]
    cols = {f["fieldId"]: f["fieldValue"] for f in p["fieldsUi"]["fieldValues"]}
    n.update(type="n8n-nodes-base.postgres", typeVersion=2.6, credentials=cred("postgres"))
    n["parameters"] = {
        "schema": {"__rl": True, "mode": "list", "value": "public"},
        "table": {"__rl": True, "mode": "name", "value": p["tableId"]},
        "columns": {"mappingMode": "defineBelow", "value": cols, "matchingColumns": [], "schema": []},
        "options": {},
    }


def main():
    wf = json.loads((ROOT / "Sonometro_001.json").read_text())
    air = {n["name"]: n for n in json.loads((ROOT / "INSPIRE/workflows/AirFlow2.json").read_text())["nodes"]}

    drop = {"Data Webhook", "Respond 200 OK"}
    nodes = [n for n in wf["nodes"] if n["name"] not in drop]
    conns = {k: v for k, v in wf["connections"].items() if k not in drop}
    for v in conns.values():
        for outs in v.values():
            for i, o in enumerate(outs):
                outs[i] = [t for t in (o or []) if t["node"] not in drop]

    # AirFlow2 ingest, now also storing zone_id (the co-exposure join needs it).
    v_air, s_air = air["Validate IoT Data"], air["Save IoT Data"]
    code = v_air["parameters"]["jsCode"]
    assert "sensor_id: iotData.id," in code
    v_air["parameters"]["jsCode"] = code.replace(
        "sensor_id: iotData.id,", "sensor_id: iotData.id,\n  zone_id: String(iotData.zone_id || iotData.id),")
    s_air["parameters"]["fieldsUi"]["fieldValues"].append({"fieldId": "zone_id", "fieldValue": "={{ $json.zone_id }}"})
    for n in (v_air, s_air):
        n.pop("credentials", None)
        n["position"] = [n["position"][0] - 2000, n["position"][1] + 2400]
    nodes += [v_air, s_air]

    x, y = -2600, 2600
    nodes += [
        {"id": "f-trigger", "name": "Kafka Trigger (AppModel)", "type": "n8n-nodes-base.kafkaTrigger",
         "typeVersion": 1, "position": [x, y], "credentials": cred("kafka"),
         "parameters": {"topic": "AppModel", "groupId": "n8n-factory",
                        "options": {"jsonParseMessage": True, "onlyMessage": True}}},
        {"id": "f-decode", "name": "Decode SwapData", "type": "n8n-nodes-base.code",
         "typeVersion": 2, "position": [x + 220, y], "parameters": {"jsCode": DECODE}},
        {"id": "f-isair", "name": "Is Air Reading?", "type": "n8n-nodes-base.if",
         "typeVersion": 2.2, "position": [x + 440, y],
         "parameters": {"conditions": {
             "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
             "conditions": [{"id": "f-isair-c1", "leftValue": "={{ $json.kind }}", "rightValue": "air",
                             "operator": {"type": "string", "operation": "equals"}}],
             "combinator": "and"}, "options": {}}},
    ]

    def link(a, b, out=0):
        outs = conns.setdefault(a, {}).setdefault("main", [])
        while len(outs) <= out:
            outs.append([])
        outs[out].append({"node": b, "type": "main", "index": 0})

    link("Kafka Trigger (AppModel)", "Decode SwapData")
    link("Decode SwapData", "Is Air Reading?")
    link("Is Air Reading?", "Validate IoT Data", 0)
    link("Is Air Reading?", "Validate Data", 1)
    link("Validate IoT Data", "Save IoT Data")

    for n in nodes:
        t = n["type"].rsplit(".", 1)[-1]
        if t == "scheduleTrigger":
            assert n["parameters"]["rule"] == {"interval": [{"field": "minutes"}]}, n["name"]  # n8n default: 5
            n["parameters"]["rule"] = {"interval": [{"field": "minutes", "minutesInterval": WINDOW_MIN}]}
        if t == "postgres" and "INTERVAL '5 min'" in n["parameters"].get("query", ""):
            n["parameters"]["query"] = n["parameters"]["query"].replace("INTERVAL '5 min'", f"INTERVAL '{WINDOW_MIN} min'")
        if n["name"] == "Save Coexposição Alert":  # WORKFLOW_FINDINGS.md #2
            fields = n["parameters"]["fieldsUi"]["fieldValues"]
            for f in fields:
                if f["fieldId"] in HI_LOG:
                    f["fieldValue"] = "={{ $('Calcular HI de Coexposição').item.json." + HI_LOG[f["fieldId"]] + " }}"
            assert sum(f["fieldId"] in HI_LOG for f in fields) == len(HI_LOG)
        if t == "agent":  # WORKFLOW_FINDINGS.md #1
            opts = n["parameters"]["options"]
            if not opts["systemMessage"].startswith("="):
                opts["systemMessage"] = "=" + opts["systemMessage"]
        if t == "supabase":
            to_postgres_insert(n)
        elif t == "supabaseTool":
            n.update(type="n8n-nodes-base.postgresTool", typeVersion=2.6, credentials=cred("postgres"),
                     parameters={"operation": "executeQuery",
                                 "query": f"SELECT * FROM {n['parameters']['tableId']};", "options": {}})
        elif t in ("postgres", "postgresTool", "vectorStorePGVector"):
            n["credentials"] = cred("postgres")
        elif t in ("lmChatGoogleGemini", "lmChatOpenAi"):
            n.update(type="@n8n/n8n-nodes-langchain.lmChatDeepSeek", typeVersion=1.1,
                     credentials=cred("deepSeekApi"),
                     parameters={"model": "deepseek-flash", "options": {"temperature": 0}})
            n["name"] = n["name"].replace("Gemini 3.6 Flash", "DeepSeek Flash")
        elif t in ("embeddingsGoogleGemini", "embeddingsOpenAi"):
            n.update(type="@n8n/n8n-nodes-langchain.embeddingsOllama", typeVersion=1,
                     credentials=cred("ollamaApi"), parameters={"model": "nomic-embed-text"})
            n["name"] = n["name"].replace("Embeddings Gemini", "Embeddings Ollama")
        elif t == "kafka":
            n.update(typeVersion=1, credentials=cred("kafka"), parameters={
                "topic": "GroupMessageTopic", "sendInputData": False, "message": "={{ $json.value }}",
                "jsonParameters": False, "useKey": True, "key": "={{ $json.key }}", "options": {"acks": True}})
        if n["name"] in PUBLISH_FOR:
            n["parameters"]["jsCode"] = PUBLISH_FOR[n["name"]]
        if n["name"] in PER_ITEM:
            n["parameters"]["jsCode"] = per_item(n["parameters"]["jsCode"])
            if n["name"].endswith(" 1"):
                assert "cleaned.startsWith('[')" in n["parameters"]["jsCode"], n["name"]

    # Model and embedding nodes were renamed: rename them in the connections too.
    renamed = {}
    for old in list(conns):
        new = old.replace("Gemini 3.6 Flash", "DeepSeek Flash").replace("Embeddings Gemini", "Embeddings Ollama")
        if new != old:
            renamed[new] = conns.pop(old)
    conns.update(renamed)

    names = {n["name"] for n in nodes}
    for src, v in conns.items():
        assert src in names, src
        for outs in v.values():
            for o in outs:
                for t in o:
                    assert t["node"] in names, t["node"]

    wf.update(name="INSPIRE Factory", id="factoryInspire01", active=False, nodes=nodes,
              connections=conns, pinData={})
    wf.pop("versionId", None)
    wf.pop("meta", None)
    OUT.mkdir(exist_ok=True)
    (OUT / "workflow.json").write_text(json.dumps(wf, ensure_ascii=False, indent=1))

    key = (ROOT / "DEEPSEEK_API.md").read_text().strip()
    creds = [
        {**CRED["postgres"], "type": "postgres", "data": {
            "host": "pgvector", "port": 5432, "database": "inspire", "user": "inspire",
            "password": "inspire", "ssl": "disable"}},
        {**CRED["deepSeekApi"], "type": "deepSeekApi", "data": {"apiKey": key, "url": "https://api.deepseek.com"}},
        {**CRED["ollamaApi"], "type": "ollamaApi", "data": {"baseUrl": "http://ollama:11434"}},
        {**CRED["kafka"], "type": "kafka", "data": {
            "clientId": "n8n-factory", "brokers": "kafka1:6110", "ssl": False, "authentication": False}},
    ]
    cf = OUT / "credentials.json"
    cf.write_text(json.dumps(creds))
    cf.chmod(0o600)
    print(f"wrote {OUT}/workflow.json ({len(nodes)} nodes) and credentials.json")


if __name__ == "__main__":
    main()
