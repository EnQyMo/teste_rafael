#!/usr/bin/env python3
"""T2: single-threshold monitor vs the HI-based trigger, on the data of one run.

  python3 entrega_artigo/scripts/t2_baseline.py results/run_<start>/ [PHASE_S=600]

Single-threshold monitor: 5-min tumbling windows from the run start over the
readings the nodes SENT (sent-a.jsonl, sent-b.jsonl), AVG per window (LCpeak:
MAX), as the workflow's 5-min queries do. A window alarms if any parameter
reaches its own isolated limit (LIMITS below, with source).
HI-based trigger: what the system did, from coexposure_alert_log
(db_coexposure_alert_log.csv) and the alerts ESP-B received (alerts.jsonl).
Writes t2_single_vs_hi.md / .csv next to this scripts/ folder.
"""
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
WINDOW = 300

# parameter -> (field in sent values, node, aggregate, limit, unit, source)
LIMITS = {
    "LAeq": ("laeq", "b", "avg", 85, "dB(A)", "NR-15 Annex 1 (85 dB(A), 8 h); LIMIT.laeq_acao in the HI node"),
    "LCpeak": ("lcpeak", "b", "max", 140, "dB(C)", "NR-15 Annex 2 / OSHA impulse peak; LIMIT.lcpeak in the HI node"),
    "VOC": ("G", "a", "avg", 1, "ppm", "LIMIT.voc_ppm in the HI node; simulated limit, the node calls it a "
            "documented placeholder (no standard)"),
    "CO": ("TypPS", "a", "avg", 9, "ppm", "LIMIT.co_ppm in the HI node (EPA); also top of the 'low' CO band, "
           "db/30_seeds.sql (EPA AQI)"),
    "PM2.5": ("PM2_5", "a", "avg", 12.1, "µg/m³", "start of the 'moderate' PM2.5 band, db/30_seeds.sql "
              "(EPA AQI / WHO 2021); the most sensitive band edge"),
    "PM10": ("PM_10", "a", "avg", 55, "µg/m³", "start of the 'moderate' PM10 band, db/30_seeds.sql (EPA AQI / WHO 2021)"),
    "CO2": ("CO2", "a", "avg", 1001, "ppm", "start of the 'moderate' CO2 band, db/30_seeds.sql "
            "(ANVISA RE 9/2003 / ASHRAE 62.1)"),
}
# Stricter variant, reported in its own column: NHO-01 action level, which is also
# the 'moderate' LAeq band of noise_thresholds (db/30_seeds.sql) used by the noise path.
LAEQ_NHO01 = 80


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def jsonl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def main():
    run = Path(sys.argv[1])
    phase_s = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    start = ts(re.search(r"running since (\S+)", (run / "demo-run.log").read_text()).group(1))
    sent = {n: jsonl(run / f"sent-{n}.jsonl") for n in "ab"}
    names = sorted({r["phase"] for n in sent for r in sent[n]})
    phase_of = lambda t: int((t - start).total_seconds() // phase_s)

    # ---- single-threshold monitor, per tumbling window --------------------
    windows = {}
    for n, rows in sent.items():
        for r in rows:
            w = int((ts(r["sent_at"]) - start).total_seconds() // WINDOW)
            windows.setdefault(w, {"a": [], "b": []})[n].append(r["values"])
    wrows = []
    for w in sorted(windows):
        vals, over, nho = {}, [], False
        for p, (field, node, agg, limit, unit, _) in LIMITS.items():
            xs = [v[field] for v in windows[w][node] if field in v]
            if not xs:
                continue
            vals[p] = round(max(xs) if agg == "max" else sum(xs) / len(xs), 2)
            if vals[p] >= limit:
                over.append(p)
        nho = vals.get("LAeq", 0) >= LAEQ_NHO01
        t0 = start + dt.timedelta(seconds=w * WINDOW)
        wrows.append({"window": w, "start": t0.strftime("%H:%M:%S"), "phase": names[phase_of(t0)]
                      if phase_of(t0) < len(names) else "-", "n_a": len(windows[w]["a"]),
                      "n_b": len(windows[w]["b"]), **vals, "single_alarm": "+".join(over),
                      "laeq_ge_80": nho})

    # ---- what the system did ----------------------------------------------
    # A row/alert at time t reflects the window [t-5 min, t]: attribute it to the phase of
    # t - 2.5 min and flag it when that window crosses a phase boundary.
    def attribute(t):
        mid = phase_of(t - dt.timedelta(seconds=WINDOW / 2))
        mixed = phase_of(t - dt.timedelta(seconds=WINDOW)) != phase_of(t)
        return mid, mixed

    hi = {}
    with open(run / "db_coexposure_alert_log.csv") as f:
        for r in csv.DictReader(f):
            ph, mixed = attribute(ts(r["created_at"].replace(" ", "T")))
            hi.setdefault(ph, []).append({"alert_id": r["alert_id"], "pred": r["predicate_fired"].strip("{}"),
                                         "hi": r["hi_auditivo"], "mixed": mixed})
    flows = {}  # phase -> flow names; '*' marks an alert whose window crosses a phase boundary
    for r in jsonl(run / "alerts.jsonl"):
        ph, mixed = attribute(ts(r["received_at"]))
        flows.setdefault(ph, []).append(r["alert"].get("flow") + ("*" if mixed else ""))

    prows = []
    for i, name in enumerate(names):
        ws = [w for w in wrows if w["phase"] == name]
        single = sorted({p for w in ws for p in w["single_alarm"].split("+") if p})
        h = hi.get(i, [])
        prows.append({
            "phase": name,
            "windows": len(ws),
            "single_threshold_alarm": "yes (" + ", ".join(single) + ")" if single else "no",
            "single_threshold_alarm_laeq80": "yes" if single or any(w["laeq_ge_80"] for w in ws) else "no",
            "hi_trigger": "yes (" + "; ".join(sorted({x["pred"] for x in h})) + "; HI "
                          + ", ".join(x["hi"] for x in h) + ")" if h else "no",
            "hi_rows_window_crosses_boundary": sum(x["mixed"] for x in h),
            "only_by_coexposure": "yes" if h and not single else "no",
            "alerts_received_by_esp_b": ", ".join(f"{k}×{v}" for k, v in
                                                  sorted({f: flows.get(i, []).count(f) for f in set(flows.get(i, []))}.items())) or "none",
        })

    with open(OUT / "t2_single_vs_hi.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=prows[0])
        w.writeheader()
        w.writerows(prows)

    L = ["# T2: single-threshold monitor vs HI-based trigger", "",
         f"Run started {start.isoformat()}, phases of {phase_s} s. Script: `scripts/t2_baseline.py`.", "",
         "| Phase | Single-threshold alarm? (parameter) | HI-based trigger? (predicate, HI) | "
         "Detected only by co-exposure? | Single-threshold with LAeq ≥ 80 instead of 85? | Alerts received by ESP-B |",
         "|---|---|---|---|---|---|"]
    for r in prows:
        L.append(f"| {r['phase']} | {r['single_threshold_alarm']} | {r['hi_trigger']} | {r['only_by_coexposure']} | "
                 f"{r['single_threshold_alarm_laeq80']} | {r['alerts_received_by_esp_b']} |")
    L += ["", "## Isolated limits of the single-threshold monitor", "", "| Parameter | Limit | Source |", "|---|---|---|"]
    L += [f"| {p} | ≥ {lim} {unit} | {src} |" for p, (_, _, _, lim, unit, src) in LIMITS.items()]
    L += ["", f"Variant column: LAeq ≥ {LAEQ_NHO01} dB(A) (NHO-01 action level; also the start of the 'moderate' "
          "LAeq band in db/30_seeds.sql, used by the system's own noise path).", "",
          "## 5-min windows (means of the readings sent; LCpeak = max)", "",
          "| # | Start (UTC) | Phase | n A/B | " + " | ".join(LIMITS) + " | Single alarm | LAeq ≥ 80 |",
          "|" + "---|" * (len(LIMITS) + 6)]
    for w in wrows:
        L.append(f"| {w['window']} | {w['start']} | {w['phase']} | {w['n_a']}/{w['n_b']} | "
                 + " | ".join(str(w.get(p, "")) for p in LIMITS) + f" | {w['single_alarm'] or '–'} | {w['laeq_ge_80']} |")
    L += ["", "Attribution: a coexposure_alert_log row or received alert at time t reflects the window "
          "[t − 5 min, t]; it is counted in the phase of t − 2.5 min. Rows whose window crosses a phase "
          "boundary are counted in `hi_rows_window_crosses_boundary` of the CSV; received alerts whose "
          "window crosses a phase boundary are marked with `*` (e.g. `air*`: the window also holds "
          "readings of the next phase).", ""]
    (OUT / "t2_single_vs_hi.md").write_text("\n".join(L))
    print("\n".join(L[:4 + len(prows) + 3]))


if __name__ == "__main__":
    main()
