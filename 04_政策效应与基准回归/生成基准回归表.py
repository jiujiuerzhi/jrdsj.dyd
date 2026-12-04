# -*- coding: utf-8 -*-
"""按老师要求的三线表格式生成基准回归表 HTML（4列递进）。被解释变量 ROA。
三线表：仅顶线、表头线、底线，无竖线、无底色。"""
import pandas as pd

res = pd.read_csv(r'D:\金融大数据\基准回归_结果_ROA.csv')
order = ['(1)', '(2)', '(3)', '(4)']  # 列顺序
res = res.set_index('列').loc[order]


def coef_cell(row):
    star = '' if pd.isna(row['星号']) else str(row['星号'])
    return f"{row['did系数']:.4f}{star}<br>({row['标准误']:.4f})"


cols_html = ''.join(f'<th>{c}</th>' for c in order)
did_row = ''.join(f'<td>{coef_cell(res.loc[c])}</td>' for c in order)
ctrl_row = ''.join(f'<td>{res.loc[c,"控制变量"]}</td>' for c in order)
year_row = ''.join(f'<td>{res.loc[c,"年份FE"]}</td>' for c in order)
firm_row = ''.join(f'<td>{res.loc[c,"企业FE"]}</td>' for c in order)
n_row = ''.join(f'<td>{int(res.loc[c,"N"])}</td>' for c in order)
r2_row = ''.join(f'<td>{res.loc[c,"R2"]:.4f}</td>' for c in order)

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>基准回归结果（三线表）</title>
<style>
  body{{font-family:"Times New Roman","Microsoft YaHei",sans-serif;margin:32px;color:#000;font-size:14px;}}
  .cap{{font-size:14px;font-weight:bold;margin-bottom:10px;text-align:center;}}
  table{{border-collapse:collapse;width:100%;max-width:880px;margin:0 auto;font-size:14px;}}
  thead th{{border-top:1.5px solid #000;border-bottom:1px solid #000;padding:6px 12px;text-align:center;font-weight:normal;}}
  tbody td{{border:none;padding:5px 12px;text-align:center;}}
  tbody tr:last-child td{{border-bottom:1.5px solid #000;}}
  tbody td:first-child{{text-align:left;}}
</style>
</head>
<body>
<div class="cap">表1 基准回归结果（被解释变量：ROA）</div>
<table>
<thead>
<tr><th>变量</th>{cols_html}</tr>
</thead>
<tbody>
<tr><td>CBEC×Post</td>{did_row}</tr>
<tr><td>控制变量</td>{ctrl_row}</tr>
<tr><td>年份固定效应</td>{year_row}</tr>
<tr><td>企业固定效应</td>{firm_row}</tr>
<tr><td>样本量</td>{n_row}</tr>
<tr><td>R²</td>{r2_row}</tr>
</tbody>
</table>
<p style="font-size:12px;line-height:1.8;max-width:880px;margin:12px auto 0;">
注：***、**、* 分别表示在 1%、5%、10% 的水平上显著，括号内为企业聚类稳健标准误。<br>
CBEC×Post 为跨境电商综试区政策交互项（did=treat_c×post_ct）；第(4)列同时纳入控制变量、企业固定效应与年份固定效应，为核心结果。<br>
被解释变量为 ROA（1%–99% 缩尾）；样本为上市公司。控制变量含 size、lev、growth、tobinq、cashflow、board、indep、top1、listage、firmage；soe 因在企业内不随时间变化被企业固定效应吸收，未纳入。
</p>
</body>
</html>'''

with open(r'D:\金融大数据\表1_基准回归结果_ROA.html', 'w', encoding='utf-8') as f:
    f.write(html)
print('saved: 表1_基准回归结果_ROA.html（三线表）')
print("第(4)列核心:", f"{res.loc['(4)','did系数']}{res.loc['(4)','星号']} ({res.loc['(4)','标准误']})")
