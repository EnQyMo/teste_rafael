"""Checks a demo run: python3 check.py <start ISO time> [phase seconds]

Pass criteria per phase (agreed design), from what ESP-B received
(out/alerts.jsonl) and what n8n stored (alert_notifications):
  0 baseline     no alert received during the baseline phase
  1 ototoxic     a co-exposure alert with predicate hi_auditivo_coexposicao
  2 heat+noise   a co-exposure alert with predicate calor_ruido_sinergia
  3 air spike    an air alert on PM2.5 or CO2
  delivery       every received alert is also a row in alert_notifications
  timestamps     every alert's timestamp is real: within 15 min before receipt
                 (WORKFLOW_FINDINGS.md #1)
  HI log         every coexposure_alert_log row has its HI/HQ values
                 (WORKFLOW_FINDINGS.md #2)
LLM wording varies, so only the flow and the predicate/metric are checked.
"""
import datetime as dt
import json
import pathlib
import subprocess
import sys


def received(path):
    p = pathlib.Path(path)
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


def psql(sql):
    return subprocess.run(["docker", "exec", "pgvector", "psql", "-U", "inspire", "-d", "inspire", "-qAt", "-c", sql],
                          capture_output=True, text=True, check=True).stdout


def stamp_ok(received_at, alert):
    try:
        t = dt.datetime.fromisoformat(str(alert.get("timestamp")).replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.utcoffset() != dt.timedelta(0):  # missing zone or not UTC (n8n runs with GENERIC_TIMEZONE=UTC)
        return False
    return dt.timedelta(0) <= received_at - t <= dt.timedelta(minutes=15)


def predicates(a):
    return {p.get("predicado") for p in a.get("predicados_disparados", [])}


def metrics(a):
    return {m.get("metrica") for s in a.get("sensores", []) for m in s.get("metricas", [])}


def evaluate(rows, ids, start, phase_s, hi_log=(0, 0)):
    alerts = [(dt.datetime.fromisoformat(r["received_at"].replace("Z", "+00:00")), r["alert"]) for r in rows]
    co = [a for _, a in alerts if a.get("flow") == "co_exposure"]
    return {
        "0 baseline: no alert": not any(t < start + dt.timedelta(seconds=phase_s) for t, _ in alerts),
        "1 ototoxic: hi_auditivo_coexposicao": any("hi_auditivo_coexposicao" in predicates(a) for a in co),
        "2 heat+noise: calor_ruido_sinergia": any("calor_ruido_sinergia" in predicates(a) for a in co),
        "3 air spike: air alert on PM2.5/CO2": any(a.get("flow") == "air" and metrics(a) & {"PM2.5", "CO2"}
                                                   for _, a in alerts),
        "delivery: alerts stored in alert_notifications": bool(alerts) and all(a.get("alert_id") in ids
                                                                               for _, a in alerts),
        "timestamps: every alert's timestamp is real": bool(alerts) and all(stamp_ok(t, a) for t, a in alerts),
        "HI log: co-exposure rows have their HQ values": hi_log[0] > 0 and hi_log[1] == 0,
    }


def main():
    start = dt.datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00"))
    phase_s = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    rows = received(pathlib.Path(__file__).resolve().parent / "out" / "alerts.jsonl")
    ids = set(psql(f"SELECT alert_id FROM alert_notifications WHERE created_at >= '{sys.argv[1]}'").split())
    hi_log = tuple(int(x) for x in psql(
        "SELECT count(*), count(*) FILTER (WHERE hi_auditivo IS NULL OR hq_laeq IS NULL OR predicate_fired IS NULL) "
        f"FROM coexposure_alert_log WHERE created_at >= '{sys.argv[1]}'").strip().split("|"))
    res = evaluate(rows, ids, start, phase_s, hi_log)
    flows = {}
    for r in rows:
        flows[r["alert"].get("flow")] = flows.get(r["alert"].get("flow"), 0) + 1
    print(f"alerts received by ESP-B: {len(rows)} {flows}")
    for name, ok in res.items():
        print(("PASS " if ok else "FAIL ") + name)
    sys.exit(0 if all(res.values()) else 1)


def selftest():
    t0 = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    at = lambda s: (t0 + dt.timedelta(seconds=s)).isoformat()
    rows = [
        {"received_at": at(700), "alert": {"flow": "co_exposure", "alert_id": "c1",
                                           "predicados_disparados": [{"predicado": "hi_auditivo_coexposicao"}]}},
        {"received_at": at(1100), "alert": {"flow": "co_exposure", "alert_id": "c2",
                                            "predicados_disparados": [{"predicado": "calor_ruido_sinergia"}]}},
        {"received_at": at(1500), "alert": {"flow": "air", "alert_id": "a1",
                                            "sensores": [{"metricas": [{"metrica": "PM2.5"}]}]}},
    ]
    for r in rows:  # stamped 20 s before receipt
        r["alert"]["timestamp"] = at(int((dt.datetime.fromisoformat(r["received_at"]) - t0).total_seconds()) - 20)
    assert all(evaluate(rows, {"c1", "c2", "a1"}, t0, 360, (2, 0)).values())
    early = [{"received_at": at(100), "alert": {"flow": "noise", "alert_id": "n1", "timestamp": at(80)}}] + rows
    res = evaluate(early, {"c1", "c2", "a1"}, t0, 360, (2, 0))
    assert not res["0 baseline: no alert"] and not res["delivery: alerts stored in alert_notifications"]
    rows[2]["alert"]["timestamp"] = "{{ $now }}"
    res = evaluate(rows, {"c1", "c2", "a1"}, t0, 360, (2, 1))
    assert not res["timestamps: every alert's timestamp is real"]
    assert not res["HI log: co-exposure rows have their HQ values"]
    rows[2]["alert"]["timestamp"] = "2025-06-11T14:32:07-03:00"  # invented, as before the fix
    assert not evaluate(rows, {"c1", "c2", "a1"}, t0, 360, (2, 0))["timestamps: every alert's timestamp is real"]


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        print("selftest ok")
    else:
        main()
