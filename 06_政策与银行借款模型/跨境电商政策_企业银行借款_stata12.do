*===============================================================================
* 跨境电商综试区政策与企业银行借款 —— Stata 12 复现脚本
* 对应成果：表4基准回归 / 表5异质性 / 表6稳健性 / 图3平行趋势
* 数据：分析用面板_借款.dta（Python 由借款明细+财务数据+DID数据合并导出）
* 模型：双向固定效应 DID，企业层面聚类稳健标准误
* 说明：纯 Stata 12 内置命令，无需 esttab / outreg2 / winsor2 等外部包
*===============================================================================

version 12
clear all
set more off

local indta "D:/金融大数据/分析用面板_借款.dta"
use `"`indta'"', clear

xtset stkcd year

global CTRL size lev growth tobinq cashflow roa
local TAB = char(9)

*-------------------------------------------------------------------------------
* 0. 缩尾 1/99（与 Python 口径一致；Stata 12 无 winsor2，用 centile 手动处理）
*-------------------------------------------------------------------------------
foreach v of varlist ln_loan $CTRL {
    centile `v', centile(1 99)
    local lo = r(c_1)
    local hi = r(c_2)
    replace `v' = `lo' if `v' < `lo' & !missing(`v')
    replace `v' = `hi' if `v' > `hi' & !missing(`v')
}

*===============================================================================
* 表4 基准回归（4列递进）
*   (1) OLS，无控制、无FE
*   (2) OLS + 控制变量
*   (3) 年份FE + 控制变量
*   (4) 企业FE + 年份FE + 控制变量  <-- 核心结果
*===============================================================================
reg ln_loan did, vce(cluster stkcd)
est store b1
reg ln_loan did $CTRL, vce(cluster stkcd)
est store b2
reg ln_loan did $CTRL i.year, vce(cluster stkcd)
est store b3
xtreg ln_loan did $CTRL i.year, fe vce(cluster stkcd)
est store b4

local mlist b1 b2 b3 b4
local mtit "(1) (2) (3) (4)"
local tblfile "D:/金融大数据/表4_基准回归_stata.txt"
file open fh using "`tblfile'", write replace
file write fh "Table 4. Baseline regression (Dep var: ln(1+loan amount))" _n
file write fh "Coefficients; firm-clustered SE in parentheses" _n
local line "Variable"
local i = 1
foreach m of local mlist {
    local t : word `i' of `mtit'
    local line "`line'`TAB'`t'"
    local i = `i' + 1
}
file write fh "`line'" _n

* --- CBECxPost 行 ---
local line "CBECxPost"
foreach m of local mlist {
    est restore `m'
    local c = _b[did]
    local se = _se[did]
    local abt = abs(`c'/`se')
    local star ""
    if `abt' > 2.576      local star "***"
    else if `abt' > 1.960 local star "**"
    else if `abt' > 1.645 local star "*"
    local cs : di %9.3f `c'
    local ses : di %9.3f `se'
    local cs = trim("`cs'")
    local ses = trim("`ses'")
    local line "`line'`TAB'`cs'`star'(`ses')'"
}
file write fh "`line'" _n

* --- 控制变量 / 年份FE / 企业FE ---
local line "Controls"
local i = 1
foreach m of local mlist {
    local yn = cond(`i'==1, "No", "Yes")
    local line "`line'`TAB'`yn'"
    local i = `i' + 1
}
file write fh "`line'" _n

local line "Year FE"
local i = 1
foreach m of local mlist {
    local yn = cond(`i'>=3, "Yes", "No")
    local line "`line'`TAB'`yn'"
    local i = `i' + 1
}
file write fh "`line'" _n

local line "Firm FE"
local i = 1
foreach m of local mlist {
    local yn = cond(`i'==4, "Yes", "No")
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

* --- 整体 R2（xtreg fe 用 e(r2_o)） ---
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
di _n "表4 DONE -> 表4_基准回归_stata.txt"

*===============================================================================
* 表5 异质性分析（分组回归）
*   地区编码：region==2 东部 / ==1 中部 / ==0 西部
*   融资约束：SA 指数 > 中位数 为约束强（SA 越大约束越强）
*===============================================================================
xtreg ln_loan did $CTRL i.year if soe==1, fe vce(cluster stkcd)
est store h_soe1
xtreg ln_loan did $CTRL i.year if soe==0, fe vce(cluster stkcd)
est store h_soe0

xtreg ln_loan did $CTRL i.year if region==2, fe vce(cluster stkcd)
est store h_east
xtreg ln_loan did $CTRL i.year if region==1, fe vce(cluster stkcd)
est store h_mid
xtreg ln_loan did $CTRL i.year if region==0, fe vce(cluster stkcd)
est store h_west

xtreg ln_loan did $CTRL i.year if bigfirm==1, fe vce(cluster stkcd)
est store h_big
xtreg ln_loan did $CTRL i.year if bigfirm==0, fe vce(cluster stkcd)
est store h_small

sum SA, detail
local SAmed = r(p50)
xtreg ln_loan did $CTRL i.year if SA>`SAmed', fe vce(cluster stkcd)
est store h_sahigh
xtreg ln_loan did $CTRL i.year if SA<=`SAmed', fe vce(cluster stkcd)
est store h_salow

local hlist h_soe1 h_soe0 h_east h_mid h_west h_big h_small h_sahigh h_salow
local hlab2 "State Private East Central West Big Small SAhigh SAlow"
local tblfile "D:/金融大数据/表5_异质性_stata.txt"
file open fh using "`tblfile'", write replace
file write fh "Table 5. Heterogeneity (grouped regression)" _n
file write fh "Coefficients; firm-clustered SE in parentheses" _n
local line "Variable"
local i = 1
foreach m of local hlist {
    local t : word `i' of `hlab2'
    local line "`line'`TAB'`t'"
    local i = `i' + 1
}
file write fh "`line'" _n

local line "CBECxPost"
foreach m of local hlist {
    est restore `m'
    local c = _b[did]
    local se = _se[did]
    local abt = abs(`c'/`se')
    local star ""
    if `abt' > 2.576      local star "***"
    else if `abt' > 1.960 local star "**"
    else if `abt' > 1.645 local star "*"
    local cs : di %9.3f `c'
    local ses : di %9.3f `se'
    local cs = trim("`cs'")
    local ses = trim("`ses'")
    local line "`line'`TAB'`cs'`star'(`ses')'"
}
file write fh "`line'" _n

local line "N"
foreach m of local hlist {
    est restore `m'
    local nn = e(N)
    local line "`line'`TAB'`nn'"
}
file write fh "`line'" _n

local line "R2 (overall)"
foreach m of local hlist {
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
di _n "表5 DONE -> 表5_异质性_stata.txt"

*===============================================================================
* 表6 稳健性检验
*===============================================================================
xtreg ln_loan did $CTRL i.year, fe vce(cluster stkcd)
est store r_base
xtreg loan_has did $CTRL i.year, fe vce(cluster stkcd)
est store r_has
xtreg ln_count did $CTRL i.year, fe vce(cluster stkcd)
est store r_count

* --- 5% 缩尾（生成新变量，不动原变量） ---
foreach v of varlist ln_loan $CTRL {
    centile `v', centile(5 95)
    local lo = r(c_1)
    local hi = r(c_2)
    gen `v'_w5 = `v'
    replace `v'_w5 = `lo' if `v'_w5 < `lo' & !missing(`v'_w5)
    replace `v'_w5 = `hi' if `v'_w5 > `hi' & !missing(`v'_w5)
}
local ctrl_w5
foreach v of varlist $CTRL {
    local ctrl_w5 `ctrl_w5' `v'_w5
}
xtreg ln_loan_w5 did `ctrl_w5' i.year, fe vce(cluster stkcd)
est store r_w5

* --- 剔除疫情年份 2020-2021 ---
xtreg ln_loan did $CTRL i.year if !inrange(year,2020,2021), fe vce(cluster stkcd)
est store r_noepid

* --- 剔除政策生效首年 2015 ---
xtreg ln_loan did $CTRL i.year if year!=2015, fe vce(cluster stkcd)
est store r_no15

local rlist r_base r_has r_count r_w5 r_noepid r_no15
local rlab2 "Base LoanHas LnCount Winsor5 NoEpid No2015"
local tblfile "D:/金融大数据/表6_稳健性_stata.txt"
file open fh using "`tblfile'", write replace
file write fh "Table 6. Robustness checks" _n
file write fh "Coefficients; firm-clustered SE in parentheses" _n
local line "Variable"
local i = 1
foreach m of local rlist {
    local t : word `i' of `rlab2'
    local line "`line'`TAB'`t'"
    local i = `i' + 1
}
file write fh "`line'" _n

local line "CBECxPost"
foreach m of local rlist {
    est restore `m'
    local c = _b[did]
    local se = _se[did]
    local abt = abs(`c'/`se')
    local star ""
    if `abt' > 2.576      local star "***"
    else if `abt' > 1.960 local star "**"
    else if `abt' > 1.645 local star "*"
    local cs : di %9.3f `c'
    local ses : di %9.3f `se'
    local cs = trim("`cs'")
    local ses = trim("`ses'")
    local line "`line'`TAB'`cs'`star'(`ses')'"
}
file write fh "`line'" _n

local line "N"
foreach m of local rlist {
    est restore `m'
    local nn = e(N)
    local line "`line'`TAB'`nn'"
}
file write fh "`line'" _n
file close fh
di _n "表6 DONE -> 表6_稳健性_stata.txt"

*===============================================================================
* 图3 平行趋势（事件研究，窗口 -3..+5，基准 -1 省略）
*   动态项 = treat_c × 1[year - eff_year = k]，控制组恒为 0
*===============================================================================
gen rel = year - eff_year if treat_c==1
gen D_m3 = (treat_c==1 & rel==-3)
gen D_m2 = (treat_c==1 & rel==-2)
gen D_0  = (treat_c==1 & rel==0)
gen D_p1 = (treat_c==1 & rel==1)
gen D_p2 = (treat_c==1 & rel==2)
gen D_p3 = (treat_c==1 & rel==3)
gen D_p4 = (treat_c==1 & rel==4)
gen D_p5 = (treat_c==1 & rel==5)

xtreg ln_loan D_m3 D_m2 D_0 D_p1 D_p2 D_p3 D_p4 D_p5 $CTRL i.year, fe vce(cluster stkcd)
est store ev

local evlist D_m3 D_m2 D_0 D_p1 D_p2 D_p3 D_p4 D_p5
local evlab  "-3 -2 0 1 2 3 4 5"
local tblfile "D:/金融大数据/平行趋势_借款_stata.txt"
file open fh using "`tblfile'", write replace
file write fh "Event study: treat x relative year (baseline -1 omitted)" _n
file write fh "Coefficients; firm-clustered SE in parentheses" _n
local line "RelYear"
local i = 1
foreach v of local evlist {
    local t : word `i' of `evlab'
    local line "`line'`TAB'`t'"
    local i = `i' + 1
}
file write fh "`line'" _n

local line "Coef"
foreach v of local evlist {
    local c = _b[`v']
    local se = _se[`v']
    local abt = abs(`c'/`se')
    local star ""
    if `abt' > 2.576      local star "***"
    else if `abt' > 1.960 local star "**"
    else if `abt' > 1.645 local star "*"
    local cs : di %9.3f `c'
    local ses : di %9.3f `se'
    local cs = trim("`cs'")
    local ses = trim("`ses'")
    local line "`line'`TAB'`cs'`star'(`ses')'"
}
file write fh "`line'" _n
file close fh
di _n "图3 DONE -> 平行趋势_借款_stata.txt"

di _n "=========================================="
di "全部完成。四个 txt 表格可直接在 Excel / 记事本打开。"
di "提示：xtreg fe 的整体 R2 记作 e(r2_o)，与 Python 的 overall R2 口径对应。"
di "=========================================="
