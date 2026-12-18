"""Checks a scale run: python3 scale_check.py <start ISO time> <zones> [phase seconds]

Zones 1001.. each hold IAQ_<zone> (air) and SLM_<zone> (sound); SLM_<zone> also
receives, to out/alerts-<zone>.jsonl. Every zone must pass the check.py criteria
(baseline quiet, both co-exposure predicates, the air spike, delivery, real
timestamps, HI log), and:
  own zone only   every alert a zone received is about that zone: a co-exposure
                  alert's zone_id, or the sensors listed in an air/noise alert.
"""
import pathlib
import sys

import check

OUT = pathlib.Path(__file__).resolve().parent / "out"


def foreign(zone, alert):
    """Zones other than `zone` that the alert is about."""
    if alert.get("flow") == "co_exposure":
        zones = {str(alert.get("zone_id"))}
    else:
        zones = {s.get("sensor_id", "").rsplit("_", 1)[-1] for s in alert.get("sensores", [])}
    return zones - {zone}


def main():
    start_s, zones = sys.argv[1], [str(1001 + i) for i in range(int(sys.argv[2]))]
    start = check.dt.datetime.fromisoformat(start_s.replace("Z", "+00:00"))
    phase_s = int(sys.argv[3]) if len(sys.argv) > 3 else 600
    ids = set(check.psql(f"SELECT alert_id FROM alert_notifications WHERE created_at >= '{start_s}'").split())
    hi_log = tuple(int(x) for x in check.psql(
        "SELECT count(*), count(*) FILTER (WHERE hi_auditivo IS NULL OR hq_laeq IS NULL OR predicate_fired IS NULL) "
        f"FROM coexposure_alert_log WHERE created_at >= '{start_s}'").strip().split("|"))

    results, total, flows, leaks = {}, 0, {}, []
    print("zone | alerts | flows | checks passed")
    for z in zones:
        rows = check.received(OUT / f"alerts-{z}.jsonl")
        res = check.evaluate(rows, ids, start, phase_s, hi_log)
        res["own zone only: no alert about another zone"] = True
        for r in rows:
            if foreign(z, r["alert"]):
                res["own zone only: no alert about another zone"] = False
                leaks.append((z, r["alert"].get("alert_id"), sorted(foreign(z, r["alert"]))))
        results[z] = res
        f = {}
        for r in rows:
            f[r["alert"].get("flow")] = f.get(r["alert"].get("flow"), 0) + 1
            flows[r["alert"].get("flow")] = flows.get(r["alert"].get("flow"), 0) + 1
        total += len(rows)
        print(f"{z} | {len(rows)} | {f} | {sum(res.values())}/{len(res)}")
    print(f"alerts received in {len(zones)} zones: {total} {flows}")
    ok = True
    for name in results[zones[0]]:
        bad = [z for z in zones if not results[z][name]]
        ok &= not bad
        print(("PASS " if not bad else "FAIL ") + name + (f" (failed in {', '.join(bad)})" if bad else ""))
    for z, aid, other in leaks:
        print(f"  zone {z} received {aid} about {other}")
    sys.exit(0 if ok else 1)


def selftest():
    assert foreign("1004", {"flow": "co_exposure", "zone_id": "1004"}) == set()
    assert foreign("1004", {"flow": "co_exposure", "zone_id": "1001"}) == {"1001"}
    assert foreign("1004", {"flow": "air", "sensores": [{"sensor_id": "IAQ_1004"}]}) == set()
    assert foreign("1004", {"flow": "noise", "sensores": [{"sensor_id": "SLM_1004"}, {"sensor_id": "SLM_1002"}]}) == {"1002"}


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        print("selftest ok")
    else:
        main()
