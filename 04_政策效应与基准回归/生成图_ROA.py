# -*- coding: utf-8 -*-
"""生成 ROA 事件研究图数据（双向FE，系数+95%CI）。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)

var = 'roa'
sub = df[['stkcd','year','eff_year',var]].dropna().reset_index(drop=True)
lo, hi = sub[var].quantile(.01), sub[var].quantile(.99)
sub[var] = sub[var].clip(lo, hi)
print('winsor:', round(lo,4), round(hi,4), '| sample:', len(sub), 'firms:', sub.stkcd.nunique())

KS = [-5,-4,-3,-2,0,1,2,3,4,5]
event_cols = []
et = sub['year'] - sub['eff_year']
for k in KS:
    col = f'D{k}'
    event_cols.append(col)
    sub[col] = 0.0
    if k == -5:   mask = et.le(-5)
    elif k == 5:  mask = et.ge(5)
    else:         mask = et.eq(k)
    sub.loc[mask.fillna(False), col] = 1.0

def double_demean(X, g1, g2, max_iter=500, tol=1e-12):
    X = X.astype(float).copy()
    for _ in range(max_iter):
        old = X.copy()
        for g in np.unique(g1):
            m = g1 == g
            X[m] -= X[m].mean(axis=0)
        for g in np.unique(g2):
            m = g2 == g
            X[m] -= X[m].mean(axis=0)
        if np.max(np.abs(X - old)) < tol:
            break
    return X

g1 = sub.groupby('stkcd').ngroup().values
g2 = sub.groupby('year').ngroup().values
Z = double_demean(sub[[var] + event_cols].values, g1, g2)
y = Z[:, 0:1]
X = Z[:, 1:]
XtX_inv = np.linalg.inv(X.T @ X)
dof = len(sub) - sub.stkcd.nunique() - sub.year.nunique() + 1 - len(KS)
beta = (XtX_inv @ X.T @ y).flatten()
resid = y - X @ beta.reshape(-1,1)
sigma2 = float((resid**2).sum()) / dof
se = np.sqrt(np.diag(XtX_inv) * sigma2)
ci_lo, ci_hi = beta - 1.96*se, beta + 1.96*se
t = beta / se

labels = ['-5','-4','-3','-2','0','1','2','3','4','5']
out = pd.DataFrame({
    'event_time': labels,
    'coef': np.round(beta, 5),
    'se': np.round(se, 5),
    'ci_lo': np.round(ci_lo, 5),
    'ci_hi': np.round(ci_hi, 5),
    't': np.round(t, 2),
})
print('\n=== ROA 事件研究系数 ===')
print(out.to_string(index=False))
out.to_csv(r'D:\金融大数据\事件研究_ROA_系数.csv', index=False, encoding='utf-8-sig')
print('\nsaved')
