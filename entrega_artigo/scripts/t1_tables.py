#!/usr/bin/env python3
"""T1 tables from one run folder.

  python3 entrega_artigo/scripts/t1_tables.py results/run_<start>/ [PHASE_S=600]

t1_phases.md / .csv: one row per phase. Mean values sent by ESP-A (air) and
ESP-B (noise), from sent-*.jsonl; the expected predicate/metric (check.py);
the alerts ESP-B received (alerts.jsonl), counted in the phase of
received_at - 2.5 min, as in t2_baseline.py; PASS/FAIL from check_output.txt.
t1_hq_values.md: the deterministic HI/HQ values of the co-exposure alerts,
from coexposure_alert_log (db_coexposure_alert_log.csv), with the SQL.
"""
import csv
import datetime as dt
import re
import sys
from pathlib import Path

from t2_baseline import OUT, WINDOW, jsonl, ts

# column -> (node, field in sent values)
MEANS = {"VOC ppm": ("a", "G"), "CO ppm": ("a", "TypPS"), "T °C": ("a", "T"), "RH %": ("a", "H"),
         "PM2.5 µg/m³": ("a", "PM2_5"), "PM10 µg/m³": ("a", "PM_10"), "CO2 ppm": ("a", "CO2"),
         "LAeq dB(A)": ("b", "laeq"), "LCpeak dB(C)": ("b", "lcpeak")}
# check.py pass criterion per phase, keyed by the phase name prefix
EXPECTED = {"0": "no alert", "1": "co_exposure: hi_auditivo_coexposicao", "2": "co_exposure: calor_ruido_sinergia",
            "3": "air: PM2.5 or CO2"}
HQ_COLS = ["predicate_fired", "hq_laeq", "hq_lcpeak", "hq_voc", "hq_co", "hi_auditivo", "wbgt_approx_c",
           "noise_action_effective", "ototoxic_modifier", "laeq_value"]
SQL = ("SELECT alert_id, " + ", ".join(HQ_COLS) + ", created_at\n"
       "FROM coexposure_alert_log\nWHERE created_at >= '<run start>'\nORDER BY created_at;")


def detail(a):
    """flow plus its predicates (co_exposure) or metrics (air/noise)."""
    items = [p.get("predicado") for p in a.get("predicados_disparados", [])] or \
            sorted({m.get("metrica") for s in a.get("sensores", []) for m in s.get("metricas", [])})
    return f"{a.get('flow')} ({', '.join(items)})"


def main():
    run = Path(sys.argv[1])
    phase_s = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    start = ts(re.search(r"running since (\S+)", (run / "demo-run.log").read_text()).group(1))
    sent = {n: jsonl(run / f"sent-{n}.jsonl") for n in "ab"}
    names = sorted({r["phase"] for n in sent for r in sent[n]})
    verdict = {p: v for v, p in re.findall(r"^(PASS|FAIL) (\d) ", (run / "check_output.txt").read_text(), re.M)}
    phase_of = lambda t: int((t - start).total_seconds() // phase_s)

    got = {}  # phase index -> received alerts; '*' = window crosses a phase boundary
    for r in jsonl(run / "alerts.jsonl"):
        t = ts(r["received_at"])
        mid, mixed = phase_of(t - dt.timedelta(seconds=WINDOW / 2)), phase_of(t - dt.timedelta(seconds=WINDOW)) != phase_of(t)
        got.setdefault(mid, []).append(detail(r["alert"]) + ("*" if mixed else ""))

    rows = []
    for i, name in enumerate(names):
        row = {"phase": name}
        for col, (node, field) in MEANS.items():
            xs = [r["values"][field] for r in sent[node] if r["phase"] == name and field in r["values"]]
            row[col] = round(sum(xs) / len(xs), 2) if xs else ""
        row["n_sent A/B"] = "/".join(str(sum(r["phase"] == name for r in sent[n])) for n in "ab")
        row["expected (check.py)"] = EXPECTED[name[0]]
        row["alerts received by ESP-B"] = "; ".join(got.get(i, [])) or "none"
        row["result"] = verdict.get(name[0], "?")
        rows.append(row)

    with open(OUT / "t1_phases.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

    cols = list(rows[0])
    check = (run / "check_output.txt").read_text().strip().splitlines()
    L = ["# T1: end-to-end scenario, per phase", "",
         f"Run `{run.name}`, started {start.isoformat()}, 4 phases of {phase_s} s. Script: `scripts/t1_tables.py`.", "",
         "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    L += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    L += ["", "Means are over every reading the node sent in the phase (ESP-A air, ESP-B noise; ±2% jitter around "
          "the phase means of `factory/esp/timeline.lua`). Simulation convention: field G = VOC in ppm, TypPS = CO in ppm.",
          "", "A received alert at time t reflects the 5-min window [t − 5 min, t]; it is counted in the phase of "
          "t − 2.5 min. `*` marks an alert whose window crosses a phase boundary (it also holds readings of the "
          "next phase).", "", "## Full check.py output", "", "```", *check, "```", ""]
    (OUT / "t1_phases.md").write_text("\n".join(L))

    with open(run / "db_coexposure_alert_log.csv") as f:
        hq = list(csv.DictReader(f))
    H = ["# T1: deterministic HI/HQ values of the co-exposure alerts", "",
         f"Source: table `coexposure_alert_log` of run `{run.name}` (`db_coexposure_alert_log.csv`). "
         "These values come from the deterministic node \"Calcular HI de Coexposição\", not from the LLM. "
         "They replace Listing 1 of the article.", "",
         "| phase | alert_id | " + " | ".join(HQ_COLS) + " |", "|" + "---|" * (len(HQ_COLS) + 2)]
    for r in hq:
        ph = phase_of(ts(r["created_at"].replace(" ", "T")) - dt.timedelta(seconds=WINDOW / 2))
        H.append(f"| {names[ph]} | {r['alert_id']} | " + " | ".join(r[c] for c in HQ_COLS) + " |")
    H += ["", "hq_laeq always divides LAeq by 85 dB(A) (`LIMIT.laeq_acao` in the node; 78.01/85 = 0.92). "
          "noise_action_effective is a separate limit: 80 dB(A) when ototoxic_modifier is on (hq_voc ≥ 0.5 or "
          "hq_co ≥ 0.5), otherwise 85 dB(A). Only the predicate ototoxicidade_ruido uses it; it does not "
          "change hq_laeq or hi_auditivo.", "",
          "Note: the LLM text of the phase-1 alert says hq_laeq 0.92 is \"against the effective acoustic limit "
          "lowered to 80 dB(A)\". That is wrong: 0.92 is against 85 dB(A). The numbers in evidencias_brutas "
          "are correct.", "", "## SQL", "", "```sql", SQL, "```", ""]
    (OUT / "t1_hq_values.md").write_text("\n".join(H))
    print("\n".join(L[4:4 + len(rows) + 2]), "\n", "\n".join(H[4:4 + len(hq) + 2]), sep="")


if __name__ == "__main__":
    main()
