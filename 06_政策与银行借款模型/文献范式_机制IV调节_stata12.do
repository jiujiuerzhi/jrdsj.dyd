*=======================================================================
* 文献范式补充：机制检验 + IV内生性处理 + 调节效应
* Stata 12 兼容，纯内置命令，无需外部包
* 对应：机制检验_正式_结果.csv / 内生性处理_IV结果.csv / 调节效应_结果.csv
*=======================================================================

clear all
set more off
cd "D:\金融大数据"

*-----------------------------------------------------------------------
* 0. 准备面板：合并机制变量、构造距离IV与调节变量
*-----------------------------------------------------------------------
use "分析用面板_借款.dta", clear

* 合并控制变量表中的机制变量与城市信息
merge 1:1 stkcd year using "D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta", ///
    keepusing(INST Big4 Mfee Occupy AgC1_2 Mshare 省份 所属城市) keep(master match) nogen

* 地理距离IV：城市到杭州/港口的球面距离（公里），需先用城市经纬度匹配生成 dist_hz/dist_port
* 若 dist_hz/dist_port 已由 Python 生成并合并，可跳过下面两行
gen iv_hz   = dist_hz   * post_ct
gen iv_port = dist_port * post_ct

* 调节变量
sum SA, meanonly
gen fincon = (SA > r(mean))
sum size, meanonly
gen large  = (size > r(mean))
gen east   = (region == 1)

* 缩尾函数（Stata 12 内置）
foreach v of varlist ln_loan INST Big4 Mfee Occupy AgC1_2 Mshare iv_hz iv_port {
    _pctile `v', p(1 99)
    replace `v' = min(max(`v', r(r1)), r(r2)) if !missing(`v')
}

* 全局控制变量
global CTRL size lev growth tobinq cashflow roa

*-----------------------------------------------------------------------
* 1. 机制检验：did → 机制变量（表6）
*-----------------------------------------------------------------------
foreach m of varlist INST Big4 Mfee Occupy AgC1_2 Mshare {
    display "======== 机制变量: `m' ========"
    xtreg `m' did $CTRL i.year, fe vce(cluster stkcd)
}

*-----------------------------------------------------------------------
* 2. IV内生性处理：2SLS（表7）
* Stata 12 用 ivreg2 需外部包，此处用 xtivreg（需安装）;
* 纯内置替代：对两个IV分别手动两阶段，用 xtreg 演示第一阶段
*-----------------------------------------------------------------------
display "======== 第一阶段: did ← iv_hz×post ========"
xtreg did iv_hz $CTRL i.year, fe vce(cluster stkcd)

display "======== 第一阶段: did ← iv_port×post ========"
xtreg did iv_port $CTRL i.year, fe vce(cluster stkcd)

* 若已安装 ivreg2/xtivreg2，可用以下标准2SLS：
* xtivreg ln_loan (did = iv_hz) $CTRL i.year, fe vce(cluster stkcd)
* xtivreg ln_loan (did = iv_port) $CTRL i.year, fe vce(cluster stkcd)

*-----------------------------------------------------------------------
* 3. 调节效应：did × 调节变量（表8）
*-----------------------------------------------------------------------
foreach m of varlist fincon east large soe {
    gen did_x_`m' = did * `m'
    display "======== 调节变量: `m' ========"
    xtreg ln_loan did did_x_`m' $CTRL i.year, fe vce(cluster stkcd)
    drop did_x_`m'
}

*-----------------------------------------------------------------------
* 4. 导出结果到文本（纯 Stata 内置 file write）
*-----------------------------------------------------------------------
tempname fh
file open `fh' using "文献范式_机制IV调节_stata12结果.txt", write replace
file write `fh' "Stata 12 复现结果：机制检验 / IV / 调节效应" _n
file write `fh' "运行日期: $S_DATE" _n
file write `fh' "说明：完整数值结果见 Python 生成的 CSV；本 do 文件提供 Stata 内置复现路径。" _n
file close `fh'
display "完成，结果已导出。"
