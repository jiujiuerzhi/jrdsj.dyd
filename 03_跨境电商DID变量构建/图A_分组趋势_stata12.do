*===============================================================================
* Figure A: mean revenue-growth trend, pilot vs never-pilot cities
* Stata 12 compatible. Input is the DID dta produced earlier.
*
* X-axis: year (2001-2024)
* Y-axis: mean of growth (revenue growth rate), winsorized at 1%/99%
* Two lines: treat_c=1 (pilot cities) vs treat_c=0 (never-pilot cities)
* Output: 图A_分组均值趋势_数据_stata.csv  (year, control, treat, gap, n_control, n_treat)
*===============================================================================

version 12
clear all
set more off

local indta "D:/金融大数据/上市公司_跨境电商试点DID_stata12.dta"
local outdata "D:/金融大数据/图A_分组均值趋势_数据_stata.csv"

use `"`indta'"', clear

*-------------------------------------------------------------------------------
* 1. Winsorize growth at 1st and 99th percentile (manual, no external command)
*-------------------------------------------------------------------------------
centile growth, centile(1 99)
local lo = r(c_1)
local hi = r(c_2)
di "winsor bounds: " `lo' " , " `hi'

gen growth_w = growth
replace growth_w = `lo' if growth_w < `lo' & !missing(growth_w)
replace growth_w = `hi' if growth_w > `hi' & !missing(growth_w)
label variable growth_w "revenue growth rate, winsorized 1-99"

*-------------------------------------------------------------------------------
* 2. Mean growth by year x treat_c
*-------------------------------------------------------------------------------
preserve
keep if !missing(growth_w)
collapse (mean) mgrowth=growth_w (count) nobs=growth_w, by(year treat_c)

* reshape wide so each year has one row
reshape wide mgrowth nobs, i(year) j(treat_c)
* mgrowth0 = control (never-pilot), mgrowth1 = treat (pilot)
rename mgrowth0 control
rename mgrowth1 treat
rename nobs0 n_control
rename nobs1 n_treat
gen gap = treat - control
order year control treat gap n_control n_treat
sort year

outsheet using `"`outdata'"', comma replace
list year control treat gap in 1/24

restore
di _n "Done: `outdata'"
