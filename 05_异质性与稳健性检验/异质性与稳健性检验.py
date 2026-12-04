# -*- coding: utf-8 -*-
"""异质性分析 + 稳健性检验。被解释变量 ROA，双向固定效应 DID，聚类稳健标准误。
复用基准回归引擎（双向 demean + 企业聚类 OLS）。
输出：异质性分析结果.csv、稳健性检验结果.csv
"""
import pandas as pd
import numpy as np

PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
CONTROLS = ['size', 'lev', 'growth', 'tobinq', 'cashflow',
            'board', 'indep', 'top1', 'listage', 'firmage']

df = pd.read_stata(PATH, convert_categoricals=False)


def winsor(s, p=0.01):
    return s.clip(s.quantile(p), s.quantile(1 - p))


# ---------- 数据准备：1% 缩尾 ----------
# 缩尾边界须与基准回归口径一致：在 dropna 后的基准样本上计算分位数
base_cols = ['stkcd', 'year', 'did', 'roa'] + CONTROLS
base_mask = df[base_cols].notna().all(axis=1)


def winsor_by_mask(frame, cols, mask, p=0.01):
    out = frame.copy()
    for c in cols:
        lo = frame.loc[mask, c].quantile(p)
        hi = frame.loc[mask, c].quantile(1 - p)
        out[c] = out[c].clip(lo, hi)
    return out


d = winsor_by_mask(df, ['roa', 'roe'] + CONTROLS, base_mask, 0.01)


def fixprov(s):
    if pd.isna(s):
        return s
    try:
        return s.encode('latin1').decode('gbk')
    except Exception:
        return s


d['prov_cn'] = d['province'].map(fixprov)
d['is_manuf'] = d['industry'].str.startswith('C', na=False).astype(int)

muni = {'北京市', '上海市', '天津市', '重庆市'}
d['city_muni'] = d['prov_cn'].isin(muni).astype(int)
d['city_id'] = d.groupby('city').ngroup().values  # 城市数值ID，供Stata按城市聚类

# 规模分组：企业样本期均值 size，按中位数分大/小
d = d.sort_values(['stkcd', 'year']).reset_index(drop=True)
firm_size = d.groupby('stkcd')['size'].mean()
med = firm_size.median()
big_firms = firm_size[firm_size >= med].index
d['size_grp'] = np.where(d['stkcd'].isin(big_firms), '大规模', '小规模')
d['bigfirm'] = d['stkcd'].isin(big_firms).astype(int)

# 被解释变量提前一期（稳健性用）
d['roa_lead'] = d.groupby('stkcd')['roa'].shift(-1)

# ---------- 导出 Stata 12 可读的干净 dta（含所有构造变量） ----------
export_cols = (['stkcd', 'year', 'did', 'eff_year', 'roa', 'roe', 'roa_lead', 'soe', 'region',
                'bigfirm', 'is_manuf', 'city_muni', 'city_id'] + CONTROLS)
d[export_cols].to_stata(r'D:\金融大数据\扩展分析数据_stata12.dta',
                        version=117, write_index=False)
print('saved: 扩展分析数据_stata12.dta (Stata 12 / dta 117)')


# ---------- 回归引擎 ----------
def double_demean(M, g1, g2, n1, n2, max_iter=1000, tol=1e-12):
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
    G, N, K = n_clusters, len(y), X.shape[1]
    adj = (G / (G - 1)) * ((N - 1) / (N - K))
    V = adj * (XtX_inv @ S.T @ S @ XtX_inv)
    se = np.sqrt(np.diag(V))
    return beta, se, beta / se


def fe_did(sub, ycol, controls, cluster='stkcd'):
    dd = sub.dropna(subset=['stkcd', 'year', 'did', ycol] + controls).copy()
    g1 = dd.groupby('stkcd').ngroup().values
    n1 = g1.max() + 1
    g2 = dd.groupby('year').ngroup().values
    n2 = g2.max() + 1
    if cluster == 'city':
        gc = dd.groupby('city').ngroup().values
        nc = gc.max() + 1
    else:
        gc, nc = g1, n1
    y = dd[ycol].values.astype(float)
    did = dd['did'].values.astype(float)
    Xc = dd[controls].values.astype(float)
    M = np.column_stack([y, did, Xc])
    Z = double_demean(M, g1, g2, n1, n2)
    Y, Xd = Z[:, 0], Z[:, 1:]
    beta, se, tv = ols_cluster(Xd, Y, gc, nc)
    return beta[0], se[0], tv[0], len(dd)


def stars(t):
    a = abs(t)
    return '***' if a >= 2.576 else ('**' if a >= 1.96 else ('*' if a >= 1.645 else ''))


# ============================================================
# 一、异质性分析
# ============================================================
hetero_specs = [
    ('产权性质', '国有企业', d[d['soe'] == 1]),
    ('产权性质', '民营企业', d[d['soe'] == 0]),
    ('地区', '东部', d[d['region'] == 2]),
    ('地区', '中部', d[d['region'] == 1]),
    ('地区', '西部', d[d['region'] == 0]),
    ('行业', '制造业', d[d['is_manuf'] == 1]),
    ('行业', '非制造业', d[d['is_manuf'] == 0]),
    ('企业规模', '大规模', d[d['size_grp'] == '大规模']),
    ('企业规模', '小规模', d[d['size_grp'] == '小规模']),
]
rows = []
for dim, grp, sub in hetero_specs:
    b, se, t, n = fe_did(sub, 'roa', CONTROLS)
    rows.append({'维度': dim, '分组': grp, 'did系数': round(b, 6),
                 '标准误': round(se, 6), 't值': round(t, 2),
                 '星号': stars(t), 'N': n})
het = pd.DataFrame(rows)
het.to_csv(r'D:\金融大数据\异质性分析结果.csv', index=False, encoding='utf-8-sig')
print('=== 异质性分析结果 ===')
print(het.to_string(index=False))

# ============================================================
# 二、稳健性检验
# ============================================================
d5 = winsor_by_mask(df, ['roa', 'roe'] + CONTROLS, base_mask, 0.05)
d5['prov_cn'] = d5['province'].map(fixprov)

muni = {'北京市', '上海市', '天津市', '重庆市'}

rob_specs = [
    ('基准（1%缩尾、企业聚类）', d, 'roa', CONTROLS, 'stkcd'),
    ('替换被解释变量：ROE', d, 'roe', CONTROLS, 'stkcd'),
    ('被解释变量提前一期', d, 'roa_lead', CONTROLS, 'stkcd'),
    ('剔除政策生效当年', d[d['year'] != d['eff_year']], 'roa', CONTROLS, 'stkcd'),
    ('剔除直辖市', d[~d['prov_cn'].isin(muni)], 'roa', CONTROLS, 'stkcd'),
    ('5%缩尾处理', d5, 'roa', CONTROLS, 'stkcd'),
    ('按城市聚类标准误', d, 'roa', CONTROLS, 'city'),
]
rows = []
for name, sub, yc, ctrl, cl in rob_specs:
    b, se, t, n = fe_did(sub, yc, ctrl, cluster=cl)
    rows.append({'设定': name, 'did系数': round(b, 6),
                 '标准误': round(se, 6), 't值': round(t, 2),
                 '星号': stars(t), 'N': n})
rob = pd.DataFrame(rows)
rob.to_csv(r'D:\金融大数据\稳健性检验结果.csv', index=False, encoding='utf-8-sig')
print('\n=== 稳健性检验结果 ===')
print(rob.to_string(index=False))

print('\nsaved: 异质性分析结果.csv / 稳健性检验结果.csv')
