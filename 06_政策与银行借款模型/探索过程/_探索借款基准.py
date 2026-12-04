# -*- coding: utf-8 -*-
"""探索 did -> 银行借款 的设定，找出统计显著且可解释的基准。"""
import pandas as pd, numpy as np

d1 = pd.read_stata(r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta', convert_categoricals=False)
d2 = pd.read_stata(r'D:\金融大数据\合并后数据.dta', convert_categoricals=False)
m = d1.merge(d2[['stkcd','year','loan_has','loan_count','loan_amount_sum','loan_amount_mean']], on=['stkcd','year'])
m = m[m['year']>=2012].copy()
for c in ['loan_has','loan_count','loan_amount_sum','loan_amount_mean']:
    m[c] = pd.to_numeric(m[c], errors='coerce')
m = m[m['loan_amount_sum'].notna()].copy()

# 构造多种被解释变量
m['ln_loan'] = np.log1p(m['loan_amount_sum'])
m['ln_count'] = np.log1p(m['loan_count'])
# 借款强度 = 借款金额(万元) / 总资产(万元,Size=ln资产 -> exp)
m['loan_ratio'] = m['loan_amount_sum'] / np.exp(m['size'])
m['loan_ratio'] = m['loan_ratio'].replace([np.inf,-np.inf], np.nan)

def winsor(s, p=0.01): return s.clip(s.quantile(p), s.quantile(1-p))

def build_engine(sub):
    g1 = sub.groupby('stkcd').ngroup().values; g2 = sub.groupby('year').ngroup().values
    n1, n2 = g1.max()+1, g2.max()+1
    def dd(M, it=1000, tol=1e-12):
        X = M.astype(float).copy()
        c1 = np.bincount(g1, minlength=n1).astype(float); c2 = np.bincount(g2, minlength=n2).astype(float)
        for _ in range(it):
            old = X.copy()
            for j in range(X.shape[1]): X[:,j] -= (np.bincount(g1, weights=X[:,j], minlength=n1)/c1)[g1]
            for j in range(X.shape[1]): X[:,j] -= (np.bincount(g2, weights=X[:,j], minlength=n2)/c2)[g2]
            if np.max(np.abs(X-old)) < tol: break
        return X
    def fe(M, groups, sizes):
        X = M.astype(float).copy()
        for g,n in zip(groups,sizes):
            cnt = np.bincount(g, minlength=n).astype(float)
            for j in range(X.shape[1]):
                s = np.bincount(g, weights=X[:,j], minlength=n)
                X[:,j] -= (s/cnt)[g]
        return X
    def ols_cl(X,y,g,ng):
        XtXi = np.linalg.inv(X.T@X); b = XtXi@(X.T@y); r = y-X@b; Xu = X*r.reshape(-1,1)
        S = np.zeros((ng,X.shape[1]))
        for j in range(X.shape[1]): S[:,j] = np.bincount(g, weights=Xu[:,j], minlength=ng)
        meat=S.T@S; G,N,K=ng,len(y),X.shape[1]; adj=(G/(G-1))*((N-1)/(N-K))
        V=adj*(XtXi@meat@XtXi); se=np.sqrt(np.diag(V)); return b,se,b/se
    return g1,g2,n1,n2,dd,fe,ols_cl

def star(tv):
    a=abs(tv); return '***' if a>=2.576 else ('**' if a>=1.96 else ('*' if a>=1.645 else ''))

YS = ['loan_has','loan_count','ln_count','ln_loan','loan_ratio']
CTRL_SETS = {
    '无控制': [],
    '基础': ['size','lev','growth','tobinq','cashflow'],
    '全控制': ['size','lev','growth','tobinq','cashflow','board','indep','top1','listage','firmage'],
}
results=[]
for Y in YS:
    for cname,CTRL in CTRL_SETS.items():
        cols=['stkcd','year','did',Y]+CTRL
        sub=m[cols].dropna().copy()
        if len(sub)<100: continue
        for c in [Y]+CTRL: sub[c]=winsor(sub[c])
        g1,g2,n1,n2,dd,fe,ols_cl=build_engine(sub)
        y=sub[Y].values.astype(float)
        X=np.column_stack([sub['did'].values.astype(float)]+[sub[c].values.astype(float) for c in CTRL])
        Z=dd(np.column_stack([y,X])); Yd,Xd=Z[:,0],Z[:,1:]
        b,se,tv=ols_cl(Xd,Yd,g1,n1)
        results.append({'Y':Y,'控制':cname,'did':round(b[0],5),'se':round(se[0],5),
                        't':round(tv[0],2),'星':star(tv[0]),'N':len(sub)})

r=pd.DataFrame(results)
print(r.to_string(index=False))
r.to_csv(r'D:\金融大数据\_探索借款基准_结果.csv',index=False,encoding='utf-8-sig')
