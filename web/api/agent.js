/* POST /api/agent {question, code}. A language model (Gemini) that answers by calling the prediction tool.
   Secrets are read from the environment and never sent to the browser: GEMINI_API_KEY, ACCESS_CODE. Optional: GEMINI_MODEL. */
const crypto = require("crypto"), tool = require("../tool.js"), R = require("../data/report.json");
const URL_ = "https://generativelanguage.googleapis.com/v1beta/interactions", MAX_ROUNDS = 5, MAX_CALLS = 12, MAX_QUESTION = 500, PER_10_MIN = 30;

const SYSTEM = `You help food scientists estimate the solubility (%) of plant proteins in water at a given test pH.
Rules:
- Every predicted number must come from predict_solubility. Never estimate one yourself. Call it once per sample or pH that you compare.
- Always give the likely range with a prediction, and repeat any warning the tool returns.
- Keep predictions apart from published measurements, and give the DOI when you mention a published sample.
- If the ranges of two samples overlap, say the model cannot tell them apart with confidence.
- The model shows what is typical in published data. Do not claim that a treatment causes a change.
- If the question gives no pH, use 7 and say so. If it gives no protein form, use Isolate and say so.
- If the protein is not in the list, say so and do not substitute another without saying it.
- If the question is not about plant protein solubility or this model, say briefly that you only cover that.
Answer in plain text without Markdown, in at most 150 words.`;

const TOOLS = [
  { type: "function", name: "predict_solubility", description: "Predict protein solubility (%) for one sample at one pH, with an 80% range, warnings and similar published samples.",
    parameters: { type: "object", required: ["source", "form", "ph"], properties: {
      source: { type: "string", enum: tool.sources, description: "Protein source" }, form: { type: "string", enum: tool.forms, description: "Protein form" },
      ph: { type: "number", description: "pH of the solubility test, 1 to 13" },
      treatments: { type: "array", items: { type: "string", enum: tool.treatments }, description: "Leave out if only extracted, dried or milled. " + Object.entries(tool.groups).map(([k, v]) => `${k}: ${v.join(", ")}`).join(". ") },
      heat_temp: { type: "number", description: "Heating temperature in °C, 30 to 250. Only together with the treatment Heat" } } } },
  { type: "function", name: "model_report", description: "How the model was tested and how accurate it is, overall and by protein source.", parameters: { type: "object", properties: {} } },
];
const run = { predict_solubility: a => tool.predict(a || {}, 3), model_report: () => ({ data: R.data, scores_on_unseen_papers: R.test, by_source: R.test_by_source, range: { target: R.range.target, held: R.range.test_coverage }, inputs: R.inputs }) };

const digest = v => crypto.createHash("sha256").update(String(v)).digest();
let recent = [];   // a light brake per running copy; the real limit on cost is the spend cap in Google AI Studio

async function gemini(input, last) {
  const r = await fetch(URL_, { method: "POST", signal: AbortSignal.timeout(25000), headers: { "Content-Type": "application/json", "x-goog-api-key": process.env.GEMINI_API_KEY },
    body: JSON.stringify({ model: process.env.GEMINI_MODEL || "gemini-3.5-flash-lite", store: false, system_instruction: SYSTEM, input, tools: TOOLS,
      generation_config: { max_output_tokens: 2048, tool_choice: last ? "none" : "auto" } }) });
  if (!r.ok) { const e = Error("Gemini " + r.status); e.status = r.status; e.detail = (await r.text()).slice(0, 300); throw e; }
  return r.json();
}

module.exports = async (req, res) => {
  const fail = (s, m) => res.status(s).json({ error: m });
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return fail(405, "Send a POST request.");
  if (!process.env.GEMINI_API_KEY || !process.env.ACCESS_CODE) return fail(503, "The agent is not set up yet: its secrets are missing.");
  const b = req.body && typeof req.body === "object" ? req.body : {}, question = typeof b.question === "string" ? b.question.trim() : "";
  const now = Date.now(); recent = recent.filter(t => now - t < 600000);
  if (recent.length >= PER_10_MIN) return fail(429, "Too many requests right now. Try again in a few minutes.");
  recent.push(now);   // wrong codes count too, which slows guessing
  if (!crypto.timingSafeEqual(digest(b.code ?? ""), digest(process.env.ACCESS_CODE))) return fail(401, "That access code is not right.");
  if (!question) return fail(400, "Type a question.");
  if (question.length > MAX_QUESTION) return fail(400, `Keep the question under ${MAX_QUESTION} characters.`);
  const history = [{ type: "user_input", content: [{ type: "text", text: question }] }], calls = [];
  try {
    for (let i = 1; i <= MAX_ROUNDS; i++) {
      const steps = (await gemini(history, i === MAX_ROUNDS || calls.length >= MAX_CALLS)).steps || [], wanted = steps.filter(s => s.type === "function_call");
      if (!wanted.length) {
        const answer = steps.filter(s => s.type === "model_output").flatMap(s => s.content || []).filter(c => c.type === "text").map(c => c.text).join("").trim();
        return answer ? res.status(200).json({ answer, calls }) : fail(502, "The agent gave no answer. Try asking it another way.");
      }
      history.push(...steps);
      for (const c of wanted) {
        const result = calls.length >= MAX_CALLS ? { error: ["Too many tool calls. Answer with what you have."] } : Object.hasOwn(run, c.name) ? run[c.name](c.arguments) : { error: ["Unknown tool"] };
        if (calls.length < MAX_CALLS) calls.push({ tool: c.name, input: c.arguments || {}, result });
        history.push({ type: "function_result", name: c.name, call_id: c.id, result: [{ type: "text", text: JSON.stringify(result) }] });
      }
    }
    return fail(502, "The agent did not finish. Try a shorter question.");
  } catch (e) {
    console.error(e.message, e.detail || "");
    if (e.status === 402 || e.status === 429) return fail(503, "The agent has reached its usage limit. The predictor above still works.");
    return fail(502, "The language model could not be reached. Try again in a moment.");
  }
};
