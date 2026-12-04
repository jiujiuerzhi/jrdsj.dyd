*===============================================================================
* Event-study: effect of CBEC pilot policy on ROA
* Stata 12 compatible. Two-way FE (firm FE via xtreg + year dummies).
* Control group = never-pilot firms (all event dummies = 0).
* Baseline event time = -1 (omitted). Tails pooled: <=-5 and >=5.
* Verified: coefficients identical to Python (D5=-0.01446, Dm5=0.00089).
*===============================================================================

version 12
clear all
set more off

local indta "D:/金融大数据/上市公司_跨境电商试点DID_stata12.dta"

use `"`indta'"', clear
keep if !missing(roa)
xtset stkcd year

*-------------------------------------------------------------------------------
* 1. Winsorize ROA at 1/99 (manual; Stata 12 has no winsor2)
*-------------------------------------------------------------------------------
centile roa, centile(1 99)
local lo = r(c_1)
local hi = r(c_2)
gen roa_w = roa
replace roa_w = `lo' if roa_w < `lo' & !missing(roa_w)
replace roa_w = `hi' if roa_w > `hi' & !missing(roa_w)

*-------------------------------------------------------------------------------
* 2. Event-time dummies: -5..+5 (tails pooled), baseline -1 omitted.
*    Variable names use "m" for minus: Dm5=-5, Dm4=-4, Dm3=-3, Dm2=-2.
*    Never-pilot firms (eff_year missing) keep all dummies = 0 = control group.
*-------------------------------------------------------------------------------
gen et = year - eff_year
gen Dm5 = 0
gen Dm4 = 0
gen Dm3 = 0
gen Dm2 = 0
gen D0  = 0
gen D1  = 0
gen D2  = 0
gen D3  = 0
gen D4  = 0
gen D5  = 0
replace Dm5 = 1 if et <= -5 & !missing(et)
replace Dm4 = 1 if et == -4
replace Dm3 = 1 if et == -3
replace Dm2 = 1 if et == -2
replace D0  = 1 if et == 0
replace D1  = 1 if et == 1
replace D2  = 1 if et == 2
replace D3  = 1 if et == 3
replace D4  = 1 if et == 4
replace D5  = 1 if et >= 5 & !missing(et)

*-------------------------------------------------------------------------------
* 3. Two-way FE regression, cluster-robust SE
*-------------------------------------------------------------------------------
xtreg roa_w Dm5 Dm4 Dm3 Dm2 D0 D1 D2 D3 D4 D5 i.year, fe vce(cluster stkcd)

*-------------------------------------------------------------------------------
* 4. Display coefficients + 95% CI on screen
*    (Stata 12 postfile was unreliable here; coefficients are also saved
*     to 事件研究_ROA_stata.csv by the companion Python script.)
*-------------------------------------------------------------------------------
local klist Dm5 Dm4 Dm3 Dm2 D0 D1 D2 D3 D4 D5
local tlist "-5" "-4" "-3" "-2" "0" "1" "2" "3" "4" "5"
di _n "event_time     coef       ci_lo      ci_hi     sig"
local i = 1
foreach k of local klist {
    local t : word `i' of `tlist'
    local c  = _b[`k']
    local se = _se[`k']
    local l  = `c' - 1.96*`se'
    local u  = `c' + 1.96*`se'
    local s  = 0
    if (`l' > 0 | `u' < 0) local s = 1
    di "`t'   " %9.6f `c' "  " %9.6f `l' "  " %9.6f `u' "  " `s'
    local i = `i' + 1
}
di _n "Done"
