# -*- coding: utf-8 -*-
"""生成 mfee 事件研究图数据（双向FE，系数+95%CI），输出供绘图使用。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)

var = 'mfee'
sub = df[['stkcd','year','eff_year',var]].dropna().reset_index(drop=True)

# 1%-99% 缩尾
lo, hi = sub[var].quantile(.01), sub[var].quantile(.99)
sub[var] = sub[var].clip(lo, hi)
print('winsor bounds:', round(lo,4), round(hi,4))
print('sample:', len(sub), 'firms:', sub.stkcd.nunique(), 'years:', sub.year.nunique())

# 事件期 -6..+6（尾部合并），基准 -1 省略
KS = [-6,-5,-4,-3,-2,0,1,2,3,4,5,6]
event_cols = []
et = sub['year'] - sub['eff_year']
for k in KS:
    col = f'D{k}'
    event_cols.append(col)
    sub[col] = 0.0
    if k == -6:
        mask = et.le(-6)
    elif k == 6:
        mask = et.ge(6)
    else:
        mask = et.eq(k)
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

labels = ['-6','-5','-4','-3','-2','0','1','2','3','4','5','6']
out = pd.DataFrame({
    'event_time': labels,
    'coef': np.round(beta, 4),
    'se': np.round(se, 4),
    'ci_lo': np.round(ci_lo, 4),
    'ci_hi': np.round(ci_hi, 4),
    't': np.round(t, 2),
})
print('\n=== mfee 事件研究系数 ===')
print(out.to_string(index=False))

out.to_csv(r'D:\金融大数据\事件研究_mfee_系数.csv', index=False, encoding='utf-8-sig')
print('\nsaved 事件研究_mfee_系数.csv')
