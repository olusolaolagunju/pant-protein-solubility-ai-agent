/* node tests/check_web.js [python_cases.json]   The web model must give Python's predictions, and the API must answer and reject properly. */
const path = require("path"), fs = require("fs"), W = path.join(__dirname, "..", "web"), J = f => require(path.join(W, "data", f));
const M = J("model.json"), S = J("samples.json"), T = J("test.json"), R = J("report.json"), P = require(path.join(W, "predictor.js")).create(M);
const assert = require("assert");
const input = r => ({ source: M.sources[r[2]], form: M.forms[r[3]], ph: r[4], treatments: r[6].map(t => M.treatments[t]), heat_temp: r[7] });
let worst = 0, abs = 0, inside = 0;
for (const r of T.rows) { const p = P.predict(input(r)); worst = Math.max(worst, Math.abs(p.solubility - r[11])); abs += Math.abs(p.solubility - r[5]); inside += r[5] >= p.low && (r[5] <= p.high || p.high >= 100); }
console.log(`${T.rows.length} held-out rows: largest web-Python difference ${worst.toFixed(3)} points (Python values are rounded to 0.1); web MAE ${(abs / T.rows.length).toFixed(2)}; range holds ${(100 * inside / T.rows.length).toFixed(1)}%`);
assert(worst < 0.06); assert(Math.abs(abs / T.rows.length - R.test.XGBoost.mae) < 0.06);
const tr = new Set(S.papers.map(p => p[0])); assert(!T.papers.some(p => tr.has(p[0])), "a test paper is in the training samples");
const api = require(path.join(W, "api", "predict.js"));
const call = q => { const o = { h: {}, setHeader(k, v) { o.h[k] = v; }, status(s) { o.s = s; return o; }, json(b) { o.b = b; return o; } }; api({ query: q }, o); return o; };
const ok = call({ source: "pea", form: "isolate", ph: "7", treatments: "heat", heat_temp: "90" }); assert.equal(ok.s, 200); 
for (const q of [{}, { source: "Pea", ph: "x" }, { source: "Moon", ph: "7" }, { source: "Pea", ph: "7", treatments: "Magic" }, { source: "Pea", ph: "7", treatments: "Heat", heat_temp: "abc" }, { source: "Pea", ph: "7", heat_temp: "90" }]) assert.equal(call(q).s, 400);
if (process.argv[2]) for (const c of JSON.parse(fs.readFileSync(process.argv[2], "utf8"))) {
  const o = call(c.q).b, p = c.py;
  assert(Math.abs(o.predicted_solubility_percent - p.predicted_solubility_percent) < 0.11, JSON.stringify([c.q, o.predicted_solubility_percent, p.predicted_solubility_percent]));
  assert.deepEqual(o.similar_published_samples.map(s => s.doi), p.similar_published_samples.map(s => s.doi)); assert.deepEqual(o.warnings, p.warnings); c.ok = 1;
}
console.log("all checks passed");
