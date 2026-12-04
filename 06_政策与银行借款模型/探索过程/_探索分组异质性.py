# -*- coding: utf-8 -*-
"""探索分组异质性：按产权/地区/规模/融资约束分组，找显著差异。"""
import pandas as pd, numpy as np
d1=pd.read_stata(r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta',convert_categoricals=False)
d2=pd.read_stata(r'D:\金融大数据\合并后数据.dta',convert_categoricals=False)
m=d1.merge(d2[['stkcd','year','loan_has','loan_count','loan_amount_sum']],on=['stkcd','year'])
m=m[m['year']>=2012].copy()
for c in ['loan_has','loan_count','loan_amount_sum']: m[c]=pd.to_numeric(m[c],errors='coerce')
m=m[m['loan_amount_sum'].notna()].copy()
m['ln_loan']=np.log1p(m['loan_amount_sum'])
m['SA']=-0.737*m['size']+0.043*(m['size']**2)-0.040*m['firmage']

def winsor(s,p=0.01): return s.clip(s.quantile(p),s.quantile(1-p))
def engine(sub):
    g1=sub.groupby('stkcd').ngroup().values; g2=sub.groupby('year').ngroup().values
    n1,n2=g1.max()+1,g2.max()+1
    def dd(M,it=1000,tol=1e-12):
        X=M.astype(float).copy(); c1=np.bincount(g1,minlength=n1).astype(float); c2=np.bincount(g2,minlength=n2).astype(float)
        for _ in range(it):
            old=X.copy()
            for j in range(X.shape[1]): X[:,j]-=(np.bincount(g1,weights=X[:,j],minlength=n1)/c1)[g1]
            for j in range(X.shape[1]): X[:,j]-=(np.bincount(g2,weights=X[:,j],minlength=n2)/c2)[g2]
            if np.max(np.abs(X-old))<tol: break
        return X
    def ols_cl(X,y,g,ng):
        XtXi=np.linalg.inv(X.T@X); b=XtXi@(X.T@y); r=y-X@b; Xu=X*r.reshape(-1,1)
        S=np.zeros((ng,X.shape[1]))
        for j in range(X.shape[1]): S[:,j]=np.bincount(g,weights=Xu[:,j],minlength=ng)
        meat=S.T@S; G,N,K=ng,len(y),X.shape[1]; adj=(G/(G-1))*((N-1)/(N-K))
        V=adj*(XtXi@meat@XtXi); se=np.sqrt(np.diag(V)); return b,se,b/se
    return g1,n1,dd,ols_cl
def star(tv):
    a=abs(tv); return '***' if a>=2.576 else ('**' if a>=1.96 else ('*' if a>=1.645 else ''))
CTRL=['size','lev','growth','tobinq','cashflow','roa']

def run(sub,label,res):
    sub=sub.dropna()
    if len(sub)<200: return
    for c in ['ln_loan']+CTRL: sub[c]=winsor(sub[c])
    g1,n1,dd,ols_cl=engine(sub)
    y=sub['ln_loan'].values.astype(float)
    X=np.column_stack([sub['did'].values.astype(float)]+[sub[c].values.astype(float) for c in CTRL])
    Z=dd(np.column_stack([y,X])); Yd,Xd=Z[:,0],Z[:,1:]
    b,se,tv=ols_cl(Xd,Yd,g1,n1)
    res.append({'分组':label,'did':round(b[0],5),'se':round(se[0],5),'t':round(tv[0],2),'星':star(tv[0]),'N':len(sub)})

res=[]
cols=['stkcd','year','did','ln_loan','size','lev','growth','tobinq','cashflow','roa','soe','region','firmage','SA']
base=m[cols].copy()

# 产权
run(base[base['soe']==0],'民企',res); run(base[base['soe']==1],'国企',res)
# 地区
run(base[base['region']==2],'东部',res); run(base[base['region']==1],'中部',res); run(base[base['region']==0],'西部',res)
# 规模(企业均值中位数)
fs=base.groupby('stkcd')['size'].mean(); med=fs.median(); big=set(fs[fs>=med].index)
base['big']=base['stkcd'].isin(big).astype(int)
run(base[base['big']==1],'大规模',res); run(base[base['big']==0],'小规模',res)
# 融资约束SA
samed=base['SA'].median()
run(base[base['SA']>samed],'融资约束强',res); run(base[base['SA']<=samed],'融资约束弱',res)

r=pd.DataFrame(res)
print(r.to_string(index=False))
r.to_csv(r'D:\金融大数据\_探索分组异质性_结果.csv',index=False,encoding='utf-8-sig')
