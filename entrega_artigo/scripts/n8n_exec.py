"""Read n8n executions from a copy of n8n's database.sqlite (read-only).

n8n stores execution data in the 'flatted' format: a JSON array whose
first item is the root; inside objects/arrays, a string holding a number
is a reference to that array index (real strings are array items too).
"""
import json
import sqlite3


def unflatten(text):
    arr = json.loads(text)
    done = {}

    def val(i):
        i = int(i)
        if i in done:
            return done[i]
        v = arr[i]
        if isinstance(v, list):
            out = done[i] = []
            out.extend(ref(x) for x in v)
        elif isinstance(v, dict):
            out = done[i] = {}
            out.update({k: ref(x) for k, x in v.items()})
        else:
            out = done[i] = v
        return out

    def ref(x):
        return val(x) if isinstance(x, str) else x  # every string in a container is an index

    return val(0)


def executions(db, since, until="9999-12-31 00:00:00"):
    """Yield (id, startedAt, stoppedAt, status, runData) for executions started in [since, until) (UTC).
    Bounds must be date strings: startedAt has numeric affinity, so a bare '9999' would compare as a number."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    q = ("SELECT e.id, e.startedAt, e.stoppedAt, e.status, d.data FROM execution_entity e "
         "JOIN execution_data d ON d.executionId = e.id WHERE e.startedAt >= ? AND e.startedAt < ? ORDER BY e.id")
    for i, start, stop, status, data in con.execute(q, (since, until)):
        yield i, start, stop, status, unflatten(data)["resultData"]["runData"]


if __name__ == "__main__":
    # self-check: strings are stored as items, containers reference them by index
    flat = json.dumps([{"a": "1", "b": "2", "n": 3}, "hello", ["1", "0"]])
    root = unflatten(flat)
    assert root["a"] == "hello" and root["n"] == 3 and root["b"][0] == "hello" and root["b"][1] is root
    print("unflatten ok")
