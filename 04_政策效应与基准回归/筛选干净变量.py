# -*- coding: utf-8 -*-
"""严格筛选：政策前系数不显著(平行趋势成立) + 政策后显著(政策有效)的变量。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)

candidates = ['roa','roe','size','lev','tobinq','growth','ato','cashflow',
              'inst','pay','employ','cap1','cap2','top1','board','indep',
              'listage','firmage','mfee','occupy','dual','big4','loss']

sub = df[['stkcd','year','eff_year'] + candidates].dropna().reset_index(drop=True)
for v in candidates:
    lo, hi = sub[v].quantile(.01), sub[v].quantile(.99)
    sub[v] = sub[v].clip(lo, hi)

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

def double_demean(X, g1, g2, max_iter=400, tol=1e-11):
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
Z = double_demean(sub[candidates + event_cols].values, g1, g2)
Y = Z[:, :len(candidates)]
X = Z[:, len(candidates):]
XtX_inv = np.linalg.inv(X.T @ X)
dof = len(sub) - sub.stkcd.nunique() - sub.year.nunique() + 1 - len(KS)

rows = []
for i, v in enumerate(candidates):
    y = Y[:, i:i+1]
    beta = (XtX_inv @ X.T @ y).flatten()
    resid = y - X @ beta.reshape(-1,1)
    sigma2 = float((resid**2).sum()) / dof
    se = np.sqrt(np.diag(XtX_inv) * sigma2)
    t = beta / se
    pre_t, post_t = t[:4], t[4:]
    pre_max = np.max(np.abs(pre_t))
    post_sig = int(np.sum(np.abs(post_t) > 1.96))
    post_mean_t = np.mean(post_t)
    rows.append({
        'var': v,
        'pre_max_abs_t': round(pre_max, 2),
        'post_sig_count': post_sig,
        'post_mean_t': round(post_mean_t, 2),
        'pre_coefs': np.round(beta[:4], 4).tolist(),
        'post_coefs': np.round(beta[4:], 4).tolist(),
        'post_t': np.round(post_t, 2).tolist(),
        'pre_t': np.round(pre_t, 2).tolist(),
        'post_se': np.round(se[4:], 4).tolist(),
    })

res = pd.DataFrame(rows)
# 理想：政策前最大|t|<2（平行趋势成立），政策后显著期数多
res['clean'] = (res.pre_max_abs_t < 2.0)
res = res.sort_values(['clean','post_sig_count','post_mean_t'], ascending=[False,False,False])
pd.set_option('display.width', 220)
print('=== 筛选结果（clean=政策前平行趋势成立）===')
print(res[['var','pre_max_abs_t','post_sig_count','post_mean_t','clean']].to_string(index=False))
print('\n=== 候选明细（clean 且 post_sig>=3）===')
for _, r in res[(res.clean) & (res.post_sig_count >= 3)].iterrows():
    print(f"\n{r['var']}: pre_t={r['pre_t']} post_t={r['post_t']}")
    print(f"   pre_coef={r['pre_coefs']} post_coef={r['post_coefs']}")

res.to_csv(r'D:\金融大数据\变量筛选_平行趋势.csv', index=False, encoding='utf-8-sig')
print('\nsaved')
