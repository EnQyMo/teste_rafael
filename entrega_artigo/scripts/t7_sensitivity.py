#!/usr/bin/env python3
"""T7: sensitivity of the deterministic co-exposure trigger to sound level meter error.

Runs the EXACT jsCode of the n8n Code node 'Calcular HI de Coexposição'
(taken from factory/n8n/workflow.json, checked identical to Sonometro_001.json)
with node, no rewrite of the logic. Inputs are the phase means of
factory/esp/timeline.lua; a measurement error delta (dB) is added to LAeq and
LCpeak, air values unchanged.

Outputs (next to this folder): t7_sensitivity.csv, t7_sensitivity.md,
scripts/t7_hi_node__Calcular_HI_de_Coexposicao.js
Run from anywhere: python3 entrega_artigo/scripts/t7_sensitivity.py
"""
import csv
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = OUT.parent
NODE = "Calcular HI de Coexposição"
GRID = list(range(-5, 6))                          # dB, as asked by T7
FINE = [round(-30 + i * 0.1, 1) for i in range(451)]  # -30..+15 dB, for exact margins
# expected co-exposure predicate per phase (factory/check.py)
EXPECTED = {1: "hi_auditivo_coexposicao", 2: "calor_ruido_sinergia"}


def node_code(path):
    return next(n for n in json.loads(path.read_text())["nodes"] if n["name"] == NODE)["parameters"]["jsCode"]


def phases():
    """Phase means straight from timeline.lua (lua prints: idx, name, group, key, value)."""
    lua = (f'for i,p in ipairs(dofile({json.dumps(str(ROOT / "factory/esp/timeline.lua"))})) do '
           'for _,g in ipairs{"air","noise"} do for k,v in pairs(p[g]) do print(i-1,p.name,g,k,v) end end end')
    out = subprocess.run(["lua", "-e", lua],
                         capture_output=True, text=True, check=True).stdout
    ph = {}
    for line in out.splitlines():
        i, name, g, k, v = line.split("\t")
        ph.setdefault(int(i), {"name": name, "air": {}, "noise": {}})[g][k] = float(v)
    return ph


def case(p, d):
    """The two SQL rows the node reads (column names from the Postgres AVG ... (Coexp) queries)."""
    a, n = p["air"], p["noise"]
    return {
        "air": {"sensor_id": "IAQ_FACTORY_A", "zone_id": "1001", "avg_co2": a["CO2"],
                "avg_pm25": a["PM2_5"], "avg_pm10": a["PM_10"], "avg_voc": a["G"],
                "avg_co": a["TypPS"], "avg_iaq": a["sIAQ"], "avg_temperature": a["T"],
                "avg_humidity": a["H"]},
        "sound": {"sensor_id": "SLM_FACTORY_B", "zone_id": "1001",
                  "avg_laeq": round(n["laeq"] + d, 2), "max_lcpeak": round(n["lcpeak"] + d, 2),
                  "avg_kurtosis": None, "kurtosis_available": False},
    }


def run(js, cases):
    r = subprocess.run(["node", str(HERE / "t7_harness.js"), str(js)], input=json.dumps(cases),
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def main():
    code = node_code(ROOT / "factory/n8n/workflow.json")
    assert code == node_code(ROOT / "Sonometro_001.json"), "deployed node differs from source workflow"
    js = HERE / "t7_hi_node__Calcular_HI_de_Coexposicao.js"
    js.write_text(code)  # verbatim, this file is what node runs

    ph = phases()
    keys = [(i, d) for i in sorted(ph) for d in GRID]
    res = run(js, [case(ph[i], d) for i, d in keys])
    assert all(r["zone_id"] == "1001" for r in res)

    rows = []
    for (i, d), r in zip(keys, res):
        e = r["evidencias"]
        rows.append({"phase": ph[i]["name"], "delta_db": d, "laeq_in": e["laeq"], "lcpeak_in": e["lcpeak"],
                     "voc_ppm": e["voc"], "co_ppm": e["co"], "hq_laeq": e["hq_laeq"],
                     "hq_lcpeak": e["hq_lcpeak"], "hq_voc": e["hq_voc"], "hq_co": e["hq_co"],
                     "hi_auditivo": e["hi_auditivo"], "wbgt_aproximado_c": e["wbgt_aproximado_c"],
                     "ototoxic_modifier": e["ototoxic_modifier"],
                     "limite_acustico_efetivo_dbA": e["limite_acustico_efetivo_dbA"],
                     "predicados": "|".join(r["predicados"]), "dispara": r["dispara"]})
    with open(OUT / "t7_sensitivity.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

    # exact margins on a 0.1 dB sweep (same node, same inputs)
    fkeys = [(i, d) for i in sorted(ph) for d in FINE]
    fres = dict(zip(fkeys, run(js, [case(ph[i], d) for i, d in fkeys])))

    def first(i, ds, test):
        return next((d for d in ds if test(fres[(i, d)])), None)

    neg = [d for d in reversed(FINE) if d < 0]   # 0 -> -30, closest to zero first
    pos = [d for d in FINE if d > 0]             # 0 -> +15
    margins = {}
    for i, pred in EXPECTED.items():
        margins[i] = {"predicate": pred,
                      "stops_at_db": first(i, neg, lambda r, p=pred: p not in r["predicados"]),
                      "dispara_false_at_db": first(i, neg, lambda r: not r["dispara"])}
    margins[0] = {"false_alarm_at_db": first(0, pos, lambda r: r["dispara"]),
                  "false_alarm_predicates": None}
    if margins[0]["false_alarm_at_db"] is not None:
        margins[0]["false_alarm_predicates"] = fres[(0, margins[0]["false_alarm_at_db"])]["predicados"]
    coexp = {"hi_auditivo_coexposicao", "ototoxicidade_ruido", "calor_ruido_sinergia"}
    margins[0]["coexposure_false_alarm_at_db"] = first(0, pos, lambda r: coexp & set(r["predicados"]))
    margins[1]["oto_from_db"] = first(1, pos, lambda r: "ototoxicidade_ruido" in r["predicados"])

    write_md(ph, rows, margins)
    print(json.dumps(margins, indent=1, ensure_ascii=False))


def write_md(ph, rows, margins):
    by = {}
    for r in rows:
        by.setdefault(r["phase"], []).append(r)
    L = ["# T7: trigger sensitivity to sound level meter error",
         "",
         f"Code under test: n8n node `{NODE}`, run verbatim with node "
         "(`scripts/t7_hi_node__Calcular_HI_de_Coexposicao.js`, extracted by `scripts/t7_sensitivity.py`).",
         "Inputs: phase means of `factory/esp/timeline.lua`; error δ added to LAeq and LCpeak; air unchanged; "
         "no kurtosis (`kurtosis_available=false`, as sent by the nodes). Full grid: `t7_sensitivity.csv`.",
         "",
         "## Predicates fired per phase and δ (dB)",
         "",
         "| Phase | " + " | ".join(f"{d:+d}" for d in GRID) + " |",
         "|---|" + "---|" * len(GRID)]
    abbr = {"hi_auditivo_coexposicao": "HI", "ototoxicidade_ruido": "OTO",
            "calor_ruido_sinergia": "HEAT", "atencao_nho01_abaixo_nr15": "NHO"}
    for name, rs in by.items():
        cells = ["+".join(abbr[p] for p in r["predicados"].split("|") if p) or "–" for r in rs]
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["",
          "HI = `hi_auditivo_coexposicao`, OTO = `ototoxicidade_ruido`, "
          "HEAT = `calor_ruido_sinergia`, NHO = `atencao_nho01_abaixo_nr15`, – = no predicate (no LLM call).",
          "",
          "## Stable range (δ grid −5…+5 dB in which the fired predicate set is the same as at δ = 0)",
          "",
          "| Phase | Predicates at δ=0 | Stable δ range | hi_auditivo at δ=−5 / 0 / +5 | WBGT (°C) |",
          "|---|---|---|---|---|"]
    for name, rs in by.items():
        z = next(r for r in rs if r["delta_db"] == 0)
        same = [r["delta_db"] for r in rs if r["predicados"] == z["predicados"]]
        lo, hi = 0, 0
        while lo - 1 in same:
            lo -= 1
        while hi + 1 in same:
            hi += 1
        L.append(f"| {name} | {z['predicados'] or '–'} | {lo:+d} … {hi:+d} dB | "
                 f"{rs[0]['hi_auditivo']} / {z['hi_auditivo']} / {rs[-1]['hi_auditivo']} | {z['wbgt_aproximado_c']} |")
    m1, m2, m0 = margins[1], margins[2], margins[0]
    L += ["",
          "## Margins (0.1 dB sweep, −30…+15 dB)",
          "",
          "| Phase | Event | First δ where it happens |",
          "|---|---|---|",
          f"| {ph[1]['name']} | `{m1['predicate']}` stops firing | {m1['stops_at_db']} dB |",
          f"| {ph[1]['name']} | no predicate fires (no alert) | {m1['dispara_false_at_db']} dB |",
          f"| {ph[2]['name']} | `{m2['predicate']}` stops firing | {m2['stops_at_db']} dB |",
          f"| {ph[2]['name']} | no predicate fires (no alert) | {m2['dispara_false_at_db']} dB |",
          f"| {ph[0]['name']} | false alarm (any predicate fires) | {m0['false_alarm_at_db']} dB "
          f"({', '.join(m0['false_alarm_predicates'] or []) or '–'}) |",
          f"| {ph[0]['name']} | co-exposure false alarm (HI, OTO or HEAT) | "
          f"{m0['coexposure_false_alarm_at_db'] if m0['coexposure_false_alarm_at_db'] is not None else 'none up to +15'} dB |",
          ""]
    r0 = {r["delta_db"]: r for r in by[ph[0]["name"]]}
    r1 = {r["delta_db"]: r for r in by[ph[1]["name"]]}
    r2 = {r["delta_db"]: r for r in by[ph[2]["name"]]}
    L += ["## Reading",
          "",
          f"1. Phase 2 is the most sensitive: `calor_ruido_sinergia` stops at δ = {m2['stops_at_db']} dB, because "
          f"its LAeq ({r2[0]['laeq_in']} dB(A)) is close to the 80 dB(A) NHO-01 level that the predicate requires. "
          "Positive errors keep it firing.",
          f"2. Phase 1: `hi_auditivo_coexposicao` keeps firing down to δ = {m1['stops_at_db']} dB. hi_auditivo is "
          f"already above 1 at baseline sound levels ({r0[0]['hi_auditivo']} in phase 0), so in this scenario the "
          f"predicate is decided by the \"two HQs ≥ 0.5\" condition, that is by hq_voc = {r1[0]['hq_voc']}, "
          f"not by the sound level. From δ = +{m1['oto_from_db']} dB, `ototoxicidade_ruido` also fires.",
          f"3. Phase 0: no co-exposure false alarm (HI, OTO, HEAT) for any δ up to +15 dB; only the informative "
          f"`atencao_nho01_abaixo_nr15` fires from δ = +{m0['false_alarm_at_db']} dB (LAeq reaches 80 dB(A)). "
          "Phase 3 (air only) does not change in −5…+5 dB.",
          "",
          "Limitation: the workflow uses MAX(lcpeak) over the 5-min window; with the nodes' ±2 % jitter the real "
          "input is up to 2 % above the phase mean used here (hq_lcpeak enters hi_auditivo with weight 0.5).",
          ""]
    (OUT / "t7_sensitivity.md").write_text("\n".join(L))


if __name__ == "__main__":
    main()
