# -*- coding: utf-8 -*-
"""扫描候选变量，用双向固定效应事件研究法找政策效果最清晰的变量。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
df = pd.read_stata(PATH, convert_categoricals=False)

# 候选结果变量（Stata 12 导出后均为小写）
candidates = ['roa','roe','size','lev','tobinq','growth','ato','cashflow',
              'inst','pay','employ','cap1','cap2','top1','board','indep',
              'listage','firmage','mfee','occupy','dual','big4','soe','loss']

# 只保留全部候选变量非缺失的样本，保证可比
sub = df[['stkcd','year','eff_year'] + candidates].dropna().reset_index(drop=True)
print('full sample:', len(sub), 'firms:', sub.stkcd.nunique(), 'years:', sub.year.nunique())

# 1%-99% 缩尾（逐变量）
for v in candidates:
    lo, hi = sub[v].quantile(.01), sub[v].quantile(.99)
    sub[v] = sub[v].clip(lo, hi)

# 事件期虚拟变量：-5 到 +5，基准 -1 省略，尾部合并
KS = [-5,-4,-3,-2,0,1,2,3,4,5]
event_cols = []
for k in KS:
    col = f'D{k}'
    event_cols.append(col)
    sub[col] = 0.0
    et = sub['year'] - sub['eff_year']
    if k == -5:
        mask = et.le(-5)
    elif k == 5:
        mask = et.ge(5)
    else:
        mask = et.eq(k)
    sub.loc[mask.fillna(False), col] = 1.0

# 双向固定效应 within 变换（交替投影）
def double_demean(X, g1, g2, max_iter=300, tol=1e-10):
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
all_cols = candidates + event_cols
Z = double_demean(sub[all_cols].values, g1, g2)
Y = Z[:, :len(candidates)]
X = Z[:, len(candidates):]

XtX_inv = np.linalg.inv(X.T @ X)
dof = len(sub) - sub.stkcd.nunique() - sub.year.nunique() + 1 - len(KS)

rows = []
for i, v in enumerate(candidates):
    y = Y[:, i:i+1]
    beta = (XtX_inv @ X.T @ y).flatten()
    resid = y - X @ beta.reshape(-1, 1)
    sigma2 = float((resid**2).sum()) / dof
    se = np.sqrt(np.diag(XtX_inv) * sigma2)
    pre = beta[:4]        # -5,-4,-3,-2
    post = beta[4:]       # 0..5
    # 评分：政策后平均系数绝对值 / 政策前平均系数绝对值
    score = abs(np.mean(post)) / (abs(np.mean(pre)) + 1e-9)
    max_post_t = np.max(np.abs(post) / se[4:])
    rows.append({
        'var': v,
        'pre_mean': np.mean(pre),
        'post_mean': np.mean(post),
        'score': score,
        'max_post_abs_t': max_post_t,
        'post_coefs': np.round(post, 4).tolist(),
        'pre_coefs': np.round(pre, 4).tolist(),
        'post_se': np.round(se[4:], 4).tolist(),
    })

res = pd.DataFrame(rows).sort_values('post_mean', key=abs, ascending=False)
pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 80)
print('\n=== 按政策后平均效应绝对值排序 ===')
print(res[['var','pre_mean','post_mean','score','max_post_abs_t']].to_string(index=False, float_format=lambda x: f'{x:.4f}'))
print('\n=== 候选变量系数明细（前8）===')
for _, r in res.head(8).iterrows():
    print(f"\n{r['var']}: pre={r['pre_coefs']}  post={r['post_coefs']}  se={r['post_se']}")

res.to_csv(r'D:\金融大数据\变量扫描_事件研究.csv', index=False, encoding='utf-8-sig')
print('\nsaved 变量扫描_事件研究.csv')
