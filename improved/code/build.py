"""Rebuild of the occupation file and the regressions of Tables 3 and 4 of Feng and Graetz (2020), in Python.

Follows prep_census_tasks.do and reg_main.do of the authors' package. Every generated variable is stored as
single precision (float32), as Stata's `gen` does; sums and regressions are computed in double, as Stata does.
"""
import numpy as np
import pandas as pd
from scipy import stats

F32 = np.float32


def need(path):
    import os
    if not os.path.exists(path):
        raise SystemExit(f"STOP: input file missing: {path}")
    return path


def read_dta(path):
    return pd.read_stata(need(path), convert_categoricals=False)


def wsum(x, w):
    """Stata `summarize x [aw=w]`: mean, sd (weights rescaled to sum to N, divisor N-1)."""
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = ~np.isnan(x) & ~np.isnan(w)
    x, w = x[ok], w[ok]
    n = len(x)
    m = np.sum(w * x) / np.sum(w)
    wn = w * n / np.sum(w)
    var = np.sum(wn * (x - m) ** 2) / (n - 1)
    return m, np.sqrt(var)


def wpctile(x, w, p):
    """Stata `summarize, detail` weighted percentile: P = W*p/100; first i with cumulative W_i >= P;
    if W_i == P the mean of x_i and x_(i+1), else x_i."""
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    o = np.argsort(x, kind="mergesort")
    x, w = x[o], w[o]
    cw = np.cumsum(w)
    P = cw[-1] * p / 100.0
    i = int(np.searchsorted(cw, P, side="left"))
    if cw[i] == P and i + 1 < len(x):
        return (x[i] + x[i + 1]) / 2
    return x[i]


def build(inp, variant=None):
    cells = read_dta(f"{inp}/census_cells_all.dta")
    dot = read_dta(f"{inp}/dot_tasks.dta")
    dd = read_dta(f"{inp}/ddtasks_alm_offshore.dta")
    key = "occ1990ddgg"

    if variant == "plant_hours":  # planted error for the tests: one occupation's 1980 hours doubled
        i = cells.index[(cells.year == 1980)][0]
        cells.loc[i, "hours"] = cells.loc[i, "hours"] * 2

    dot = dot[dot["all"] == 1]
    if dot.duplicated([key, "year"]).any():
        raise SystemExit("STOP: dot_tasks (all==1) not unique by occupation and year")
    d = cells.merge(dot[[key, "year", "trainmons", "complexity"]], on=[key, "year"], how="left", validate="1:1")
    d = d.merge(dd[[key, "year", "task_abstract", "task_routine", "task_manual", "task_offshorability"]],
                on=[key, "year"], how="left", validate="1:1")
    y80 = d.year == 1980
    if d.loc[y80, "trainmons"].isna().any() or d.loc[y80, "task_routine"].isna().any():
        raise SystemExit("STOP: a 1980 occupation did not merge with the task files")

    d = d.sort_values([key, "year"])
    g = d.groupby(key)
    if (g.size() != 2).any():
        raise SystemExit("STOP: an occupation lacks one of the two years")
    first = g.nth(0).set_index(key)
    second = g.nth(1).set_index(key)
    o = first.copy()
    o["ch_lh"] = (np.log(second["hours"].astype(float)) - np.log(first["hours"].astype(float))).astype(F32)
    o["share_hours_2008"] = second["share_hours"].astype(F32)
    o = o.reset_index()

    o["lw"] = o["log_real_wkwage"].astype(F32)
    o["lw2"] = (o["log_real_wkwage"].astype(float) ** 2).astype(F32)
    o["trainmons2"] = (o["trainmons"].astype(float) ** 2 / 100).astype(F32)

    w = o["share_hours"].astype(float)
    for m in ["abstract", "manual"]:
        c = f"task_{m}"
        p10 = wpctile(o[c], w, 10)
        o[c] = np.where(o[c].astype(float) < p10, p10, o[c].astype(float)).astype(F32)
    o["rti"] = (np.log(o.task_routine.astype(float)) - np.log(o.task_abstract.astype(float))
                - np.log(o.task_manual.astype(float))).astype(F32)
    o["complexity_raw"] = o["complexity"].astype(F32)
    for c in ["complexity", "task_abstract", "task_routine", "task_manual", "rti", "task_offshorability"]:
        m, s = wsum(o[c], w)
        o[c] = ((o[c].astype(float) - m) / s).astype(F32)
    o["trainintensive"] = (o["trainmons"] > 12).astype(F32)
    o["complex_trainintensive"] = (o["trainintensive"].astype(float) * o["complexity"].astype(float)).astype(F32)

    if variant == "share_outcome":
        o["ch_lh"] = (o["share_hours_2008"].astype(float) - o["share_hours"].astype(float)).astype(F32)
    return o


def reg(o, y, xs, weighted=True, se="HC1"):
    """Stata `reg y xs [w=share_hours], r`: WLS with analytic weights, robust (HC1) variance."""
    sub = o[[y] + xs].astype(float).copy()
    sub["_w"] = o["share_hours"].astype(float)
    sub = sub.dropna()
    Y = sub[y].to_numpy()
    X = np.column_stack([sub[xs].to_numpy(), np.ones(len(sub))])
    w = sub["_w"].to_numpy() if weighted else np.ones(len(sub))
    w = w * len(w) / w.sum()
    n, k = X.shape
    XtWX = X.T @ (w[:, None] * X)
    A = np.linalg.inv(XtWX)
    b = A @ (X.T @ (w * Y))
    e = Y - X @ b
    if se in ("HC1", "HC0"):
        meat = (X * (w * e)[:, None]).T @ (X * (w * e)[:, None])
        V = A @ meat @ A
        if se == "HC1":
            V = V * n / (n - k)
    else:
        s2 = np.sum(w * e ** 2) / (n - k)
        V = A * s2
    ybar = np.sum(w * Y) / np.sum(w)
    r2 = 1 - np.sum(w * e ** 2) / np.sum(w * (Y - ybar) ** 2)
    names = xs + ["_cons"]
    res = {"n": n, "r2": r2, "b": dict(zip(names, b)), "se": dict(zip(names, np.sqrt(np.diag(V)))),
           "V": V, "names": names, "df": n - k}
    return res


def testparm(res, vars_):
    idx = [res["names"].index(v) for v in vars_]
    b = np.array([res["b"][v] for v in vars_])
    V = res["V"][np.ix_(idx, idx)]
    q = len(vars_)
    Fst = b @ np.linalg.solve(V, b) / q
    return float(stats.f.sf(Fst, q, res["df"]))


SPECS = [  # reg_main.do, in its order; None marks the training quadratic
    ["trainmons", "trainmons2"],
    ["complexity"],
    ["rti"],
    ["trainmons", "trainmons2", "complexity"],
    ["trainmons", "trainmons2", "rti"],
    ["trainmons", "trainmons2", "complexity", "rti"],
    ["trainmons", "trainmons2", "complexity", "rti", "share_hours"],
    ["trainintensive", "complexity", "complex_trainintensive"],
    ["trainintensive", "complexity", "complex_trainintensive", "rti", "share_hours"],
]


def table(o, case, weighted=True, se="HC1"):
    """Columns of Table 4 (case 'wage') or Table 3 (case 'nowage'), in printed order."""
    add = ["lw", "lw2"] if case == "wage" else []
    cols = []
    if case == "wage":
        r = reg(o, "ch_lh", ["lw", "lw2"], weighted, se)
        r["pwage"] = testparm(r, ["lw", "lw2"])
        cols.append(r)
    for xs in SPECS:
        r = reg(o, "ch_lh", xs + add, weighted, se)
        if "trainmons" in xs:
            r["ptrain"] = testparm(r, ["trainmons", "trainmons2"])
        if add:
            r["pwage"] = testparm(r, ["lw", "lw2"])
        cols.append(r)
    return cols
