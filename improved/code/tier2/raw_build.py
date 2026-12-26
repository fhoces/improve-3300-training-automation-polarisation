"""Tier 2 of the improvement of study 3300: the occupation cells of Table 4 built from the raw files in the authors' package.

Python translation of build/code of Feng and Graetz (2020): pull_us_census_work.do with the IPUMS do-files, clean_us_census.do,
program_uscensusworktime.do, program_uscensuswages.do, program_uscensuscells.do, xwalk_occ-occ1990dd.do, xwalk_occ1990dd-occ1990ddgg.do,
clean_dot.do, clean_dot_tasks.do and clean_ddtasks.do. Only what Table 4 uses is translated (see log/frozen.txt, section "Tier 2").
Every file is read from the package zip in memory; nothing of the authors is written to disk.

Stata behaviour that matters here: variables made by `gen` are float32 unless declared double; each step is computed in double from the
stored value; a missing value is larger than any number in a comparison; `wkswork1` in the 2008 file is an abbreviation of wkswork1_imp.
"""
import io
import re
import zipfile

import numpy as np
import pandas as pd

F32 = np.float32
STATA_BYTE_MAX = 100


class Zip:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.names = set(self.z.namelist())

    def need(self, name):
        if name not in self.names:
            raise SystemExit(f"STOP: {name} is not in the package zip")
        return name

    def text(self, name):
        return self.z.read(self.need(name)).decode("latin-1")

    def dta(self, name, columns=None):
        return pd.read_stata(io.BytesIO(self.z.read(self.need(name))), convert_categoricals=False, columns=columns)

    def stream(self, name):
        return self.z.open(self.need(name))


# ---------------------------------------------------------------- IPUMS extracts

def infix_spec(do_text):
    """Column positions from the IPUMS do-file: {name: (type, first, last)} (1-based, inclusive)."""
    spec = {}
    for m in re.finditer(r"^\s*(int|byte|long|float|double|str)\s+(\w+)\s+(\d+)-(\d+)", do_text, re.M):
        spec[m.group(2)] = (m.group(1), int(m.group(3)), int(m.group(4)))
    if not spec:
        raise SystemExit("STOP: no infix columns found in the IPUMS do-file")
    return spec


def read_fixed(zp, dat_name, spec, fields, chunk_records=400_000):
    """Read the needed numeric fields of a fixed-width extract, in chunks. Returns {field: int64 array}."""
    reclen = max(v[2] for v in spec.values())
    width = reclen + 1  # newline
    out = {f: [] for f in fields}
    n = 0
    with zp.stream(dat_name) as fh:
        while True:
            buf = fh.read(width * chunk_records)
            if not buf:
                break
            if len(buf) % width:
                raise SystemExit(f"STOP: {dat_name}: a chunk is not a whole number of {width}-byte records")
            blk = np.frombuffer(buf, dtype=np.uint8).reshape(-1, width)
            if not np.all(blk[:, -1] == 10):
                raise SystemExit(f"STOP: {dat_name}: records do not end with a newline at byte {width}")
            for f in fields:
                typ, a, b = spec[f]
                sub = blk[:, a - 1:b]
                if np.any((sub < 48) | (sub > 57)):
                    raise SystemExit(f"STOP: {dat_name}: field {f} holds a character that is not a digit")
                v = np.zeros(len(blk), dtype=np.int64)
                for j in range(sub.shape[1]):
                    v = v * 10 + (sub[:, j].astype(np.int64) - 48)
                out[f].append(v)
            n += len(blk)
    res = {f: np.concatenate(v) for f, v in out.items()}
    for f in fields:
        if spec[f][0] == "byte" and np.any(res[f] > STATA_BYTE_MAX):
            raise SystemExit(f"STOP: {dat_name}: byte field {f} holds values above 100 (Stata would make them missing)")
    res["_n"] = n
    return res


# ---------------------------------------------------------------- occupation crosswalks

def _cmp(x, op, c):
    """Stata comparison: a missing value (NaN) counts as larger than any number."""
    x = np.where(np.isnan(x), np.inf, x)
    return {"==": x == c, "!=": x != c, ">=": x >= c, "<=": x <= c, ">": x > c, "<": x < c}[op]


def xwalk_rules(do_text, year):
    """The `replace occ1990dd=N if <condition>` lines of the year block, in file order."""
    lines = do_text.splitlines()
    start = [i for i, l in enumerate(lines) if re.match(r"\s*if `year'==%d\s*\{" % year, l)]
    if len(start) != 1:
        raise SystemExit(f"STOP: year block {year} not found once in xwalk_occ-occ1990dd.do")
    if not any(re.match(r"\s*gen occ1990dd=occ1990 if occ1990<900\s*$", l) for l in lines):
        raise SystemExit("STOP: the base line `gen occ1990dd=occ1990 if occ1990<900` is not in xwalk_occ-occ1990dd.do")
    rules = []
    for l in lines[start[0] + 1:]:
        s = re.sub(r"/\*.*?\*/", "", l)
        s = re.sub(r"//.*", "", s).strip()
        if s == "}":
            break
        if s == "" or s.startswith("*"):
            continue
        m = re.match(r"^replace occ1990dd\s*=\s*(\d+)\s+if\s+(.+)$", s)
        if not m:
            raise SystemExit(f"STOP: unexpected line in the {year} block: {s}")
        cond = re.sub(r"\b(occ1990dd|occ1990|occ)\s*(==|!=|>=|<=|>|<)\s*(\d+)", r"_cmp(V['\1'],'\2',\3)", m.group(2))
        if not re.fullmatch(r"(?:_cmp\(V\['\w+'\],'[=!<>]{1,2}',\d+\)|[|&()\s])+", cond):
            raise SystemExit(f"STOP: condition not understood in the {year} block: {m.group(2)}")
        rules.append((int(m.group(1)), cond))
    return rules


def to_occ1990dd(occ, occ1990, rules):
    V = {"occ": occ.astype(float), "occ1990": occ1990.astype(float)}
    dd = np.where(occ1990 < 900, occ1990, np.nan).astype(float)
    for val, cond in rules:
        V["occ1990dd"] = dd
        mask = eval(cond, {"_cmp": _cmp, "V": V, "__builtins__": {}})
        dd = np.where(mask, float(val), dd)
    return dd


def to_ddgg(dd, grouping):
    g = grouping.drop_duplicates()
    if g["occ1990dd"].duplicated().any():
        raise SystemExit("STOP: the grouping file maps one occ1990dd to two groups")
    mp = dict(zip(g["occ1990dd"].astype(float), g["occ1990ddgg"].astype(float)))
    out = np.array([mp.get(x, np.nan) for x in np.unique(dd[~np.isnan(dd)])])
    lut = dict(zip(np.unique(dd[~np.isnan(dd)]), out))
    res = np.full(len(dd), np.nan)
    ok = ~np.isnan(dd)
    res[ok] = pd.Series(dd[ok]).map(lut).to_numpy()
    unused = len(set(mp) - set(lut))
    return res, unused


# ---------------------------------------------------------------- Stata weighted percentile

def wpctile(x, w, p):
    """Stata `summarize, detail` with weights: P = W*p/100; first i with cumulative weight >= P; the mean of x_i and x_(i+1) if equal."""
    o = np.argsort(x, kind="mergesort")
    x, w = x[o], w[o]
    cw = np.cumsum(w)
    P = cw[-1] * p / 100.0
    i = int(np.searchsorted(cw, P, side="left"))
    if cw[i] == P and i + 1 < len(x):
        return (x[i] + x[i + 1]) / 2
    return float(x[i])


# ---------------------------------------------------------------- census and ACS

YEAR = {
    1980: dict(dat="build/input/usa_00037.dat", do="build/code/usa_00037.do", topcode=75000, pce=42.118, weeks="wkswork1"),
    2008: dict(dat="build/input/usa_00039.dat", do="build/code/usa_00039.do", topcode=200000, pce=109.031, weeks="wkswork2"),
}
WKS2_MID = {1: 7, 2: 20, 3: 33, 4: 43.5, 5: 48.5, 6: 51}  # program_uscensusworktime.do


def census_persons(zp, year, grouping, xw_text, gates):
    """Person-level variables of one year, as clean_us_census.do makes them (only what the cells need)."""
    Y = YEAR[year]
    spec = infix_spec(zp.text(Y["do"]))
    fields = ["year", "gqtyped", "perwt", "age", "occ", "occ1990", "classwkrd", Y["weeks"], "uhrswork", "workedyr", "incwage"]
    r = read_fixed(zp, Y["dat"], spec, fields)
    G = lambda name, v: gates.append((year, name, v))  # noqa: E731
    G("records", r["_n"])
    if np.any(r["year"] != year):
        raise SystemExit(f"STOP: assert year=={year} fails")
    perwt = (r["perwt"].astype(F32).astype(float) / 100).astype(F32)
    uh = r["uhrswork"].astype(float)
    if year == 1980:
        wk = r["wkswork1"].astype(float)
    else:  # wkswork1_imp from the intervals; `wkswork1` later resolves to it
        wk = np.full(r["_n"], np.nan)
        for code, mid in WKS2_MID.items():
            wk[r["wkswork2"] == code] = mid
        wk = wk.astype(F32).astype(float)

    dd = to_occ1990dd(r["occ"], r["occ1990"], xwalk_rules(xw_text, year))
    ddgg, unused = to_ddgg(dd, grouping)
    G("persons without occ1990ddgg", int(np.isnan(ddgg).sum()))
    G("rows of the grouping file unused", unused)

    age, gq, cw = r["age"], r["gqtyped"], r["classwkrd"]
    work = (age >= 17) & (age <= 65) & (r["workedyr"] == 3) & (cw != 29) & ((gq < 100) | (gq >= 500))
    G("worksample", int(work.sum()))
    lswt = ((perwt.astype(float) * (uh / 35)) * (wk / 50)).astype(F32)
    G("missing lswt in worksample", int(np.isnan(lswt[work]).sum()))
    if np.isnan(lswt[work]).any():
        raise SystemExit("STOP: missing lswt in worksample; the imputation of program_uscensusworktime.do is not translated")

    earn = np.isin(cw, [0, 20, 21, 22, 23, 24, 25, 26, 27, 28]).astype(float)
    inc = r["incwage"].astype(float)
    zero = (uh == 0) | (wk == 0) | (inc == 0)
    G("earnsample set to 0", int(((earn != 0) & zero).sum()))
    earn[zero] = 0
    G("incwage 999999 set to missing", int((inc == 999999).sum()))
    inc[inc == 999999] = np.nan
    maxwg = 1.5 * Y["topcode"] / (35 * 50)
    den = uh * wk
    with np.errstate(divide="ignore", invalid="ignore"):
        hr = np.where((den == 0) | np.isnan(den) | np.isnan(inc), np.nan, inc / den)
    hr = hr.astype(F32).astype(float)
    G("hrwage missing when generated", int(np.isnan(hr).sum()))
    cap = ~np.isnan(hr) & (hr > maxwg)
    # Stata's "real changes made" leaves out values that already equal the new value (float32 of maxwg)
    G("hrwage capped", int((cap & (hr != float(F32(maxwg)))).sum()))
    hr[cap] = float(F32(maxwg))
    tomiss = (earn == 0) & ~np.isnan(hr)
    G("hrwage set missing (earnsample 0)", int(tomiss.sum()))
    hr[earn == 0] = np.nan
    s = work & ~np.isnan(hr)
    G("hrwage in worksample, N", int(s.sum()))
    G("hrwage in worksample, sum of weights", float(perwt[s].astype(float).sum()))
    minwg = wpctile(hr[s], perwt[s].astype(float), 1)
    G("hrwage 1st percentile", minwg)
    hr_nofloor = hr.copy()
    low = ~np.isnan(hr) & (hr < minwg)
    G("floor replacements", int(low.sum()))
    hr[low] = float(F32(minwg))

    def logwage(h):
        wkw = (h * uh).astype(F32).astype(float)
        real = (wkw * 100 / Y["pce"]).astype(F32).astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.log(real).astype(F32)

    keep = ~np.isnan(ddgg)
    P = pd.DataFrame({
        "occ1990ddgg": ddgg[keep].astype(np.int16),
        "perwt": perwt[keep],
        "work": work[keep],
        "earn": earn[keep],
        "hours": (wk * uh).astype(F32)[keep],
        "lswt": lswt[keep],
        "lw": logwage(hr)[keep],
        "lw_nofloor": logwage(hr_nofloor)[keep],
    })
    G("persons with occ1990ddgg", len(P))
    return P


def census_cells(P, year, variant=None):
    """program_uscensuscells.do for the full sample: hours, share_hours, log_real_wkwage by occupation."""
    k = "occ1990ddgg"
    sel = np.ones(len(P), bool) if variant == "hours_all" else P["work"].to_numpy()
    h = P.loc[sel].assign(_h=P["perwt"].astype(float) * P["hours"].astype(float)).groupby(k)["_h"].sum()
    c = pd.DataFrame({"hours": h})
    c["share_hours"] = (c["hours"] / c["hours"].sum() * 100).astype(F32)
    e = P[P["earn"] != 0]
    w = np.trunc(1000 * e["lswt"].astype(float))
    x = (e["lw_nofloor"] if variant == "no_floor" else e["lw"]).astype(float)
    ok = ~np.isnan(w) & ~np.isnan(x) & (w > 0)
    g = pd.DataFrame({k: e[k][ok], "wx": (w * x)[ok], "w": w[ok]}).groupby(k).sum()
    lw = (g["wx"] / g["w"]).astype(F32).rename("log_real_wkwage")
    if set(lw.index) != set(c.index):
        raise SystemExit(f"STOP: checkmerge fails in {year}: the two collapses give different occupations")
    c = c.join(lw).reset_index()
    c["year"] = F32(year)
    return c[[k, "year", "log_real_wkwage", "hours", "share_hours"]]


# ---------------------------------------------------------------- DOT

TEMPER = [("D", 1, "temper_dcp"), ("F", 1, "temper_fif"), ("I", 1, "temper_influ"), ("J", 1, "temper_sjc"), ("M", -1, "temper_mvc"),
          ("P", 1, "temper_depl"), ("R", -1, "temper_repcon"), ("S", 0, "temper_pus"), ("T", -1, "temper_sts"), ("V", 0, "temper_varch")]


def dot_cells(zp, grouping, gates, variant=None):
    """clean_dot.do and clean_dot_tasks.do (rows all==1): trainmons and complexity by occ1990ddgg."""
    cols = ["V029", "V077", "V018"] + [f"V{i:03d}" for i in range(97, 102)]
    d = zp.dta("build/input/07845-0001-Data.dta", columns=cols)
    G = lambda name, v: gates.append(("DOT", name, v))  # noqa: E731
    G("records", len(d))
    wt = np.trunc(d["V029"].astype(F32).astype(float) * 100)
    svp = d["V077"].astype(float).to_numpy()
    G("svp missing", int(np.isnan(svp).sum()))
    sv = np.where(np.isnan(svp), np.inf, svp)  # Stata: missing >= 8
    zone = np.select([sv < 4, (sv >= 4) & (sv < 6), (sv >= 6) & (sv < 7), (sv >= 7) & (sv < 8), sv >= 8], [1, 2, 3, 4, 5], 0)
    if variant == "svp_missing":
        zone = np.where(np.isnan(svp), 0, zone)
    for z in range(1, 6):
        G(f"job zone {z}", int((zone == z).sum()))
    train = np.select([zone == 1, zone == 2, zone == 3, zone == 4, zone == 5], [1.5, 7.5, 18, 36, 90], np.nan).astype(F32)
    temps = d[[f"V{i:03d}" for i in range(97, 102)]].astype(str)
    comp = np.zeros(len(d))
    for letter, add, _name in TEMPER:
        has = (temps == letter).any(axis=1).to_numpy()
        G(f"complexity changed, letter {letter}", int((has & (add != 0)).sum()))
        comp = comp + np.where(has, add, 0)
    comp = comp.astype(F32)
    xw = zp.dta("build/input/occ1970_occ1990dd.dta")
    if xw["occ"].duplicated().any():
        raise SystemExit("STOP: occ1970_occ1990dd is not unique by occ")
    mp = dict(zip(xw["occ"].astype(int), xw["occ1990dd"].astype(float)))
    occ70 = d["V018"].astype(int).to_numpy()
    dd = np.array([mp.get(o, np.nan) for o in occ70])
    G("records without a 1970 crosswalk match", int(np.isnan(dd).sum()))
    if np.isnan(dd).any():
        raise SystemExit("STOP: assert _merge!=1 fails (a DOT record has no 1970 crosswalk match)")
    dd = np.where(occ70 == 823, 479.0, dd)
    ddgg, _ = to_ddgg(dd, grouping)
    G("records without occ1990ddgg", int(np.isnan(ddgg).sum()))
    k = "occ1990ddgg"
    T = pd.DataFrame({k: ddgg, "wt": wt, "trainmons": train.astype(float), "complexity": comp.astype(float)})
    T = T[~np.isnan(T[k]) & (T["wt"] > 0)]
    g = T.groupby(k)["wt"].sum().to_frame()
    for v in ["trainmons", "complexity"]:  # collapse (mean) [aw=wt]: missing values left out, variable by variable
        t = T[~np.isnan(T[v])]
        sw = t.assign(_wx=t["wt"] * t[v]).groupby(k)[["_wx", "wt"]].sum()
        g[v] = (sw["_wx"] / sw["wt"]).reindex(g.index)
    out = pd.DataFrame({k: g.index.astype(np.int16), "year": F32(1980), "all": F32(1), "wt": g["wt"].to_numpy(),
                        "trainmons": g["trainmons"].astype(F32).to_numpy(),
                        "complexity": g["complexity"].astype(F32).to_numpy()})
    return out


def ddtasks(zp):
    """clean_ddtasks.do: the Autor and Dorn task scores (taken as published), mean by occ1990ddgg."""
    a = zp.dta("build/input/occ1990dd_task_alm.dta")
    o = zp.dta("build/input/occ1990dd_task_offshore.dta")
    a["occ1990dd"] = a["occ1990dd"].astype(float)
    o["occ1990dd"] = o["occ1990dd"].astype(float)
    m = a.merge(o, on="occ1990dd", how="outer", indicator=True)
    if (m["_merge"] != "both").any():
        raise SystemExit("STOP: assert _merge==3 fails in clean_ddtasks.do")
    g = zp.dta("build/input/occ1990dd-occ1990ddgg.dta")
    m = m.drop(columns="_merge").merge(g.assign(occ1990dd=g["occ1990dd"].astype(float)), on="occ1990dd", how="left")
    tv = ["task_abstract", "task_routine", "task_manual", "task_offshorability"]
    c = m.groupby("occ1990ddgg")[tv].apply(lambda x: x.astype(float).mean()).astype(F32).reset_index()
    c["occ1990ddgg"] = c["occ1990ddgg"].astype(np.int16)
    c["year"] = F32(1980)
    return c
