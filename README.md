# Improvement of "Training Requirements, Automation, and Job Polarisation" (Feng and Graetz)

The Economic Journal 130(631), October 2020, pp. 2249-2271, https://doi.org/10.1093/ej/ueaa044.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written by the census
project from the authors' Stata files, for the occupation file and the regressions behind Tables 3 and 4 of the paper, with checks against the
authors' own results. Everything is in `improved/`. It holds none of the authors' materials and no input data.

## Where to get the original materials

- **The paper and the replication package**: the article page, https://academic.oup.com/ej/article/130/631/2249/5831197, under supplementary
  data (`ueaa044_Replication_Package.zip`, about 920 MB, free to download).
- **Input files** (inside the package, folder `analysis/input`): `census_cells_all.dta`, `dot_tasks.dta`, `ddtasks_alm_offshore.dta`.
- **Target files** (inside the package, used only for the checks): `analysis/temp/census_cells_tasks_all.dta`,
  `analysis/output/reg_main_wage.tex`, `analysis/output/reg_main_nowage.tex` and `analysis/code/launcher_trainautopol_analysis.log`.
- The sha256 of each file is in `improved/inputs/SOURCES.tsv`.

## Running

Python 3 with numpy, pandas and scipy. From `improved/`, with the three input files in `inputs/` and the four target files in `inputs/targets/`:

    python3 code/run_all.py inputs     # builds the occupation file, runs Tables 3 and 4, writes out/ and prints the checks

It prints the two log wage coefficients of Table 4 and "checks: 46 passed, 0 failed".
