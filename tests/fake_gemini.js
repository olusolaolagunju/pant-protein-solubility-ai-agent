/* A stand-in for Gemini, so the agent can be tested without a key or cost. It checks each request and plays a scripted model. */
const assert = require("assert"), real = globalThis.fetch;
globalThis.fake = { requests: [], mode: "normal" };
globalThis.fetch = async (url, o) => {
  if (!String(url).includes("generativelanguage")) return real(url, o);
  const b = JSON.parse(o.body); fake.requests.push(b);
  assert.equal(o.headers["x-goog-api-key"], process.env.GEMINI_API_KEY); assert.equal(b.store, false); assert(b.tools.length === 2 && b.system_instruction);
  const reply = steps => ({ ok: true, status: 200, json: async () => ({ steps }) }), say = t => reply([{ type: "thought", signature: "s" }, { type: "model_output", content: [{ type: "text", text: t }] }]);
  if (fake.mode === "broke") return { ok: false, status: 402, text: async () => "no credit" };
  const results = b.input.filter(s => s.type === "function_result"), call = (id, name, a) => ({ type: "function_call", id, name, arguments: a });
  if (fake.mode === "loop" && b.generation_config.tool_choice !== "none") return reply([call("x" + b.input.length, "predict_solubility", { source: "Pea", form: "Isolate", ph: 7 })]);
  if (fake.mode === "odd" && !results.length) return reply([call("1", "constructor", {}), call("2", "predict_solubility", { source: "Moon", form: "Isolate", ph: 7 })]);
  if (!results.length) return reply([{ type: "thought", signature: "keep-me" }, call("1", "predict_solubility", { source: "Pea", form: "Isolate", ph: 7 }), call("2", "predict_solubility", { source: "Soybean", form: "Isolate", ph: 7, treatments: ["Heat"], heat_temp: 90 })]);
  const p = results.map(r => JSON.parse(r.result[0].text)).filter(r => !r.error);
  return say("SCRIPTED TEST REPLY. " + p.map(r => `${r.input.source}: ${r.predicted_solubility_percent}% (likely ${r.likely_range_percent.join(" to ")}%)`).join("; "));
};
