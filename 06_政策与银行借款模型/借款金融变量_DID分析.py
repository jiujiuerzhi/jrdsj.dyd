# -*- coding: utf-8 -*-
"""用文献同类型的金融变量（信贷期限/抵押要求）做双向固定效应DID。
文献用融资约束/出口，我们用"信贷条件"——属于我们自己的东西。
输出：借款金融变量_基准回归.csv / 借款金融变量_其他结果.csv / 分析用面板_借款金融.dta
"""
import pandas as pd
import numpy as np

BASE = r'D:\金融大数据'
CTRL = ['size', 'lev', 'growth', 'tobinq', 'cashflow', 'roa']

d1 = pd.read_stata(BASE + r'\分析用面板_借款.dta', convert_categoricals=False)
fin = pd.read_csv(BASE + r'\借款金融变量_公司年.csv')
m = d1.merge(fin, on=['stkcd', 'year'], how='left')
print(f'合并后: {m.shape[0]} 行')


def winsor(s, p=0.01):
    return s.clip(lower=s.quantile(p), upper=s.quantile(1 - p))


def stars(t):
    a = abs(t)
    return '***' if a >= 2.576 else ('**' if a >= 1.96 else ('*' if a >= 1.645 else ''))


def build(sub, yvar, use_ctrl=True):
    """返回准备好去均值的数据字典。"""
    ctrl = [c for c in CTRL if c != yvar]
    cols = ['stkcd', 'year', 'did', yvar] + (ctrl if use_ctrl else [])
    s = sub[cols].dropna().copy()
    s = s[np.isfinite(s[yvar])]
    for c in [yvar] + (ctrl if use_ctrl else []):
        s[c] = winsor(s[c])
    g1 = s.groupby('stkcd').ngroup().values
    g2 = s.groupby('year').ngroup().values
    n1, n2 = g1.max() + 1, g2.max() + 1
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)
    y = s[yvar].values.astype(float)
    X = np.column_stack([s['did'].values.astype(float)] +
                        ([s[c].values.astype(float) for c in ctrl] if use_ctrl else []))
    return dict(s=s, g1=g1, g2=g2, n1=n1, n2=n2, c1=c1, c2=c2, y=y, X=X, ctrl=ctrl)


def dd(M, B):
    """双向去均值。"""
    X = M.astype(float).copy()
    for _ in range(1000):
        old = X.copy()
        for j in range(X.shape[1]):
            X[:, j] -= (np.bincount(B['g1'], weights=X[:, j], minlength=B['n1']) / B['c1'])[B['g1']]
        for j in range(X.shape[1]):
            X[:, j] -= (np.bincount(B['g2'], weights=X[:, j], minlength=B['n2']) / B['c2'])[B['g2']]
        if np.max(np.abs(X - old)) < 1e-12:
            break
    return X


def demean(M, g, n):
    cnt = np.bincount(g, minlength=n).astype(float)
    X = M.astype(float).copy()
    for j in range(X.shape[1]):
        X[:, j] -= (np.bincount(g, weights=X[:, j], minlength=n) / cnt)[g]
    return X


def ols(X, y, g, ng):
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ (X.T @ y)
    r = y - X @ b
    Xu = X * r.reshape(-1, 1)
    S = np.zeros((ng, X.shape[1]))
    for j in range(X.shape[1]):
        S[:, j] = np.bincount(g, weights=Xu[:, j], minlength=ng)
    G, N, K = ng, len(y), X.shape[1]
    adj = (G / (G - 1)) * ((N - 1) / (N - K))
    V = adj * (XtXi @ (S.T @ S) @ XtXi)
    se = np.sqrt(np.diag(V))
    return b, se, b / se, r


def r2_overall(y, Xb, B):
    e = y - Xb
    fitted = Xb.copy()
    for i in range(B['n1']):
        mk = B['g1'] == i
        if mk.sum():
            a = e[mk].mean()
            fitted[mk] += a
            e[mk] -= a
    for t in range(B['n2']):
        mk = B['g2'] == t
        if mk.sum():
            gm = e[mk].mean()
            fitted[mk] += gm
    return 1 - ((y - fitted) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def run(B, mode='both'):
    y, X = B['y'], B['X']
    if mode == 'both':
        Z = dd(np.column_stack([y, X]), B)
        b, se, t, r = ols(Z[:, 1:], Z[:, 0], B['g1'], B['n1'])
        r2 = r2_overall(y, X @ b, B)
    elif mode == 'firm':
        Z = demean(np.column_stack([y, X]), B['g1'], B['n1'])
        b, se, t, r = ols(Z[:, 1:], Z[:, 0], B['g1'], B['n1'])
        r2 = np.nan
    elif mode == 'year':
        Z = demean(np.column_stack([y, X]), B['g2'], B['n2'])
        b, se, t, r = ols(Z[:, 1:], Z[:, 0], B['g1'], B['n1'])
        r2 = np.nan
    else:
        Xf = np.column_stack([X, np.ones(len(y))])
        b, se, t, r = ols(Xf, y, B['g1'], B['n1'])
        r2 = 1 - (r ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return b[0], se[0], t[0], r2, len(y)


# ============ 1. 贷款期限基准回归（4列递进） ============
print('\n[1] 基准回归：被解释变量=贷款期限(年)...')
rows = []
specs = [('(1)', False, 'none'), ('(2)', True, 'none'),
         ('(3)', True, 'year'), ('(4)', True, 'both')]
for name, ctrl, mode in specs:
    B = build(m, 'loan_term_mean', use_ctrl=ctrl)
    b, se, t, r2, n = run(B, mode)
    rows.append({'列': name, '被解释变量': '贷款期限(年)', 'did系数': round(b, 6),
                 '标准误': round(se, 6), 't值': round(t, 3), '星号': stars(t),
                 'R2': round(r2, 4) if np.isfinite(r2) else np.nan, 'N': n})
base = pd.DataFrame(rows)
base.to_csv(BASE + r'\借款金融变量_基准回归.csv', index=False, encoding='utf-8-sig')
print(base.to_string(index=False))

# ============ 2. 其他金融变量（双向FE） ============
print('\n[2] 其他金融变量（双向FE）...')
others = []
for yv, lab in [('loan_secured_ratio', '抵押借款占比'),
                ('loan_syndicate_ratio', '银团借款占比'),
                ('loan_amt_sum', '借款金额(万元)'),
                ('loan_n', '借款笔数'),
                ('loan_bank_n', '贷款银行数'),
                ('ln_loan', 'ln(1+贷款金额)')]:
    B = build(m, yv)
    b, se, t, r2, n = run(B, 'both')
    others.append({'被解释变量': lab, 'did系数': round(b, 6), '标准误': round(se, 6),
                   't值': round(t, 3), '星号': stars(t), 'R2': round(r2, 4), 'N': n})
oth = pd.DataFrame(others)
oth.to_csv(BASE + r'\借款金融变量_其他结果.csv', index=False, encoding='utf-8-sig')
print(oth.to_string(index=False))

# ============ 3. 导出面板 ============
keep = ['stkcd', 'year', 'did', 'treat_c', 'post_ct', 'ln_loan', 'loan_term_mean',
        'loan_secured_ratio', 'loan_syndicate_ratio', 'loan_amt_sum', 'loan_n', 'loan_bank_n'] + CTRL
out = m[keep].copy()
out.to_stata(BASE + r'\分析用面板_借款金融.dta', write_index=False, version=118)
print('\n已导出面板:', out.shape)
print('全部完成。')
