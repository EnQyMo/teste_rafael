"""Fills the two RAG tables with Ollama (nomic-embed-text) embeddings.

- documents: the air knowledge base from INSPIRE (loaded at DB init with
  OpenAI vectors) is re-embedded from its text column.
- audio_documents: three open-access noise sources cited in rafael.pdf are
  downloaded, cut into ~1000-character chunks and embedded.
Idempotent: rows already at the model's dimension and PDFs already loaded
are skipped. Talks to Postgres through `docker exec pgvector psql`.
"""
import json
import pathlib
import subprocess
import urllib.request

OLLAMA = "http://127.0.0.1:11434"
MODEL = "nomic-embed-text"
KB = pathlib.Path(__file__).resolve().parent / "out" / "kb"
PDFS = {  # [19], [21], [23] in rafael.pdf
    "niosh_2018-124_ototoxicity.pdf": "https://www.cdc.gov/niosh/docs/2018-124/pdfs/2018-124.pdf",
    "eu-osha_2009_noise_ototoxic.pdf": "https://osha.europa.eu/sites/default/files/Doss%20WRO-108%20-%20Combined%20exposure%20to%20noise%20and%20ototoxic.pdf",
    "who_2018_environmental_noise_guidelines.pdf": "https://iris.who.int/bitstreams/f53c45ba-11d3-4502-a424-c1cf49f5a053/download",
}


def post(path, body):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return [json.loads(line) for line in r.read().splitlines() if line.strip()]


def embed(texts):
    return post("/api/embed", {"model": MODEL, "input": texts})[0]["embeddings"]


def psql(sql, stdin=None):
    return subprocess.run(["docker", "exec", "-i", "pgvector", "psql", "-U", "inspire", "-d", "inspire",
                           "-v", "ON_ERROR_STOP=1", "-qAt", "-c" if stdin is None else "-f", sql if stdin is None else "-"],
                          input=stdin, text=True, capture_output=True, check=True).stdout


def lit(s):
    return "'" + s.replace("'", "''") + "'"


def vec(v):
    return "'[" + ",".join(f"{x:.6f}" for x in v) + "]'"


def chunks(text, size=1000):
    """Packs paragraphs into chunks of at most ~size characters."""
    out, cur = [], ""
    for para in (p.strip() for p in text.split("\n\n")):
        if not para:
            continue
        while len(para) > size:  # a huge paragraph is cut hard
            out.append(para[:size])
            para = para[size:]
        if len(cur) + len(para) + 2 > size and cur:
            out.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
    return out + ([cur] if cur else [])


def main():
    post("/api/pull", {"model": MODEL, "stream": False})
    dim = len(embed(["x"])[0])

    rows = json.loads(psql(f"SELECT coalesce(json_agg(json_build_object('id', id, 'text', text)), '[]') "
                           f"FROM documents WHERE embedding IS NULL OR vector_dims(embedding) <> {dim}"))
    for i in range(0, len(rows), 32):
        batch = rows[i:i + 32]
        vs = embed([r["text"] or "" for r in batch])
        psql(None, "".join(f"UPDATE documents SET embedding = {vec(v)} WHERE id = {lit(r['id'])};\n"
                           for r, v in zip(batch, vs)))
        print(f"documents: {min(i + 32, len(rows))}/{len(rows)}", flush=True)

    KB.mkdir(parents=True, exist_ok=True)
    for name, url in PDFS.items():
        if psql(f"SELECT count(*) FROM audio_documents WHERE metadata->>'source' = {lit(name)}").strip() != "0":
            continue
        pdf = KB / name
        if not pdf.exists():
            urllib.request.urlretrieve(url, pdf)
        text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
        parts = chunks(text)
        for i in range(0, len(parts), 32):
            batch = parts[i:i + 32]
            vs = embed(batch)
            psql(None, "".join(
                f"INSERT INTO audio_documents (text, metadata, embedding) VALUES ({lit(t)}, "
                f"{lit(json.dumps({'source': name, 'url': url, 'chunk': i + j}))}, {vec(v)});\n"
                for j, (t, v) in enumerate(zip(batch, vs))))
        print(f"audio_documents: {name}: {len(parts)} chunks", flush=True)


if __name__ == "__main__":
    assert chunks("a" * 2500) == ["a" * 1000, "a" * 1000, "a" * 500]
    assert chunks("x\n\ny") == ["x\n\ny"]
    main()
