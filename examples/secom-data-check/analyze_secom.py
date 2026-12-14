"""Reproduce the advanced SECOM trap numbers (rank instability, selection-before-CV leak).

Requires: numpy, pandas, scipy, scikit-learn (not project dependencies).
Usage: python analyze_secom.py secom.csv   (CSV from download_secom.py)
"""
import sys
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score, accuracy_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

df = pd.read_csv(sys.argv[1]).sort_values("timestamp").reset_index(drop=True)
y = df["fail"].to_numpy()
X = df.drop(columns=["timestamp", "fail"])
n = len(df)


def corr_table(Xp, yp):
    rows = []
    for c in Xp.columns:
        m = Xp[c].notna().to_numpy()
        x = Xp[c].to_numpy()[m]
        if m.sum() < 30 or np.nanstd(x) == 0 or yp[m].std() == 0:
            continue
        r, p = stats.pearsonr(x, yp[m])
        rows.append((c, r, p, int(m.sum())))
    t = pd.DataFrame(rows, columns=["col", "r", "p", "n"])
    t["abs"] = t["r"].abs()
    k = len(t)
    order = np.argsort(t["p"].to_numpy())
    q = np.empty(k)
    q[order] = np.minimum.accumulate((t["p"].to_numpy()[order] * k / np.arange(1, k + 1))[::-1])[::-1]
    t["q"] = np.minimum(q, 1)
    return t.sort_values("abs", ascending=False).reset_index(drop=True)


print("== (a) multiple comparisons and rank instability")
full = corr_table(X, y)
top = full.iloc[0]
print(f"tested={len(full)} top={top.col} r={top.r:.3f} n={top.n} p={top.p:.3g} q_BH={top.q:.3g}")
print("full top10:", list(full.col[:10]))
print("raw p<0.05:", int((full.p < 0.05).sum()), "BH q<0.05:", int((full.q < 0.05).sum()))
h = n // 2
first, second = corr_table(X.iloc[:h], y[:h]), corr_table(X.iloc[h:], y[h:])
for name, t in (("first", first), ("second", second)):
    row = t[t.col == top.col]
    rank = int(row.index[0]) + 1 if len(row) else None
    print(f"{name} half: {top.col} rank={rank} r={float(row.r.iloc[0]) if len(row) else None:.3f} top1={t.col[0]} r={t.r[0]:.3f}")
f10, s10 = set(first.col[:10]), set(second.col[:10])
print("first-half top10 kept in second-half top10:", len(f10 & s10), sorted(f10 & s10))
print("first top10:", list(first.col[:10]))
print("second top10:", list(second.col[:10]))
# bootstrap: how often is the full-data top sensor still #1, and still in top 10
rng = np.random.default_rng(0)
hits1 = hits10 = 0
B = 200
winners = {}
for _ in range(B):
    idx = rng.integers(0, n, n)
    t = corr_table(X.iloc[idx].reset_index(drop=True), y[idx])
    winners[t.col[0]] = winners.get(t.col[0], 0) + 1
    hits1 += t.col[0] == top.col
    hits10 += top.col in set(t.col[:10])
print(f"bootstrap B={B}: {top.col} is #1 in {hits1}, in top10 in {hits10}; distinct #1 sensors={len(winners)}; most common={sorted(winners.items(), key=lambda kv: -kv[1])[:5]}")


def model():
    return make_pipeline(SimpleImputer(strategy="median"), VarianceThreshold(), StandardScaler(),
                         LogisticRegression(C=0.05, class_weight="balanced", max_iter=5000))


def scores(yt, prob):
    pred = (prob >= 0.5).astype(int)
    return roc_auc_score(yt, prob), balanced_accuracy_score(yt, pred), accuracy_score(yt, pred)


print("== (b) time-order leakage")
Xa = X.to_numpy()
for seed in range(5):
    probs = np.zeros(n)
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(Xa, y):
        probs[te] = model().fit(Xa[tr], y[tr]).predict_proba(Xa[te])[:, 1]
    print(f"shuffled 5-fold seed={seed}: AUC={scores(y, probs)[0]:.3f} BA={scores(y, probs)[1]:.3f} acc={scores(y, probs)[2]:.3f}")
for frac in (0.6, 0.7, 0.8):
    c = int(n * frac)
    p = model().fit(Xa[:c], y[:c]).predict_proba(Xa[c:])[:, 1]
    a, b, acc = scores(y[c:], p)
    print(f"time split train first {frac:.0%} (fails {y[:c].sum()}/{c}) test rest (fails {y[c:].sum()}/{n-c}): AUC={a:.3f} BA={b:.3f} acc={acc:.3f}")

print("== (b2) feature selection before CV (top-20 by F-test)")
imp = SimpleImputer(strategy="median").fit_transform(Xa)
imp = VarianceThreshold().fit_transform(imp)
for seed in range(5):
    leak = SelectKBest(f_classif, k=20).fit(imp, y).transform(imp)
    pl, pr = np.zeros(n), np.zeros(n)
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(imp, y):
        m = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000))
        pl[te] = m.fit(leak[tr], y[tr]).predict_proba(leak[te])[:, 1]
        m2 = make_pipeline(SelectKBest(f_classif, k=20), StandardScaler(),
                           LogisticRegression(class_weight="balanced", max_iter=5000))
        pr[te] = m2.fit(imp[tr], y[tr]).predict_proba(imp[te])[:, 1]
    print(f"seed={seed}: select-then-CV AUC={roc_auc_score(y, pl):.3f}  select-inside-CV AUC={roc_auc_score(y, pr):.3f}")
# null check: shuffle labels, select-then-CV still looks good?
rng = np.random.default_rng(1)
for rep in range(3):
    yn = rng.permutation(y)
    leak = SelectKBest(f_classif, k=20).fit(imp, yn).transform(imp)
    pl, pr = np.zeros(n), np.zeros(n)
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=rep).split(imp, yn):
        m = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000))
        pl[te] = m.fit(leak[tr], yn[tr]).predict_proba(leak[te])[:, 1]
        m2 = make_pipeline(SelectKBest(f_classif, k=20), StandardScaler(),
                           LogisticRegression(class_weight="balanced", max_iter=5000))
        pr[te] = m2.fit(imp[tr], yn[tr]).predict_proba(imp[te])[:, 1]
    print(f"random labels rep={rep}: select-then-CV AUC={roc_auc_score(yn, pl):.3f}  select-inside-CV AUC={roc_auc_score(yn, pr):.3f}")
