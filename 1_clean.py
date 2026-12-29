"""Step 1. Clean the solubility data down to five inputs (pH, protein source, protein form, treatment group, heating temperature) and the target.

Input:  flat_solubility.csv.zip from the Protein Database of Functionality (read only)
Output: data/solubility_clean.csv, data/cleaning_log.csv, data/source_corrections.csv
"""
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import features as F

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw" if (HERE / "raw").exists() else HERE.parent / "plant-protein-kg-mcp" / "prediction-data"   # put the download in raw/
FORMS = ["Isolate", "Concentrate", "Protein fraction", "Flour / meal / whole seed", "Hydrolysate", "Extract (crude)", "Single purified protein"]
COLS = ["sample_id", "doi", "title", "sample_name", "description", "protein_category", "protein_source", "protein_source_std", "protein_form_std", "treatment_types",
        "treatment_summary", "system", "measure_name", "value_std", "unit_std", "multiplier", "cond_ph", "conditions_all", "series", "x", "test_method", "method_params", "data_origin"]
# The database matched some names by part of a word (camelina -> camel milk, buckwheat -> wheat). These are put right from the original name.
FIXES = [(r"camelina", "Camelina"), (r"camellia|tea seed", "Camellia / tea seed"), (r"buckwheat", "Buckwheat"), (r"bambarr?a|voandzeia", "Bambara groundnut"),
         (r"grape\s?seed", "Fruit / vegetable (other)"), (r"milk thistle|silybum|arabidopsis|inca peanut|sacha inchi|bee pollen", "Plant (other)"),
         (r"rat-eyed bean|rhynchosia|yam bean", "Bean (other)")]


def load(name):
    z = zipfile.ZipFile(RAW / f"flat_{name}.csv.zip")
    d = pd.read_csv(z.open(f"flat_{name}.csv"), usecols=COLS, low_memory=False)
    return d[d["protein_category"] == "Plant protein"].copy()


def one_number(s):
    return pd.to_numeric(s.astype(str).str.extract(r"^\s*(\d+\.?\d*)\s*$")[0], errors="coerce")


def corrected(d):
    """The original name decides, but only where it names a single source (a blend keeps the database's label)."""
    raw, std = d["protein_source"].fillna("").str.lower(), d["protein_source_std"].copy()
    for pattern, name in FIXES:
        std[raw.str.contains(pattern) & ~raw.str.contains(r"\|")] = name
    std[(std == "Milk (bovine) | Soybean") & (raw == "soybean")] = "Soybean"
    return std


sol = load("solubility")
log = []
def keep(d, mask, rule):
    d = d[mask]
    log.append({"rule": rule, "rows_left": len(d), "samples_left": d["sample_id"].nunique(), "papers_left": d["doi"].nunique()})
    return d

sol = keep(sol, slice(None), "Plant protein, any solubility value")
sol = keep(sol, (sol["unit_std"] == "%") & sol["multiplier"].isna() & sol["value_std"].between(0, 105), "In %, between 0 and 105")
name = sol["measure_name"].fillna("").str.lower()
assay = (sol["test_method"].fillna("") + " " + sol["method_params"].fillna("")).str.lower()
says_protein = name.str.contains(r"protein solub|solubility of protein|nitrogen solub|\bnsi\b|\bpsi\b") & ~name.str.contains("digest|loss")
generic = name.str.replace(r"[^a-z]", "", regex=True).isin(["solubility", "solubilityindex"])
by_protein_test = assay.str.contains("protein|nitrogen|kjeldahl|bradford|lowry|biuret|bca|bicinch|dumas") & ~sol["test_method"].fillna("").str.contains("Gravimetric")
sol = keep(sol, says_protein | (generic & by_protein_test), "Protein solubility: named so, or measured with a protein test")
where = sol[["conditions_all", "series", "x", "measure_name"]].fillna("").astype(str).agg(" ".join, axis=1).str.lower()
sol = keep(sol, ~where.str.contains(r"\bsds\b|urea|mercapto|\bdtt\b|dithio|guanidin|β-me\b|ethanol|digest"), "Not measured in protein-unfolding solvents, ethanol or digestion fluids")
sol = keep(sol, sol["protein_form_std"].isin(FORMS) & sol["system"].isin(["Powder / solid", "Solution / dispersion"]), "Protein ingredients only (no films, gels, emulsions, foods)")
sol["ph"] = one_number(sol["cond_ph"])
sol = keep(sol, sol["ph"].between(1.5, 12.5), "One stated test pH, about 2 to 12")
sol = keep(sol, sol["protein_source_std"].notna(), "Protein source known")

sol["source_db"], sol["protein_source_std"] = sol["protein_source_std"], corrected(sol)
sol["treatment_group"] = sol["treatment_types"].map(F.group_treatments)
sol["heat_temp"] = sol["treatment_summary"].map(F.heating_temperature).where(sol["treatment_group"].str.contains("Heat"))

# Several readings of the same sample under the same recorded conditions -> their median (one row = one sample at one pH)
first = ["doi", "title", "sample_name", "description", "protein_source_std", "protein_form_std", "treatment_group", "heat_temp", "treatment_types", "treatment_summary", "protein_source", "source_db"]
g = sol.groupby(["sample_id", "ph"])
out = g[first].first().join(g["value_std"].median().rename("solubility")).join(g.size().rename("readings"))
out["author_reported"] = g["data_origin"].agg(lambda s: (s == "author-reported").any())
out = keep(out.reset_index(), slice(None), "One row per sample and pH (median of repeated readings)")

out = out.rename(columns={"protein_source": "source_as_written", "protein_source_std": "protein_source", "protein_form_std": "protein_form"})
fixed = out[out["protein_source"] != out["source_db"]]
fixed.groupby(["source_db", "source_as_written", "protein_source"]).agg(rows=("ph", "size"), papers=("doi", "nunique")).reset_index().to_csv(HERE / "data" / "source_corrections.csv", index=False)
out.to_csv(HERE / "data" / "solubility_clean.csv", index=False)
log = pd.DataFrame(log)
log.to_csv(HERE / "data" / "cleaning_log.csv", index=False)
print(log.to_string())
print(f"\nsource corrected: {len(fixed)} rows, {fixed['doi'].nunique()} papers", fixed.groupby(["source_db", "protein_source"]).size().to_dict())
heat = out["treatment_group"].str.contains("Heat")
print("treatment group rows:", {g: int(out["treatment_group"].str.contains(g, regex=False).sum()) for g in F.TREATMENTS}, "| none:", int((out["treatment_group"] == "").sum()))
print(f"heated rows with a stated heating temperature: {out.loc[heat, 'heat_temp'].notna().mean():.0%}")
print(out[["ph", "heat_temp", "solubility"]].describe(percentiles=[.01, .5, .99]).round(1).to_string())
print(out["protein_source"].value_counts().head(30).to_dict()); print(out["protein_form"].value_counts().to_dict())
