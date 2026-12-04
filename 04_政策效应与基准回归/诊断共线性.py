# -*- coding: utf-8 -*-
"""诊断控制变量共线性来源。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
CONTROLS = ['size', 'lev', 'growth', 'tobinq', 'cashflow',
            'board', 'indep', 'top1', 'soe', 'listage', 'firmage']
df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'did', 'roa'] + CONTROLS].dropna()

def winsor(s):
    return s.clip(s.quantile(.01), s.quantile(.99))
for c in ['roa'] + CONTROLS:
    sub[c] = winsor(sub[c])

X = np.column_stack([np.ones(len(sub)), sub['did'].values] + [sub[c].values for c in CONTROLS]).astype(float)
print('矩阵形状:', X.shape, '秩:', np.linalg.matrix_rank(X))
print('列数:', X.shape[1])

# 相关系数矩阵，找 |r|>0.99 的
corr = pd.DataFrame(X[:, 1:], columns=['did'] + CONTROLS).corr()
pairs = []
for i in range(len(corr.columns)):
    for j in range(i+1, len(corr.columns)):
        r = corr.iloc[i, j]
        if abs(r) > 0.95:
            pairs.append((corr.columns[i], corr.columns[j], round(r, 4)))
print('\n高度相关(>0.95)的变量对:')
for p in pairs:
    print(p)

# 逐列加进去看秩何时不增
print('\n逐列累计秩:')
cols = ['did'] + CONTROLS
cur = np.ones((len(sub), 1))
for c in cols:
    cur = np.column_stack([cur, sub[c].values])
    print(c, '-> rank', np.linalg.matrix_rank(cur), 'cols', cur.shape[1])
