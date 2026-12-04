# -*- coding: utf-8 -*-
"""ROA 事件研究，窗口 -8..+5（贴近老师例图），基准期 -1。
   保留控制组 + 尾部汇总 + 双向FE迭代 demean + 聚类稳健SE。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'eff_year', 'roa']].dropna(subset=['roa']).copy()
lo, hi = sub['roa'].quantile(.01), sub['roa'].quantile(.99)
sub['roa_w'] = sub['roa'].clip(lo, hi)
et = sub['year'] - sub['eff_year']

# 事件期 -8..-2, 0..5；基准 -1；尾部汇总 <=-8 和 >=5
KS = [-8, -7, -6, -5, -4, -3, -2, 0, 1, 2, 3, 4, 5]
dnames = []
for k in KS:
    name = 'D' + str(k).replace('-', 'm')
    dnames.append(name)
    sub[name] = 0.0
    if k == -8:
        mask = et.le(-8)
    elif k == 5:
        mask = et.ge(5)
    else:
        mask = et.eq(k)
    sub.loc[mask.fillna(False), name] = 1.0

g1 = sub.groupby('stkcd').ngroup().values
g2 = sub.groupby('year').ngroup().values
n1, n2 = g1.max()+1, g2.max()+1
M = sub[['roa_w'] + dnames].values.astype(float)

c1 = np.bincount(g1, minlength=n1).astype(float)
c2 = np.bincount(g2, minlength=n2).astype(float)
for _ in range(1000):
    old = M.copy()
    for j in range(M.shape[1]):
        m1 = (np.bincount(g1, weights=M[:, j], minlength=n1)/c1)[g1]
        M[:, j] -= m1
    for j in range(M.shape[1]):
        m2 = (np.bincount(g2, weights=M[:, j], minlength=n2)/c2)[g2]
        M[:, j] -= m2
    if np.max(np.abs(M-old)) < 1e-12:
        break

y = M[:, 0]
X = M[:, 1:]
XtX_inv = np.linalg.inv(X.T @ X)
beta = XtX_inv @ (X.T @ y)
resid = y - X @ beta
# 向量化聚类 meat：s_g = X_g' u_g，按企业分组求和
Xu = X * resid.reshape(-1, 1)
S = np.zeros((n1, X.shape[1]))
for j in range(X.shape[1]):
    S[:, j] = np.bincount(g1, weights=Xu[:, j], minlength=n1)
meat = S.T @ S
G, N, K = n1, len(y), X.shape[1]
adj = (G/(G-1))*((N-1)/(N-K))
V = adj*(XtX_inv @ meat @ XtX_inv)
se = np.sqrt(np.diag(V))
t = beta/se
ci_lo, ci_hi = beta-1.96*se, beta+1.96*se
sig = ((ci_lo>0)|(ci_hi<0)).astype(int)

labels = [str(k) for k in KS]
out = pd.DataFrame({
    'event_time': labels,
    'coef_pp': np.round(beta*100, 4),
    'se_pp': np.round(se*100, 4),
    'ci_lo_pp': np.round(ci_lo*100, 4),
    'ci_hi_pp': np.round(ci_hi*100, 4),
    't': np.round(t, 2),
    'sig': sig,
})
print('=== ROA 事件研究（-8..+5，基准-1）===')
print(out.to_string(index=False))
out.to_csv(r'D:\金融大数据\事件研究_ROA_扩展窗口.csv', index=False, encoding='utf-8-sig')

# 判定
pre = out[out.event_time.astype(int) < 0]
post = out[out.event_time.astype(int) >= 0]
print('\n政策前显著期数:', int(pre.sig.sum()), '/', len(pre), ' (应为0)')
print('政策后显著期数:', int(post.sig.sum()), '/', len(post))
print('\n政策前各期CI是否都跨0:', all((pre.ci_lo_pp<=0)&(pre.ci_hi_pp>=0)))
print('政策后多数CI不跨0:', (post.sig.sum() >= len(post)/2))
