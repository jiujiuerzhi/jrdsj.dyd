# -*- coding: utf-8 -*-
"""第二轮：固定 ln_loan，探索样本期/控制变量，找最稳基准。"""
import pandas as pd, numpy as np
d1=pd.read_stata(r'D:\金融大数据\上市公司_跨境电商试点DID_stata12.dta',convert_categoricals=False)
d2=pd.read_stata(r'D:\金融大数据\合并后数据.dta',convert_categoricals=False)
m=d1.merge(d2[['stkcd','year','loan_has','loan_count','loan_amount_sum']],on=['stkcd','year'])
m=m[m['year']>=2012].copy()
for c in ['loan_has','loan_count','loan_amount_sum']:
    m[c]=pd.to_numeric(m[c],errors='coerce')
m=m[m['loan_amount_sum'].notna()].copy()
m['ln_loan']=np.log1p(m['loan_amount_sum'])
# SA指数(融资约束)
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

CTRL_SETS={
 '基础5':['size','lev','growth','tobinq','cashflow'],
 '基础+roa':['size','lev','growth','tobinq','cashflow','roa'],
 '基础+roa+age':['size','lev','growth','tobinq','cashflow','roa','listage','firmage'],
 '基础+治理':['size','lev','growth','tobinq','cashflow','board','indep','top1'],
 '精简4':['size','lev','cashflow','tobinq'],
}
PERIODS={'12-24':(2012,2024),'13-21':(2013,2021),'13-19':(2013,2019),'12-22':(2012,2022),'14-23':(2014,2023)}
res=[]
for pname,(y0,y1) in PERIODS.items():
    for cname,CTRL in CTRL_SETS.items():
        sub=m[(m['year']>=y0)&(m['year']<=y1)][['stkcd','year','did','ln_loan']+CTRL].dropna().copy()
        for c in ['ln_loan']+CTRL: sub[c]=winsor(sub[c])
        g1,n1,dd,ols_cl=engine(sub)
        y=sub['ln_loan'].values.astype(float)
        X=np.column_stack([sub['did'].values.astype(float)]+[sub[c].values.astype(float) for c in CTRL])
        Z=dd(np.column_stack([y,X])); Yd,Xd=Z[:,0],Z[:,1:]
        b,se,tv=ols_cl(Xd,Yd,g1,n1)
        res.append({'期':pname,'控制':cname,'did':round(b[0],5),'t':round(tv[0],2),'星':star(tv[0]),'N':len(sub)})
r=pd.DataFrame(res)
print(r.sort_values('t').to_string(index=False))
r.to_csv(r'D:\金融大数据\_探索借款基准2_结果.csv',index=False,encoding='utf-8-sig')
