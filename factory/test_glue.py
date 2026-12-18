"""Self-check of the multi-zone glue code in build_workflow.py (WORKFLOW_FINDINGS.md #3).
Runs each node's jsCode with node and a stub $ / $input:  python3 test_glue.py
"""
import json
import subprocess

import build_workflow as b

HARNESS = r"""
const [code, inputs, refs] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const mk = items => ({ all: () => items.map(j => ({ json: j })), first: () => ({ json: items[0] }) });
const out = new Function('$', '$input', 'Buffer', code)(name => mk(refs[name]), mk(inputs), Buffer);
console.log(JSON.stringify(out.map(o => ({ key: o.json?.key, pairedItem: o.pairedItem,
  msg: o.json?.value ? JSON.parse(Buffer.from(JSON.parse(o.json.value).message, 'base64').toString()) : o.json }))));
"""


def run(code, inputs, refs):
    r = subprocess.run(["node", "-e", HARNESS], input=json.dumps([code, inputs, refs]), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])  # the code under test may console.log first


# air: one alert over 3 sensors in 3 zones; the LLM wrote a wrong zone for IAQ_1003 -> the DB row wins
air = {"alert_id": "a1", "sensores": [{"sensor_id": "IAQ_1001", "zone_id": "1001"},
                                      {"sensor_id": "IAQ_1002"}, {"sensor_id": "IAQ_1003", "zone_id": "1001"}]}
rows = [{"sensor_id": f"IAQ_{z}", "zone_id": str(z)} for z in (1001, 1002, 1003)]
out = run(b.PUBLISH_FOR["Process Air Analysis 4 (Kafka)"], [{"message_content": json.dumps(air)}],
          {"Postgres AVG Ar 5min": [{"sensors": rows}]})
got = {o["key"]: [s["sensor_id"] for s in o["msg"]["sensores"]] for o in out}
assert got == {"1001": ["IAQ_1001"], "1002": ["IAQ_1002"], "1003": ["IAQ_1003"]}, got
assert all(o["msg"]["flow"] == "air" and o["msg"]["alert_id"] == "a1" for o in out)

# single zone, as in T1: one message, same content as before
one = {"alert_id": "n1", "sensores": [{"sensor_id": "SLM_FACTORY_B", "zone_id": "1001"}]}
out = run(b.PUBLISH_FOR["Process Audio Analysis 4 (Kafka)"], [{"message_content": json.dumps(one)}],
          {"Postgres AVG Som 5min": [{"sensors": None}]})
assert [o["key"] for o in out] == ["1001"] and out[0]["msg"] == {"flow": "noise", **one}, out

# co-exposure: 2 zones fired in one cycle, both published
fired = [{"analysis": {"alert": [{"alert_id": "c1", "zone_id": "1001"}]}},
         {"analysis": {"alert": [{"alert_id": "c2", "zone_id": "1004"}]}}]
out = run(b.PUBLISH_FOR["Prepare Kafka Payload (Coexp)"], [{}, {}], {"If Coexposição Alert Exists": fired})
assert [(o["key"], o["msg"]["alert_id"]) for o in out] == [("1001", "c1"), ("1004", "c2")], out

# parse nodes: the upstream code (Sonometro_001.json) run once per item by per_item()
upstream = {n["name"]: n["parameters"]["jsCode"] for n in json.loads((b.ROOT / "Sonometro_001.json").read_text())["nodes"]
            if n["name"] in b.PER_ITEM}
assert set(upstream) == set(b.PER_ITEM), set(b.PER_ITEM) - set(upstream)

# alert agents: every agent output, each paired with its item
outputs = [{"output": 'x {"alert":[{"alert_id":"c1"}]} y'}, {"output": "not json"},
           {"output": '{"alert":[{"alert_id":"c3"}]}'}]
for name in ("Process Coexposição Analysis", "Process Air Analysis", "Process Audio Analysis"):
    out = run(b.per_item(upstream[name]), outputs, {})
    assert [(o["pairedItem"], [a["alert_id"] for a in o["msg"]["analysis"]["alert"]]) for o in out] == \
           [(0, ["c1"]), (1, []), (2, ["c3"])], (name, out)

# threshold agents: a JSON array (one object per sensor) -> one item per sensor; one object with text
# around it -> one item, as upstream; no JSON -> upstream's "Nao Encontrado" item
outputs = [{"output": '```json\n[{"sensor_id":"IAQ_1001"},{"sensor_id":"IAQ_1002"}]\n```'},
           {"output": 'Resultado: {"sensor_id":"IAQ_1003","thresholds":[{"v":1}]} fim'},
           {"output": "sem json"}]
for name in ("Process Air Analysis 1", "Process Audio Analysis 1"):
    out = run(b.per_item(upstream[name]), outputs, {})
    got = [(o["pairedItem"], o["msg"]["analisys"].get("sensor_id") or o["msg"]["analisys"].get("threshold_afected"))
           for o in out]
    assert got == [(0, "IAQ_1001"), (0, "IAQ_1002"), (1, "IAQ_1003"), (2, "Nao Encontrado")], (name, got)
print("glue self-check ok")
