# Improvement report: training requirements, complexity and job polarisation, in Python

| | |
|---|---|
| Study | Training Requirements, Automation, and Job Polarisation |
| Authors | Andy Feng and Georg Graetz, 2020 |
| Version used | The Economic Journal 130(631), October 2020, pp. 2249-2271, https://doi.org/10.1093/ej/ueaa044, with its online appendix and the replication package posted on the journal page (ueaa044_Replication_Package.zip, README dated 6 February 2020) |
| Census score before | 3 of 6: the authors' code and data are public on the page of the journal, and every script is written for Stata, which is paid software |
| Census score after | 6 of 6: the main result about automation runs again with free software from the raw census records and the Dictionary file in the authors' package (second tier, section 10); mark "our translation". The first tier, from the authors' occupation file, gives 5 of 6 |
| Date | 26 December 2026 |
| Done by | Claude Opus 5.5 (claude-opus-5-5), under the census project's improvement protocol |
| Cost | 11.08 dollars at API list prices: 3.46 for the first tier (translation on the authors' occupation file, with its second check), 3.87 for the rebuild from the raw files and its checks, and 3.75 for the second check of the rebuild and this repository |

## 1. Summary

The authors published their data and Stata code, but the code runs only with a Stata licence. This improvement translates the steps behind Table 4 of the paper into Python and runs them on the occupation file in the authors' package. The main result, that the link between an occupation's 1980 wage and its growth in hours worked from 1980 to 2008 falls from -10.3 (standard error 2.69) to -3.72 (3.40) once training time and task complexity are taken into account, comes out as -10.3299 (2.6927) and -3.7169 (3.3994), the same digits as the authors' log. In the first tier the score is 5, not 6, because the chain starts from occupation averages that the authors made from the census records. A second tier (section 10) builds those averages from the raw census records and the Dictionary of Occupational Titles file in the package. Every cell agrees with the authors' and the main result comes out with the same digits.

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

- The first tier does not rebuild the occupation cells from the census records, nor the task measures from the Dictionary of Occupational Titles. The second tier does (section 10).
- It covers Tables 3 and 4 only: not the predicted polarisation figures, the smoothing, the subsamples, the training-change table or the simulation.
- The row label "1985 hours share" in Table 4 refers, in the code, to the 1980 share of hours.

## 6. Choices the paper does not state

The paper's notes give the weights and robust standard errors. The rest comes from the authors' code: the exact form of the robust errors (Stata's, with the factor n/(n-k)), the standardization with analytic weights, the floor at the 10th percentile before the routine index, and single precision. All are in `out/choices.tsv`, with where each comes from and whether it moves the main number.

## 7. How to get the data

The three input files and the authors' result files used as targets are in the replication package on the journal page (folder analysis/input, and analysis/temp, analysis/output and the analysis log for the targets). The package is free to download. This repository holds no data: put the files in one folder as listed in `inputs/SOURCES.tsv` (file names and sha256), with the targets in a subfolder `targets/`.

## 8. How to run it

Python 3.11 with numpy, pandas and scipy (tested with Python 3.11.11, pandas 2.2.3, numpy 1.26.4, scipy 1.13.1). From the folder `improved/`, with the files in `inputs/` and the targets in `inputs/targets/`: `python3 code/run_all.py inputs`. It stops with a clear message when an input file is missing. It takes a few seconds.

Second tier, from the folder `improved/`: `python3 code/tier2/run_tier2.py <path to ueaa044_Replication_Package.zip>`. It reads the package zip in memory and writes `out/tier2/` and `out/private/` (the cells, kept out of the repository). About 30 seconds and 2.8 GB of memory.

## 9. Files

- `improved/code/`: build.py and run_all.py.
- `improved/out/`: checks.txt, tables.tsv, main.txt, choices.tsv.
- `improved/log/frozen.txt`: the choices written down before any result was computed.
- `improved/inputs/SOURCES.tsv`: the input files and the target files, where they are in the package, and their sha256.
- `improved/README.md`: a pointer to this report.
- Second tier: `improved/code/tier2/` (raw_build.py, run_tier2.py; they use build.py and run_all.py of the first tier) and `improved/out/tier2/` (checks.txt, gates.tsv, main.txt, tables.tsv, diagnostic_svp.txt). Its input is the package zip itself (sha256 in `improved/inputs/SOURCES.tsv`). The folder `out/private/` that a run writes (our cells from the IPUMS extracts) is not published.

## 10. Second tier: the occupation cells from the raw files (26 December 2026)

The project lead asked for a rebuild from the raw files. The choices were written down before any number of this tier was computed (`log/frozen.txt`, section "Tier 2").

- What is built from raw files. `code/tier2/raw_build.py` translates the authors' build code into Python and reads every file from the package zip, in memory. From the IPUMS extracts of the 1980 census (11,343,120 records) and the 2008 American Community Survey (3,000,657 records) it makes, for each of the 258 occupations and both years, the hours worked, the share of hours and the mean log real weekly wage. From the ICPSR file 7845 (April 1971 CPS with Dictionary of Occupational Titles codes, 60,441 records) it makes training time and complexity by occupation. The person weights are the Census Bureau's, as IPUMS publishes them.
- What is still taken as published. The crosswalks between occupation codes (the authors' crosswalk code, David Dorn's 1970 crosswalk, and the authors' grouping into 258 occupations). The task scores of Autor and Dorn (2013), which enter only the routine index (columns 3 and 6 to 10 of Table 4), not columns (1) and (5); the package has no raw source for them.
- Not translated, because Table 4 does not use them: the wage adjusted for worker traits, education and industry shares, the subsample cells, the female and male rows of the Dictionary measures, and O*NET.
- How it was checked. All 89 checks pass, with one command: `python3 code/tier2/run_tier2.py <package zip>`.
  - 44 counts printed in the authors' build log, each read from the log: records, worker sample (5,411,301 in 1980, 1,504,132 in 2008), wage cap and floor counts, the 1st percentile of the hourly wage (0.55740738 and 2.2549019), persons without an occupation group, the Dictionary job zones and temperament counts. All agree. In the first run one count differed (wages at the 2008 cap, 9,401 against 9,301): Stata does not count a value that already equals the cap. The count was corrected and the correction recorded; no value changed.
  - Our cells against the authors' cells: hours equal for all 516 occupation-years; hours shares within 0.0000005; log wages equal as single-precision numbers; training time and complexity equal for all 258 occupations; the routine task scores equal.
  - Main result on our cells: Table 4, column (1), log wage -10.3299 (2.6927) against -10.3 (2.69); column (5), -3.7169 (3.3994) against -3.72 (3.40). All 119 printed cells of Table 4 and all 68 of Table 3 round to the printed digits. Every coefficient and standard error of columns (1) and (5) agrees with the authors' analysis log to its last digit.
  - Tests that must fail, and do: hours summed over everyone with an occupation (largest gap 26 percent), no wage floor (gap 0.045 in a log wage), a record without a training value left out instead of placed in the top zone (gap 31 months), an error planted in one occupation's hours, and an unweighted regression (-8.635).
  - The run from a clean copy gives the same files.
- A fact about the code, with a diagnostic. 7,003 of the 60,441 Dictionary records (11.6 percent of the weight) have no training (SVP) value. The authors' code places them in the top job zone (90 months), because Stata treats a missing value as larger than any number. Our build does the same, which is why the cells agree. With those records left out of the training mean, column (5) gives a log wage coefficient of -3.92 (3.14) in place of -3.72 (3.40); column (1) does not use training. The training terms of column (5) move more: -0.007 (0.010) in place of -0.018 (0.012) for training, and 0.013 (0.010) in place of 0.020 (0.012) for its square. The codebook of the file describes a blank value as "no information", and the paper does not mention these records. This is reported, not used for the match.
- Level. Every input of columns (1) and (5) is built from raw public files (census and survey microdata with the Census Bureau's weights, the ICPSR Dictionary file), with only the crosswalks, the authors' grouping of occupations and two price index values taken as published, and the main result matches: level 6. A second check by a new helper, with its own code, gave the same numbers. The study is about automation, its own technology.
- Data terms. The occupation cells made from the IPUMS extracts and the comparison by occupation stay out of this repository (IPUMS terms). The repository holds the code, the checks with a few totals, the gate counts and the regression results. Anyone can rebuild the cells from the package with the command above (Python 3.11.11, pandas 2.2.3, numpy 1.26.4; about 35 seconds and 2.6 GB of memory).

