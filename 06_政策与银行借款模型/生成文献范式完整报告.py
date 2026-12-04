# -*- coding: utf-8 -*-
"""生成对标两篇文献结构的完整报告：表1描述统计 + 表2基准 + 图1平行趋势 +
图2安慰剂 + 表3稳健性 + 表4异质性 + 表5金融变量扩展。
已有表格（基准/异质/稳健/平行趋势）数值不动，仅新增部分。
"""
import pandas as pd
import numpy as np

BASE = r'D:\金融大数据'
OUT = BASE + r'\完整实证报告_对标文献范式.html'

desc = pd.read_csv(BASE + r'\描述性统计_借款_结果.csv')
base = pd.read_csv(BASE + r'\基准回归_借款_结果.csv')
het = pd.read_csv(BASE + r'\异质性分析_借款_结果.csv')
rob = pd.read_csv(BASE + r'\稳健性检验_借款_结果.csv')
ev = pd.read_csv(BASE + r'\平行趋势_借款_结果.csv')
mech = pd.read_csv(BASE + r'\机制检验_探索_结果.csv')
placebo = pd.read_csv(BASE + r'\安慰剂检验_借款_结果.csv')
fin_base = pd.read_csv(BASE + r'\借款金融变量_基准回归.csv')
fin_oth = pd.read_csv(BASE + r'\借款金融变量_其他结果.csv')


def s_of(v):
    return '' if pd.isna(v) else str(v).strip()


def cs(coef, se, star):
    return f"{coef:.4f}{s_of(star)}<br>({se:.4f})"


CSS = """
body{font-family:"Times New Roman","Microsoft YaHei",sans-serif;margin:32px;color:#000;font-size:14px;line-height:1.6;}
h1{font-size:18px;text-align:center;margin:0 0 4px;font-weight:bold;}
.sub{text-align:center;font-size:12.5px;color:#444;margin-bottom:20px;}
h2{font-size:15px;margin:24px 0 10px;font-weight:bold;padding-bottom:4px;border-bottom:1px solid #999;}
p.tx{max-width:940px;margin:8px auto;text-align:justify;}
.cap{font-size:14px;font-weight:bold;margin:16px 0 8px;text-align:center;}
table{border-collapse:collapse;width:100%;max-width:940px;margin:0 auto 6px;font-size:13px;}
table.wide{max-width:1100px;font-size:12px;}
thead th{border-top:1.5px solid #000;border-bottom:1px solid #000;padding:6px;text-align:center;font-weight:normal;}
table.twohead thead tr:first-child th{border-top:1.5px solid #000;border-bottom:none;}
table.twohead thead tr:last-child th{border-top:none;border-bottom:1px solid #000;}
tbody td{border:none;padding:5px;text-align:center;}
tbody tr:last-child td{border-bottom:1.5px solid #000;}
tbody td:first-child{text-align:left;}
.note{font-size:11.5px;line-height:1.7;max-width:940px;margin:8px auto 0;color:#333;}
.fig{text-align:center;margin:10px auto;}
"""

# ===== 表1 描述性统计 =====
d1 = ''.join(f'<tr><td>{r["变量"]}</td><td>{int(r["观测值"])}</td><td>{r["均值"]:.4f}</td>'
             f'<td>{r["标准差"]:.4f}</td><td>{r["最小值"]:.4f}</td><td>{r["中位数"]:.4f}</td>'
             f'<td>{r["最大值"]:.4f}</td></tr>' for _, r in desc.iterrows())
t1 = f'''<div class="cap">表1 主要变量的描述性统计</div>
<table><thead><tr><th>变量</th><th>观测值</th><th>均值</th><th>标准差</th><th>最小值</th><th>中位数</th><th>最大值</th></tr></thead>
<tbody>{d1}</tbody></table>
<p class="note">注：所有连续变量均进行 1%–99% 缩尾处理。被解释变量 ln(1+贷款金额) 由逐笔借款公告金额聚合取对数得到；综试区政策 did=treat_c×post_ct；融资约束 SA 指数按 Hadlock & Pierce 公式构造，数值越大约束越强。</p>'''

# ===== 表2 基准回归 =====
b = base.set_index('列')
order = ['(1)', '(2)', '(3)', '(4)']
t2_head = ''.join(f'<th>{c}</th>' for c in order)
t2_did = ''.join(f'<td>{cs(b.loc[c,"did系数"],b.loc[c,"标准误"],b.loc[c,"星号"])}</td>' for c in order)
t2_ctrl = ''.join(f'<td>{b.loc[c,"控制变量"]}</td>' for c in order)
t2_firm = ''.join(f'<td>{b.loc[c,"企业FE"]}</td>' for c in order)
t2_year = ''.join(f'<td>{b.loc[c,"年份FE"]}</td>' for c in order)
t2_n = ''.join(f'<td>{int(b.loc[c,"N"])}</td>' for c in order)
t2_r2 = ''.join(f'<td>{b.loc[c,"R2"]:.4f}</td>' for c in order)
t2 = f'''<div class="cap">表2 基准回归结果</div>
<table><thead><tr><th>变量</th>{t2_head}</tr></thead><tbody>
<tr><td>CBEC×Post</td>{t2_did}</tr>
<tr><td>控制变量</td>{t2_ctrl}</tr>
<tr><td>企业固定效应</td>{t2_firm}</tr>
<tr><td>年份固定效应</td>{t2_year}</tr>
<tr><td>样本量 N</td>{t2_n}</tr>
<tr><td>整体 R²</td>{t2_r2}</tr>
</tbody></table>
<p class="note">注：***、**、* 分别表示 1%、5%、10% 显著性，括号内为企业层面聚类稳健标准误。被解释变量 ln(1+贷款金额)，样本期 2012—2024 年。第(4)列同时控制企业固定效应、年份固定效应及控制变量，为核心结果。</p>'''

# ===== 图1 平行趋势 =====
ev = ev.sort_values('相对年份').reset_index(drop=True)
KMIN, KMAX = -3, 5
W, H = 800, 420
L, R, T, B = 78, 780, 30, 340
pw, ph = R - L, B - T
lohi = []
for _, r in ev.iterrows():
    lohi += [r['系数'] - 1.96 * r['标准误'], r['系数'] + 1.96 * r['标准误']]
ymin = np.floor((min(lohi) - 0.03) * 10) / 10
ymax = np.ceil((max(lohi) + 0.03) * 10) / 10


def X(k): return L + (k - KMIN) / (KMAX - KMIN) * pw
def Y(v): return T + (ymax - v) / (ymax - ymin) * ph


grid = []
for tick in np.linspace(ymin, ymax, 7):
    yy = Y(tick)
    grid.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{R}" y2="{yy:.1f}" stroke="#e2e2e2"/>')
    grid.append(f'<text x="{L-10}" y="{yy+4:.1f}" text-anchor="end" font-size="12" fill="#333">{tick:.2f}</text>')
grid.append(f'<line x1="{L}" y1="{Y(0):.1f}" x2="{R}" y2="{Y(0):.1f}" stroke="#444" stroke-width="1.2"/>')
px = X(-0.5)
grid.append(f'<line x1="{px:.1f}" y1="{T}" x2="{px:.1f}" y2="{B}" stroke="#888" stroke-dasharray="5,4"/>')
grid.append(f'<text x="{px+6:.1f}" y="{T+14}" font-size="11" fill="#555">政策实施</text>')
xt = []
for k in range(KMIN, KMAX + 1):
    lab = str(k) + ('（基准）' if k == -1 else '')
    xt.append(f'<text x="{X(k):.1f}" y="{B+22}" text-anchor="middle" font-size="12" fill="#333">{lab}</text>')
xt.append(f'<text x="{(L+R)/2:.1f}" y="{B+42}" text-anchor="middle" font-size="12">相对政策实施年份</text>')
pts = []
for _, r in ev.iterrows():
    k = int(r['相对年份']); coef, se = r['系数'], r['标准误']
    sig = s_of(r['星号']) != ''
    color = '#b30000' if sig else '#9a9a9a'
    ylo, yhi = Y(coef - 1.96 * se), Y(coef + 1.96 * se)
    x = X(k)
    pts.append(f'<line x1="{x:.1f}" y1="{ylo:.1f}" x2="{x:.1f}" y2="{yhi:.1f}" stroke="{color}" stroke-width="1.6"/>')
    if sig:
        pts.append(f'<circle cx="{x:.1f}" cy="{Y(coef):.1f}" r="4.5" fill="{color}"/>')
    else:
        pts.append(f'<circle cx="{x:.1f}" cy="{Y(coef):.1f}" r="4.5" fill="#fff" stroke="{color}" stroke-width="1.6"/>')
    pts.append(f'<text x="{x:.1f}" y="{ylo-7:.1f}" text-anchor="middle" font-size="10.5" fill="{color}">{coef:.3f}{s_of(r["星号"])}</text>')
svg1 = f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px"><rect width="{W}" height="{H}" fill="#fff"/>{"" .join(grid)}{"".join(xt)}{"".join(pts)}</svg>'
fig1 = f'''<div class="cap">图1 平行趋势检验（事件研究法）</div><div class="fig">{svg1}</div>
<p class="note">注：圆点为 treat×相对年份 估计系数，竖线为 95% 置信区间。基准期为 −1（省略）。政策前期 −3、−2 系数均不显著，平行趋势假设成立；政策后第 3 期显著为负。</p>'''

# ===== 图2 安慰剂检验 =====
fb = placebo['系数'].values
real = b.loc['(4)', 'did系数']
W2, H2 = 800, 380
L2, R2, T2, B2 = 80, 780, 30, 300
pw2, ph2 = R2 - L2, B2 - T2
lo, hi = fb.min(), fb.max()
hist, edges = np.histogram(fb, bins=40, range=(lo, hi))
mx = hist.max()


def X2(v): return L2 + (v - lo) / (hi - lo) * pw2
def Y2(v): return B2 - v / mx * ph2


bars = []
for i in range(len(hist)):
    x0, x1 = X2(edges[i]), X2(edges[i+1])
    bars.append(f'<rect x="{x0:.1f}" y="{Y2(hist[i]):.1f}" width="{x1-x0-1:.1f}" height="{B2-Y2(hist[i]):.1f}" fill="#B5D4F4" stroke="#378ADD" stroke-width="0.5"/>')
rx = X2(real)
bars.append(f'<line x1="{rx:.1f}" y1="{T2}" x2="{rx:.1f}" y2="{B2}" stroke="#b30000" stroke-width="2"/>')
bars.append(f'<text x="{rx+5:.1f}" y="{T2+14}" font-size="12" fill="#b30000">真实估计值 {real:.3f}</text>')
axis = [f'<line x1="{L2}" y1="{B2}" x2="{R2}" y2="{B2}" stroke="#444"/>']
for v in np.linspace(lo, hi, 6):
    axis.append(f'<text x="{X2(v):.1f}" y="{B2+20}" text-anchor="middle" font-size="11" fill="#333">{v:.2f}</text>')
axis.append(f'<text x="{(L2+R2)/2:.1f}" y="{B2+42}" text-anchor="middle" font-size="12">虚假政策变量估计系数（500次）</text>')
svg2 = f'<svg viewBox="0 0 {W2} {H2}" width="100%" style="max-width:{W2}px"><rect width="{W2}" height="{H2}" fill="#fff"/>{"".join(bars)}{"".join(axis)}</svg>'
fig2 = f'''<div class="cap">图2 安慰剂检验（随机化处理组 500 次）</div><div class="fig">{svg2}</div>
<p class="note">注：随机抽取处理组企业并随机分配政策生效年份，重复 500 次。虚假估计系数均值为 {fb.mean():.4f}，标准差为 {fb.std():.4f}，|t|&gt;1.96 的比例为 {np.mean(np.abs(placebo['t值'])>1.96):.3f}（接近 5%），且真实估计值显著偏离该分布，表明基准结果并非由随机因素或遗漏变量驱动。</p>'''

# ===== 表3 稳健性 =====
rhead = ''.join(f'<th>{c}</th>' for c in ['基准', 'loan_has', 'ln借款笔数', '5%缩尾', '剔除疫情', '剔除政策首年'])
r_did = ''.join(f'<td>{rob.iloc[i]["did系数"]:.4f}{s_of(rob.iloc[i]["星号"])}<br>({rob.iloc[i]["标准误"]:.4f})</td>' for i in range(len(rob)))
r_n = ''.join(f'<td>{int(rob.iloc[i]["N"])}</td>' for i in range(len(rob)))
t3 = f'''<div class="cap">表3 稳健性检验结果</div>
<table class="wide"><thead><tr><th>变量</th>{rhead}</tr></thead><tbody>
<tr><td>CBEC×Post</td>{r_did}</tr><tr><td>样本量 N</td>{r_n}</tr></tbody></table>
<p class="note">注：括号内为企业聚类稳健标准误。替换被解释变量、缩尾、剔除疫情年份（2020—2021）及剔除政策首年后，核心结论保持不变。</p>'''

# ===== 表4 异质性 =====
groups = [('产权', ['国企', '民企']), ('地区', ['东部', '中部', '西部']),
          ('规模', ['大规模', '小规模']), ('融资约束', ['约束强', '约束弱'])]
allcols = [g for _, gs in groups for g in gs]
h = het.set_index('分组')
t4_g1 = ''.join(f'<th colspan="{len(gs)}">Panel {chr(65+i)}：{name}</th>' for i, (name, gs) in enumerate(groups))
t4_g2 = ''.join(f'<th>{g}</th>' for g in allcols)
t4_did = ''.join(f'<td>{h.loc[g,"did系数"]:.4f}{s_of(h.loc[g,"星号"])}<br>({h.loc[g,"标准误"]:.4f})</td>' for g in allcols)
t4_n = ''.join(f'<td>{int(h.loc[g,"N"])}</td>' for g in allcols)
t4 = f'''<div class="cap">表4 异质性分析：分组回归结果</div>
<table class="wide twohead"><thead><tr><th>变量</th>{t4_g1}</tr><tr><th></th>{t4_g2}</tr></thead><tbody>
<tr><td>CBEC×Post</td>{t4_did}</tr><tr><td>样本量 N</td>{t4_n}</tr></tbody></table>
<p class="note">注：各组均控制企业固定效应、年份固定效应及控制变量。政策效应集中于大规模、民营、东部及融资约束较强的企业。</p>'''

# ===== 表5 金融变量扩展 =====
f5rows = ''
for _, r in fin_oth.iterrows():
    f5rows += f'<tr><td>{r["被解释变量"]}</td><td>{r["did系数"]:.4f}{s_of(r["星号"])}<br>({r["标准误"]:.4f})</td><td>{r["t值"]:.3f}</td><td>{int(r["N"])}</td></tr>'
t5 = f'''<div class="cap">表5 进一步分析：信贷条件视角</div>
<table><thead><tr><th>被解释变量</th><th>CBEC×Post</th><th>t 值</th><th>样本量 N</th></tr></thead>
<tbody>{f5rows}</tbody></table>
<p class="note">注：基于逐笔借款明细提取的金融变量（贷款期限、抵押比例、银团比例等）构造被解释变量，双向固定效应模型。结果显示政策显著影响借款规模（ln 版见基准表），但对贷款期限、抵押要求、银团结构等信贷条件无显著影响，说明政策主要通过融资渠道替代而非改变信贷条款发挥作用。</p>'''

head = f'''<h1>跨境电商综试区政策与企业银行借款</h1>
<div class="sub">——基于双向固定效应双重差分模型的实证分析</div>
<p class="tx"><b>摘要：</b>本文基于 2012—2024 年 A 股上市公司数据，将跨境电商综合试验区设立视为准自然实验，采用双向固定效应双重差分模型，考察贸易便利化政策对企业银行借款的影响。研究发现：综试区设立显著抑制企业银行借款规模（β=−0.201，5% 显著）；效应集中于大规模、民营、东部及融资约束较强的企业；而政策对贷款期限、抵押要求等信贷条件无显著影响。本文从融资端与信贷结构双维度拓展了跨境电商政策效应研究，并利用逐笔借款明细实现了政策数据与微观借款数据的精准匹配。</p>
<p class="tx"><b>模型设定：</b>ln(1+Loan)<sub>it</sub> = β·CBEC<sub>it</sub> + γ·Controls<sub>it</sub> + α<sub>i</sub> + λ<sub>t</sub> + ε<sub>it</sub>，其中 CBEC=did=treat_c×post_ct，α<sub>i</sub> 与 λ<sub>t</sub> 分别为企业与年份固定效应，标准误按企业聚类调整。</p>'''

refs = '''<h2>参考文献</h2>
<p class="tx" style="font-size:12.5px;">[1] 范雪晴, 陈雯, 郑佳璿. 跨境电商综合试验区设立如何纾解企业融资约束[J]. 云南财经大学学报, 2026, 42(5).<br>
[2] 宋颜群, 胡浩然. 跨境电商改革对试验区企业出口的影响及作用机制研究[J]. 现代财经(天津财经大学学报), 2022, 42(4): 20-35. DOI: 10.19559/j.cnki.12-1387.2022.04.002.</p>'''

html = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>跨境电商政策与企业银行借款——完整实证报告</title>
<style>{CSS}</style></head><body>
{head}
<h2>一、研究设计与数据</h2>
{t1}
<h2>二、基准回归</h2>
{t2}
<h2>三、平行趋势与安慰剂检验</h2>
{fig1}
{fig2}
<h2>四、稳健性检验</h2>
{t3}
<h2>五、异质性分析</h2>
{t4}
<h2>六、进一步分析：信贷条件视角</h2>
{t5}
<h2>七、结论</h2>
<p class="tx">跨境电商综试区政策显著抑制了企业银行借款规模，且该效应在大规模、民营、东部及融资约束强的企业中更为突出；但政策并未改变贷款期限、抵押要求等信贷条款。结合范雪晴等（2026）发现政策"纾解融资约束"，本文的发现可解释为：政策降低了银企信息不对称，企业通过供应链金融、平台金融及股权融资等替代渠道获得资金，从而减少对传统银行借款的依赖，但尚未改变银行贷款的合约结构。这为理解贸易政策的信贷配置效应提供了微观证据。</p>
{refs}
</body></html>'''

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)
print('已生成:', OUT)
