# -*- coding: utf-8 -*-
"""严格版：保留控制组 + D5=et==5 + 企业 demean + 年份虚拟变量，与 Stata xtreg fe i.year 完全一致。
输出含聚类稳健 SE（按企业聚类），与 Stata vce(cluster stkcd) 对齐。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'eff_year', 'roa']].dropna(subset=['roa']).copy()

lo, hi = sub['roa'].quantile(.01), sub['roa'].quantile(.99)
sub['roa_w'] = sub['roa'].clip(lo, hi)
et = sub['year'] - sub['eff_year']

KS = [-5, -4, -3, -2, 0, 1, 2, 3, 4, 5]
d = {}
for k in KS:
    name = 'D' + str(k)
    if k == -5:
        mask = et.le(-5)
    elif k == 5:
        mask = et.eq(5)
    else:
        mask = et.eq(k)
    d[name] = mask.fillna(False).astype(float).values

Dm = np.column_stack([d['D' + str(k)] for k in KS])
Yd = pd.get_dummies(sub['year'], drop_first=True).values.astype(float)
A = np.column_stack([sub['roa_w'].values, Dm, Yd])

g1 = sub.groupby('stkcd').ngroup().values
n = g1.max() + 1

def entity_demean(M, g, n):
    cnt = np.bincount(g, minlength=n).astype(float)
    out = np.empty_like(M)
    for j in range(M.shape[1]):
        s = np.bincount(g, weights=M[:, j], minlength=n)
        out[:, j] = M[:, j] - s[g] / cnt[g]
    return out

D = entity_demean(A, g1, n)
y = D[:, 0]
X = D[:, 1:]

k = len(KS)
XtX_inv = np.linalg.inv(X.T @ X)
beta = XtX_inv @ (X.T @ y)
resid = y - X @ beta

# 聚类稳健 SE（按企业聚类，与 Stata vce(cluster stkcd) 一致）
meat = np.zeros((X.shape[1], X.shape[1]))
for firm in range(n):
    m = (g1 == firm)
    Xg = X[m]
    ug = resid[m]
    s = Xg.T @ ug
    meat += np.outer(s, s)
G = n
N = len(y)
K = X.shape[1]
adj = (G / (G - 1)) * ((N - 1) / (N - K))
V = adj * (XtX_inv @ meat @ XtX_inv)
se = np.sqrt(np.diag(V))[:k]
beta_k = beta[:k]

t = beta_k / se
ci_lo, ci_hi = beta_k - 1.96 * se, beta_k + 1.96 * se
sig = ((ci_lo > 0) | (ci_hi < 0)).astype(int)

labels = ['-5', '-4', '-3', '-2', '0', '1', '2', '3', '4', '5']
out = pd.DataFrame({
    'event_time': labels,
    'coef': np.round(beta_k, 6),
    'se': np.round(se, 6),
    'ci_lo': np.round(ci_lo, 6),
    'ci_hi': np.round(ci_hi, 6),
    't': np.round(t, 2),
    'sig': sig,
})
print('winsor: %.4f ~ %.4f | sample: %d | firms: %d' % (lo, hi, len(sub), sub.stkcd.nunique()))
print('\n=== 严格版（保留控制组 + et==5 + 聚类稳健SE）===')
print(out.to_string(index=False))

out.to_csv(r'D:\金融大数据\事件研究_ROA_系数_严格版.csv', index=False, encoding='utf-8-sig')
print('\nsaved: 事件研究_ROA_系数_严格版.csv')

# 与 Stata 日志系数对比
stata = np.array([0.004114, 0.0058483, 0.0047229, 0.002758, 0.0041581,
                  0.0003529, -0.0024712, -0.0032204, -0.0012793, -0.0059502])
print('\n与 Stata 系数最大绝对差:', round(np.max(np.abs(beta_k - stata)), 6))
