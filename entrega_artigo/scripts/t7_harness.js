// Runs the extracted n8n Code node verbatim. The node reads its inputs with
// $('<node name>').first().json.sensors; this stub serves the two query rows.
// Usage: node t7_harness.js <extracted.js> < cases.json > results.json
const fs = require('fs');
const run = new Function('$', fs.readFileSync(process.argv[2], 'utf8'));
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = cases.map(c => {
  const rows = {
    'Postgres AVG Ar 5min (Coexp)': [c.air],
    'Postgres AVG Som 5min (Coexp)': [c.sound],
  };
  const $ = name => {
    if (!(name in rows)) throw new Error('unexpected node reference: ' + name);
    return { first: () => ({ json: { sensors: rows[name] } }) };
  };
  return run($)[0].json;
});
process.stdout.write(JSON.stringify(out));
