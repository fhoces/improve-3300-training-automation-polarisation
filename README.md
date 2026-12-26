# Improvement of "Training Requirements, Automation, and Job Polarisation" (Feng and Graetz)

The Economic Journal 130(631), October 2020, pp. 2249-2271, https://doi.org/10.1093/ej/ueaa044.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written by the census
project from the authors' Stata files, for the occupation file and the regressions behind Tables 3 and 4 of the paper, with checks against the
authors' own results. Everything is in `improved/`. It holds none of the authors' materials and no input data.

It has two tiers. The first runs the regressions on the occupation file that the authors prepared. The second builds that file again from the
raw records in the authors' package: hours and wages of 258 occupations in 1980 and 2008 from the IPUMS extracts of the 1980 census and the
2008 American Community Survey, and training time and complexity from the Dictionary of Occupational Titles file of ICPSR study 7845. Both
tiers give the printed log wage coefficients of Table 4, columns (1) and (5).

## Where to get the original materials

- **The paper and the replication package**: the article page, https://academic.oup.com/ej/article/130/631/2249/5831197, under supplementary
  data (`ueaa044_Replication_Package.zip`, about 920 MB, free to download).
- **Input files** (inside the package, folder `analysis/input`): `census_cells_all.dta`, `dot_tasks.dta`, `ddtasks_alm_offshore.dta`.
- **Target files** (inside the package, used only for the checks): `analysis/temp/census_cells_tasks_all.dta`,
  `analysis/output/reg_main_wage.tex`, `analysis/output/reg_main_nowage.tex` and `analysis/code/launcher_trainautopol_analysis.log`.
- **Raw files for the second tier** (inside the same package, read from the zip in memory, nothing to extract): `build/input/usa_00037.dat`
  and `build/input/usa_00039.dat` (IPUMS USA extracts, 1980 census and 2008 ACS, with their layouts in `build/code/usa_00037.do` and
  `usa_00039.do`), `build/input/07845-0001-Data.dta` (ICPSR 7845), the crosswalks in `build/input/` and `build/code/xwalk_occ-occ1990dd.do`,
  and the authors' build log `build/code/launcher_trainautopol_build.log`, used only for the checks. The IPUMS extracts are under the IPUMS
  terms of use, so the cells made from them are not in this repository.
- The sha256 of each file is in `improved/inputs/SOURCES.tsv`.

## Running

Python 3 with numpy, pandas and scipy. From `improved/`, with the three input files in `inputs/` and the four target files in `inputs/targets/`:

    python3 code/run_all.py inputs     # builds the occupation file, runs Tables 3 and 4, writes out/ and prints the checks

It prints the two log wage coefficients of Table 4 and "checks: 46 passed, 0 failed".

Second tier, also from `improved/` (Python 3 with numpy and pandas; about 30 seconds and 2.8 GB of memory):

    python3 code/tier2/run_tier2.py <path to ueaa044_Replication_Package.zip>

It builds the cells from the raw files, checks 44 counts of the authors' build log and every cell against the authors' occupation files, runs
Tables 3 and 4 on the new cells, writes `out/tier2/` and prints "checks: 89 passed, 0 failed". The cells go to `out/private/`, which git ignores.
