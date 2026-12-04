# -*- coding: utf-8 -*-
"""最终版：保留控制组 + et>=5 汇总尾部 + 迭代双向 demean（标准 TWFE 事件研究）。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'eff_year', 'roa']].dropna(subset=['roa']).copy()

lo, hi = sub['roa'].quantile(.01), sub['roa'].quantile(.99)
sub['roa_w'] = sub['roa'].clip(lo, hi)
et = sub['year'] - sub['eff_year']

KS = [-5, -4, -3, -2, 0, 1, 2, 3, 4, 5]
dnames = []
for k in KS:
    name = 'D' + str(k)
    dnames.append(name)
    sub[name] = 0.0
    if k == -5:
        mask = et.le(-5)
    elif k == 5:
        mask = et.ge(5)          # 汇总尾部：第5年及以后
    else:
        mask = et.eq(k)
    sub.loc[mask.fillna(False), name] = 1.0

g1 = sub.groupby('stkcd').ngroup().values
g2 = sub.groupby('year').ngroup().values
n_firm = g1.max() + 1
n_year = g2.max() + 1

def double_demean(X, g1, g2, n1, n2, max_iter=1000, tol=1e-12):
    X = X.astype(float).copy()
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)
    for it in range(max_iter):
        old = X.copy()
        for j in range(X.shape[1]):
            m1 = (np.bincount(g1, weights=X[:, j], minlength=n1) / c1)[g1]
            X[:, j] -= m1
        for j in range(X.shape[1]):
            m2 = (np.bincount(g2, weights=X[:, j], minlength=n2) / c2)[g2]
            X[:, j] -= m2
        if np.max(np.abs(X - old)) < tol:
            break
    return X, it

Z, iters = double_demean(sub[['roa_w'] + dnames].values, g1, g2, n_firm, n_year)
y = Z[:, 0:1]
X = Z[:, 1:]
XtX_inv = np.linalg.inv(X.T @ X)
beta = (XtX_inv @ (X.T @ y)).flatten()
resid = y - X @ beta.reshape(-1, 1)
dof = len(sub) - n_firm - n_year + 1 - len(KS)
sigma2 = float((resid ** 2).sum()) / dof
se = np.sqrt(np.diag(XtX_inv) * sigma2)
t = beta / se
ci_lo, ci_hi = beta - 1.96 * se, beta + 1.96 * se
sig = ((ci_lo > 0) | (ci_hi < 0)).astype(int)

labels = ['-5', '-4', '-3', '-2', '0', '1', '2', '3', '4', '5']
out = pd.DataFrame({
    'event_time': labels,
    'coef': np.round(beta, 6),
    'se': np.round(se, 6),
    'ci_lo': np.round(ci_lo, 6),
    'ci_hi': np.round(ci_hi, 6),
    't': np.round(t, 2),
    'sig': sig,
})
print('winsor: %.4f ~ %.4f | sample: %d | firms: %d | years: %d | iter: %d' % (
    lo, hi, len(sub), n_firm, n_year, iters))
print('\n=== 最终版（保留控制组 + et>=5汇总尾部 + 双向FE）===')
print(out.to_string(index=False))

out.to_csv(r'D:\金融大数据\事件研究_ROA_系数_最终版.csv', index=False, encoding='utf-8-sig')
print('\nsaved: 事件研究_ROA_系数_最终版.csv')

# 与原图数据对比（原图用的是删控制组+et>=5）
old = pd.read_csv(r'D:\金融大数据\事件研究_ROA_系数.csv')
print('\n=== 与原图数据对比（coef）===')
cmp = pd.DataFrame({
    'et': labels,
    '原图(删控制组)': old['coef'].values,
    '最终版(保留控制组)': np.round(beta, 6),
})
print(cmp.to_string(index=False))
print('最大系数差异:', round(np.max(np.abs(beta - old['coef'].values)), 5))
