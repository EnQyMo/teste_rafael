#!/usr/bin/env python3
"""Scale runs: one row per run, from the folders that factory/collect_run.sh wrote.

  python3 entrega_artigo/scripts/scale_metrics.py results/run_<start>/ ...

Each folder needs scale_params.txt (ZONES, PHASE_S, WINDOW_MIN), demo-run.log, check_output.txt,
alerts-<zone>.jsonl, sent-*.jsonl, db_*.csv, n8n_executions.jsonl, docker_stats.jsonl,
host_stats.jsonl. Writes scale/scale_runs.md, .csv and .json next to scripts/.
"""
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

from t5_metrics import PATHS, stats, ts

OUT = Path(__file__).resolve().parent.parent / "scale"
# phase -> (flow, predicate or None) of the alert that detects it (factory/check.py)
EXPECTED = {1: ("co_exposure", "hi_auditivo_coexposicao"), 2: ("co_exposure", "calor_ruido_sinergia"),
            3: ("air", None)}


def jsonl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def exec_time(s):
    return ts(s if "+" in s or s.endswith("Z") else s + "+00:00")


def pct(s):
    return float(s.rstrip("%"))


def gib(s):  # docker MemUsage "1.2GiB / 31GiB" -> used GiB
    v = s.split("/")[0].strip()
    num, unit = re.match(r"([\d.]+)\s*([KMGT]?i?B)", v).groups()
    return float(num) * {"B": 2**-30, "KiB": 2**-20, "MiB": 2**-10, "GiB": 1, "TiB": 2**10}[unit]


def run_row(run):
    params = dict(l.split("=", 1) for l in (run / "scale_params.txt").read_text().splitlines() if "=" in l)
    zones = int(params["ZONES"].split()[0])
    phase_s = int(params["PHASE_S"])
    window_s = 60 * int(params["WINDOW_MIN"])
    start = ts(re.search(r"running since (\S+)", (run / "demo-run.log").read_text()).group(1))
    end = start + dt.timedelta(seconds=5 * phase_s)
    check = (run / "check_output.txt").read_text()
    passed, failed = len(re.findall(r"^PASS ", check, re.M)), len(re.findall(r"^FAIL ", check, re.M))

    alerts = [(str(1001 + i), a) for i in range(zones) for a in jsonl(run / f"alerts-{1001 + i}.jsonl")]
    # alert.timestamp is $now in the prompt, but the LLM can still invent one (WORKFLOW_FINDINGS.md #1):
    # those are left out of the latency, by check.py's rule (0 to 15 min before receipt), and counted.
    delivery, invalid = [], 0
    for _, a in alerts:
        try:
            d = (ts(a["received_at"]) - ts(a["alert"]["timestamp"])).total_seconds()
        except (KeyError, ValueError):
            d = None
        if d is not None and 0 <= d <= 900:
            delivery.append(d)
        else:
            invalid += 1
    detection = {}
    for ph, (flow, pred) in EXPECTED.items():
        p0 = start + dt.timedelta(seconds=ph * phase_s)
        firsts = []
        for i in range(zones):
            z = str(1001 + i)
            hits = sorted(ts(a["received_at"]) for zz, a in alerts if zz == z and a["alert"].get("flow") == flow
                          and (pred is None or pred in {p.get("predicado") for p in a["alert"].get("predicados_disparados", [])})
                          and p0 <= ts(a["received_at"]) < p0 + dt.timedelta(seconds=phase_s + window_s))
            if hits:
                firsts.append((hits[0] - p0).total_seconds())
        detection[ph] = {"zones_detected": len(firsts), "median_s": stats(firsts)["median"] if firsts else None}

    sent = sum(len(jsonl(p)) for p in run.glob("sent-*.jsonl"))
    stored = sum(sum(1 for _ in csv.DictReader(open(run / f))) for f in ("db_iot_sensor_data.csv", "db_audio_sensor_data.csv"))

    paths = {f: {"cycles": 0, "llm_calls": 0, "tokens": 0, "durations": []} for f in PATHS}
    ingest = []
    for e in jsonl(run / "n8n_executions.jsonl"):
        t0 = exec_time(e["startedAt"])
        if not start <= t0 < end:
            continue
        dur = (exec_time(e["stoppedAt"]) - t0).total_seconds() if e.get("stoppedAt") else None
        rd = e["runData"]
        if "Kafka Trigger (AppModel)" in rd and dur is not None:
            ingest.append(dur)
        for f, (trig, _, models) in PATHS.items():
            if trig in rd:
                p = paths[f]
                p["cycles"] += 1
                if dur is not None:
                    p["durations"].append(dur)
                for r in (r for m in models for r in rd.get(m, [])):
                    p["llm_calls"] += 1
                    u = r["data"]["ai_languageModel"][0][0]["json"].get("tokenUsage") or {}
                    p["tokens"] += u.get("promptTokens", 0) + u.get("completionTokens", 0)

    peak = {}
    for s in jsonl(run / "docker_stats.jsonl"):
        c = peak.setdefault(s["Name"], {"cpu_pct": 0.0, "mem_gib": 0.0})
        c["cpu_pct"] = max(c["cpu_pct"], pct(s["CPUPerc"]))
        c["mem_gib"] = round(max(c["mem_gib"], gib(s["MemUsage"])), 2)
    host = jsonl(run / "host_stats.jsonl")

    row = {
        "zones": zones, "sensors": 2 * zones, "run_start": start.isoformat(), "phase_s": phase_s, "window_s": window_s,
        "checks_passed": f"{passed}/{passed + failed}",
        "readings_sent": sent, "readings_stored": stored,
        "readings_lost_pct": round(100 * (sent - stored) / sent, 2) if sent else None,
        "alerts_received": len(alerts), "invalid_timestamps": invalid, "alerts_per_zone": round(len(alerts) / zones, 2),
        "delivery_latency_s": stats(delivery),
        "detection": detection,
        "ingest_execution_s": stats(ingest),
        "paths": {f: {"cycles": p["cycles"], "llm_calls": p["llm_calls"], "tokens": p["tokens"],
                      "cycle_s": stats(p["durations"]),
                      "cycles_longer_than_interval": sum(d > window_s for d in p["durations"])}
                  for f, p in paths.items()},
        "containers_peak": peak,
        "host_peak": {"load1": max((h["load1"] for h in host), default=None),
                      "lua_cpu_pct": max((h["lua_cpu_pct"] for h in host), default=None),
                      "mem_available_min_gib": round(min((h["mem_available_kb"] for h in host), default=0) / 2**20, 2)},
    }
    return row


def main():
    rows = sorted((run_row(Path(p)) for p in sys.argv[1:]), key=lambda r: r["zones"])
    OUT.mkdir(exist_ok=True)
    (OUT / "scale_runs.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))

    def g(r, *keys):
        for k in keys:
            r = (r or {}).get(k) if isinstance(r, dict) else None
        return "" if r is None else r

    flat = [{
        "sensors": r["sensors"], "zones": r["zones"], "checks_passed": r["checks_passed"],
        "readings_sent": r["readings_sent"], "readings_lost_pct": r["readings_lost_pct"],
        "alerts_received": r["alerts_received"], "invalid_timestamps": r["invalid_timestamps"],
        "delivery_median_s": g(r, "delivery_latency_s", "median"), "delivery_p95_s": g(r, "delivery_latency_s", "p95"),
        "delivery_max_s": g(r, "delivery_latency_s", "max"),
        **{f"detect_phase{ph}_zones": r["detection"][ph]["zones_detected"] for ph in EXPECTED},
        **{f"detect_phase{ph}_median_s": g(r["detection"][ph], "median_s") for ph in EXPECTED},
        "ingest_median_s": g(r, "ingest_execution_s", "median"), "ingest_p95_s": g(r, "ingest_execution_s", "p95"),
        **{f"{f}_{k}": r["paths"][f][k] for f in PATHS for k in ("llm_calls", "tokens", "cycles_longer_than_interval")},
        **{f"{f}_cycle_max_s": g(r["paths"][f], "cycle_s", "max") for f in PATHS},
        "n8n_cpu_peak_pct": g(r, "containers_peak", "n8n", "cpu_pct"),
        "n8n_mem_peak_gib": g(r, "containers_peak", "n8n", "mem_gib"),
        "host_load1_peak": r["host_peak"]["load1"], "lua_cpu_peak_pct": r["host_peak"]["lua_cpu_pct"],
        "mem_available_min_gib": r["host_peak"]["mem_available_min_gib"],
    } for r in rows]
    with open(OUT / "scale_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=flat[0])
        w.writeheader()
        w.writerows(flat)

    r0 = rows[0]
    L = ["# Scale runs: 1 air + 1 sound virtual sensor per zone", "",
         f"Phases of {r0['phase_s']} s, averaging window and schedule interval of {r0['window_s']} s "
         "(WORKFLOW_FINDINGS.md #3). All zones play the same 4-phase scenario at the same time. "
         "Script: `scripts/scale_metrics.py`; data: `scale_runs.json`, `scale_runs.csv`.", "",
         "| Sensors | Zones | Checks passed | Readings sent | Lost % | Alerts received | Invented timestamps | Delivery median / p95 / max (s) "
         "| Zones detecting phase 1 / 2 / 3 | Detection median, phase 1 / 2 / 3 (s) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r, f in zip(rows, flat):
        L.append(f"| {r['sensors']} | {r['zones']} | {r['checks_passed']} | {r['readings_sent']} | {r['readings_lost_pct']} | "
                 f"{r['alerts_received']} | {r['invalid_timestamps']} | {f['delivery_median_s']} / {f['delivery_p95_s']} / {f['delivery_max_s']} | "
                 + " / ".join(f"{r['detection'][ph]['zones_detected']}" for ph in EXPECTED) + " | "
                 + " / ".join(str(g(r['detection'][ph], 'median_s')) for ph in EXPECTED) + " |")
    L += ["", "## n8n and the LLM", "",
          "| Sensors | Ingest execution median / p95 (s) | Path | LLM calls | Tokens | Longest cycle (s) "
          "| Cycles longer than the interval |", "|---|---|---|---|---|---|---|"]
    for r, f in zip(rows, flat):
        for p in PATHS:
            L.append(f"| {r['sensors']} | {f['ingest_median_s']} / {f['ingest_p95_s']} | {p} | {r['paths'][p]['llm_calls']} | "
                     f"{r['paths'][p]['tokens']} | {g(r['paths'][p], 'cycle_s', 'max')} | {r['paths'][p]['cycles_longer_than_interval']} |")
    L += ["", "## Resources (peaks over 30-s samples)", "",
          "| Sensors | n8n CPU % | n8n memory (GiB) | Host load (1 min) | Virtual sensors CPU % (ps, 0 = under 0.1) | Min. free memory (GiB) |",
          "|---|---|---|---|---|---|"]
    for f in flat:
        L.append(f"| {f['sensors']} | {f['n8n_cpu_peak_pct']} | {f['n8n_mem_peak_gib']} | {f['host_load1_peak']} | "
                 f"{f['lua_cpu_peak_pct']} | {f['mem_available_min_gib']} |")
    L += ["", "Delivery latency: alert.timestamp (set when the LLM agent starts) to receipt at the zone's sound sensor; "
          "alerts with an invented timestamp (not 0 to 15 min before receipt) are left out and counted. "
          "Detection: phase start to the first alert of the expected flow and predicate in each zone. "
          "CPU % of a container can exceed 100 (one core = 100).", ""]
    (OUT / "scale_runs.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
