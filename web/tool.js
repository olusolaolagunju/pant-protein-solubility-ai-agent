/* The prediction tool: checks the five inputs, runs the model, returns the evidence. Used by /api/predict and by the agent. */
const M = require("./data/model.json"), S = require("./data/samples.json");
const P = require("./predictor.js").create(M);
const match = (v, list) => list.find(x => x.toLowerCase() === String(v ?? "").trim().toLowerCase());

/* q: {source, form, ph, treatments: "Heat|Chemical" or ["Heat"], heat_temp}. Returns {error: [...]} or the prediction. */
function predict(q, similar = 5) {
  const bad = [], source = match(q.source, M.sources), form = match(q.form ?? "Isolate", M.forms), ph = parseFloat(q.ph);
  if (!source) bad.push("source must be one of: " + M.sources.join(", "));
  if (!form) bad.push("form must be one of: " + M.forms.join(", "));
  if (!(ph >= 1 && ph <= 13)) bad.push("ph must be a number from 1 to 13");
  const asked = Array.isArray(q.treatments) ? q.treatments : String(q.treatments ?? "").split("|").filter(t => t.trim());
  const treatments = asked.map(t => match(t, M.treatments));
  if (treatments.includes(undefined)) bad.push("treatments must be from: " + M.treatments.join(", "));
  const heat = q.heat_temp === undefined || q.heat_temp === null || q.heat_temp === "" ? null : +q.heat_temp;
  if (heat !== null && !(heat >= 30 && heat <= 250)) bad.push("heat_temp must be a number from 30 to 250");
  if (heat !== null && !treatments.includes("Heat")) bad.push("heat_temp needs treatments=Heat");
  if (bad.length) return { error: bad };
  const input = { source, form, ph, treatments, heat_temp: heat }, p = P.predict(input), r = v => Math.round(v * 10) / 10;
  return { input, predicted_solubility_percent: r(p.solubility), likely_range_percent: [r(p.low), r(p.high)],
    range_meaning: "80% range, checked on papers held out of training", ...P.warnings(S, input), similar_published_samples: P.similar(S, input, similar),
    note: "Research estimate, not a measurement. Data: Protein Database of Functionality, CC BY-NC 4.0, doi:10.26434/chemrxiv.15014197/v2" };
}
module.exports = { predict, sources: M.offered, forms: M.forms, treatments: M.treatments, groups: M.groups };
