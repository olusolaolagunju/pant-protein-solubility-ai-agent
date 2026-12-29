/* GET /api/predict?source=Pea&form=Isolate&ph=7[&treatments=Heat|Chemical&heat_temp=90]  (a tool any agent can call) */
const tool = require("../tool.js");
module.exports = (req, res) => {
  const out = tool.predict(req.query || {});
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.status(out.error ? 400 : 200).json(out);
};
