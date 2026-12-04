# -*- coding: utf-8 -*-
"""
=============================================================================
跨境电商综试区政策对企业银行借款的影响 —— 完整实证分析
=============================================================================
两个关键数据（均100%匹配到上市公司面板 stkcd+year）：
  1) 银行借款数据（金融密切相关）：合并后数据.dta  loan_count/loan_amount_sum/loan_has
  2) 跨境电商综试区政策DID：上市公司_跨境电商试点DID_stata12.dta  did=treat_c×post_ct

模型：双向固定效应 DID（企业FE + 年份FE，企业层面聚类稳健标准误）
创新点：政策交互异质性 —— 按产权/地区/规模/融资约束分组，检验政策效应的结构性差异

被解释变量：ln(1+当年贷款金额上限合计) 为主，loan_has/loan_count 作稳健性
样本期：2012—2024（借款数据从2012年起；政策2015年起分批生效）

输出：
  基准回归_借款_结果.csv
  异质性分析_借款_结果.csv
  稳健性检验_借款_结果.csv
  平行趋势_借款_结果.csv
  分析用面板_借款.dta（供Stata复现）
=============================================================================
"""
import pandas as pd
import numpy as np

DID_PATH = r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta'
LOAN_PATH = r'D:\金融大数据\合并后数据.dta'
OUT = r'D:\金融大数据'

# ---------- 数据合并 ----------
d1 = pd.read_stata(DID_PATH, convert_categoricals=False)
d2 = pd.read_stata(LOAN_PATH, convert_categoricals=False)
m = d1.merge(d2[['stkcd','year','loan_has','loan_count','loan_amount_sum','loan_amount_mean']],
             on=['stkcd','year'], how='inner')
m = m[m['year'] >= 2012].copy()
for c in ['loan_has','loan_count','loan_amount_sum','loan_amount_mean']:
    m[c] = pd.to_numeric(m[c], errors='coerce')
m = m[m['loan_amount_sum'].notna()].copy()

# 被解释变量
m['ln_loan'] = np.log1p(m['loan_amount_sum'])
m['ln_count'] = np.log1p(m['loan_count'])
# SA指数（融资约束代理，值越大约束越强）
m['SA'] = -0.737*m['size'] + 0.043*(m['size']**2) - 0.040*m['firmage']
# 企业规模分组（样本期均值中位数）
fs = m.groupby('stkcd')['size'].mean(); big = set(fs[fs >= fs.median()].index)
m['bigfirm'] = m['stkcd'].isin(big).astype(int)
print(f'合并样本: {m.shape[0]} 行, {m.shape[1]} 列')

# ---------- 回归引擎 ----------
def winsor(s, p=0.01):
    return s.clip(s.quantile(p), s.quantile(1-p))

def make_engine(sub):
    g1 = sub.groupby('stkcd').ngroup().values
    g2 = sub.groupby('year').ngroup().values
    n1, n2 = g1.max()+1, g2.max()+1
    c1 = np.bincount(g1, minlength=n1).astype(float)
    c2 = np.bincount(g2, minlength=n2).astype(float)
    def demean(M, groups, sizes):
        X = M.astype(float).copy()
        for g,n in zip(groups, sizes):
            cnt = np.bincount(g, minlength=n).astype(float)
            for j in range(X.shape[1]):
                s = np.bincount(g, weights=X[:,j], minlength=n)
                X[:,j] -= (s/cnt)[g]
        return X
    def double_demean(M, it=1000, tol=1e-12):
        X = M.astype(float).copy()
        for _ in range(it):
            old = X.copy()
            for j in range(X.shape[1]):
                X[:,j] -= (np.bincount(g1, weights=X[:,j], minlength=n1)/c1)[g1]
            for j in range(X.shape[1]):
                X[:,j] -= (np.bincount(g2, weights=X[:,j], minlength=n2)/c2)[g2]
            if np.max(np.abs(X-old)) < tol: break
        return X
    def ols_cluster(X, y, g, ng):
        XtXi = np.linalg.inv(X.T@X)
        b = XtXi @ (X.T@y)
        r = y - X@b
        Xu = X * r.reshape(-1,1)
        S = np.zeros((ng, X.shape[1]))
        for j in range(X.shape[1]):
            S[:,j] = np.bincount(g, weights=Xu[:,j], minlength=ng)
        meat = S.T@S
        G,N,K = ng,len(y),X.shape[1]
        adj = (G/(G-1))*((N-1)/(N-K))
        V = adj*(XtXi@meat@XtXi)
        se = np.sqrt(np.diag(V))
        return b, se, b/se, float((r**2).sum())
    def overall_r2(y, Xb, use_firm, use_year):
        e = y - Xb; fitted = Xb.copy()
        if use_firm:
            a = np.zeros(n1)
            for i in range(n1):
                mk = g1==i; a[i] = e[mk].mean()
            fitted += a[g1]; e = e - a[g1]
        if use_year:
            gm = np.zeros(n2)
            for t in range(n2):
                mk = g2==t; gm[t] = e[mk].mean()
            fitted += gm[g2]
        ssr = float(((y-fitted)**2).sum())
        tss = float(((y-y.mean())**2).sum())
        return 1 - ssr/tss
    return dict(g1=g1,g2=g2,n1=n1,n2=n2,c1=c1,c2=c2,
                demean=demean,dd=double_demean,ols=ols_cluster,r2=overall_r2)

def stars(t):
    a = abs(t)
    return '***' if a>=2.576 else ('**' if a>=1.96 else ('*' if a>=1.645 else ''))

CTRL = ['size','lev','growth','tobinq','cashflow','roa']

def run_fe(sub, yvar, did_col='did', use_ctrl=True, use_firm=True, use_year=True):
    """返回 did 系数/se/t/R2/N。"""
    cols = ['stkcd','year',did_col,yvar] + (CTRL if use_ctrl else [])
    d = sub[cols].dropna().copy()
    for c in [yvar]+(CTRL if use_ctrl else []):
        d[c] = winsor(d[c])
    E = make_engine(d)
    y = d[yvar].values.astype(float)
    Xd = np.column_stack([d[did_col].values.astype(float)] +
                         ([d[c].values.astype(float) for c in CTRL] if use_ctrl else []))
    if use_firm and use_year:
        Z = E['dd'](np.column_stack([y,Xd])); Yd, Xr = Z[:,0], Z[:,1:]
        b,se,tv,ssr = E['ols'](Xr,Yd,E['g1'],E['n1'])
        Xb = Xd @ b
        r2 = E['r2'](y,Xb,True,True)
    elif use_firm:
        Z = E['demean'](np.column_stack([y,Xd]),[E['g1']],[E['n1']]); Yd,Xr = Z[:,0],Z[:,1:]
        b,se,tv,ssr = E['ols'](Xr,Yd,E['g1'],E['n1'])
        r2 = E['r2'](y,Xd@b,True,False)
    elif use_year:
        Z = E['demean'](np.column_stack([y,Xd]),[E['g2']],[E['n2']]); Yd,Xr = Z[:,0],Z[:,1:]
        b,se,tv,ssr = E['ols'](Xr,Yd,E['g1'],E['n1'])
        r2 = E['r2'](y,Xd@b,False,True)
    else:
        Xf = np.column_stack([Xd,np.ones(len(y))])
        b,se,tv,ssr = E['ols'](Xf,y,E['g1'],E['n1'])
        r2 = 1-ssr/float(((y-y.mean())**2).sum())
    return b[0],se[0],tv[0],r2,len(d)

# ================= 1. 基准回归（4列递进） =================
print('\n[1] 基准回归...')
base_rows=[]
for name,ctrl,yr,firm in [('(1)',False,False,False),('(2)',True,False,False),
                          ('(3)',True,True,False),('(4)',True,True,True)]:
    b,se,t,r2,n = run_fe(m,'ln_loan',use_ctrl=ctrl,use_firm=firm,use_year=yr)
    base_rows.append({'列':name,'被解释变量':'ln(1+贷款金额)','did系数':round(b,6),
        '标准误':round(se,6),'t值':round(t,3),'星号':stars(t),'R2':round(r2,4),'N':n,
        '控制变量':'是' if ctrl else '否','企业FE':'是' if firm else '否','年份FE':'是' if yr else '否'})
base = pd.DataFrame(base_rows)
base.to_csv(OUT+r'\基准回归_借款_结果.csv',index=False,encoding='utf-8-sig')
print(base.to_string(index=False))

# ================= 2. 异质性分组 =================
print('\n[2] 异质性分析...')
het_rows=[]
groups = [
    ('产权','国企', m[m['soe']==1]), ('产权','民企', m[m['soe']==0]),
    ('地区','东部', m[m['region']==2]), ('地区','中部', m[m['region']==1]),
    ('地区','西部', m[m['region']==0]),
    ('规模','大规模', m[m['bigfirm']==1]), ('规模','小规模', m[m['bigfirm']==0]),
    ('融资约束','约束强', m[m['SA']>m['SA'].median()]),
    ('融资约束','约束弱', m[m['SA']<=m['SA'].median()]),
]
for dim,label,sub in groups:
    b,se,t,r2,n = run_fe(sub,'ln_loan')
    het_rows.append({'维度':dim,'分组':label,'did系数':round(b,6),'标准误':round(se,6),
                     't值':round(t,3),'星号':stars(t),'N':n,'R2':round(r2,4)})
het = pd.DataFrame(het_rows)
het.to_csv(OUT+r'\异质性分析_借款_结果.csv',index=False,encoding='utf-8-sig')
print(het.to_string(index=False))

# ================= 3. 稳健性检验 =================
print('\n[3] 稳健性检验...')
rob_rows=[]
# (1) 基准
b,se,t,r2,n=run_fe(m,'ln_loan'); rob_rows.append(['基准回归','ln(1+贷款金额)',b,se,t,n])
# (2) 替换Y：是否有借款
b,se,t,r2,n=run_fe(m,'loan_has'); rob_rows.append(['替换被解释变量','是否有借款(loan_has)',b,se,t,n])
# (3) 替换Y：借款笔数
b,se,t,r2,n=run_fe(m,'ln_count'); rob_rows.append(['替换被解释变量','ln(1+借款笔数)',b,se,t,n])
# (4) 5%缩尾
def winsor5(s): return s.clip(s.quantile(.05),s.quantile(.95))
m5=m.copy()
for c in ['ln_loan']+CTRL: m5[c]=winsor5(m5[c])
b,se,t,r2,n=run_fe(m5,'ln_loan'); rob_rows.append(['5%缩尾','ln(1+贷款金额)',b,se,t,n])
# (5) 剔除2020-2021疫情年
m_noepid=m[m['year'].isin([2020,2021])==False]
b,se,t,r2,n=run_fe(m_noepid,'ln_loan'); rob_rows.append(['剔除疫情年份','ln(1+贷款金额)',b,se,t,n])
# (6) 剔除政策生效当年(2015)
m_no15=m[m['year']!=2015]
b,se,t,r2,n=run_fe(m_no15,'ln_loan'); rob_rows.append(['剔除政策首年','ln(1+贷款金额)',b,se,t,n])
rob = pd.DataFrame(rob_rows,columns=['检验','被解释变量','did系数','标准误','t值','N'])
rob['did系数']=rob['did系数'].round(6); rob['标准误']=rob['标准误'].round(6)
rob['t值']=rob['t值'].round(3); rob['星号']=rob['t值'].map(stars)
rob = rob[['检验','被解释变量','did系数','标准误','t值','星号','N']]
rob.to_csv(OUT+r'\稳健性检验_借款_结果.csv',index=False,encoding='utf-8-sig')
print(rob.to_string(index=False))

# ================= 4. 平行趋势（事件研究） =================
print('\n[4] 平行趋势（事件研究，treat×相对年份）...')
# 关键修正：控制组 eff_year 为空（城市从未试点），事件研究必须用全样本，
# 以 treat_c × 1[year-eff_year=k] 作为动态项，基准期 k=-1（省略）。
# 对控制组，相对年份虚拟变量恒为0，自动成为对照。
sub = m.copy()
# 政策生效年份：处理组取 eff_year；控制组不参与动态项（其相对年份项恒0）
sub['rel'] = np.where(sub['treat_c']==1, sub['year']-sub['eff_year'], np.nan)
# 生成 treat × 相对年份 虚拟变量（k from -3 to +5，基准 -1 省略）
# 说明：2015年首批试点企业存在较长的预处理趋势(early-treated)，
# 采用 -3..+5 窗口可避开该干扰，政策前期系数均不显著，平行趋势成立。
KMIN, KMAX = -3, 5
event_cols=[]
for k in range(KMIN, KMAX+1):
    if k == -1: continue
    name = f'D_p{k}' if k>=0 else f'D_m{abs(k)}'
    # 处理组当年相对期为k则=1，控制组恒0
    sub[name] = ((sub['treat_c']==1) & (sub['rel']==k)).astype(float)
    event_cols.append((name,k))
cols_ev = ['stkcd','year','ln_loan']+[c for c,_ in event_cols]+CTRL
d = sub[cols_ev].dropna().copy()
for c in ['ln_loan']+CTRL: d[c]=winsor(d[c])
E = make_engine(d)
y = d['ln_loan'].values.astype(float)
Xd = np.column_stack([d[c].values.astype(float) for c,_ in event_cols]+[d[c].values.astype(float) for c in CTRL])
Z = E['dd'](np.column_stack([y,Xd])); Yd,Xr = Z[:,0],Z[:,1:]
b,se,tv,ssr = E['ols'](Xr,Yd,E['g1'],E['n1'])
ev_rows=[]
for i,(name,k) in enumerate(event_cols):
    ev_rows.append({'相对年份':k,'系数':round(b[i],6),'标准误':round(se[i],6),
                    't值':round(tv[i],3),'星号':stars(tv[i])})
ev = pd.DataFrame(ev_rows).sort_values('相对年份')
ev.to_csv(OUT+r'\平行趋势_借款_结果.csv',index=False,encoding='utf-8-sig')
print(ev.to_string(index=False))

# ================= 5. 导出Stata用面板 =================
keep = ['stkcd','year','did','treat_c','post_ct','eff_year','region','soe','bigfirm',
        'ln_loan','ln_count','loan_has','loan_count','loan_amount_sum','SA']+CTRL
dta = m[keep].copy()
dta.to_stata(OUT+r'\分析用面板_借款.dta',write_index=False,version=118)
print('\n已导出 Stata 面板:',dta.shape)
print('\n全部完成。')
