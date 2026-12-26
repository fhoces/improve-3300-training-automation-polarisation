"""Tier 2 of the improvement of study 3300: Table 4 from occupation cells built from the raw files of the authors' package.

Usage: python3 code/tier2/run_tier2.py <package zip> [<output folder>]
The zip is ueaa044_Replication_Package.zip (sha256 in inputs/SOURCES.tsv). Everything is read from it in memory.
Writes <output>/tier2/ (checks, gates, regression results) and <output>/private/ (our occupation cells and the comparison by occupation:
tables made from IPUMS microdata, kept out of any public repository).
"""
import os
import re
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import raw_build as RB  # noqa: E402
import build as B  # noqa: E402
import run_all as R1  # noqa: E402

K = "occ1990ddgg"


# ---------------------------------------------------------------- targets read from the authors' build log

def num(s):
    return float(s.replace(",", ""))


def log_gates(text):
    """Counts printed in launcher_trainautopol_build.log, by year (1980 first, then 2008) and for the DOT."""
    L = text.splitlines()
    t = {}
    # records: "(N real changes made)" after `replace perwt = perwt / 100`
    i80 = [i for i, l in enumerate(L) if l.startswith(". replace perwt")]
    for y, i in zip((1980, 2008), i80):
        t[(y, "records")] = num(re.search(r"\(([\d,]+) real changes", L[i + 1]).group(1))
    # the hrwage percentile tables and the messages just before and after them
    hw = [i for i, l in enumerate(L) if l.strip() == "hrwage" and "Percentiles" in L[i + 2]]
    for y, i in zip((1980, 2008), hw):
        msgs = [l for l in L[i - 12:i] if l.startswith("(") or re.match(r"^\d+\.\d+$", l.strip())]
        msgs = msgs[-6:]
        t[(y, "earnsample set to 0")] = num(re.search(r"\(([\d,]+)", msgs[0]).group(1))
        t[(y, "incwage 999999 set to missing")] = num(re.search(r"\(([\d,]+)", msgs[1]).group(1))
        t[(y, "hrwage missing when generated")] = num(re.search(r"\(([\d,]+)", msgs[3]).group(1))
        t[(y, "hrwage capped")] = num(re.search(r"\(([\d,]+)", msgs[4]).group(1))
        t[(y, "hrwage set missing (earnsample 0)")] = num(re.search(r"\(([\d,]+)", msgs[5]).group(1))
        blk = L[i:i + 16]
        t[(y, "hrwage in worksample, N")] = num(re.search(r"Obs\s+([\d,]+)", " ".join(blk)).group(1))
        t[(y, "hrwage in worksample, sum of weights")] = num(re.search(r"Sum of Wgt\.\s+([\d,]+)", " ".join(blk)).group(1))
        j = i + 3
        while not re.match(r"^\s*\.?\d*\.\d+\s*$", L[j]):
            j += 1
        t[(y, "hrwage 1st percentile")] = L[j].strip()
        t[(y, "floor replacements")] = num(re.search(r"\(([\d,]+) real changes", L[j + 1]).group(1))
    # worksample: the `sum lswt if worksample` line
    ls = [l for l in L if re.match(r"^\s+lswt \|\s+[\d,]+", l)]
    for y, l in zip((1980, 2008), ls):
        t[(y, "worksample")] = num(l.split("|")[1].split()[0])
    # persons without occ1990ddgg: the census merges with the grouping file (master only)
    mm = [i for i, l in enumerate(L) if l.startswith(". merge m:1 occ1990dd using") and "occ1990ddgg" in l]
    census_m = []
    for i in mm[:3]:  # census 1980, census 2008, DOT (the later ones are other files)
        blk = "\n".join(L[i:i + 10])
        mo = re.search(r"from master\s+([\d,]+)", blk)
        mu = re.search(r"from using\s+([\d,]+)", blk)
        census_m.append((num(mo.group(1)), num(mu.group(1))))
    # order in the log: census 1980, census 2008, DOT
    t[(1980, "persons without occ1990ddgg")], t[(1980, "rows of the grouping file unused")] = census_m[0]
    t[(2008, "persons without occ1990ddgg")], t[(2008, "rows of the grouping file unused")] = census_m[1]
    t[("DOT", "records without occ1990ddgg")] = census_m[2][0]
    # DOT
    for i, l in enumerate(L):
        m = re.match(r"^\.\s+temperaments\s+(\w)\s", l)
        if m:
            t[("DOT", f"complexity changed, letter {m.group(1)}")] = num(re.search(r"\(([\d,]+) real changes", L[i + 1]).group(1))
        m = re.match(r"^\.\s+replace trainmons = [\d.]+ if jobzone==(\d)", l)
        if m and ("DOT", f"job zone {m.group(1)}") not in t:  # first occurrence: clean_dot.do
            t[("DOT", f"job zone {m.group(1)}")] = num(re.search(r"\(([\d,]+) real changes", L[i + 1]).group(1))
    md = [i for i, l in enumerate(L) if l.startswith(".         merge m:1 occ using") or re.match(r"^\.\s+merge m:1 occ using", l)]
    blk = "\n".join(L[md[0]:md[0] + 10])
    t[("DOT", "records")] = num(re.search(r"matched\s+([\d,]+)\s+\(_merge==3\)", blk).group(1))
    t[("DOT", "records without a 1970 crosswalk match")] = num(re.search(r"from master\s+([\d,]+)", blk).group(1))
    return t


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 code/tier2/run_tier2.py <package zip> [<output folder>]")
    zpath = sys.argv[1]
    if not os.path.exists(zpath):
        raise SystemExit(f"STOP: package zip missing: {zpath}")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(HERE)), "out")
    o2, priv = os.path.join(out, "tier2"), os.path.join(out, "private")
    cdir = os.path.join(priv, "cells")
    for d in (o2, priv, cdir):
        os.makedirs(d, exist_ok=True)
    zp = RB.Zip(zpath)
    grouping = zp.dta("build/input/occ1990dd-occ1990ddgg.dta")
    xw = zp.text("build/code/xwalk_occ-occ1990dd.do")
    gates = []

    cells, variants = [], {"hours_all": [], "no_floor": []}
    for year in (1980, 2008):
        P = RB.census_persons(zp, year, grouping, xw, gates)
        cells.append(RB.census_cells(P, year))
        for v in variants:
            variants[v].append(RB.census_cells(P, year, v))
        del P
        print(f"census {year} done", flush=True)
    cells = pd.concat(cells, ignore_index=True)
    dot = RB.dot_cells(zp, grouping, gates)
    dot_v = RB.dot_cells(zp, grouping, [], variant="svp_missing")
    dd = RB.ddtasks(zp)
    cells.to_stata(os.path.join(cdir, "census_cells_all.dta"), write_index=False, version=118)
    dot.to_stata(os.path.join(cdir, "dot_tasks.dta"), write_index=False, version=118)
    dd.to_stata(os.path.join(cdir, "ddtasks_alm_offshore.dta"), write_index=False, version=118)

    lines = []

    def chk(name, ok, a, b):
        lines.append(f"{'PASS' if ok else 'FAIL'}\t{name}\tours={a}\ttarget={b}")
        return ok

    # 1. intermediate targets: the counts of the authors' build log
    tg = log_gates(zp.text("build/code/launcher_trainautopol_build.log"))
    grow = []
    for (grp, name, v) in gates:
        target = tg.get((grp, name))
        if target is None:
            ok = None
        elif isinstance(target, str):
            ok = R1.within_print(float(v), target)
        else:
            ok = abs(float(v) - target) < 0.5
        grow.append([grp, name, v, target if target is not None else "", "" if ok is None else ("PASS" if ok else "FAIL")])
        if ok is not None:
            chk(f"build log gate, {grp}: {name}", ok, v, target)
    pd.DataFrame(grow, columns=["part", "gate", "ours", "authors_log", "result"]).to_csv(os.path.join(o2, "gates.tsv"), sep="\t", index=False)
    missing = [k for k in tg if not any((g[0], g[1]) == k for g in gates)]
    chk("every gate read from the build log was computed", not missing, len(tg) - len(missing), len(tg))

    # 2. our cells against the authors' cells (analysis/input)
    A = zp.dta("analysis/input/census_cells_all.dta").set_index([K, "year"]).sort_index()
    M = cells.set_index([K, "year"]).sort_index()
    chk("same occupation-year cells as census_cells_all", list(A.index) == list(M.index), len(M), len(A))
    J = M.join(A[["hours", "share_hours", "log_real_wkwage"]], rsuffix="_authors", how="outer")
    comp = []
    for v, tol, rel in [("hours", 1e-9, True), ("share_hours", 5e-6, False), ("log_real_wkwage", 5e-6, False)]:
        a, b = J[v].astype(float), J[v + "_authors"].astype(float)
        gap = (a - b).abs() / b.abs() if rel else (a - b).abs()
        nok = int((gap < tol).sum())
        chk(f"cells: {v}, occupation-years that agree ({'relative gap < 1e-9' if rel else 'gap < 0.000005'})", nok == len(J), nok, len(J))
        lines.append(f"   largest gap {v}: {float(gap.max()):.3g}")
        comp.append(gap.rename(v + "_gap"))
    pd.concat([J] + comp, axis=1).to_csv(os.path.join(priv, "cell_compare_census.tsv"), sep="\t", float_format="%.9g")

    Dt = zp.dta("analysis/input/dot_tasks.dta")
    Dt = Dt[Dt["all"] == 1].set_index(K).sort_index()
    D = dot.set_index(K).sort_index()
    chk("same occupations as dot_tasks (all==1)", list(Dt.index) == list(D.index), len(D), len(Dt))
    JD = D.join(Dt[["wt", "trainmons", "complexity"]], rsuffix="_authors", how="outer")
    for v in ["trainmons", "complexity"]:
        gap = (JD[v].astype(float) - JD[v + "_authors"].astype(float)).abs()
        nok = int((gap < 5e-6).sum())
        chk(f"cells: DOT {v}, occupations that agree (gap < 0.000005)", nok == len(JD), nok, len(JD))
        lines.append(f"   largest gap {v}: {float(gap.max()):.3g}")
    gap = (JD["wt"] - JD["wt_authors"]).abs()
    chk("cells: DOT cell size (sum of weights) equal", float(gap.max()) == 0, f"{float(gap.max()):.3g}", 0)
    JD.to_csv(os.path.join(priv, "cell_compare_dot.tsv"), sep="\t", float_format="%.9g")
    Ad = zp.dta("analysis/input/ddtasks_alm_offshore.dta").set_index(K).sort_index()
    Dd = dd.set_index(K).sort_index()
    chk("same occupations as ddtasks_alm_offshore", list(Ad.index) == list(Dd.index), len(Dd), len(Ad))
    for v in ["task_abstract", "task_routine", "task_manual", "task_offshorability"]:
        gap = float((Dd[v].astype(float) - Ad[v].astype(float)).abs().max())
        chk(f"cells: {v} (published scores, mean by group), largest gap < 0.000005", gap < 5e-6, f"{gap:.3g}", "0")

    # 3. Table 4 (and 3) with the tier 1 step on our cells
    o = B.build(cdir)
    chk("N of occupations in 1980", len(o) == 258, len(o), 258)
    t4, t3 = B.table(o, "wage"), B.table(o, "nowage")
    c1, c5 = t4[0], t4[4]
    with tempfile.TemporaryDirectory(dir=o2) as td:
        for n in ["analysis/output/reg_main_wage.tex", "analysis/output/reg_main_nowage.tex", "analysis/code/launcher_trainautopol_analysis.log"]:
            open(os.path.join(td, os.path.basename(n)), "wb").write(zp.z.read(zp.need(n)))
        tex4 = R1.parse_tex(os.path.join(td, "reg_main_wage.tex"))
        tex3 = R1.parse_tex(os.path.join(td, "reg_main_nowage.tex"))
        blocks = R1.parse_log(os.path.join(td, "launcher_trainautopol_analysis.log"))
    printed = [tex4[("lw", "b")][0], tex4[("lw", "se")][0], tex4[("lw", "b")][4], tex4[("lw", "se")][4]]
    ours = [c1["b"]["lw"], c1["se"]["lw"], c5["b"]["lw"], c5["se"]["lw"]]
    names = ["col (1) log wage coefficient", "col (1) log wage s.e.", "col (5) log wage coefficient", "col (5) log wage s.e."]
    for nm, v, s in zip(names, ours, printed):
        chk(f"MAIN Table 4 {nm} rounds to printed", R1.rounds_to(v, s), f"{v:.6f}", s)
    chk("N = 258 in all 19 regressions of Tables 3 and 4", all(r["n"] == 258 for r in t4 + t3), 258, 258)
    for tab, cols, tex in [("Table 4", t4, tex4), ("Table 3", t3, tex3)]:
        k, n, f = R1.compare_table(cols, tex)
        chk(f"{tab}, every printed cell rounds to printed digits", k == n, f"{k} of {n}", n)
        lines.extend("   miss: " + x for x in f)
    for label, blk, col in [("col (1)", blocks[27], c1), ("col (5)", blocks[12], c5)]:
        for v in col["names"]:
            bs, ss = blk[v]
            chk(f"authors' analysis log {label} {v} coefficient to its last digit", R1.within_print(col["b"][v], bs), f"{col['b'][v]:.7g}", bs)
            chk(f"authors' analysis log {label} {v} s.e. to its last digit", R1.within_print(col["se"][v], ss), f"{col['se'][v]:.7g}", ss)

    # 4. tests that must fail
    def hours_ok(cc):
        m = pd.concat(cc, ignore_index=True).set_index([K, "year"]).sort_index()
        g = ((m["hours"] - A["hours"]).abs() / A["hours"]).max()
        return float(g) < 1e-9, float(g)

    ok, g = hours_ok(variants["hours_all"])
    chk("MUST FAIL: hours over everyone with an occupation (no worksample) fails the hours cell check", not ok, f"{g:.3g}", ">= 1e-9")
    m = pd.concat(variants["no_floor"], ignore_index=True).set_index([K, "year"]).sort_index()
    g = float((m["log_real_wkwage"].astype(float) - A["log_real_wkwage"].astype(float)).abs().max())
    chk("MUST FAIL: no floor at the 1st percentile fails the log wage cell check", g >= 5e-6, f"{g:.3g}", ">= 0.000005")
    g = float((dot_v.set_index(K).sort_index()["trainmons"].astype(float) - Dt["trainmons"].astype(float)).abs().max())
    chk("MUST FAIL: a missing svp left missing (not zone 5) fails the trainmons cell check", g >= 5e-6, f"{g:.3g}", ">= 0.000005")
    pl = cells.copy()
    i = pl.index[pl["year"] == 1980][0]
    pl.loc[i, "hours"] *= 2
    ok, g = hours_ok([pl])
    chk("MUST FAIL: planted error (one occupation's 1980 hours doubled) fails the hours cell check", not ok, f"{g:.3g}", ">= 1e-9")
    tu = B.table(o, "wage", weighted=False)
    gate_u = all(R1.rounds_to(v, s) for v, s in zip([tu[0]["b"]["lw"], tu[0]["se"]["lw"], tu[4]["b"]["lw"], tu[4]["se"]["lw"]], printed))
    chk("MUST FAIL: unweighted regression on our cells fails the main gate", not gate_u,
        f"{tu[0]['b']['lw']:.3f} ({tu[0]['se']['lw']:.3f}); {tu[4]['b']['lw']:.3f} ({tu[4]['se']['lw']:.3f})", "gate fails")

    # outputs (regression results only; no cell table)
    rows = []
    for tab, cols in [("Table 4", t4), ("Table 3", t3)]:
        for j, c in enumerate(cols):
            for v in c["names"]:
                rows.append([tab, j + 1, v, c["b"][v], c["se"][v]])
            rows.append([tab, j + 1, "R2", c["r2"], ""])
    pd.DataFrame(rows, columns=["table", "column", "term", "value", "se"]).to_csv(os.path.join(o2, "tables.tsv"), sep="\t", index=False, float_format="%.8g")
    with open(os.path.join(o2, "checks.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(o2, "main.txt"), "w") as fh:
        fh.write(f"Tier 2 (cells built from the raw files). Table 4 col (1) log wage: {ours[0]:.4f} ({ours[1]:.4f}); printed {printed[0]} ({printed[1]})\n")
        fh.write(f"Tier 2 (cells built from the raw files). Table 4 col (5) log wage: {ours[2]:.4f} ({ours[3]:.4f}); printed {printed[2]} ({printed[3]})\n")
    npass = sum(1 for x in lines if x.startswith("PASS"))
    nfail = sum(1 for x in lines if x.startswith("FAIL"))
    print(open(os.path.join(o2, "main.txt")).read() + f"checks: {npass} passed, {nfail} failed")


if __name__ == "__main__":
    main()
