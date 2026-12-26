# Improvement report: training requirements, complexity and job polarisation, in Python

| | |
|---|---|
| Study | Training Requirements, Automation, and Job Polarisation |
| Authors | Andy Feng and Georg Graetz, 2020 |
| Version used | The Economic Journal 130(631), October 2020, pp. 2249-2271, https://doi.org/10.1093/ej/ueaa044, with its online appendix and the replication package posted on the journal page (ueaa044_Replication_Package.zip, README dated 6 February 2020) |
| Census score before | 4 of 7: the authors' code and data are public on the page of the journal, and every script is written for Stata, which is paid software |
| Census score after | 6 of 7: the main result about automation runs again with free software from the authors' occupation file; marks "our translation; the authors' prepared data" |
| Date | 26 December 2026 |
| Done by | Claude Opus 5.5 (claude-opus-5-5), under the census project's improvement protocol |
| Cost | 3.46 dollars at API list prices: 1.90 for the searches, the code and its checks and 1.56 for the second check and this repository |

## 1. Summary

The authors published their data and Stata code, but the code runs only with a Stata licence. This improvement translates the steps behind Table 4 of the paper into Python and runs them on the occupation file in the authors' package. The main result, that the link between an occupation's 1980 wage and its growth in hours worked from 1980 to 2008 falls from -10.3 (standard error 2.69) to -3.72 (3.40) once training time and task complexity are taken into account, comes out as -10.3299 (2.6927) and -3.7169 (3.3994), the same digits as the authors' log. The score is 6, not 7, because the chain starts from occupation averages that the authors made from the census records.

## 2. What the authors published

- The journal page (https://academic.oup.com/ej/article/130/631/2249/5831197) holds the online appendix and a replication package of about 920 MB. The package has a README, the build code (census, Dictionary of Occupational Titles, O*NET and crosswalks), the raw census extracts and the Dictionary file, the analysis code, the prepared occupation files, the regression file, a full log of the analysis run (6 February 2020) and the output tables.
- The build part is complete: a launcher with its log of 6 February 2020, the programs it calls, the raw census extracts (1980 census and 2008 American Community Survey, from IPUMS), the Dictionary of Occupational Titles file, O*NET job zones, and the task scores and crosswalks of Autor and Dorn (2013).
- Searched again on 26 December 2026 for newer materials: GitHub repositories (two searches) and DataCite. Nothing new was found.

## 3. What was improved

- `code/build.py` rebuilds the authors' regression file from three prepared input files (occupation cells for 1980 and 2008, Dictionary task measures, routine task scores). The fourth input file of the analysis, the O*NET training of 2008, enters only the training-change table and is not read. It follows the authors' preparation step: change in log hours, 1980 log wage and its square, training months and their square, complexity and the routine index standardized with hours weights. Every new variable is kept in single precision, as Stata does.
- The same file runs the 19 regressions of Tables 3 and 4: weighted least squares with 1980 hours shares as weights, robust standard errors of the Stata type, and the joint tests of the training terms and the wage terms.
- `code/run_all.py` runs everything with one command and writes `out/checks.txt`, `out/tables.tsv` (every coefficient, standard error, R2 and p-value of both tables) and `out/main.txt`.

## 4. How it was checked

All checks run with the one command; 46 of 46 pass.
- Regression file: for each of 12 variables (outcome, wages, training, complexity, routine index, weights and others) the gap with the authors' own file is zero for all 258 occupations.
- Main result: Table 4, column (1), log wage -10.3299 (2.6927) against -10.3 (2.69); column (5), -3.7169 (3.3994) against -3.72 (3.40). Every coefficient, standard error and R2 of these two columns agrees with the authors' log to its last printed digit (7 significant digits).
- Whole tables: all 119 printed cells of Table 4 and all 68 of Table 3 round to the printed digits. N is 258 in every regression.
- Tests that must fail, and do: unweighted least squares (-8.635 in column 1), classical standard errors (3.232), standard errors without the small-sample factor (2.677), and an outcome built from hours shares in place of log hours. An error planted in one occupation's hours is caught by the check against the authors' file.
- The run from a clean copy gives the same output files, byte for byte.

## 5. What it does not do

- It does not rebuild the occupation cells from the census records, nor the task measures from the Dictionary of Occupational Titles. The package has the raw files and the authors' code for those steps, so a later improvement could take the result to level 7.
- It covers Tables 3 and 4 only: not the predicted polarisation figures, the smoothing, the subsamples, the training-change table or the simulation.
- The row label "1985 hours share" in Table 4 refers, in the code, to the 1980 share of hours.

## 6. Choices the paper does not state

The paper's notes give the weights and robust standard errors. The rest comes from the authors' code: the exact form of the robust errors (Stata's, with the factor n/(n-k)), the standardization with analytic weights, the floor at the 10th percentile before the routine index, and single precision. All are in `out/choices.tsv`, with where each comes from and whether it moves the main number.

## 7. How to get the data

The three input files and the authors' result files used as targets are in the replication package on the journal page (folder analysis/input, and analysis/temp, analysis/output and the analysis log for the targets). The package is free to download. This repository holds no data: put the files in one folder as listed in `inputs/SOURCES.tsv` (file names and sha256), with the targets in a subfolder `targets/`.

## 8. How to run it

Python 3.11 with numpy, pandas and scipy (tested with Python 3.11.11, pandas 2.2.3, numpy 1.26.4, scipy 1.13.1). From the folder `improved/`, with the files in `inputs/` and the targets in `inputs/targets/`: `python3 code/run_all.py inputs`. It stops with a clear message when an input file is missing. It takes a few seconds.

## 9. Files

- `improved/code/`: build.py and run_all.py.
- `improved/out/`: checks.txt, tables.tsv, main.txt, choices.tsv.
- `improved/log/frozen.txt`: the choices written down before any result was computed.
- `improved/inputs/SOURCES.tsv`: the input files and the target files, where they are in the package, and their sha256.
- `improved/README.md`: a pointer to this report.
