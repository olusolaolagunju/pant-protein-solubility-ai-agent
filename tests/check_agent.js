/* node tests/check_agent.js   Tests the agent's loop and limits with a scripted stand-in for Gemini. */
process.env.GEMINI_API_KEY = "test-key-not-real";
require("./fake_gemini.js"); console.error = () => {};
const assert = require("assert"), path = require("path"), W = path.join(__dirname, "..", "web"), file = path.join(W, "api", "agent.js"), tool = require(path.join(W, "tool.js"));
let agent = require(file);
const call = async (body, method = "POST", ip = "1.1.1.1") => { const o = { setHeader() {}, status(s) { o.s = s; return o; }, json(b) { o.b = b; return o; } }; await agent({ method, body, headers: { "x-real-ip": ip } }, o); assert(!JSON.stringify(o.b).includes("not-real")); return o; };
const fresh = () => { delete require.cache[require.resolve(file)]; agent = require(file); fake.requests = []; };
(async () => {
  const q = { question: "Compare pea and heated soy at pH 7" };
  let o = await call(q); assert.equal(o.s, 200); assert.equal(o.b.calls.length, 2);
  assert.equal(o.b.calls[0].result.predicted_solubility_percent, tool.predict({ source: "Pea", form: "Isolate", ph: 7 }).predicted_solubility_percent);
  const second = fake.requests[1].input; assert.deepEqual(second.map(s => s.type), ["user_input", "thought", "function_call", "function_call", "function_result", "function_result"]);
  assert.equal(second[1].signature, "keep-me"); assert.deepEqual(second.filter(s => s.type === "function_result").map(s => s.call_id), ["1", "2"]); console.log("answers with the tool's own numbers:", o.b.answer);
  fake.requests = [];
  assert.equal((await call({ question: 5 })).s, 400); assert.equal((await call(undefined)).s, 400); assert.equal((await call(q, "GET")).s, 405);
  assert.equal((await call({ ...q, question: " " })).s, 400); assert.equal((await call({ ...q, question: "x".repeat(501) })).s, 400); assert.equal(fake.requests.length, 0); console.log("bad requests are refused before Gemini is called");
  fresh(); fake.mode = "loop"; o = await call(q); assert.equal(o.s, 200); assert.equal(fake.requests.length, 5); console.log("an endless tool loop is stopped after 5 rounds");
  fresh(); fake.mode = "odd"; o = await call(q); assert.equal(o.s, 200); assert(o.b.calls.every(c => c.result.error)); console.log("unknown tools and proteins return an error to the model");
  fresh(); fake.mode = "broke"; o = await call(q); assert.equal(o.s, 503); assert(/usage limit/.test(o.b.error)); console.log("no credit gives a clear message");
  fresh(); fake.mode = "normal"; for (let i = 0; i < 8; i++) assert.equal((await call(q)).s, 200); assert.equal((await call(q)).s, 429); assert.equal((await call(q, "POST", "2.2.2.2")).s, 200); console.log("one visitor is limited to 8 questions in 10 minutes, others are not affected");
  for (let i = 0; i < 40; i++) await call(q, "POST", "9.9.9." + i); assert.equal((await call(q, "POST", "3.3.3.3")).s, 429); console.log("all visitors together are limited too");
  fresh(); delete process.env.GEMINI_API_KEY; assert.equal((await call(q)).s, 503); assert.equal(fake.requests.length, 0); console.log("without a key set, the agent stays off");
  console.log("all agent checks passed");
})().catch(e => { console.log("FAILED", e); process.exit(1); });
