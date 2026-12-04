# -*- coding: utf-8 -*-
"""按两篇文献范式补充三块：①描述性统计表 ②机制检验 ③安慰剂检验。
复用主分析的双向 demean + 企业聚类 OLS 引擎，口径完全一致。
已有成果（基准/异质性/稳健性/平行趋势）保持不变。
"""
import pandas as pd
import numpy as np

BASE = r'D:\金融大数据'
d = pd.read_stata(BASE + r'\分析用面板_借款.dta', convert_categoricals=False)
CTRL = ['size', 'lev', 'growth', 'tobinq', 'cashflow', 'roa']


def winsor(s, p=0.01):
    if np.isscalar(s):
        return s
    return s.clip(lower=s.quantile(p), upper=s.quantile(1 - p))


def make_engine(sub):
    g1 = sub.groupby('stkcd').ngroup().values
    g2 = sub.groupby('year').ngroup().values
    n1, n2 = g1.max() + 1, g2.max() + 1
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)

    def dd(M, it=1000, tol=1e-12):
        X = M.astype(float).copy()
        for _ in range(it):
            old = X.copy()
            for j in range(X.shape[1]):
                X[:, j] -= (np.bincount(g1, weights=X[:, j], minlength=n1) / c1)[g1]
            for j in range(X.shape[1]):
                X[:, j] -= (np.bincount(g2, weights=X[:, j], minlength=n2) / c2)[g2]
            if np.max(np.abs(X - old)) < tol:
                break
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
        return b, se, b / se

    return dict(g1=g1, n1=n1, dd=dd, ols=ols)


def fe_coef(sub, yvar, did_col='did'):
    ctrl = [c for c in CTRL if c != yvar]
    cols = ['stkcd', 'year', did_col, yvar] + ctrl
    s = sub[cols].dropna().copy()
    for c in [yvar] + ctrl:
        s[c] = winsor(s[c])
    E = make_engine(s)
    y = s[yvar].values.astype(float)
    X = np.column_stack([s[did_col].values.astype(float)] +
                        [s[c].values.astype(float) for c in ctrl])
    Z = E['dd'](np.column_stack([y, X]))
    b, se, t = E['ols'](Z[:, 1:], Z[:, 0], E['g1'], E['n1'])
    return b[0], se[0], t[0], len(s)


def stars(t):
    a = abs(t)
    return '***' if a >= 2.576 else ('**' if a >= 1.96 else ('*' if a >= 1.645 else ''))


# ============ 1. 描述性统计（对应文献表1） ============
print('[1] 描述性统计...')
desc_vars = {
    'ln(1+贷款金额)': 'ln_loan', '是否借款': 'loan_has', 'ln(1+借款笔数)': 'ln_count',
    '综试区政策(did)': 'did', '融资约束SA': 'SA',
    '企业规模': 'size', '资产负债率': 'lev', '成长能力': 'growth',
    '托宾Q': 'tobinq', '现金流': 'cashflow', 'ROA': 'roa',
}
rows = []
for lab, c in desc_vars.items():
    s = d[c].dropna()
    s = winsor(s)
    rows.append({'变量': lab, '观测值': int(len(s)), '均值': round(s.mean(), 4),
                 '标准差': round(s.std(), 4), '最小值': round(s.min(), 4),
                 '中位数': round(s.median(), 4), '最大值': round(s.max(), 4)})
desc = pd.DataFrame(rows)
desc.to_csv(BASE + r'\描述性统计_借款_结果.csv', index=False, encoding='utf-8-sig')
print(desc.to_string(index=False))

# ============ 2. 机制检验探索（对应文献表4：did→机制变量） ============
print('\n[2] 机制检验探索（did → 候选机制变量）...')
mech_candidates = ['SA', 'cashflow', 'lev', 'tobinq', 'roa', 'growth', 'ln_count']
mech_rows = []
for c in mech_candidates:
    b, se, t, n = fe_coef(d, c)
    mech_rows.append({'机制变量': c, 'did系数': round(b, 6), '标准误': round(se, 6),
                      't值': round(t, 3), '星号': stars(t), 'N': n})
mech = pd.DataFrame(mech_rows)
mech.to_csv(BASE + r'\机制检验_探索_结果.csv', index=False, encoding='utf-8-sig')
print(mech.to_string(index=False))

# ============ 3. 安慰剂检验（对应文献附图1：随机化处理组500次） ============
print('\n[3] 安慰剂检验（随机化政策变量 500 次）...')
rng = np.random.default_rng(20260404)
# 用基准样本
cols = ['stkcd', 'year', 'did', 'ln_loan'] + CTRL
s = d[cols].dropna().copy()
for c in ['ln_loan'] + CTRL:
    s[c] = winsor(s[c])
firms = s['stkcd'].unique()
# 真实处理组企业（treat_c=1）数量
treat_firms = d.loc[d['treat_c'] == 1, 'stkcd'].unique()
n_treat = len(treat_firms)
print(f'真实处理组企业数: {n_treat}, 全部企业数: {len(firms)}')

# 预先构造双向固定效应去均值矩阵（只做一次，加速）
y = s['ln_loan'].values.astype(float)
Xctrl = np.column_stack([s[c].values.astype(float) for c in CTRL])
E = make_engine(s)
g1, g2, n1, n2 = E['g1'], s.groupby('year').ngroup().values, E['n1'], s.groupby('year').ngroup().max() + 1
c2 = np.bincount(g2, minlength=n2).astype(float)


def demean2(M):
    X = M.astype(float).copy()
    for _ in range(1000):
        old = X.copy()
        for j in range(X.shape[1]):
            X[:, j] -= (np.bincount(g1, weights=X[:, j], minlength=n1) / E['n1'] if False else
                        np.bincount(g1, weights=X[:, j], minlength=n1) / np.bincount(g1, minlength=n1))[g1]
        for j in range(X.shape[1]):
            X[:, j] -= (np.bincount(g2, weights=X[:, j], minlength=n2) / c2)[g2]
        if np.max(np.abs(X - old)) < 1e-12:
            break
    return X


# 控制变量的双向去均值只需算一次
Zc = demean2(np.column_stack([y, Xctrl]))
Yd, Cd = Zc[:, 0], Zc[:, 1:]

fake_b, fake_t = [], []
NREP = 500
firm_idx = {f: i for i, f in enumerate(firms)}
s_firm = s['stkcd'].map(firm_idx).values
s_year = s['year'].values
for rep in range(NREP):
    pick = set(rng.choice(firms, size=n_treat, replace=False))
    fake_treat = np.array([f in pick for f in s['stkcd'].values], dtype=float)
    # 随机分配政策生效年份（2015-2018）
    eff = rng.integers(2015, 2019, size=len(firms))
    fake_post = (s_year >= eff[s_firm]).astype(float)
    fake_did = fake_treat * fake_post
    ddm = demean2(fake_did.reshape(-1, 1))[:, 0]
    X = np.column_stack([ddm, Cd])
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ (X.T @ Yd)
    r = Yd - X @ b
    Xu = X * r.reshape(-1, 1)
    G = n1
    S = np.zeros((G, X.shape[1]))
    for j in range(X.shape[1]):
        S[:, j] = np.bincount(g1, weights=Xu[:, j], minlength=G)
    adj = (G / (G - 1)) * ((len(Yd) - 1) / (len(Yd) - X.shape[1]))
    V = adj * (XtXi @ (S.T @ S) @ XtXi)
    se = np.sqrt(np.diag(V))[0]
    fake_b.append(b[0])
    fake_t.append(b[0] / se)

placebo = pd.DataFrame({'系数': fake_b, 't值': fake_t})
placebo.to_csv(BASE + r'\安慰剂检验_借款_结果.csv', index=False, encoding='utf-8-sig')
print(f'完成 {NREP} 次。fake系数均值={np.mean(fake_b):.5f}, 标准差={np.std(fake_b):.5f}')
print(f'|t|>1.96 占比={np.mean(np.abs(np.array(fake_t)) > 1.96):.4f} (预期约0.05)')
print('\n全部完成。')
