#!/usr/bin/env python3
"""T5: delivery/detection latency and LLM use, from the files of one run.

  python3 entrega_artigo/scripts/t5_metrics.py results/run_<start>/ [PHASE_S=600]

Inputs: alerts.jsonl (ESP-B), n8n_executions.jsonl (extracted by factory/collect_run.sh),
demo-run.log (run start). Writes t5_metrics.json / t5_metrics.md next to scripts/.
"""
import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
PATHS = {  # flow -> (schedule trigger, LLM agents, DeepSeek model nodes)
    "noise": ("Schedule Trigger Som (5min)", ["AI_AGENT_AUDIO", "AI Agent Audio (Saude Ocupacional)"],
              ["DeepSeek Flash (Threshold)", "DeepSeek Flash (Saude Som)"]),
    "air": ("Schedule Trigger Ar (5min)", ["AI_AGENT_AR", "AI Agent Ar (Saude Ocupacional)"],
            ["DeepSeek Flash (Threshold Ar)", "DeepSeek Flash (Saude Ar)"]),
    "co_exposure": ("Schedule Trigger Coexposição (5min)", ["AI Agent Coexposição"],
                    ["DeepSeek Flash (Coexposição)"]),
}
# phase -> flow of the alert that detects it (factory/check.py)
EXPECTED = {1: "co_exposure", 2: "co_exposure", 3: "air"}


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T"))


def stats(xs):
    xs = sorted(xs)
    if not xs:
        return None
    p95 = xs[min(len(xs) - 1, round(0.95 * (len(xs) - 1)))]  # nearest rank on the sorted list
    return {"n": len(xs), "median": round(statistics.median(xs), 3), "p95": round(p95, 3),
            "min": round(xs[0], 3), "max": round(xs[-1], 3)}


def main():
    run = Path(sys.argv[1])
    phase_s = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    start = ts(re.search(r"running since (\S+)", (run / "demo-run.log").read_text()).group(1))
    end = start + dt.timedelta(seconds=5 * phase_s)  # 4 phases + 1 phase for the last alerts
    alerts = [json.loads(l) for l in (run / "alerts.jsonl").read_text().splitlines() if l.strip()]

    # delivery: alert.timestamp ($now when the agent starts) -> received_at at ESP-B
    delivery = [(ts(a["received_at"]) - ts(a["alert"]["timestamp"])).total_seconds() for a in alerts]
    per_flow = {f: stats([d for d, a in zip(delivery, alerts) if a["alert"].get("flow") == f]) for f in PATHS}

    # detection: phase start -> first alert of the expected flow received after it
    detection = {}
    for i, flow in EXPECTED.items():
        p0 = start + dt.timedelta(seconds=i * phase_s)
        hits = sorted(ts(a["received_at"]) for a in alerts
                      if a["alert"].get("flow") == flow and p0 <= ts(a["received_at"]) < p0 + dt.timedelta(seconds=phase_s))
        detection[str(i)] = round((hits[0] - p0).total_seconds(), 1) if hits else None

    # n8n executions inside the run
    cyc = {f: {"cycles": 0, "cycles_with_llm": 0, "llm_calls": 0, "agent_runs": 0,
               "prompt_tokens": 0, "completion_tokens": 0, "stopped_no_predicate": 0} for f in PATHS}
    kafka = 0
    for line in (run / "n8n_executions.jsonl").read_text().splitlines():
        e = json.loads(line)
        if not start <= ts(e["startedAt"] + "+00:00" if "+" not in e["startedAt"] else e["startedAt"]) < end:
            continue
        rd = e["runData"]
        if "Kafka Trigger (AppModel)" in rd:
            kafka += 1
        for f, (trig, agents, models) in PATHS.items():
            if trig not in rd:
                continue
            c = cyc[f]
            c["cycles"] += 1
            calls = [r for m in models for r in rd.get(m, [])]
            c["llm_calls"] += len(calls)
            c["cycles_with_llm"] += bool(calls)
            c["agent_runs"] += sum(len(rd.get(a, [])) for a in agents)
            c["stopped_no_predicate"] += "Stop — Sem Coexposição" in rd
            for r in calls:
                u = r["data"]["ai_languageModel"][0][0]["json"].get("tokenUsage") or {}
                c["prompt_tokens"] += u.get("promptTokens", 0)
                c["completion_tokens"] += u.get("completionTokens", 0)
    n_alerts = {f: sum(a["alert"].get("flow") == f for a in alerts) for f in PATHS}
    for f, c in cyc.items():
        c["alerts_received"] = n_alerts[f]
        c["tokens_per_alert"] = round((c["prompt_tokens"] + c["completion_tokens"]) / n_alerts[f]) if n_alerts[f] else None

    res = {"run_start": start.isoformat(), "phase_s": phase_s, "window_s": 300, "schedule_interval_s": 300,
           "delivery_latency_s": {"all": stats(delivery), **per_flow},
           "detection_latency_s_from_phase_start": detection,
           "ingest_executions_kafka": kafka, "paths": cyc}
    (OUT / "t5_metrics.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))

    d = res["delivery_latency_s"]["all"]
    L = ["# T5: latency and LLM use", "",
         f"Run started {res['run_start']}; phases of {phase_s} s; 5-min window; n8n schedule every 5 min. "
         "Script: `scripts/t5_metrics.py`; data: `t5_metrics.json`.", "",
         "## Delivery latency (alert.timestamp in n8n → received_at at ESP-B)", "",
         "| Alerts | Flow | Median (s) | p95 (s) | Min (s) | Max (s) |", "|---|---|---|---|---|---|",
         f"| {d['n']} | all | {d['median']} | {d['p95']} | {d['min']} | {d['max']} |"]
    L += [f"| {s['n']} | {f} | {s['median']} | {s['p95']} | {s['min']} | {s['max']} |"
          for f, s in per_flow.items() if s]
    L += ["", "`alert.timestamp` is `$now` in the agent's prompt, so it is set when the LLM agent starts: "
          "this latency holds the LLM/RAG work after that point, the Kafka producer, the gateway and the "
          "mrUDP hop to the node.", "",
          "## Detection latency (phase start → first alert of the phase)", "",
          "| Phase | Expected flow | Detection latency (s) |", "|---|---|---|"]
    L += [f"| {i} | {EXPECTED[int(i)]} | {v} |" for i, v in detection.items()]
    L += ["", "Dominated by the 5-min averaging window and the 5-min schedule: the trigger fires only at "
          "a schedule tick whose window mean has crossed the predicate, so a step change is seen after "
          "up to one window plus one interval (≤ 10 min).", "",
          "## n8n cycles and LLM calls (scenario period)", "",
          "| Path | Cycles | Cycles with an LLM call | LLM calls | Agent runs | Prompt tokens | Completion tokens "
          "| Alerts received | Tokens per alert |", "|---|---|---|---|---|---|---|---|---|"]
    for f, c in cyc.items():
        L.append(f"| {f} | {c['cycles']} | {c['cycles_with_llm']} | {c['llm_calls']} | {c['agent_runs']} | "
                 f"{c['prompt_tokens']} | {c['completion_tokens']} | {c['alerts_received']} | {c['tokens_per_alert']} |")
    co = cyc["co_exposure"]
    L += ["", f"Co-exposure: {co['stopped_no_predicate']} of {co['cycles']} cycles stopped at the deterministic "
          "\"no predicate\" node, with no LLM call. The noise and air paths (from INSPIRE) call the LLM in every "
          "cycle, because their threshold check is itself an LLM agent. "
          f"Ingest: {kafka} Kafka-triggered executions (one per reading), no LLM.", ""]
    (OUT / "t5_metrics.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
