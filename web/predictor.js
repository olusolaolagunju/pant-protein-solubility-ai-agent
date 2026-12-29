/* The trained XGBoost model in plain JavaScript. The page and the API both use this file. */
(function (root, make) { if (typeof module === "object" && module.exports) module.exports = make(); else root.Predictor = make(); })(this, function () {
  const clip = v => Math.min(100, Math.max(0, v));
  const num = v => (v === null || v === undefined || v === "" || !Number.isFinite(+v) ? NaN : +v);

  function create(M) {
    /* input: {source, form, ph, treatments: [], heat_temp} */
    function vector(q) {
      const treat = new Set(q.treatments || []), base = { ph: num(q.ph), heat_temp: num(q.heat_temp) }, field = { source: q.source, form: q.form };
      return M.columns.map(c => {
        if (c in base) return Math.fround(base[c]);
        const i = c.indexOf("="), kind = c.slice(0, i), name = c.slice(i + 1);
        return kind === "treat" ? +treat.has(name) : +(field[kind] === name);
      });
    }
    function raw(q) {
      const x = vector(q); let sum = M.base;
      for (const [f, t, yes, no, miss] of M.trees) {
        let k = 0;
        while (f[k] >= 0) { const v = x[f[k]]; k = Number.isNaN(v) ? miss[k] : v < t[k] ? yes[k] : no[k]; }
        sum += t[k];
      }
      return clip(sum);
    }
    function predict(q) {
      const p = raw(q), z = p >= M.range.edges[1] ? 2 : p >= M.range.edges[0] ? 1 : 0, b = M.range.bands[z];
      return { solubility: p, low: clip(p + b[0]), high: clip(p + b[1]) };
    }
    /* published training samples of the same protein, closest first, one per paper */
    function similar(S, q, n = 5) {
      const s = M.sources.indexOf(q.source), f = M.forms.indexOf(q.form), want = new Set(q.treatments || []), hits = [];
      S.rows.forEach((r, i) => {
        if (r[2] !== s) return;
        const have = r[6]; let both = 0;
        for (const t of have) if (want.has(M.treatments[t])) both++;
        const all = have.length + want.size - both;
        hits.push([Math.abs(r[4] - q.ph) + (r[3] === f ? 0 : 1.5) + (all ? 2 * (1 - both / all) : 0), i]);
      });
      hits.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      const out = [], seen = new Set();
      for (const [, i] of hits) {
        const r = S.rows[i];
        if (seen.has(r[0])) continue;
        seen.add(r[0]);
        out.push({ sample: r[1], form: M.forms[r[3]], ph: r[4], solubility: r[5], treatments: r[6].map(t => M.treatments[t]), doi: S.papers[r[0]][0], title: S.papers[r[0]][1] });
        if (out.length === n) break;
      }
      return out;
    }
    /* reasons to trust a prediction less */
    function warnings(S, q) {
      const s = M.sources.indexOf(q.source), f = M.forms.indexOf(q.form), w = [];
      const near = new Set(S.rows.filter(r => r[2] === s && r[3] === f && Math.abs(r[4] - q.ph) <= 1).map(r => r[0])).size;
      if (q.ph < 2 || q.ph > 12) w.push("pH is outside 2 to 12, where there is almost no training data.");
      if (near < 10) w.push(`Only ${near} training paper${near === 1 ? "" : "s"} measured this protein and form near this pH.`);
      if (num(q.heat_temp) > 150) w.push("Heating temperature is above almost all training data.");
      return { training_papers_nearby: near, warnings: w };
    }
    return { predict, similar, warnings };
  }
  return { create };
});
