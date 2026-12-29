"""The five inputs of the model, and how they become numbers. Used by training, the tool and (copied to JavaScript) the website.

1 pH   2 protein source   3 protein form   4 treatment group (none, one or several)   5 heating temperature
"""
import re

import numpy as np
import pandas as pd

INPUTS = {"ph": "pH", "form": "Protein form", "source": "Protein source", "treat": "Treatment group", "heat_temp": "Heating temperature"}
# The database's treatment names, gathered into four groups. Preparation steps (drying, extraction, separation, milling, storage ...) are in no group.
GROUPS = {
    "Heat": ["Heating", "Microwave / radio frequency", "Extrusion"],
    "Enzyme / fermentation": ["Enzyme treatment (other)", "Enzymatic hydrolysis", "Enzymatic cross-linking", "Fermentation", "Deamidation", "Germination / malting"],
    "High-energy physical": ["Ultrasound", "High-pressure homogenization", "High-shear mixing / homogenization", "High hydrostatic pressure", "Cold plasma",
                             "Pulsed electric field", "Irradiation / UV / light"],
    "Chemical": ["Glycation (Maillard)", "Acylation", "Phosphorylation", "Chemical cross-linking", "Chemical modification (other)", "Reduction / disulfide cleavage",
                 "Oxidation", "pH shifting", "Chemical denaturation", "Polyphenol binding", "Polysaccharide complexation"],
}
TREATMENTS = list(GROUPS)
_HEAT_STEP = re.compile(r"(?<!non-)(?<!non)(?<!without )(?:heat|boil|autoclav|cook|steam|pasteur|roast|toast|blanch|extru|thermal|microwave)", re.I)
_CELSIUS = re.compile(r"(\d+\.?\d*)\s*(?:±\s*\d+\.?\d*\s*)?(?:[°º]\s*C|℃|C\b)")


def group_treatments(types) -> str:
    have = set(str(types).split(" | "))
    return " | ".join(g for g, names in GROUPS.items() if have & set(names))


def heating_temperature(summary) -> float:
    """Highest temperature written in a heating step ('extraction (40 °C) → heating (90 °C, 30 min)' gives 90). Other steps are ignored."""
    t = [float(x) for step in str(summary).split("→") if _HEAT_STEP.search(step) for x in _CELSIUS.findall(step)]
    t = [x for x in t if 30 <= x <= 250]
    return max(t) if t else np.nan


def columns(sources, forms):
    return ["ph", "heat_temp"] + [f"source={s}" for s in sources] + [f"form={f}" for f in forms] + [f"treat={t}" for t in TREATMENTS]


def matrix(d: pd.DataFrame, cols) -> pd.DataFrame:
    """d has the columns of solubility_clean.csv. A category is stored as one yes/no column per class; a missing temperature stays missing."""
    treat = [set(t.split(" | ")) if isinstance(t, str) else set() for t in d["treatment_group"]]
    field, out = {"source": "protein_source", "form": "protein_form"}, {}
    for c in cols:
        kind, _, name = c.partition("=")
        out[c] = (pd.to_numeric(d[c], errors="coerce").to_numpy(float) if not name else np.array([name in t for t in treat], float) if kind == "treat"
                  else (d[field[kind]] == name).to_numpy(float))
    return pd.DataFrame(out, columns=list(cols)).astype("float32")
