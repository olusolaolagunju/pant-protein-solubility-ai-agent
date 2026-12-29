/* node tests/check_agent.js   Tests the agent's loop, limits and access code with a scripted stand-in for Gemini. */
process.env.GEMINI_API_KEY = "test-key-not-real"; process.env.ACCESS_CODE = "test-code";
require("./fake_gemini.js"); console.error = () => {};
const assert = require("assert"), path = require("path"), W = path.join(__dirname, "..", "web"), file = path.join(W, "api", "agent.js"), tool = require(path.join(W, "tool.js"));
let agent = require(file);
const call = async (body, method = "POST") => { const o = { setHeader() {}, status(s) { o.s = s; return o; }, json(b) { o.b = b; return o; } }; await agent({ method, body }, o); assert(!JSON.stringify(o.b).includes("not-real")); return o; };
const fresh = () => { delete require.cache[require.resolve(file)]; agent = require(file); fake.requests = []; };
(async () => {
  const q = { question: "Compare pea and heated soy at pH 7", code: "test-code" };
  let o = await call(q); assert.equal(o.s, 200); assert.equal(o.b.calls.length, 2);
  assert.equal(o.b.calls[0].result.predicted_solubility_percent, tool.predict({ source: "Pea", form: "Isolate", ph: 7 }).predicted_solubility_percent);
  const second = fake.requests[1].input; assert.deepEqual(second.map(s => s.type), ["user_input", "thought", "function_call", "function_call", "function_result", "function_result"]);
  assert.equal(second[1].signature, "keep-me"); assert.deepEqual(second.filter(s => s.type === "function_result").map(s => s.call_id), ["1", "2"]); console.log("answers with the tool's own numbers:", o.b.answer);
  fake.requests = [];
  assert.equal((await call({ ...q, code: "wrong" })).s, 401); assert.equal((await call({ question: "x" })).s, 401); assert.equal((await call(undefined)).s, 401); assert.equal((await call(q, "GET")).s, 405);
  assert.equal((await call({ ...q, question: " " })).s, 400); assert.equal((await call({ ...q, question: "x".repeat(501) })).s, 400); assert.equal(fake.requests.length, 0); console.log("bad requests are refused before Gemini is called");
  fresh(); fake.mode = "loop"; o = await call(q); assert.equal(o.s, 200); assert.equal(fake.requests.length, 5); console.log("an endless tool loop is stopped after 5 rounds");
  fresh(); fake.mode = "odd"; o = await call(q); assert.equal(o.s, 200); assert(o.b.calls.every(c => c.result.error)); console.log("unknown tools and proteins return an error to the model");
  fresh(); fake.mode = "broke"; o = await call(q); assert.equal(o.s, 503); assert(/usage limit/.test(o.b.error)); console.log("no credit gives a clear message");
  fresh(); fake.mode = "normal"; for (let i = 0; i < 30; i++) await call({ ...q, code: "guess" + i }); assert.equal((await call(q)).s, 429); console.log("too many requests are slowed down");
  fresh(); delete process.env.ACCESS_CODE; assert.equal((await call(q)).s, 503); assert.equal(fake.requests.length, 0); console.log("without an access code set, the agent stays off");
  console.log("all agent checks passed");
})().catch(e => { console.log("FAILED", e); process.exit(1); });
