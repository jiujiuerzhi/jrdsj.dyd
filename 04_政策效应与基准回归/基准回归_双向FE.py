# -*- coding: utf-8 -*-
"""基准回归：双向固定效应 DID，4列递进表格。被解释变量 ROA。
   核心解释变量 did (=treat_c x post_ct)；聚类稳健标准误(按企业聚类)。
   报告 overall R²（含固定效应解释的方差），与老师表格口径一致。"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
Y_VAR = 'roa'
CONTROLS = ['size', 'lev', 'growth', 'tobinq', 'cashflow',
            'board', 'indep', 'top1', 'listage', 'firmage']
# soe 在企业内不随时间变化，被企业FE吸收，不纳入

df = pd.read_stata(PATH, convert_categoricals=False)
sub = df[['stkcd', 'year', 'did'] + [Y_VAR] + CONTROLS].dropna().copy()
print('原始样本:', len(df), '| 有效样本:', len(sub))
print('被解释变量:', Y_VAR)

def winsor(s):
    return s.clip(s.quantile(.01), s.quantile(.99))
for c in [Y_VAR] + CONTROLS:
    sub[c] = winsor(sub[c])

g1 = sub.groupby('stkcd').ngroup().values
g2 = sub.groupby('year').ngroup().values
n1, n2 = g1.max()+1, g2.max()+1
y_raw = sub[Y_VAR].values.astype(float)
did_raw = sub['did'].values.astype(float)
Xc_raw = sub[CONTROLS].values.astype(float)


def make_X(use_ctrl):
    cols = [did_raw] + ([Xc_raw] if use_ctrl else [])
    return np.column_stack(cols) if use_ctrl else did_raw.reshape(-1, 1)


def demean(M, groups, sizes):
    out = M.astype(float).copy()
    for g, n in zip(groups, sizes):
        cnt = np.bincount(g, minlength=n).astype(float)
        for j in range(out.shape[1]):
            s = np.bincount(g, weights=out[:, j], minlength=n)
            out[:, j] -= (s / cnt)[g]
    return out


def double_demean(M, max_iter=1000, tol=1e-12):
    X = M.astype(float).copy()
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)
    for _ in range(max_iter):
        old = X.copy()
        for j in range(X.shape[1]):
            m1 = (np.bincount(g1, weights=X[:, j], minlength=n1) / c1)[g1]
            X[:, j] -= m1
        for j in range(X.shape[1]):
            m2 = (np.bincount(g2, weights=X[:, j], minlength=n2) / c2)[g2]
            X[:, j] -= m2
        if np.max(np.abs(X - old)) < tol:
            break
    return X


def ols_cluster(X, y, g, n_clusters):
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    Xu = X * resid.reshape(-1, 1)
    S = np.zeros((n_clusters, X.shape[1]))
    for j in range(X.shape[1]):
        S[:, j] = np.bincount(g, weights=Xu[:, j], minlength=n_clusters)
    meat = S.T @ S
    G, N, K = n_clusters, len(y), X.shape[1]
    adj = (G/(G-1))*((N-1)/(N-K))
    V = adj*(XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.diag(V))
    return beta, se, beta/se, float((resid**2).sum())


def overall_r2(y, Xb, use_year, use_firm, has_const):
    """用原始尺度重建固定效应拟合值，计算 overall R²。"""
    e = y - Xb
    fitted = Xb.copy()
    if use_firm:
        alpha = np.zeros(n1)
        for i in range(n1):
            m = (g1 == i)
            alpha[i] = e[m].mean()
        fitted += alpha[g1]
        e = e - alpha[g1]
    if use_year:
        gamma = np.zeros(n2)
        for t in range(n2):
            m = (g2 == t)
            gamma[t] = e[m].mean()
        fitted += gamma[g2]
    ssr = float(((y - fitted)**2).sum())
    tss = float(((y - y.mean())**2).sum())
    return 1 - ssr/tss


def stars(t):
    a = abs(t)
    return '***' if a >= 2.576 else ('**' if a >= 1.96 else ('*' if a >= 1.645 else ''))


def run_spec(use_ctrl, use_year, use_firm):
    Xr = make_X(use_ctrl)
    X = Xr.astype(float).copy()
    const_idx = -1
    if use_year and use_firm:
        Z = double_demean(np.column_stack([y_raw, X]))
        Y, Xd = Z[:, 0], Z[:, 1:]
        beta, se, tv, ssr = ols_cluster(Xd, Y, g1, n1)
        Xb = Xr @ beta                      # 原始尺度线性部分
        r2 = overall_r2(y_raw, Xb, True, True, False)
    elif use_firm:
        Z = demean(np.column_stack([y_raw, X]), [g1], [n1])
        Y, Xd = Z[:, 0], Z[:, 1:]
        beta, se, tv, ssr = ols_cluster(Xd, Y, g1, n1)
        Xb = Xr @ beta
        r2 = overall_r2(y_raw, Xb, False, True, False)
    elif use_year:
        Z = demean(np.column_stack([y_raw, X]), [g2], [n2])
        Y, Xd = Z[:, 0], Z[:, 1:]
        beta, se, tv, ssr = ols_cluster(Xd, Y, g1, n1)
        Xb = Xr @ beta
        r2 = overall_r2(y_raw, Xb, True, False, False)
    else:
        Xf = np.column_stack([X, np.ones(len(y_raw))])
        beta, se, tv, ssr = ols_cluster(Xf, y_raw, g1, n1)
        Xb = Xf @ beta
        r2 = 1 - ssr/float(((y_raw - y_raw.mean())**2).sum())
    return beta[0], se[0], tv[0], r2, len(y_raw)


specs = [
    ('(1)', True, False, False),
    ('(2)', True, True, False),
    ('(3)', True, False, True),
    ('(4)', True, True, True),
]
rows = []
for name, ctrl, yr, firm in specs:
    b, se, t, r2, n = run_spec(ctrl, yr, firm)
    rows.append({'列': name, 'did系数': round(b, 6), '标准误': round(se, 6),
                 't值': round(t, 2), '星号': stars(t), 'R2': round(r2, 4),
                 'N': n, '控制变量': '是', '年份FE': '是' if yr else '否',
                 '企业FE': '是' if firm else '否'})
res = pd.DataFrame(rows)
print('\n=== 基准回归结果（Y = %s，overall R²）===' % Y_VAR)
print(res.to_string(index=False))
res.to_csv(r'D:\金融大数据\基准回归_结果_ROA.csv', index=False, encoding='utf-8-sig')
print('\nsaved: 基准回归_结果_ROA.csv')
