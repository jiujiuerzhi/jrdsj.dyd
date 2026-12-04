# -*- coding: utf-8 -*-
"""诊断双向 demean 后哪一列造成奇异。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
CONTROLS = ['size', 'lev', 'growth', 'tobinq', 'cashflow',
            'board', 'indep', 'top1', 'soe', 'listage', 'firmage']
df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'did', 'roa'] + CONTROLS].dropna()
def winsor(s): return s.clip(s.quantile(.01), s.quantile(.99))
for c in ['roa'] + CONTROLS: sub[c] = winsor(sub[c])
g1 = sub.groupby('stkcd').ngroup().values
g2 = sub.groupby('year').ngroup().values
n1, n2 = g1.max()+1, g2.max()+1

def dd(M, max_iter=1000, tol=1e-12):
    X = M.astype(float).copy()
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)
    for _ in range(max_iter):
        old = X.copy()
        for j in range(X.shape[1]):
            m1 = (np.bincount(g1, weights=X[:, j], minlength=n1)/c1)[g1]
            X[:, j] -= m1
        for j in range(X.shape[1]):
            m2 = (np.bincount(g2, weights=X[:, j], minlength=n2)/c2)[g2]
            X[:, j] -= m2
        if np.max(np.abs(X-old))<tol: break
    return X

Y = sub['roa'].values
cols = ['did'] + CONTROLS
X = np.column_stack([sub[c].values for c in cols])
Z = dd(np.column_stack([Y, X]))
Xd = Z[:, 1:]
print('双向demean后矩阵:', Xd.shape, '秩:', np.linalg.matrix_rank(Xd))
print('列数:', len(cols))
# 逐列累计秩
cur = np.empty((len(Xd), 0))
for c in cols:
    idx = cols.index(c)
    cur = np.column_stack([cur, Xd[:, idx]])
    print(c, '-> rank', np.linalg.matrix_rank(cur), 'cols', cur.shape[1])
# 检查每列方差
print('\n每列 demean 后标准差:')
for c in cols:
    idx = cols.index(c)
    print(c, round(Xd[:, idx].std(), 8))
