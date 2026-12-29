"""Step 3. Write the model and data files the website reads (web/data/*.json)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import features as F

HERE = Path(__file__).resolve().parent
OUT = HERE / "web" / "data"; OUT.mkdir(parents=True, exist_ok=True)
report = json.loads((HERE / "model" / "report.json").read_text(encoding="utf-8"))
bundle = joblib.load(HERE / "model" / "xgboost.joblib")
model, cols = bundle["model"], list(bundle["columns"])
train, test = (pd.read_csv(HERE / "data" / f, low_memory=False) for f in ("train_rows.csv", "test_predictions.csv"))

booster, pos, trees = model.get_booster(), {c: i for i, c in enumerate(cols)}, []
for text in booster.get_dump(dump_format="json"):
    flat = []
    def walk(n):
        flat.append(n)
        for c in n.get("children", []): walk(c)
    walk(json.loads(text))
    at = {n["nodeid"]: i for i, n in enumerate(flat)}
    leaf = ["leaf" in n for n in flat]
    trees.append([[-1 if l else pos[n["split"]] for n, l in zip(flat, leaf)],
                  [n["leaf"] if l else float(np.float32(n["split_condition"])) for n, l in zip(flat, leaf)],
                  *[[0 if l else at[n[k]] for n, l in zip(flat, leaf)] for k in ("yes", "no", "missing")]])
base = json.loads(booster.save_config())["learner"]["learner_model_param"]["base_score"]
both = pd.concat([train, test])
sources, forms = (sorted(both[c].unique()) for c in ("protein_source", "protein_form"))
# sources with too little training data are not offered as inputs, only shown on held-out samples
offered = [s for s in sources if f"source={s}" in pos and s != "Plant (other)"]


def rows(d, extra=()):
    papers = d[["doi", "title"]].drop_duplicates("doi").reset_index(drop=True)
    pi, si = {v: i for i, v in enumerate(papers["doi"])}, {v: i for i, v in enumerate(d["sample_id"].unique())}
    n = lambda v, k=1: None if pd.isna(v) else round(float(v), k)
    out = [[pi[r.doi], str(r.sample_name).split(" / ")[0][:80], sources.index(r.protein_source), forms.index(r.protein_form), n(r.ph, 4), n(r.solubility),
            [i for i, t in enumerate(F.TREATMENTS) if t in str(r.treatment_group).split(" | ")], n(r.heat_temp, 4), int(r.author_reported), si[r.sample_id], *[n(getattr(r, e)) for e in extra]]
           for r in d.itertuples()]
    return {"papers": papers.fillna("").values.tolist(), "rows": out}


log = pd.read_csv(HERE / "data" / "cleaning_log.csv").to_dict("records")
files = {"model.json": {"columns": cols, "base": float(str(base).strip("[]")), "trees": trees, "range": report["range"], "sources": sources, "offered": offered, "forms": forms,
                        "treatments": F.TREATMENTS, "groups": F.GROUPS},
         "samples.json": rows(train), "test.json": rows(test, ("pred_rf", "pred_xgb")), "report.json": {**report, "cleaning": log}}
for name, x in files.items():
    (OUT / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(name, round((OUT / name).stat().st_size / 1e6, 2), "MB")
print("offered:", len(offered), offered)
