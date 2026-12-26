"""One command for the whole improvement of study 3300.

Usage: python3 code/run_all.py <inputs folder> [<output folder>]
The inputs folder holds three input files of the authors' package (analysis/input: census_cells_all, dot_tasks, ddtasks_alm_offshore) and, under targets/, the
authors' result files used only as targets (see inputs/SOURCES.tsv).
"""
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B  # noqa: E402

LABELS = {
    "Training time in months": "trainmons",
    "Training time squared": "trainmons2",
    r"$\mathbbm{1}\{\text{training}>12\}$": "trainintensive",
    "Complexity": "complexity",
    r"Complexity$\times\mathbbm{1}\{\text{training}>12\}$": "complex_trainintensive",
    "Routine index": "rti",
    "1985 hours share": "share_hours",
    "Log wage": "lw",
    "Log wage squared": "lw2",
    r"\emph{p}-value, training": "ptrain",
    r"\emph{p}-value, log wage": "pwage",
    r"\(R^2\)": "r2",
}


def parse_tex(path):
    """Cells of an esttab table: {(var, kind): [string per column]}; kind b, se or stat."""
    out = {}
    last = None
    for line in open(B.need(path), encoding="utf-8"):
        line = line.strip()
        if "&" not in line or line.startswith(r"\midrule") or "multicolumn" in line:
            continue
        cells = [c.strip() for c in line.rstrip("\\").split("&")]
        lab, vals = cells[0], cells[2:]  # cells[1] is the empty extra column
        if lab:
            var = LABELS[lab]
            kind = "stat" if var in ("ptrain", "pwage", "r2") else "b"
            out[(var, kind)] = vals
            last = var
        else:
            out[(last, "se")] = [v.strip("()") for v in vals]
    return out


def rounds_to(v, s):
    if s == "":
        return None
    s = s.replace("−", "-")
    d = len(s.split(".")[1]) if "." in s else 0
    t = f"{round(v, d):.{d}f}"
    if t == "-" + "0." + "0" * d:
        t = t[1:]
    return t == s


def value(col, var, kind):
    if kind == "b":
        return col["b"].get(var)
    if kind == "se":
        return col["se"].get(var)
    return col.get(var)


def compare_table(cols, tex):
    n_ok = n_all = 0
    fails = []
    for (var, kind), vals in tex.items():
        for j, s in enumerate(vals):
            if s == "":
                continue
            v = value(cols[j], var, kind)
            n_all += 1
            if v is not None and rounds_to(v, s):
                n_ok += 1
            else:
                fails.append(f"col {j+1} {var} {kind}: printed {s}, ours {v}")
    return n_ok, n_all, fails


def parse_log(path):
    """The authors' Stata log: list of regression blocks, each {var: (b, se)} plus R-squared and N."""
    blocks = []
    cur = None
    for line in open(B.need(path), encoding="latin-1"):
        if line.startswith("Linear regression"):
            cur = {}
            blocks.append(cur)
            m = re.search(r"Number of obs\s+=\s+([\d,]+)", line)
            cur["_n"] = int(m.group(1).replace(",", ""))
            continue
        if cur is None:
            continue
        m = re.search(r"R-squared\s+=\s+([\d.]+)", line)
        if m:
            cur["_r2"] = m.group(1)
        m = re.match(r"^\s*(\w+) \|\s+(-?[\d.]+(?:e[-+]\d+)?)\s+([\d.]+(?:e[-+]\d+)?)\s", line)
        if m and m.group(1) not in ("Source", "Robust"):
            cur.setdefault(m.group(1), (m.group(2), m.group(3)))
    return blocks


def within_print(v, s):
    """Our value agrees with a printed Stata number to its last printed digit."""
    if "e" in s:
        return abs(v - float(s)) <= abs(float(s)) * 5e-7
    d = len(s.split(".")[1]) if "." in s else 0
    return abs(v - float(s)) <= 0.5 * 10 ** (-d) + 1e-12


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 code/run_all.py <inputs folder> [<output folder>]")
    inp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
    os.makedirs(out, exist_ok=True)
    tg = os.path.join(inp, "targets")
    lines = []

    def chk(name, ok, a, b):
        lines.append(f"{'PASS' if ok else 'FAIL'}\t{name}\tours={a}\ttarget={b}")
        return ok

    o = B.build(inp)
    chk("N of occupations in 1980", len(o) == 258, len(o), 258)

    # 1. intermediate: the authors' regression file
    a = B.read_dta(os.path.join(tg, "census_cells_tasks_all.dta")).set_index("occ1990ddgg").sort_index()
    m = o.set_index("occ1990ddgg").sort_index()
    chk("same occupations as the authors' regression file", list(a.index) == list(m.index), len(m), len(a))
    for v in ["ch_lh", "lw", "lw2", "trainmons", "trainmons2", "complexity", "rti", "share_hours",
              "trainintensive", "complex_trainintensive", "share_hours_2008", "task_offshorability"]:
        dmax = float(np.nanmax(np.abs(m[v].astype(float).to_numpy() - a[v].astype(float).to_numpy())))
        chk(f"variable {v}, largest gap by occupation (< 0.000005)", dmax < 5e-6, f"{dmax:.2e}", "0")

    # 2. tables
    t4 = B.table(o, "wage")
    t3 = B.table(o, "nowage")
    c1, c5 = t4[0], t4[4]
    main = [("Table 4 col (1) log wage coefficient", c1["b"]["lw"], "-10.3"),
            ("Table 4 col (1) log wage s.e.", c1["se"]["lw"], "2.69"),
            ("Table 4 col (5) log wage coefficient", c5["b"]["lw"], "-3.72"),
            ("Table 4 col (5) log wage s.e.", c5["se"]["lw"], "3.40")]
    tex4 = parse_tex(os.path.join(tg, "reg_main_wage.tex"))
    # the printed strings of the main gate are read from the authors' table, not typed
    printed = {"c1b": tex4[("lw", "b")][0], "c1se": tex4[("lw", "se")][0],
               "c5b": tex4[("lw", "b")][4], "c5se": tex4[("lw", "se")][4]}
    for (name, v, _), s in zip(main, printed.values()):
        chk("MAIN " + name + " rounds to printed", rounds_to(v, s), f"{v:.6f}", s)
    for j, r in enumerate(t4 + t3):
        if r["n"] != 258:
            chk(f"N of regression {j}", False, r["n"], 258)
    chk("N = 258 in all 19 regressions of Tables 3 and 4", all(r["n"] == 258 for r in t4 + t3), 258, 258)

    k, n, f = compare_table(t4, tex4)
    chk("Table 4, every printed cell rounds to printed digits", k == n, f"{k} of {n}", n)
    lines.extend("   miss: " + x for x in f)
    tex3 = parse_tex(os.path.join(tg, "reg_main_nowage.tex"))
    k, n, f = compare_table(t3, tex3)
    chk("Table 3, every printed cell rounds to printed digits", k == n, f"{k} of {n}", n)
    lines.extend("   miss: " + x for x in f)

    # 3. the authors' log, full printed digits, Table 4 columns (1) and (5)
    blocks = B.need(os.path.join(tg, "launcher_trainautopol_analysis.log")) and parse_log(os.path.join(tg, "launcher_trainautopol_analysis.log"))
    for label, blk, col in [("col (1)", blocks[27], c1), ("col (5)", blocks[12], c5)]:
        for v in col["names"]:
            lv = "_cons" if v == "_cons" else v
            if lv not in blk:
                chk(f"log {label} {v} present", False, "", "missing")
                continue
            bs, ss = blk[lv]
            chk(f"log {label} {v} coefficient to the log's last digit", within_print(col["b"][v], bs), f"{col['b'][v]:.7g}", bs)
            chk(f"log {label} {v} s.e. to the log's last digit", within_print(col["se"][v], ss), f"{col['se'][v]:.7g}", ss)
        chk(f"log {label} R-squared", within_print(col["r2"], blk["_r2"]), f"{col['r2']:.4f}", blk["_r2"])

    # 4. tests that must fail
    def gate(cols):
        c1, c5 = cols[0], cols[4]
        return all(rounds_to(v, s) for v, s in zip(
            [c1["b"]["lw"], c1["se"]["lw"], c5["b"]["lw"], c5["se"]["lw"]], printed.values()))

    def show(cols):
        return f"{cols[0]['b']['lw']:.3f} ({cols[0]['se']['lw']:.3f}); {cols[4]['b']['lw']:.3f} ({cols[4]['se']['lw']:.3f})"

    for name, cols in [("unweighted OLS", B.table(o, "wage", weighted=False)),
                       ("classical standard errors", B.table(o, "wage", se="classical")),
                       ("HC0 standard errors", B.table(o, "wage", se="HC0")),
                       ("outcome = change in hours share", B.table(B.build(inp, "share_outcome"), "wage"))]:
        chk(f"MUST FAIL: {name} does not pass the main gate", not gate(cols), show(cols), "gate fails")
    p = B.build(inp, "plant_hours").set_index("occ1990ddgg").sort_index()
    dmax = float(np.max(np.abs(p["ch_lh"].astype(float) - a["ch_lh"].astype(float))))
    chk("MUST FAIL: planted error (one occupation's 1980 hours doubled) is caught by the intermediate check", dmax >= 5e-6, f"{dmax:.3f}", ">= 0.000005")

    # outputs
    rows = []
    for tab, cols in [("Table 4", t4), ("Table 3", t3)]:
        for j, c in enumerate(cols):
            for v in c["names"]:
                rows.append([tab, j + 1, v, c["b"][v], c["se"][v]])
            rows.append([tab, j + 1, "R2", c["r2"], ""])
            for pv in ("ptrain", "pwage"):
                if pv in c:
                    rows.append([tab, j + 1, pv, c[pv], ""])
    pd.DataFrame(rows, columns=["table", "column", "term", "value", "se"]).to_csv(os.path.join(out, "tables.tsv"), sep="\t", index=False, float_format="%.8g")
    with open(os.path.join(out, "checks.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, "main.txt"), "w") as fh:
        fh.write(f"Table 4 col (1) log wage: {c1['b']['lw']:.4f} ({c1['se']['lw']:.4f}); printed {printed['c1b']} ({printed['c1se']})\n")
        fh.write(f"Table 4 col (5) log wage: {c5['b']['lw']:.4f} ({c5['se']['lw']:.4f}); printed {printed['c5b']} ({printed['c5se']})\n")
    nfail = sum(1 for x in lines if x.startswith("FAIL"))
    print(open(os.path.join(out, "main.txt")).read() + f"checks: {sum(1 for x in lines if x.startswith('PASS'))} passed, {nfail} failed")


if __name__ == "__main__":
    main()
