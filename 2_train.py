"""Step 2. Train and compare Random Forest and XGBoost, keeping every paper entirely in train or entirely in test.

Tuning, model choice and the prediction range use only the training papers (5-fold, split by paper). The test papers are scored once.
Output: model/*.joblib, model/report.json, data/test_predictions.csv, data/cv_tuning.csv
"""
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from xgboost import XGBRegressor

import features as F

HERE, SEED, COVER = Path(__file__).resolve().parent, 42, 0.80
d = pd.read_csv(HERE / "data" / "solubility_clean.csv", low_memory=False)
tr, te = next(GroupShuffleSplit(1, test_size=0.2, random_state=SEED).split(d, groups=d["doi"]))
train, test = d.iloc[tr].reset_index(drop=True), d.iloc[te].reset_index(drop=True)
assert not set(train["doi"]) & set(test["doi"])
n_papers = train.groupby("protein_source")["doi"].nunique()
cols = F.columns(sorted(n_papers[n_papers >= 5].index), sorted(train["protein_form"].unique()))
X, y, Xt, yt = F.matrix(train, cols), train["solubility"].to_numpy(), F.matrix(test, cols), test["solubility"].to_numpy()
folds = list(GroupKFold(5).split(X, y, train["doi"]))
# papers with hundreds of points should not dominate: a paper's total weight grows with the square root of its size
weight = lambda f: 1 / np.sqrt(f.groupby("doi")["doi"].transform("size").to_numpy())
w = weight(train)
print(f"train {len(train)} rows / {train.doi.nunique()} papers, test {len(test)} rows / {test.doi.nunique()} papers, 5 inputs stored as {len(cols)} columns")


def rf(**k): return RandomForestRegressor(n_jobs=6, random_state=SEED, **k)
def xgb(**k): return XGBRegressor(n_jobs=6, random_state=SEED, tree_method="hist", subsample=0.8, **k)
clip = lambda p: np.clip(p, 0, 100)


def baseline(fit, new):
    """Average for that protein at that pH (rounded), falling back to the average at that pH."""
    f, n = fit.assign(b=fit["ph"].round()), new.assign(b=new["ph"].round())
    a = f.groupby(["protein_source", "b"])["solubility"].mean().rename("a").reset_index()
    p = n[["protein_source", "b"]].merge(a, how="left", on=["protein_source", "b"])["a"].to_numpy()
    return np.where(np.isnan(p), n["b"].map(f.groupby("b")["solubility"].mean()).fillna(f["solubility"].mean()), p)


def score(y, p): return {"r2": round(r2_score(y, p), 3), "mae": round(mean_absolute_error(y, p), 1), "rmse": round(float(np.sqrt(mean_squared_error(y, p))), 1)}


def oof(make, X):
    p = np.empty(len(X))
    for a, b in folds:
        p[b] = clip(make().fit(X.iloc[a], y[a], sample_weight=w[a]).predict(X.iloc[b]))
    return p


grid = {"Random Forest": [(rf, dict(n_estimators=150, min_samples_leaf=l, max_features=m)) for l, m in ((3, .33), (8, .33), (8, .6), (20, .5))],
        "XGBoost": [(xgb, dict(n_estimators=n, learning_rate=.04, max_depth=dp, min_child_weight=c, colsample_bytree=cs, reg_lambda=5))
                    for n, dp, c, cs in ((300, 4, 3, .5), (300, 6, 3, .5), (600, 5, 5, .5), (300, 8, 5, .4), (150, 6, 5, .5))]}
best, tuning = {}, []
for name, options in grid.items():
    for make, k in options:
        t = time.time(); p = oof(lambda: make(**k), X); s = score(y, p)
        tuning.append({"model": name, **s, "settings": json.dumps(k)}); print(name, k, s, f"{time.time() - t:.0f}s", flush=True)
        if name not in best or s["rmse"] < best[name]["cv"]["rmse"]:
            best[name] = {"make": make, "k": k, "cv": s, "oof": p}
base_cv = np.empty(len(y))
for a, b in folds: base_cv[b] = baseline(train.iloc[a], train.iloc[b])
chosen = min(best, key=lambda n: best[n]["cv"]["rmse"])

# What each input adds: put them in one at a time, same folds (training papers only)
b, steps, use = best[chosen], [], []
for k, label in F.INPUTS.items():
    use += [c for c in cols if c.split("=")[0] == k]
    steps.append({"input": label, **(b["cv"] if len(use) == len(cols) else score(y, oof(lambda: b["make"](**b["k"]), X[use])))})
    print(steps[-1], flush=True)

# Range: out-of-paper errors on the training papers, taken separately for low, middle and high predictions
edges = np.quantile(b["oof"], [1 / 3, 2 / 3]); zone = np.digitize(b["oof"], edges)
bands = [[round(float(np.quantile((y - b["oof"])[zone == z], q)), 2) for q in ((1 - COVER) / 2, (1 + COVER) / 2)] for z in range(3)]

fitted, pred = {}, {"Average for that protein and pH": baseline(train, test)}
for n, v in best.items():
    fitted[n] = v["make"](**v["k"]).fit(X, y, sample_weight=w); pred[n] = clip(fitted[n].predict(Xt))
p = pred[chosen]; zt = np.digitize(p, edges)
lo, hi = clip(p + np.array([bands[z][0] for z in zt])), clip(p + np.array([bands[z][1] for z in zt]))
inside = (yt >= lo) & (yt <= np.maximum(hi, 0)) | (yt > 100) & (hi >= 100)
au = test["author_reported"].to_numpy(bool)
top = test["protein_source"].value_counts().head(10).index
report = {
    "chosen": chosen, "settings": {n: v["k"] for n, v in best.items()},
    "data": {"rows": len(d), "samples": int(d.sample_id.nunique()), "papers": int(d.doi.nunique()), "train_rows": len(train), "train_papers": int(train.doi.nunique()),
             "test_rows": len(test), "test_papers": int(test.doi.nunique()), "author_reported_share": round(float(d.author_reported.mean()), 3)},
    "cv": {"Average for that protein and pH": score(y, base_cv), **{n: v["cv"] for n, v in best.items()}},
    "test": {n: score(yt, q) for n, q in pred.items()},
    "test_author_reported": {"rows": int(au.sum()), **{n: score(yt[au], q[au]) for n, q in pred.items()}},
    "test_by_source": {s: {"rows": int((k := (test.protein_source == s).to_numpy()).sum()), "papers": int(test.doi[k].nunique()), **score(yt[k], p[k])} for s in top},
    "range": {"target": COVER, "test_coverage": round(float(inside.mean()), 3), "mean_width": round(float((hi - lo).mean()), 1), "edges": [round(float(e), 3) for e in edges], "bands": bands},
    "inputs": list(F.INPUTS.values()), "steps": steps, "columns": cols,
}
(HERE / "model" / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
pd.DataFrame(tuning).to_csv(HERE / "data" / "cv_tuning.csv", index=False)
test.assign(pred_rf=pred["Random Forest"].round(1), pred_xgb=pred["XGBoost"].round(1), low=lo.round(1), high=hi.round(1)).to_csv(HERE / "data" / "test_predictions.csv", index=False)
train.to_csv(HERE / "data" / "train_rows.csv", index=False)
for n, m in fitted.items():
    joblib.dump({"model": m, "columns": cols, "name": n}, HERE / "model" / f"{n.lower().replace(' ', '_')}.joblib", compress=3)
print(json.dumps(report, indent=1, ensure_ascii=False))
