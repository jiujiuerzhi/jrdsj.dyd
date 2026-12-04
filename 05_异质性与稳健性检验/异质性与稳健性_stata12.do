*===============================================================================
* Heterogeneity + Robustness checks. Dep var = ROA. Stata 12 compatible.
* No external packages required. All group variables pre-built by Python.
* Data: 扩展分析数据_stata12.dta (dta 117)
*   bigfirm = 1 large firm ; is_manuf = 1 manufacturing ; city_muni = 1 municipality
*   roa_lead = next-period ROA ; region: 0=west 1=central 2=east
*===============================================================================

version 12
clear all
set more off

local indta "D:/金融大数据/扩展分析数据_stata12.dta"
use `"`indta'"', clear

local ctrl size lev growth tobinq cashflow board indep top1 listage firmage
xtset stkcd year

*===============================================================================
* TASK A: HETEROGENEITY - grouped two-way FE regressions
*===============================================================================
di _n "===== HETEROGENEITY: did coefficient (coef / se / N) ====="

di _n "-- Ownership: SOE --"
xtreg roa did `ctrl' i.year if soe==1, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)
di _n "-- Ownership: Private --"
xtreg roa did `ctrl' i.year if soe==0, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Region: East --"
xtreg roa did `ctrl' i.year if region==2, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)
di _n "-- Region: Central --"
xtreg roa did `ctrl' i.year if region==1, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)
di _n "-- Region: West --"
xtreg roa did `ctrl' i.year if region==0, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Industry: Manufacturing --"
xtreg roa did `ctrl' i.year if is_manuf==1, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)
di _n "-- Industry: Non-manufacturing --"
xtreg roa did `ctrl' i.year if is_manuf==0, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Size: Large --"
xtreg roa did `ctrl' i.year if bigfirm==1, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)
di _n "-- Size: Small --"
xtreg roa did `ctrl' i.year if bigfirm==0, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

*===============================================================================
* TASK B: ROBUSTNESS - alternative specifications
* NOTE: variable roa/roe/ctrl in this dta are already 1% winsorized by Python.
*===============================================================================
di _n "===== ROBUSTNESS: did coefficient (coef / se / N) ====="

di _n "-- Baseline: roa, firm cluster --"
xtreg roa did `ctrl' i.year, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Alt Y: ROE --"
xtreg roe did `ctrl' i.year, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Lead Y: next-period ROA --"
xtreg roa_lead did `ctrl' i.year, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Drop policy effective year --"
xtreg roa did `ctrl' i.year if year != eff_year, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- Drop municipalities --"
xtreg roa did `ctrl' i.year if city_muni==0, fe vce(cluster stkcd)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "-- City-level cluster --"
xtreg roa did `ctrl' i.year, fe vce(cluster city_id)
di "  did = " %9.6f _b[did] "  se = " %9.6f _se[did] "  N = " e(N)

di _n "ALL DONE"
