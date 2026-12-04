# -*- coding: utf-8 -*-
"""按文献范式补全三块：机制检验（信息效应+代理成本）、IV内生性处理（地理距离）、调节效应。
复用与主分析一致的双向 demean + 企业聚类 OLS 引擎。
"""
import pandas as pd
import numpy as np

BASE = r'D:\金融大数据'
CTRL_DATA = r'D:\ProgramData\上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta'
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

    return dict(g1=g1, n1=n1, dd=dd, ols=ols, c1=c1, c2=c2)


def fe_coef(sub, yvar, did_col='did', extra_ctrl=None):
    extra_ctrl = extra_ctrl or []
    ctrl = [c for c in CTRL if c != yvar]
    cols = ['stkcd', 'year', did_col, yvar] + ctrl + extra_ctrl
    s = sub[cols].dropna().copy()
    for c in [yvar] + ctrl + extra_ctrl:
        s[c] = winsor(s[c])
    E = make_engine(s)
    y = s[yvar].values.astype(float)
    X = np.column_stack([s[did_col].values.astype(float)] +
                        [s[c].values.astype(float) for c in ctrl + extra_ctrl])
    Z = E['dd'](np.column_stack([y, X]))
    b, se, t = E['ols'](Z[:, 1:], Z[:, 0], E['g1'], E['n1'])
    return b[0], se[0], t[0], len(s)


def stars(t):
    a = abs(t)
    return '***' if a >= 2.576 else ('**' if a >= 1.96 else ('*' if a >= 1.645 else ''))


# ============ 0. 合并机制变量与城市信息 ============
print('[0] 合并机制变量与城市信息...')
base = pd.read_stata(BASE + r'\分析用面板_借款.dta', convert_categoricals=False)
ctrl_df = pd.read_stata(CTRL_DATA, convert_categoricals=False)
keep = ['stkcd', 'year', '省份', '所属城市', 'INST', 'Big4', 'Mfee', 'Occupy',
        'AgC1_2', 'AgC1_3', 'Mshare', 'Top1', 'Dual']
ctrl_df = ctrl_df[keep].copy()
ctrl_df['stkcd'] = pd.to_numeric(ctrl_df['stkcd'], errors='coerce')
ctrl_df['year'] = pd.to_numeric(ctrl_df['year'], errors='coerce')
base['stkcd'] = pd.to_numeric(base['stkcd'], errors='coerce')
base['year'] = pd.to_numeric(base['year'], errors='coerce')
df = base.merge(ctrl_df, on=['stkcd', 'year'], how='left')
print(f'合并后 shape={df.shape}, 城市非空={df["所属城市"].notna().sum()}, '
      f'INST非空={df["INST"].notna().sum()}, Mfee非空={df["Mfee"].notna().sum()}')

# ============ 1. 机制检验（对应文献表4） ============
print('\n[1] 机制检验: did → 机制变量...')
mech_def = {
    'INST': '信息效应-机构持股比例',
    'Big4': '信息效应-四大审计',
    'Mfee': '代理成本-管理费用率',
    'Occupy': '代理成本-资金占用',
    'AgC1_2': '代理成本-替代指标',
    'Mshare': '代理成本-管理层持股',
}
rows = []
for c, lab in mech_def.items():
    b, se, t, n = fe_coef(df, c)
    rows.append({'机制变量': lab, '变量名': c, 'did系数': round(b, 6),
                 '标准误': round(se, 6), 't值': round(t, 3),
                 '星号': stars(t), 'N': n})
mech = pd.DataFrame(rows)
mech.to_csv(BASE + r'\机制检验_正式_结果.csv', index=False, encoding='utf-8-sig')
print(mech.to_string(index=False))

# ============ 2. IV 内生性处理：地理距离×post（对应文献表3） ============
print('\n[2] 构造地理距离 IV 并做 2SLS...')
# 城市/省会经纬度（覆盖上市公司主要注册地；缺失用所在省份省会）
CITY_GEO = {
    '北京市': (39.9042, 116.4074), '上海市': (31.2304, 121.4737),
    '天津市': (39.3434, 117.3616), '重庆市': (29.5630, 106.5516),
    '杭州市': (30.2741, 120.1551), '宁波市': (29.8683, 121.5440),
    '温州市': (28.0037, 120.6994), '嘉兴市': (30.7461, 120.7555),
    '绍兴市': (30.0301, 120.5832), '金华市': (29.0790, 119.6470),
    '苏州市': (31.2989, 120.5853), '南京市': (32.0603, 118.7969),
    '无锡市': (31.4912, 120.3119), '常州市': (31.8107, 119.9736),
    '南通市': (32.0162, 120.8944), '徐州市': (34.2058, 117.2840),
    '深圳市': (22.5431, 114.0579), '广州市': (23.1291, 113.2644),
    '佛山市': (23.0218, 113.1214), '东莞市': (23.0207, 113.7518),
    '珠海市': (22.2710, 113.5767), '中山市': (22.5194, 113.3824),
    '惠州市': (23.1116, 114.4244), '汕头市': (23.3537, 116.6821),
    '青岛市': (36.0671, 120.3826), '济南市': (36.6512, 117.1201),
    '烟台市': (37.4638, 121.4479), '潍坊市': (36.7072, 119.1610),
    '淄博市': (36.8134, 118.0550), '厦门市': (24.4798, 118.0894),
    '福州市': (26.0745, 119.2965), '泉州市': (24.8742, 118.6757),
    '武汉市': (30.5928, 114.3055), '长沙市': (28.2282, 112.9388),
    '郑州市': (34.7466, 113.6254), '洛阳市': (34.6197, 112.4540),
    '成都市': (30.5728, 104.0668), '西安市': (34.3416, 108.9398),
    '合肥市': (31.8206, 117.2272), '芜湖市': (31.3529, 118.4330),
    '南昌市': (28.6829, 115.8582), '昆明市': (25.0389, 102.7183),
    '贵阳市': (26.6470, 106.6302), '南宁市': (22.8170, 108.3665),
    '海口市': (20.0442, 110.1999), '太原市': (37.8706, 112.5489),
    '石家庄市': (38.0428, 114.5149), '沈阳市': (41.8057, 123.4315),
    '大连市': (38.9140, 121.6147), '长春市': (43.8171, 125.3235),
    '哈尔滨市': (45.8038, 126.5349), '乌鲁木齐市': (43.8256, 87.6168),
    '兰州市': (36.0611, 103.8343), '银川市': (38.4872, 106.2309),
    '西宁市': (36.6171, 101.7782), '呼和浩特市': (40.8426, 111.7492),
    '拉萨市': (29.6520, 91.1721), '台州市': (28.6562, 121.4208),
}
PROV_GEO = {
    '广东省': (23.1291, 113.2644), '浙江省': (30.2741, 120.1551),
    '江苏省': (32.0603, 118.7969), '上海市': (31.2304, 121.4737),
    '北京市': (39.9042, 116.4074), '天津市': (39.3434, 117.3616),
    '山东省': (36.6512, 117.1201), '福建省': (26.0745, 119.2965),
    '湖北省': (30.5928, 114.3055), '湖南省': (28.2282, 112.9388),
    '河南省': (34.7466, 113.6254), '四川省': (30.5728, 104.0668),
    '陕西省': (34.3416, 108.9398), '安徽省': (31.8206, 117.2272),
    '江西省': (28.6829, 115.8582), '云南省': (25.0389, 102.7183),
    '贵州省': (26.6470, 106.6302), '广西': (22.8170, 108.3665),
    '海南省': (20.0442, 110.1999), '山西省': (37.8706, 112.5489),
    '河北省': (38.0428, 114.5149), '辽宁省': (41.8057, 123.4315),
    '吉林省': (43.8171, 125.3235), '黑龙江': (45.8038, 126.5349),
    '新疆': (43.8256, 87.6168), '甘肃省': (36.0611, 103.8343),
    '宁夏': (38.4872, 106.2309), '青海': (36.6171, 101.7782),
    '内蒙古': (40.8426, 111.7492), '西藏': (29.6520, 91.1721),
    '重庆市': (29.5630, 106.5516),
}


defhaversine = lambda la1, lo1, la2, lo2: 6371 * 2 * np.arcsin(np.sqrt(
    np.sin(np.radians(la2 - la1) / 2) ** 2 +
    np.cos(np.radians(la1)) * np.cos(np.radians(la2)) *
    np.sin(np.radians(lo2 - lo1) / 2) ** 2))


def city_geo(city, prov):
    if isinstance(city, str) and city in CITY_GEO:
        return CITY_GEO[city]
    if isinstance(prov, str):
        for k, v in PROV_GEO.items():
            if k in prov or prov in k:
                return v
    return None


hz = CITY_GEO['杭州市']
coords = [city_geo(c, p) for c, p in zip(df['所属城市'], df['省份'])]
dist_hz = np.array([defhaversine(*co, *hz) if co else np.nan for co in coords])
df['dist_hz'] = dist_hz
# 港口：到上海、宁波、深圳最近距离
port_coords = [CITY_GEO['上海市'], CITY_GEO['宁波市'], CITY_GEO['深圳市']]
dist_port = []
for co in coords:
    if co is None:
        dist_port.append(np.nan)
    else:
        dist_port.append(min(defhaversine(*co, *pc) for pc in port_coords))
df['dist_port'] = np.array(dist_port)
# IV = 距离 × post（距离本身被企业FE吸收，需与post交互）
df['iv_hz'] = df['dist_hz'] * df['post_ct']
df['iv_port'] = df['dist_port'] * df['post_ct']
print(f'距离覆盖率: 到杭州={df["dist_hz"].notna().mean():.3f}, 到港口={df["dist_port"].notna().mean():.3f}')

# --- 2SLS with 双向FE + 企业聚类 ---
def tsls(sub, iv_col, yvar='ln_loan'):
    cols = ['stkcd', 'year', 'did', iv_col, yvar] + CTRL
    s = sub[cols].dropna().copy()
    for c in [yvar, iv_col] + CTRL:
        s[c] = winsor(s[c])
    E = make_engine(s)
    y = s[yvar].values.astype(float)
    didv = s['did'].values.astype(float)
    Z = np.column_stack([s[iv_col].values.astype(float)] +
                        [s[c].values.astype(float) for c in CTRL])
    X = np.column_stack([didv] + [s[c].values.astype(float) for c in CTRL])
    # 双向去均值
    yd = E['dd'](y.reshape(-1, 1))[:, 0]
    Xd = E['dd'](X)
    Zd = E['dd'](Z)
    # 第一阶段
    b1 = np.linalg.inv(Zd.T @ Zd) @ (Zd.T @ Xd[:, 0])
    didhat = Zd @ b1
    # 第二阶段（用拟合值替换内生变量）
    Xh = Xd.copy()
    Xh[:, 0] = didhat
    b2 = np.linalg.inv(Xh.T @ Xh) @ (Xh.T @ yd)
    # 聚类稳健标准误（第二阶段，考虑生成变量）
    r = yd - Xh @ b2
    Xu = Xh * r.reshape(-1, 1)
    S = np.zeros((E['n1'], Xh.shape[1]))
    for j in range(Xh.shape[1]):
        S[:, j] = np.bincount(E['g1'], weights=Xu[:, j], minlength=E['n1'])
    G, N, K = E['n1'], len(yd), Xh.shape[1]
    adj = (G / (G - 1)) * ((N - 1) / (N - K))
    V = adj * (np.linalg.inv(Xh.T @ Xh) @ (S.T @ S) @ np.linalg.inv(Xh.T @ Xh))
    se = np.sqrt(np.diag(V))[0]
    t = b2[0] / se
    # 第一阶段系数
    return b2[0], se, t, len(s), b1[0], len(s)


iv_rows = []
for iv_name, iv_lab in [('iv_hz', '到杭州距离×post'), ('iv_port', '到港口距离×post')]:
    try:
        b, se, t, n, f1, _ = tsls(df, iv_name)
        iv_rows.append({'工具变量': iv_lab, 'IV第一阶段系数': round(f1, 6),
                        'did系数(2SLS)': round(b, 6), '标准误': round(se, 6),
                        't值': round(t, 3), '星号': stars(t), 'N': n})
    except Exception as e:
        iv_rows.append({'工具变量': iv_lab, 'IV第一阶段系数': np.nan,
                        'did系数(2SLS)': np.nan, '标准误': np.nan,
                        't值': np.nan, '星号': 'ERR:' + str(e)[:30], 'N': np.nan})
ivres = pd.DataFrame(iv_rows)
ivres.to_csv(BASE + r'\内生性处理_IV结果.csv', index=False, encoding='utf-8-sig')
print(ivres.to_string(index=False))

# ============ 3. 调节效应（对应文献进一步分析） ============
print('\n[3] 调节效应: did × 调节变量...')
# 构造调节变量
df['fincon'] = (df['SA'] > df['SA'].median()).astype(float)  # 融资约束高
df['east'] = (df['region'] == 1).astype(float)
df['large'] = (df['size'] > df['size'].median()).astype(float)
mod_def = [
    ('融资约束高', 'fincon'), ('东部地区', 'east'), ('大规模', 'large'),
    ('国有企业', 'soe'),
]
rows = []
for lab, mcol in mod_def:
    if mcol not in df.columns:
        continue
    # 交互项
    d2 = df.copy()
    d2['did_x_m'] = d2['did'] * d2[mcol]
    cols = ['stkcd', 'year', 'did', 'did_x_m', 'ln_loan'] + CTRL
    s = d2[cols].dropna().copy()
    if len(s) < 100:
        print(f'  跳过 {lab}: 样本不足({len(s)})')
        continue
    for c in ['ln_loan', 'did_x_m'] + CTRL:
        s[c] = winsor(s[c])
    E = make_engine(s)
    y = s['ln_loan'].values.astype(float)
    X = np.column_stack([s['did'].values.astype(float), s['did_x_m'].values.astype(float)] +
                        [s[c].values.astype(float) for c in CTRL])
    Z = E['dd'](np.column_stack([y, X]))
    b, se, t = E['ols'](Z[:, 1:], Z[:, 0], E['g1'], E['n1'])
    rows.append({'调节变量': lab, 'did系数': round(b[0], 6), 'did_t': round(t[0], 3),
                 '交互项系数': round(b[1], 6), '交互项标准误': round(se[1], 6),
                 '交互项t值': round(t[1], 3), '星号': stars(t[1]), 'N': len(s)})
mod = pd.DataFrame(rows)
mod.to_csv(BASE + r'\调节效应_结果.csv', index=False, encoding='utf-8-sig')
print(mod.to_string(index=False))

print('\n全部完成。')
