/* Runs the whole site on this computer, including /api:   node dev_server.js   then open http://127.0.0.1:8090
   The agent needs GEMINI_API_KEY and ACCESS_CODE as environment variables; everything else works without them. */
const http = require("http"), fs = require("fs"), path = require("path"), W = path.join(__dirname, "web");
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8" }, api = ["predict", "agent"];
http.createServer(async (req, res) => {
  const u = new URL(req.url, "http://x"), name = u.pathname.replace("/api/", "");
  res.status = s => { res.statusCode = s; return res; };
  res.json = b => { res.setHeader("Content-Type", "application/json; charset=utf-8"); res.end(JSON.stringify(b)); return res; };
  if (u.pathname.startsWith("/api/")) {
    if (!api.includes(name)) return res.status(404).json({ error: "Not found" });
    let text = ""; for await (const c of req) if ((text += c).length > 1e5) return res.status(413).json({ error: "Too long" });
    try { req.body = text ? JSON.parse(text) : undefined; } catch { return res.status(400).json({ error: "Not JSON" }); }
    req.query = Object.fromEntries(u.searchParams); return require(path.join(W, "api", name + ".js"))(req, res);
  }
  const f = path.join(W, path.normalize(decodeURIComponent(u.pathname === "/" ? "/index.html" : u.pathname)));
  if (!f.startsWith(W + path.sep) || !fs.existsSync(f) || !fs.statSync(f).isFile()) return res.status(404).end("Not found");
  res.setHeader("Content-Type", types[path.extname(f)] || "application/octet-stream"); fs.createReadStream(f).pipe(res);
}).listen(+process.env.PORT || 8090, "127.0.0.1", function () { console.log("Open http://127.0.0.1:" + this.address().port); });
