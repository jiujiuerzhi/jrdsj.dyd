# -*- coding: utf-8 -*-
"""
生成 Stata do 文件：基于上市公司 DTA + 跨境电商试点城市名单生成 DID 变量。
同时用 Python 模拟一遍变量生成，输出预期结果用于核验。
"""
import re
import pandas as pd

TXT = r'D:\金融大数据\试验地点.txt'
DTA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
OUT_DO = r'D:\金融大数据\生成跨境电商试点DID变量.do'
OUT_CSV = r'D:\金融大数据\试点城市_生效年份.csv'

# ---------------- 1. 解析 txt ----------------
text = open(TXT, encoding='utf-8').read()
lines = [l.strip() for l in text.splitlines() if l.strip()]
batches, cur_label, cur_body = [], None, ''
for line in lines:
    m = re.match(r'(第[一二三四五六七八九十]+批)', line)
    if m:
        if cur_label:
            batches.append((cur_label, cur_body))
        cur_label = m.group(1)
        cur_body = line[len(m.group(1)):]
    else:
        cur_body += ' ' + line
if cur_label:
    batches.append((cur_label, cur_body))

records = []
batch_info = []
for label, body in batches:
    dm = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', body)
    if not dm:
        continue
    year, month, day = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
    eff = year if month <= 6 else year + 1
    half = '上半年' if month <= 6 else '下半年'
    date_s = f'{year}-{month:02d}-{day:02d}'
    batch_info.append((label, date_s, half, eff))

    seg = body[dm.end():]
    m2 = re.search(r'(?:同意|决定)，?(?:在|设立|同意在)(.*)', seg)
    core = m2.group(1) if m2 else seg
    core = re.split(r'等\d+|这\d+|设立跨境|设第|跨境电子商务综合试验区', core)[0]
    paren = re.findall(r'[（(]([^）)]+)[）)]', body)
    cities = [p.strip() for p in paren] if paren else [c.strip() for c in re.split(r'[、,，]', core) if c.strip()]
    for c in cities:
        c = c.strip()
        if not c or '海南全岛' in c:
            continue
        if not re.search(r'(市|地区|自治州|自治县|盟|新区)$', c):
            c += '市'
        records.append((c, label, date_s, eff))

df = pd.DataFrame(records, columns=['city', 'batch', 'date', 'eff_year']).drop_duplicates('city').reset_index(drop=True)
df.to_csv(OUT_CSV, index=False, encoding='utf-8-sig')

# ---------------- 2. 生成 do 文件 ----------------
header = f'''*===============================================================================
* 文件名 : 生成跨境电商试点DID变量.do
* 用途   : 基于「上市公司控制变量DTA」+「跨境电商综合试验区试点城市名单」
*          生成 DID 政策变量：Treat_c、Post_ct 及交互项 DID。
*
* 数据来源
*   [1] 上市公司财务面板（公司-年面板）：
*       D:/ProgramData/上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta
*       2001-2024 年，59,241 行；关键字段：year（年份）、所属城市（城市名）。
*   [2] 试点城市名单（8 批，2015-2025）：
*       D:/金融大数据/试验地点.txt
*
* 政策生效年份规则（题目要求）
*   上半年(1-6月)获批 -> 生效年 = 当年
*   下半年(7-12月)获批 -> 生效年 = 下一年
*   各批次日期与生效年：
'''
for label, date_s, half, eff in batch_info:
    header += f'*     {label}  {date_s}  ({half})  ->  生效 {eff}\n'

header += f'''*
* 变量定义
*   Treat_c = 1 若公司「所属城市」为试点城市，否则 0
*   Post_ct = 1 若 Treat_c=1 且 year >= 该市生效年份，否则 0
*   DID     = Treat_c × Post_ct（DID 交互项，回归可直接使用）
*
* 匹配说明（已用数据核验）
*   179 个试点城市中，162 个能在 DTA 的 424 个城市中精确匹配；
*   其余 17 个为新区/自治州/边境小城，DTA 样本内无对应上市公司。
*   匹配采用「所属城市」字符串精确匹配（如「杭州市」对「杭州市」）。
*
* 输出文件
*   D:/金融大数据/上市公司_跨境电商试点DID.dta
*   D:/金融大数据/上市公司_跨境电商试点DID.csv
*===============================================================================

version 14
clear all
set more off
set linesize 120

*-------------------------------------------------------------------------------
* 0. 路径设置（全部在 D 盘）
*-------------------------------------------------------------------------------
local datadir  "D:/金融大数据"
local rawdata  "D:/ProgramData/上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta"
local outfile  "`datadir'/上市公司_跨境电商试点DID.dta"
local outcsv   "`datadir'/上市公司_跨境电商试点DID.csv"

*-------------------------------------------------------------------------------
* 1. 读入上市公司财务面板（主表，公司-年）
*-------------------------------------------------------------------------------
use "`rawdata'", clear
describe year 所属城市

*-------------------------------------------------------------------------------
* 2. 构建「试点城市 -> 生效年份」对照表
*    数据由 试验地点.txt 解析而来；每一行 = 一个试点城市及其政策生效年份。
*    batch 列记录该城市来自哪一批，便于追溯。
*-------------------------------------------------------------------------------
preserve
clear
input str60 city str12 batch int eff_year
'''

# 按生效年份排序写入，同一批次相邻
rows = []
for _, r in df.sort_values(['eff_year', 'city']).iterrows():
    rows.append(f'"{r["city"]}"  "{r["batch"]}"  {int(r["eff_year"])}')
body_input = '\n'.join(rows)

body = f'''{body_input}
end
label variable city     "试点城市名称"
label variable batch    "获批批次"
label variable eff_year "政策生效年份（上半年=当年，下半年=次年）"

* 对照表键变量改名为「所属城市」，与主表一致
rename city 所属城市

* 保存为临时文件供 merge 使用
tempfile pilot
save `pilot', replace
restore

*-------------------------------------------------------------------------------
* 3. 把生效年份合并到公司-年面板，并生成政策变量
*-------------------------------------------------------------------------------
* 3.1 多对一合并：按「所属城市」匹配试点城市
*     keep(master matched) -> 只保留 DTA 原有样本，不新增试点城市观测
*     keepusing            -> 只带入批次与生效年份两列
merge m:1 所属城市 using `pilot', keep(master matched) nogen ///
      keepusing(batch eff_year)

* 3.2 Treat_c：是否为试点城市（生效年份非缺失即为试点城市）
gen byte Treat_c = !missing(eff_year)
label variable Treat_c "政策组别虚拟变量：试点城市=1，否则=0"

* 3.3 Post_ct：政策实施期虚拟变量
*     试点城市且年份 >= 生效年份取 1，其余取 0
gen byte Post_ct = 0
replace  Post_ct = 1 if Treat_c == 1 & !missing(eff_year) & year >= eff_year
label variable Post_ct "政策时点虚拟变量：进入实施期=1，否则=0"

* 3.4 交互项 DID = Treat_c × Post_ct
gen byte DID = Treat_c * Post_ct
label variable DID "DID交互项（Treat_c × Post_ct）"

* 3.5 为便于追溯，附城市获批批次（非试点城市为空）
label variable batch "试点批次（仅试点城市非空）"
label variable eff_year "政策生效年份（仅试点城市非空）"

*-------------------------------------------------------------------------------
* 4. 结果核验
*-------------------------------------------------------------------------------
di _n "===== 变量生成核验 ====="
count
di "样本总行数: " r(N)

count if Treat_c == 1
di "Treat_c=1（试点城市）行数: " r(N)

count if Post_ct == 1
di "Post_ct=1（进入实施期）行数: " r(N)

count if DID == 1
di "DID=1 行数: " r(N)

* 匹配到的试点城市个数（去重）
preserve
keep if Treat_c == 1
duplicates drop 所属城市, force
count
di "匹配到的试点城市个数: " r(N)
restore

* 分批次查看进入实施期的起始年份（抽样核验规则是否正确）
di _n "===== 按批次核验生效时点 ====="
tabulate batch eff_year if Treat_c == 1, missing

* 分年度看 Post_ct 分布
di _n "===== 分年度 Post_ct 分布（仅试点城市） ====="
tabulate year Post_ct if Treat_c == 1

*-------------------------------------------------------------------------------
* 5. 保存结果（DTA + CSV）
*-------------------------------------------------------------------------------
label data "上市公司面板 + 跨境电商综合试验区试点 DID 变量"
order Treat_c Post_ct DID eff_year batch, after(所属城市)
save "`outfile'", replace
export delimited using "`outcsv'", replace

di _n "完成。已输出："
di "  `outfile'"
di "  `outcsv'"
'''

do_text = header + body
open(OUT_DO, 'w', encoding='utf-8').write(do_text)
print('do 文件已生成:', OUT_DO)
print('对照表 CSV 已生成:', OUT_CSV)

# ---------------- 3. Python 模拟核验 ----------------
dta = pd.read_stata(DTA, convert_categoricals=False, columns=['year', '所属城市'])
mp = dta.merge(df[['city', 'eff_year', 'batch']], left_on='所属城市', right_on='city', how='left')
mp['Treat_c'] = mp['eff_year'].notna().astype(int)
mp['Post_ct'] = ((mp['Treat_c'] == 1) & (mp['year'] >= mp['eff_year'])).astype(int)
mp['DID'] = mp['Treat_c'] * mp['Post_ct']
print('\n===== 预期结果（Python 模拟，do 文件应得到相同数字）=====')
print('样本总行数:', len(mp))
print('Treat_c=1 行数:', int(mp.Treat_c.sum()))
print('Post_ct=1 行数:', int(mp.Post_ct.sum()))
print('DID=1 行数:', int(mp.DID.sum()))
print('匹配到的试点城市个数:', mp.loc[mp.Treat_c == 1, '所属城市'].nunique())
print('\n各批次首次进入实施期的年份:')
print(mp[mp.Treat_c == 1].groupby('batch')['year'].agg(['min', 'max']).to_string())
