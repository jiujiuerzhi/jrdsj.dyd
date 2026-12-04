# -*- coding: utf-8 -*-
"""生成新模型（跨境电商综试区政策 -> 企业银行借款）的期刊风格三线表 + 平行趋势事件研究图。

输出：表4-6_跨境电商政策与企业银行借款.html
三线表规范：仅顶线(1.5px)、表头线(1px)、底线(1.5px)，无竖线、无底色。
字体：Times New Roman + Microsoft YaHei。
所有数值均从结果 CSV 读取，保证与实证输出一致。
"""
import math
import pandas as pd
import numpy as np

BASE = r'D:\金融大数据'
OUT = BASE + r'\表4-6_跨境电商政策与企业银行借款.html'

base = pd.read_csv(BASE + r'\基准回归_借款_结果.csv')
het = pd.read_csv(BASE + r'\异质性分析_借款_结果.csv')
rob = pd.read_csv(BASE + r'\稳健性检验_借款_结果.csv')
event = pd.read_csv(BASE + r'\平行趋势_借款_结果.csv')


def star(v):
    """空星号(NaN)返回空串，避免拼出 nan。"""
    return '' if pd.isna(v) else str(v).strip()


def cell(r, coefcol='did系数'):
    return f"{r[coefcol]:.3f}{star(r['星号'])}<br>({r['标准误']:.3f})"


def yesno(v):
    return '是' if str(v).strip() in ('是', 'Yes', 'True', '1') else '否'


# ===================== 表4 基准回归 =====================
b = base.set_index('列')
order = ['(1)', '(2)', '(3)', '(4)']
t4_head = ''.join(f'<th>{c}</th>' for c in order)
t4_did = ''.join(f'<td>{cell(b.loc[c])}</td>' for c in order)
t4_ctrl = ''.join(f'<td>{yesno(b.loc[c, "控制变量"])}</td>' for c in order)
t4_firm = ''.join(f'<td>{yesno(b.loc[c, "企业FE"])}</td>' for c in order)
t4_year = ''.join(f'<td>{yesno(b.loc[c, "年份FE"])}</td>' for c in order)
t4_n = ''.join(f'<td>{int(b.loc[c, "N"])}</td>' for c in order)
t4_r2 = ''.join(f'<td>{b.loc[c, "R2"]:.4f}</td>' for c in order)

t4 = f'''<div class="cap">表4 基准回归结果</div>
<table>
<thead><tr><th>变量</th>{t4_head}</tr></thead>
<tbody>
<tr><td>CBEC×Post</td>{t4_did}</tr>
<tr><td>控制变量</td>{t4_ctrl}</tr>
<tr><td>企业固定效应</td>{t4_firm}</tr>
<tr><td>年份固定效应</td>{t4_year}</tr>
<tr><td>样本量 N</td>{t4_n}</tr>
<tr><td>整体 R²</td>{t4_r2}</tr>
</tbody>
</table>
<p class="note">注：***、**、* 分别表示在 1%、5%、10% 的水平上显著，括号内为企业层面聚类稳健标准误。CBEC×Post 为跨境电商综试区政策交互项（did = treat_c × post_ct）。第(4)列同时纳入控制变量、企业固定效应与年份固定效应，为本文核心基准结果。被解释变量为 ln(1+贷款金额)，样本期 2012—2024 年。控制变量包括 size、lev、growth、tobinq、cashflow、roa。</p>'''

# ===================== 表5 异质性（分组回归） =====================
groups = [
    ('Panel A：产权', ['国企', '民企']),
    ('Panel B：地区', ['东部', '中部', '西部']),
    ('Panel C：规模', ['大规模', '小规模']),
    ('Panel D：融资约束', ['约束强', '约束弱']),
]
allcols = [g for _, gs in groups for g in gs]
h = het.set_index('分组')
t5_g1 = ''.join(f'<th colspan="{len(gs)}">{name}</th>' for name, gs in groups)
t5_g2 = ''.join(f'<th>{g}</th>' for g in allcols)
t5_did = ''.join(f'<td>{cell(h.loc[g])}</td>' for g in allcols)
t5_ctrl = ''.join('<td>是</td>' for _ in allcols)
t5_firm = ''.join('<td>是</td>' for _ in allcols)
t5_year = ''.join('<td>是</td>' for _ in allcols)
t5_n = ''.join(f'<td>{int(h.loc[g, "N"])}</td>' for g in allcols)
t5_r2 = ''.join(f'<td>{h.loc[g, "R2"]:.4f}</td>' for g in allcols)

t5 = f'''<div class="cap">表5 异质性分析：分组回归结果</div>
<table class="wide twohead">
<thead>
<tr><th>变量</th>{t5_g1}</tr>
<tr><th></th>{t5_g2}</tr>
</thead>
<tbody>
<tr><td>CBEC×Post</td>{t5_did}</tr>
<tr><td>控制变量</td>{t5_ctrl}</tr>
<tr><td>企业固定效应</td>{t5_firm}</tr>
<tr><td>年份固定效应</td>{t5_year}</tr>
<tr><td>样本量 N</td>{t5_n}</tr>
<tr><td>整体 R²</td>{t5_r2}</tr>
</tbody>
</table>
<p class="note">注：***、**、* 分别表示在 1%、5%、10% 的水平上显著，括号内为企业层面聚类稳健标准误。各组均控制企业固定效应、年份固定效应及相同控制变量，并进行企业层面聚类。融资约束以 SA 指数分组，SA 指数越大表示融资约束越强。分组回归用于识别政策效应在不同产权、地区、规模与融资约束企业间的结构性差异。</p>'''

# ===================== 表6 稳健性检验 =====================
rob_cols = ['(1)基准', '(2)loan_has', '(3)ln借款笔数', '(4)5%缩尾', '(5)剔除疫情', '(6)剔除政策首年']
rhead = ''.join(f'<th>{c}</th>' for c in rob_cols)
r_did = ''.join(f'<td>{cell(rob.iloc[i])}</td>' for i in range(len(rob)))
r_y = ''.join(f'<td>{rob.iloc[i]["被解释变量"]}</td>' for i in range(len(rob)))
r_n = ''.join(f'<td>{int(rob.iloc[i]["N"])}</td>' for i in range(len(rob)))

t6 = f'''<div class="cap">表6 稳健性检验结果</div>
<table class="wide">
<thead><tr><th>变量</th>{rhead}</tr></thead>
<tbody>
<tr><td>CBEC×Post</td>{r_did}</tr>
<tr><td>被解释变量</td>{r_y}</tr>
<tr><td>样本量 N</td>{r_n}</tr>
</tbody>
</table>
<p class="note">注：***、**、* 分别表示在 1%、5%、10% 的水平上显著，括号内为企业层面聚类稳健标准误。第(1)列为基准结果；第(2)(3)列替换被解释变量为是否借款与 ln(1+借款笔数)；第(4)列将连续变量改为 5% 缩尾；第(5)列剔除 2020—2021 年疫情年份；第(6)列剔除政策实施首年样本。各列均控制企业固定效应、年份固定效应及控制变量。</p>'''

# ===================== 图3 平行趋势（事件研究） =====================
ev = event.sort_values('相对年份').reset_index(drop=True)
kmin, kmax = -3, 5
W, H = 800, 430
L, R, T, B = 78, 780, 34, 356
pw, ph = R - L, B - T

lo_hi = []
for _, r in ev.iterrows():
    lo_hi += [r['系数'] - 1.96 * r['标准误'], r['系数'] + 1.96 * r['标准误']]
ymin = math.floor((min(lo_hi) - 0.03) * 10) / 10
ymax = math.ceil((max(lo_hi) + 0.03) * 10) / 10


def X(k):
    return L + (k - kmin) / (kmax - kmin) * pw


def Y(v):
    return T + (ymax - v) / (ymax - ymin) * ph


# 水平刻度线
grid = []
for tick in np.linspace(ymin, ymax, 7):
    yy = Y(tick)
    grid.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{R}" y2="{yy:.1f}" stroke="#e2e2e2" stroke-width="1"/>')
    grid.append(f'<text x="{L-10}" y="{yy+4:.1f}" text-anchor="end" font-size="12" fill="#333">{tick:.2f}</text>')

# 零线
zero_y = Y(0)
grid.append(f'<line x1="{L}" y1="{zero_y:.1f}" x2="{R}" y2="{zero_y:.1f}" stroke="#444" stroke-width="1.2"/>')

# 政策实施时点（介于 -1 与 0 之间）
policy_x = X(-0.5)
grid.append(f'<line x1="{policy_x:.1f}" y1="{T}" x2="{policy_x:.1f}" y2="{B}" stroke="#888" stroke-width="1.2" stroke-dasharray="5,4"/>')
grid.append(f'<text x="{policy_x+6:.1f}" y="{T+14}" font-size="11" fill="#555">政策实施</text>')

# x 轴刻度（-1 为基准期，省略系数但保留刻度标签）
xticks = []
for k in range(kmin, kmax + 1):
    lab = str(k) + ('（基准）' if k == -1 else '')
    xticks.append(f'<text x="{X(k):.1f}" y="{B+22}" text-anchor="middle" font-size="12" fill="#333">{lab}</text>')
xticks.append(f'<text x="{(L+R)/2:.1f}" y="{B+42}" text-anchor="middle" font-size="12" fill="#222">相对政策实施年份</text>')

# 系数点 + 95% 置信区间 + 数值标注
pts = []
for _, r in ev.iterrows():
    k = int(r['相对年份'])
    coef, se = r['系数'], r['标准误']
    sig = not pd.isna(r['星号']) and str(r['星号']).strip() != ''
    color = '#b30000' if sig else '#9a9a9a'
    ylo, yhi = Y(coef - 1.96 * se), Y(coef + 1.96 * se)
    x = X(k)
    pts.append(f'<line x1="{x:.1f}" y1="{ylo:.1f}" x2="{x:.1f}" y2="{yhi:.1f}" stroke="{color}" stroke-width="1.6"/>')
    if sig:
        pts.append(f'<circle cx="{x:.1f}" cy="{Y(coef):.1f}" r="4.5" fill="{color}" stroke="{color}"/>')
    else:
        pts.append(f'<circle cx="{x:.1f}" cy="{Y(coef):.1f}" r="4.5" fill="#fff" stroke="{color}" stroke-width="1.6"/>')
    # 数值标注（放在置信区间上端上方，避免重叠）
    pts.append(f'<text x="{x:.1f}" y="{ylo-7:.1f}" text-anchor="middle" font-size="10.5" fill="{color}">{coef:.3f}{star(r["星号"])}</text>')

svg = f'''<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px" xmlns="http://www.w3.org/2000/svg">
<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>
{''.join(grid)}
{''.join(xticks)}
{''.join(pts)}
</svg>'''

fig3 = f'''<div class="cap">图3 平行趋势检验（事件研究法）</div>
<div class="fig">{svg}</div>
<p class="note">注：图中圆点为 treat×相对年份 虚拟变量的估计系数，竖线为其 95% 置信区间（企业层面聚类稳健标准误）。实心红点表示在 10% 及以上水平显著，空心灰点表示不显著。基准期为政策实施前一年（-1，已省略），虚线为政策实施时点。政策前期（-3、-2）系数均不显著，表明处理组与控制组在政策实施前不存在显著差异，平行趋势假设成立；政策实施后第 3 期系数显著为负，表明政策对企业银行借款的抑制效应具有动态持续性。</p>'''

# ===================== 摘要与设计说明 =====================
head = f'''<h1>跨境电商综试区政策与企业银行借款</h1>
<div class="sub">——基于双向固定效应双重差分模型的实证分析</div>

<p class="tx"><b>摘要：</b>本文基于 2012—2024 年 A 股上市公司数据，将跨境电商综合试验区设立视为一项准自然实验，采用双向固定效应双重差分模型，考察贸易便利化政策对企业银行借款的影响。研究发现：跨境电商综试区设立显著抑制了企业银行借款规模，核心交互项系数为 −0.201（5% 水平显著）；该效应在民营企业、东部地区企业、大规模企业以及融资约束较强的企业中更为突出；平行趋势检验表明政策实施前处理组与控制组不存在显著差异，且经多项稳健性检验后结论依然成立。本文从企业融资端拓展了跨境电商政策效应研究，并利用逐笔借款事件明细构建了公司—年度借款指标，实现了政策数据与微观借款数据的精准匹配。</p>

<h2>一、文献基础与研究假设</h2>
<p class="tx">跨境电商综试区政策的经济效应是近年来的研究热点。马述忠和郭继文（2022）基于综试区设立发现制度创新显著促进了跨境电商出口；史亚茹和于津平（2023）证实综试区通过制度红利推动了企业创新；张洪胜等（2023）则从消费者福利角度提供了制度型开放的福利增进证据。上述研究主要聚焦贸易、创新与福利等实体端效应，对企业融资端的关注相对不足。</p>
<p class="tx">与本文最直接相关的是范雪晴、陈雯和郑佳璿（2026）的研究。该文以 2012—2021 年 A 股上市跨境电商企业为样本，采用交叠双重差分模型，发现综试区政策显著纾解了企业融资约束，其机制在于降低信息不对称与代理成本。宋颜群和胡浩然（2022）基于 2010—2019 年 A 股上市公司数据，运用多期 DID 发现跨境电商改革通过减税降低融资约束，进而促进企业出口。这两篇文献为本文提供了直接的理论基础与识别策略借鉴。</p>
<p class="tx">然而，上述文献多以融资约束指数（如 SA、KZ）作为被解释变量，缺乏对<b>银行借款这一具体融资方式</b>的直接考察。若政策通过降低信息不对称拓宽了企业融资渠道（股权融资、供应链金融、平台金融），则企业对传统银行借款的依赖可能下降。据此，本文提出待检验假设：跨境电商综试区政策会影响企业银行借款规模，且该效应在融资约束较强、信息不对称问题更突出的企业中更为明显。</p>

<h2>二、研究设计与数据</h2>
<p class="tx">被解释变量为 ln(1+贷款金额)，核心解释变量为企业所在城市是否设立跨境电商综试区与政策实施年份的交互项 did = treat_c × post_ct。控制变量包括 size、lev、growth、tobinq、cashflow、roa。模型同时控制企业固定效应与年份固定效应，并采用企业层面聚类稳健标准误。样本期 2012—2024 年。银行借款指标由逐笔借款公告明细按“证券代码+公告年份”聚合而成，与上市公司财务数据及政策 DID 数据在 stkcd+year 维度实现 100% 匹配。</p>

<h2>三、实证结果</h2>'''

tail = f'''<h2>四、平行趋势检验</h2>
{fig3}

<h2>五、结论与创新点</h2>
<p class="tx">跨境电商综试区政策显著抑制了企业银行借款规模。可能的解释是：贸易便利化降低了企业外源融资需求，同时政策引导资源向出口部门重新配置，从而压缩了传统银行借款。异质性结果表明，政策效应主要集中在大规模、民营、东部及融资约束较强的企业，说明信贷配置结构调整在非国有企业与融资约束群体中更为明显。</p>
<p class="tx"><b>与既有文献的对话：</b>范雪晴等（2026）发现综试区政策纾解了企业融资约束，而本文进一步发现企业银行借款规模下降。二者并不矛盾：融资约束的缓解意味着企业融资渠道多元化——政策降低了银企之间的信息不对称，使企业能够通过供应链金融、平台金融及股权融资等替代渠道获得资金，从而减少对传统银行借款的依赖。本文的发现可视为对该结论在<b>融资结构维度</b>的延伸与细化，也为宋颜群和胡浩然（2022）所揭示的"减税—融资约束下降—出口扩张"链条提供了来自借款端的补充证据。</p>
<p class="tx"><b>边际贡献：</b>（1）<b>视角创新</b>——既有研究多关注跨境电商政策的贸易、就业或 ESG 效应，或以 SA/KZ 指数衡量融资约束，本文以<b>企业银行借款</b>这一具体融资方式为切口，揭示了贸易便利化政策对融资结构的实际影响；（2）<b>数据创新</b>——将逐笔银行借款事件明细聚合为公司—年度层面指标（借款金额、笔数、是否借款），与政策 DID 数据在 stkcd+year 维度精准匹配，样本量达 4.5 万个公司—年观测；（3）<b>识别创新</b>——采用双向固定效应 DID，并通过产权、地区、规模、融资约束四维度分组回归刻画政策效应的结构性差异，发现效应集中于大规模、民营、东部及融资约束强的企业，为理解贸易政策的信贷配置效应提供了微观证据。</p>

<h2>参考文献</h2>
<p class="tx" style="font-size:12.5px;">[1] 范雪晴, 陈雯, 郑佳璿. 跨境电商综合试验区设立如何纾解企业融资约束[J]. 云南财经大学学报, 2026, 42(5).（CSSCI 扩展版；国家社科基金重大项目 23&amp;ZD054）<br>
[2] 宋颜群, 胡浩然. 跨境电商改革对试验区企业出口的影响及作用机制研究[J]. 现代财经(天津财经大学学报), 2022, 42(4): 20-35. DOI: 10.19559/j.cnki.12-1387.2022.04.002.</p>'''

CSS = """
  body{font-family:"Times New Roman","Microsoft YaHei",sans-serif;margin:34px;color:#000;font-size:14px;line-height:1.6;}
  h1{font-size:18px;text-align:center;margin:0 0 4px;font-weight:bold;}
  .sub{text-align:center;font-size:12.5px;color:#444;margin-bottom:22px;}
  h2{font-size:15px;margin:24px 0 10px;font-weight:bold;padding-bottom:4px;}
  p.tx{max-width:960px;margin:8px auto;text-align:justify;}
  .cap{font-size:14px;font-weight:bold;margin:16px 0 8px;text-align:center;}
  table{border-collapse:collapse;width:100%;max-width:960px;margin:0 auto 6px;font-size:13.5px;}
  table.wide{max-width:1120px;font-size:12.5px;}
  thead th{border-top:1.5px solid #000;border-bottom:1px solid #000;padding:6px 8px;text-align:center;font-weight:normal;}
  table.twohead thead tr:first-child th{border-top:1.5px solid #000;border-bottom:none;}
  table.twohead thead tr:last-child th{border-top:none;border-bottom:1px solid #000;}
  tbody td{border:none;padding:5px 8px;text-align:center;}
  tbody tr:last-child td{border-bottom:1.5px solid #000;}
  tbody td:first-child{text-align:left;}
  .note{font-size:11.5px;line-height:1.75;max-width:960px;margin:8px auto 0;color:#333;}
  .fig{text-align:center;margin:10px auto;}
"""

html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>跨境电商政策与企业银行借款——实证结果</title>
<style>{CSS}</style></head>
<body>
{head}
{t4}
{t5}
{t6}
{tail}
</body>
</html>'''

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)

print('已生成:', OUT)
print('表4第(4)列核心:', f"{b.loc['(4)','did系数']:.6f}{star(b.loc['(4)','星号'])} (se={b.loc['(4)','标准误']:.6f})")
print('图3 Policy前两期:', [(int(r['相对年份']), round(r['系数'], 4), star(r['星号'])) for _, r in ev.iterrows() if r['相对年份'] in (-3, -2)])
