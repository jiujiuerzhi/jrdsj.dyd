# -*- coding: utf-8 -*-
"""把异质性分析结果、稳健性检验结果生成三线表格式 HTML。
三线表：仅顶线、表头线、底线，无竖线、无底色。"""
import pandas as pd

het = pd.read_csv(r'D:\金融大数据\异质性分析结果.csv')
rob = pd.read_csv(r'D:\金融大数据\稳健性检验结果.csv')


def s_of(x):
    return '' if pd.isna(x) else str(x)


def coef_cell(b, se, star):
    return f"{b:.4f}{s_of(star)}<br>({se:.4f})"


# ---- 异质性表：按维度分块，维度名单独占一行 ----
het_html = ''
for dim, grp in het.groupby('维度', sort=False):
    het_html += f'<tr class="dimrow"><td colspan="4">{dim}</td></tr>'
    for _, r in grp.iterrows():
        het_html += (f'<tr><td>{r["分组"]}</td>'
                     f'<td>{coef_cell(r["did系数"], r["标准误"], r["星号"])}</td>'
                     f'<td>{r["t值"]:.2f}</td><td>{int(r["N"])}</td></tr>')

# ---- 稳健性表 ----
rob_html = ''
for _, r in rob.iterrows():
    rob_html += (f'<tr><td>{r["设定"]}</td>'
                 f'<td>{coef_cell(r["did系数"], r["标准误"], r["星号"])}</td>'
                 f'<td>{r["t值"]:.2f}</td><td>{int(r["N"])}</td></tr>')

STYLE = '''<style>
  body{font-family:"Times New Roman","Microsoft YaHei",sans-serif;margin:32px;color:#000;font-size:14px;}
  .cap{font-size:14px;font-weight:bold;margin:18px 0 10px;text-align:center;}
  table{border-collapse:collapse;width:100%;max-width:880px;margin:0 auto;font-size:14px;}
  thead th{border-top:1.5px solid #000;border-bottom:1px solid #000;padding:6px 12px;text-align:center;font-weight:normal;}
  tbody td{border:none;padding:5px 12px;text-align:center;}
  tbody tr:last-child td{border-bottom:1.5px solid #000;}
  tbody td:first-child{text-align:left;}
  tbody tr.dimrow td{text-align:left;font-weight:bold;padding-top:9px;}
  .note{font-size:12px;line-height:1.8;max-width:880px;margin:12px auto 0;}
</style>'''

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>异质性与稳健性检验结果（三线表）</title>
{STYLE}
</head>
<body>
<div class="cap">表2 异质性分析（被解释变量：ROA）</div>
<table>
<thead>
<tr><th>分组</th><th>CBEC×Post</th><th>t 值</th><th>样本量</th></tr>
</thead>
<tbody>
{het_html}
</tbody>
</table>
<p class="note">
注：***、**、* 分别表示 1%、5%、10% 显著；括号内为企业聚类稳健标准误。各回归均控制 size、lev、growth、tobinq、cashflow、board、indep、top1、listage、firmage 及企业/年份双向固定效应。<br>
规模按企业样本期内 size 均值的中位数分组；地区中东部=region2、中部=region1、西部=region0；制造业=行业代码 C 开头。
</p>

<div class="cap">表3 稳健性检验（被解释变量：ROA）</div>
<table>
<thead>
<tr><th>设定</th><th>CBEC×Post</th><th>t 值</th><th>样本量</th></tr>
</thead>
<tbody>
{rob_html}
</tbody>
</table>
<p class="note">
注：***、**、* 分别表示 1%、5%、10% 显著；括号内为聚类稳健标准误（默认按企业聚类）。<br>
"被解释变量提前一期"指用下一期 ROA 检验政策的滞后效应；"剔除政策生效当年"去除 eff_year 当年观测；"剔除直辖市"去除北京、上海、天津、重庆；"按城市聚类"改用城市层面聚类标准误。<br>
结论：7 种设定下核心系数均为负，除替换 ROE 为边缘显著（*）外均高度显著，基准回归结论稳健。
</p>
</body>
</html>'''

with open(r'D:\金融大数据\表2-3_异质性与稳健性检验_ROA.html', 'w', encoding='utf-8') as f:
    f.write(html)
print('saved: 表2-3_异质性与稳健性检验_ROA.html（三线表）')
