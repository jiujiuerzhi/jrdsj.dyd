*===============================================================================
* Stata 12 compatible do-file
* Generate DID policy variables for cross-border e-commerce comprehensive
* pilot zones (CBEC pilot cities), merged onto listed-firm panel.
*
* Why CSV instead of the original .dta:
*   The original dta is release 118 (Stata 13 format). Stata 12 can only read
*   up to release 117, so we first exported the panel to a GBK-encoded CSV
*   (all variable names converted to English) by the prepare script.
*
* Variable definitions:
*   treat_c = 1 if the firm city is a CBEC pilot city, else 0
*   post_ct = 1 if treat_c==1 and year >= the city's effective year, else 0
*   did     = treat_c * post_ct  (DID interaction term)
*
* Effective-year rule:
*   approved in Jan-Jun  -> effective in the same year
*   approved in Jul-Dec  -> effective in the next year
*===============================================================================

version 12
clear all
set more off
set linesize 120

local firmcsv  "D:/金融大数据/财务面板_stata12.csv"
local pilotcsv "D:/金融大数据/试点城市_stata12.csv"
local outdta   "D:/金融大数据/上市公司_跨境电商试点DID_stata12.dta"
local outcsv   "D:/金融大数据/上市公司_跨境电商试点DID_stata12.csv"

*-------------------------------------------------------------------------------
* 1. Read firm-year panel
*-------------------------------------------------------------------------------
insheet using `"`firmcsv'"', clear
describe year city

*-------------------------------------------------------------------------------
* 2. Read pilot-city -> effective-year table and save as tempfile
*-------------------------------------------------------------------------------
preserve
insheet using `"`pilotcsv'"', clear
label variable city     "pilot city name"
label variable batch    "approval batch (1-8)"
label variable eff_year "policy effective year"
tempfile pilot
save `pilot', replace
restore

*-------------------------------------------------------------------------------
* 3. Merge and generate policy variables
*-------------------------------------------------------------------------------
* m:1 merge: keep all firm observations, attach effective year for pilot cities
merge m:1 city using `pilot', keep(master matched) nogen keepusing(batch eff_year)

* treat_c: 1 if city is a pilot city (eff_year not missing)
gen byte treat_c = !missing(eff_year)
label variable treat_c "treatment group: 1 if pilot city"

* post_ct: 1 if pilot city and year >= effective year
gen byte post_ct = 0
replace post_ct = 1 if treat_c==1 & !missing(eff_year) & year>=eff_year
label variable post_ct "post period: 1 if year>=effective year"

* DID interaction
gen byte did = treat_c * post_ct
label variable did "DID interaction (treat_c x post_ct)"

*-------------------------------------------------------------------------------
* 4. Checks
*-------------------------------------------------------------------------------
di _n "===== checks ====="
count
di "total obs: " r(N)
count if treat_c==1
di "treat_c=1 obs: " r(N)
count if post_ct==1
di "post_ct=1 obs: " r(N)
count if did==1
di "did=1 obs: " r(N)
preserve
keep if treat_c==1
duplicates drop city, force
count
di "matched pilot cities: " r(N)
restore
di _n "===== effective year by batch ====="
tabulate batch eff_year if treat_c==1, missing

*-------------------------------------------------------------------------------
* 5. Save results
*-------------------------------------------------------------------------------
order treat_c post_ct did batch eff_year, after(city)
label data "Firm panel + CBEC pilot DID variables"
save `"`outdta'"', replace
outsheet using `"`outcsv'"', comma replace

di _n "Done."
di "  `outdta'"
di "  `outcsv'"
