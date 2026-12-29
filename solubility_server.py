# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=1.24,<2", "xgboost==3.2.0", "scikit-learn==1.7.2", "pandas", "joblib"]
# ///
"""MCP server: plant-protein solubility prediction as a tool for an agent.   uv run solubility_server.py"""
import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import joblib
import numpy as np
import pandas as pd
from mcp.server.fastmcp import FastMCP
from pydantic import Field

import features as F

HERE = Path(__file__).resolve().parent
mcp = FastMCP("plant-protein-solubility", log_level="WARNING", instructions=(
    "Predicts protein solubility (%) of plant proteins from published data. Always report the range and warnings with the number, and keep "
    "predicted values apart from measured ones. The model does not explain causes: do not use it to claim that a treatment will improve a sample."))


@lru_cache(maxsize=1)
def load():
    m = json.loads((HERE / "web" / "data" / "model.json").read_text(encoding="utf-8"))
    b = joblib.load(HERE / "model" / "xgboost.joblib")
    s = json.loads((HERE / "web" / "data" / "samples.json").read_text(encoding="utf-8"))   # the published training samples
    rows = pd.DataFrame([{"doi": s["papers"][r[0]][0], "title": s["papers"][r[0]][1], "sample_name": r[1], "protein_source": m["sources"][r[2]], "protein_form": m["forms"][r[3]],
                          "ph": r[4], "solubility": r[5], "treatment_group": " | ".join(m["treatments"][t] for t in r[6])} for r in s["rows"]])
    return m, b["model"], list(b["columns"]), rows


def pick(value, known, what):
    hit = {k.lower(): k for k in known}.get(value.strip().lower())
    if not hit:
        raise ValueError(f"Unknown {what} '{value}'. Use one of: {', '.join(known)}")
    return hit


def similar_rows(rows, source, form, ph, treatments, n):
    d, want = rows[rows["protein_source"] == source], set(treatments)
    def gap(t):
        have = set(t.split(" | ")) if t else set()
        return 2 * (1 - len(have & want) / len(have | want)) if have | want else 0
    dist = (d["ph"] - ph).abs() + (d["protein_form"] != form) * 1.5 + d["treatment_group"].map(gap).astype(float)
    return d.assign(dist=dist.round(9)).sort_values("dist", kind="stable").drop_duplicates("doi").head(n)


@mcp.tool()
def list_options() -> dict:
    """Exact names of the protein sources, forms and treatment groups that predict_solubility accepts, and what each group covers."""
    m = load()[0]
    return {"sources": m["offered"], "forms": m["forms"], "treatment_groups": m["groups"]}


@mcp.tool()
def predict_solubility(
    source: Annotated[str, Field(description="Protein source from list_options, e.g. 'Pea'")],
    ph: Annotated[float, Field(ge=1, le=13, description="pH of the solubility test")],
    form: Annotated[str, Field(description="Protein form from list_options")] = "Isolate",
    treatment_groups: Annotated[list[str] | None, Field(description="Any of the groups from list_options; leave out if the protein was only extracted, dried or milled")] = None,
    heating_temperature_c: Annotated[float | None, Field(ge=30, le=250, description="Temperature of the heating step; only with the group 'Heat'")] = None,
    similar: Annotated[int, Field(ge=0, le=20, description="How many similar published samples to return")] = 5,
) -> dict:
    """Predict protein solubility (%) with an 80% range, warnings when the sample is unlike the training data, and similar measured samples with DOIs."""
    m, model, cols, rows = load()
    source, form = pick(source, m["sources"], "source"), pick(form, m["forms"], "form")
    used = [pick(t, m["treatments"], "treatment group") for t in treatment_groups or []]
    if heating_temperature_c is not None and "Heat" not in used:
        raise ValueError("heating_temperature_c needs 'Heat' in treatment_groups")
    x = pd.DataFrame([{"ph": ph, "heat_temp": heating_temperature_c, "protein_source": source, "protein_form": form, "treatment_group": " | ".join(used)}])
    p = float(np.clip(model.predict(F.matrix(x, cols))[0], 0, 100))
    lo, hi = m["range"]["bands"][int(np.digitize(p, m["range"]["edges"]))]
    near = rows[(rows["protein_source"] == source) & (rows["protein_form"] == form) & ((rows["ph"] - ph).abs() <= 1)]["doi"].nunique()
    warn = []
    if not 2 <= ph <= 12: warn.append("pH is outside 2 to 12, where there is almost no training data.")
    if near < 10: warn.append(f"Only {near} training paper{'' if near == 1 else 's'} measured this protein and form near this pH.")
    if heating_temperature_c is not None and heating_temperature_c > 150: warn.append("Heating temperature is above almost all training data.")
    s = similar_rows(rows, source, form, ph, used, similar)
    return {"predicted_solubility_percent": round(p, 1), "likely_range_percent": [round(max(0, p + lo), 1), round(min(100, p + hi), 1)],
            "range_meaning": "80% range, checked on papers held out of training", "treatment_groups": used,
            "training_papers_nearby": int(near), "warnings": warn,
            "similar_published_samples": [{"sample": r.sample_name, "form": r.protein_form, "ph": r.ph, "measured_solubility_percent": round(r.solubility, 1), "doi": r.doi, "title": r.title} for r in s.itertuples()]}


@mcp.tool()
def model_report() -> dict:
    """How the model was tested and how accurate it is. Use it when asked whether a prediction can be trusted."""
    r = json.loads((HERE / "model" / "report.json").read_text(encoding="utf-8"))
    return {k: r[k] for k in ("chosen", "data", "cv", "test", "test_author_reported", "test_by_source", "range", "inputs", "steps")}


if __name__ == "__main__":
    predict_solubility("Pea", 7.0)  # load everything before listening: on Windows, loading during a call ended the server
    mcp.run()
