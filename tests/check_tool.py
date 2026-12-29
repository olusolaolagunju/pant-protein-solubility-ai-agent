"""Starts the MCP server, calls its tools, and saves the answers so check_web.js can compare the web API with them.
uv run --no-project --python 3.12 --with "mcp<2" --with xgboost==3.2.0 --with scikit-learn==1.7.2 --with pandas --with joblib python tests/check_tool.py out.json"""
import asyncio, json, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parents[1] / "solubility_server.py"
CASES = [dict(source="Pea", form="Isolate", ph="7"), dict(source="Pea", form="Isolate", ph="7", treatments="Heat", heat_temp="90"), dict(source="Soybean", form="Concentrate", ph="4.5"),
         dict(source="Hemp", form="Isolate", ph="9", treatments="High-energy physical|Chemical"), dict(source="Potato", form="Hydrolysate", ph="12.5", treatments="Enzyme / fermentation"),
         dict(source="Buckwheat", form="Flour / meal / whole seed", ph="3", treatments="Heat", heat_temp="160"), dict(source="Camelina", form="Isolate", ph="7")]

async def main():
    async with stdio_client(StdioServerParameters(command=sys.executable, args=[str(SERVER)])) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        print("tools:", [t.name for t in (await s.list_tools()).tools])
        out = []
        for q in CASES:
            a = dict(source=q["source"], form=q["form"], ph=float(q["ph"]))
            if "heat_temp" in q: a["heating_temperature_c"] = float(q["heat_temp"])
            if "treatments" in q: a["treatment_groups"] = q["treatments"].split("|")
            res = await s.call_tool("predict_solubility", a); assert not res.isError, res
            out.append({"q": q, "py": json.loads(res.content[0].text)})
            print(q, "->", out[-1]["py"]["predicted_solubility_percent"], out[-1]["py"]["likely_range_percent"], out[-1]["py"]["warnings"])
        bad = await s.call_tool("predict_solubility", {"source": "Moon", "ph": 7}); assert bad.isError and "Use one of" in bad.content[0].text
        bad = await s.call_tool("predict_solubility", {"source": "Pea", "ph": 7, "heating_temperature_c": 90}); assert bad.isError and "needs" in bad.content[0].text
        rep = await s.call_tool("model_report", {}); assert not rep.isError
    Path(sys.argv[1]).write_text(json.dumps(out), encoding="utf-8")

asyncio.run(main())
