# -*- coding: utf-8 -*-
"""生成 Stata 12 复现 do 文件：基准回归表 + 平行趋势事件研究。
表格导出使用纯 Stata 12 内置命令（file write），不依赖 esttab / outreg2 等外部包。
do 文件正文为纯 ASCII，编码 GBK。"""

do = r'''*===============================================================================
* Task 1: Baseline regression (4-column递进) + Task 2: Parallel trend event study
* Stata 12 compatible. Dep var = ROA. Treatment = CBEC pilot policy (did).
* Data: 上市公司_跨境电商试点DID_stata12.dta (has treat_c post_ct did eff_year)
* NOTE: No external packages required (no esttab / outreg2 / winsor2).
*===============================================================================

version 12
clear all
set more off

local indta "D:/金融大数据/上市公司_跨境电商试点DID_stata12.dta"
use `"`indta'"', clear

*-------------------------------------------------------------------------------
* 0. Winsorize ROA 1/99 and controls 1/99 (Stata 12 has no winsor2)
*-------------------------------------------------------------------------------
foreach v of varlist roa size lev growth tobinq cashflow board indep top1 listage firmage {
    centile `v', centile(1 99)
    local lo = r(c_1)
    local hi = r(c_2)
    replace `v' = `lo' if `v' < `lo' & !missing(`v')
    replace `v' = `hi' if `v' > `hi' & !missing(`v')
}
* note: soe omitted (time-invariant within firm, absorbed by firm FE)

xtset stkcd year

*===============================================================================
* TASK 1: Baseline regression - 4 columns
*   col1: did + controls, no FE
*   col2: did + controls + year FE
*   col3: did + controls + firm FE
*   col4: did + controls + firm FE + year FE   <-- CORE
*===============================================================================
local ctrl size lev growth tobinq cashflow board indep top1 listage firmage

* --- col1: OLS, controls, no FE ---
reg roa did `ctrl', vce(cluster stkcd)
est store m1

* --- col2: year FE only (reg with i.year), controls ---
reg roa did `ctrl' i.year, vce(cluster stkcd)
est store m2

* --- col3: firm FE only, controls ---
xtreg roa did `ctrl', fe vce(cluster stkcd)
est store m3

* --- col4: firm FE + year FE, controls (CORE) ---
xtreg roa did `ctrl' i.year, fe vce(cluster stkcd)
est store m4

*-------------------------------------------------------------------------------
* Export Table 1 to plain text (tab-delimited; open with Excel / Notepad)
* Pure Stata 12: file write. No esttab / estout / outreg2 needed.
*-------------------------------------------------------------------------------
local mlist m1 m2 m3 m4
local mtit  "(1) (2) (3) (4)"
local TAB = char(9)
local tblfile "D:/金融大数据/表1_基准回归_stata.txt"
file open fh using "`tblfile'", write replace

file write fh "Table 1. Baseline regression (Dep var: ROA)" _n
file write fh "Coefficients; standard errors in parentheses; clustered by firm" _n
local line "Variable"
local i = 1
foreach m of local mlist {
    local t : word `i' of `mtit'
    local line "`line'`TAB'`t'"
    local i = `i' + 1
}
file write fh "`line'" _n

* --- did coefficient with stars ---
local line "CBECxPost"
foreach m of local mlist {
    est restore `m'
    local c  = _b[did]
    local se = _se[did]
    local abt = abs(`c'/`se')
    local star ""
    if `abt' > 2.576      local star "***"
    else if `abt' > 1.960 local star "**"
    else if `abt' > 1.645 local star "*"
    local cs : di %9.4f `c'
    local ses : di %9.4f `se'
    local cs = trim("`cs'")
    local ses = trim("`ses'")
    local cell "`cs'`star'(`ses')'"
    local line "`line'`TAB'`cell'"
}
file write fh "`line'" _n

* --- controls row (all specs include controls) ---
local line "Controls"
foreach m of local mlist {
    local line "`line'`TAB'Yes"
}
file write fh "`line'" _n

* --- year FE row: specs 2 and 4 ---
local line "Year FE"
local i = 1
foreach m of local mlist {
    local yn = cond(`i'==2 | `i'==4, "Yes", "No")
    local line "`line'`TAB'`yn'"
    local i = `i' + 1
}
file write fh "`line'" _n

* --- firm FE row: specs 3 and 4 ---
local line "Firm FE"
local i = 1
foreach m of local mlist {
    local yn = cond(`i'==3 | `i'==4, "Yes", "No")
    local line "`line'`TAB'`yn'"
    local i = `i' + 1
}
file write fh "`line'" _n

* --- N ---
local line "N"
foreach m of local mlist {
    est restore `m'
    local nn = e(N)
    local line "`line'`TAB'`nn'"
}
file write fh "`line'" _n

* --- R2: use overall R2 for xtreg fe (e(r2_o)), else e(r2) ---
local line "R2 (overall)"
foreach m of local mlist {
    est restore `m'
    local r2 = e(r2)
    local r2o "`e(r2_o)'"
    if "`r2o'" != "" local r2 = `r2o'
    local r2s : di %9.4f `r2'
    local r2s = trim("`r2s'")
    local line "`line'`TAB'`r2s'"
}
file write fh "`line'" _n

file close fh
di _n "TASK1 DONE -> 表1_基准回归_stata.txt"

*===============================================================================
* TASK 2: Parallel trend - event study, -8..+5, baseline -1, tails pooled
*===============================================================================
preserve
keep if !missing(roa)
gen et = year - eff_year

gen Dm8=0
gen Dm7=0
gen Dm6=0
gen Dm5=0
gen Dm4=0
gen Dm3=0
gen Dm2=0
gen D0=0
gen D1=0
gen D2=0
gen D3=0
gen D4=0
gen D5=0
replace Dm8=1 if et<=-8 & !missing(et)
replace Dm7=1 if et==-7
replace Dm6=1 if et==-6
replace Dm5=1 if et==-5
replace Dm4=1 if et==-4
replace Dm3=1 if et==-3
replace Dm2=1 if et==-2
replace D0=1  if et==0
replace D1=1  if et==1
replace D2=1  if et==2
replace D3=1  if et==3
replace D4=1  if et==4
replace D5=1  if et>=5 & !missing(et)

xtreg roa Dm8 Dm7 Dm6 Dm5 Dm4 Dm3 Dm2 D0 D1 D2 D3 D4 D5 i.year, fe vce(cluster stkcd)

local klist Dm8 Dm7 Dm6 Dm5 Dm4 Dm3 Dm2 D0 D1 D2 D3 D4 D5
local tlist "-8" "-7" "-6" "-5" "-4" "-3" "-2" "0" "1" "2" "3" "4" "5"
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
restore
di _n "ALL DONE"
'''

with open(r'D:\金融大数据\基准回归与平行趋势_stata12.do', 'w', encoding='gbk') as f:
    f.write(do)
print('saved: 基准回归与平行趋势_stata12.do')
print('chars:', len(do))
print('esttab removed:', 'esttab' not in do)
