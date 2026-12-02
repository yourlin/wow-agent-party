"""Train the D1 / D2 decision trees and export them for bot/dtree.py.

    /home/ec2-user/decider-work/.probe/bin/python scripts/train_dtree.py

Labels use the same rules as scripts/decider_rows.py. Time split: rows before the frozen eval cutoff
(/home/ec2-user/decider-work/eval/summary.json) train, rows after it test, so the numbers compare with
baselines.md. Writes bot/models/dtree_d1_danger.json and dtree_d2_retreat.json (trees, classes, the shadow
threshold, test metrics) and prints the metrics and the most important features.
"""
import collections
import json
import os
import sys
import time
from datetime import timedelta

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import decider_rows as R  # noqa: E402
import dtree  # noqa: E402

CUT = json.load(open("/home/ec2-user/decider-work/eval/summary.json"))


def samples():
    recs = R.load(R.SRC)
    deaths = collections.defaultdict(list)
    for d in R.load(R.DEATHS):
        try:
            deaths[d.get("name")].append(R._t(d["time"]))
        except (KeyError, ValueError):
            pass
    d1, d2 = [], []
    for r in recs:
        if r.get("kind") != "fight":
            continue
        o, snap = r["outcome"], r["snap"]
        if o["unreachable"] or not o["engaged"]:
            continue
        end = R._t(r["ts"]) + timedelta(seconds=o.get("dur") or 0)
        if not o["died"] and any(end <= t <= end + R.DEATH_AFTER for t in deaths.get(r["name"], [])):
            o = {**o, "died": True}
        lv = R.danger_level(o)
        if lv is not None:
            d1.append((r["ts"], dtree.fight_features(snap), lv))
        tr = r.get("trace") or []
        for cut in (60, 35):
            i = next((k for k, s in enumerate(tr) if s[1] is not None and s[1] < cut), None)
            if i is not None:
                d2.append((r["ts"], dtree.retreat_features(snap, tr[:i + 1]), int(o["died"])))
    return d1, d2


def export(clf):
    trees = []
    for it in clf._predictors:
        row = []
        for p in it:
            nodes = []
            for n in p.nodes:
                if n["is_leaf"]:
                    nodes.append([1, float(n["value"])])
                else:
                    nodes.append([0, int(n["feature_idx"]), float(n["num_threshold"]), bool(n["missing_go_to_left"]),
                                  int(n["left"]), int(n["right"])])
            row.append(nodes)
        trees.append(row)
    return {"baseline": [float(v) for v in np.ravel(clf._baseline_prediction)], "trees": trees,
            "classes": [int(c) for c in clf.classes_]}


def fit(task, rows, cutoff, rare, names):
    rows.sort(key=lambda r: r[0])
    tr = [r for r in rows if r[0] < cutoff]
    te = [r for r in rows if r[0] >= cutoff]
    X, y = np.array([r[1] for r in tr], float), np.array([r[2] for r in tr])
    Xt, yt = np.array([r[1] for r in te], float), np.array([r[2] for r in te])
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, class_weight="balanced",
                                         l2_regularization=1.0, random_state=0)
    clf.fit(X, y)
    pr = clf.predict_proba(Xt)
    idx = [i for i, c in enumerate(clf.classes_) if c in rare]
    risk = pr[:, idx].sum(1)
    pos = np.isin(yt, rare)
    m = export(clf)
    # shadow threshold: the lowest risk at which at least half of the flagged rows are really rare-label rows
    thr = 0.5
    for t in np.arange(0.2, 0.96, 0.02):
        f = risk >= t
        if f.sum() >= 5 and pos[f].mean() >= 0.5:
            thr = float(round(t, 2))
            break
    flag = risk >= thr
    rep = {"train_rows": len(tr), "test_rows": len(te), "test_rare": int(pos.sum()),
           "accuracy": round(float((clf.predict(Xt) == yt).mean()), 3),
           "majority": round(float((yt == collections.Counter(y).most_common(1)[0][0]).mean()), 3),
           "rare_auc": round(float(roc_auc_score(pos, risk)), 3) if 0 < pos.sum() < len(pos) else None,
           "threshold": thr, "flagged": int(flag.sum()),
           "precision_at_thr": round(float(pos[flag].mean()), 3) if flag.any() else None,
           "recall_at_thr": round(float(flag[pos].mean()), 3) if pos.any() else None}
    # parity (below): the exported pure-Python model must give the same probabilities
    imp = permutation_importance(clf, Xt, yt, n_repeats=5, random_state=0, scoring="neg_log_loss")
    top = sorted(zip(names, imp.importances_mean, strict=True), key=lambda kv: -kv[1])[:8]
    m.update({"task": task, "threshold": thr, "rare": rare, "features": names,
              "trained": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": len(tr), "test": rep,
              "importance": [[n, round(float(v), 4)] for n, v in top]})
    os.makedirs(dtree.MODEL_DIR, exist_ok=True)
    p = os.path.join(dtree.MODEL_DIR, f"dtree_{task}.json")
    with open(p + ".tmp", "w") as f:
        json.dump(m, f, separators=(",", ":"))
    os.replace(p + ".tmp", p)
    dtree._MODELS.pop(task, None)
    got = np.array([dtree.predict(task, list(x)) for x in Xt[:200]])
    diff = float(np.abs(got - pr[:200]).max())
    print(task, json.dumps(rep, ensure_ascii=False))
    print("  parity max |p_sklearn - p_python| =", round(diff, 6), "| size KB", os.path.getsize(p) // 1024)
    print("  top features:", ", ".join(f"{n} {v:+.3f}" for n, v in top))
    return diff


d1, d2 = samples()
a = fit("d1_danger", d1, CUT["d1_danger.cutoff"], [2, 3], dtree.FIGHT_NAMES)
b = fit("d2_retreat", d2, CUT["d2_retreat.cutoff"], [1], dtree.RETREAT_NAMES)
assert max(a, b) < 1e-6, "exported model does not match sklearn"
