# Train-period rows only. Stops before the train/validation boundary; never reads later labels.
import csv,sys,time,os
import numpy as np
sys.path.insert(0,os.getcwd())
from core.features import batch_features,ALLOWED_CURRENT_FIELDS
import lightgbm as lgb
END=8_726_400  # start of relative day 101, before the frozen train end 8,745,772
t0=time.time()
num=[f"C{i}" for i in range(1,15)]+[f"D{i}" for i in range(1,16)]+["dist1","dist2"]
cat=[f"M{i}" for i in range(1,10)]
rows=[];y=[];xn=[];xc=[]
with open("data/raw/train_transaction.csv",newline="") as f:
    r=csv.reader(f);h=next(r);ix={n:i for i,n in enumerate(h)}
    keep=[(n,ix[n]) for n in ("TransactionID","TransactionDT")+ALLOWED_CURRENT_FIELDS]
    ni=[ix[n] for n in num];ci=[ix[n] for n in cat];it,iy=ix["TransactionDT"],ix["isFraud"]
    last=-1
    for v in r:
        dt=int(v[it]); assert dt>=last; last=dt
        if dt>=END: break
        rows.append({n:v[i] for n,i in keep}); y.append(int(v[iy]))
        xn.append(np.array([float(v[i]) if v[i] else np.nan for i in ni],np.float32)); xc.append([v[i] for i in ci])
y=np.array(y);dt=np.array([int(a["TransactionDT"]) for a in rows]);day=dt//86400
print("rows",len(y),"days",day.min(),day.max(),round(time.time()-t0),"s",flush=True)
fe=batch_features(rows)
hist=["card1_prior_count","card1_prior_mean_amount","proxy_prior_count","proxy_prior_mean_amount"]
fl=lambda v: np.nan if v in(None,"") else float(v)
base=[np.array([fl(d["TransactionAmt"]) for d in fe])]+[np.array([fl(d[k]) for d in fe]) for k in hist]
SPLIT=81; tr=day<SPLIT; te=day>=SPLIT
def codes(vals,trn):
    m={}
    for v,t in zip(vals,trn):
        if t and v not in m: m[v]=len(m)
    return np.array([m.get(v,-1) for v in vals],float)
cc=[codes([d[c] for d in fe],tr) for c in ALLOWED_CURRENT_FIELDS[1:]]
A=np.column_stack(base+cc).astype(np.float32); catA=list(range(5,5+len(cc)))
Xc=np.column_stack([codes([q[j] for q in xc],tr) for j in range(9)]).astype(np.float32)
hour=((dt%86400)//3600).astype(np.float32)[:,None]
B=np.column_stack([A,np.array(xn),Xc,hour])
def ev(name,s):
    tp=n=0
    for d in np.unique(day[te]):
        i=np.where(day[te]==d)[0];k=len(i)//100
        top=i[np.argsort(-s[i],kind="stable")[:k]];tp+=y[te][top].sum();n+=k
    P=y[te].sum();o=np.argsort(-s);hit=y[te][o];ap=(np.cumsum(hit)/np.arange(1,len(o)+1))[hit==1].mean()
    print(f"{name}: reviewed {n} TP {tp} precision {tp/n:.3f} recall {tp/P:.3f} (max {min(1,n/P):.3f}) AP {ap:.3f}",flush=True)
amt=base[0][te];m=np.where(np.isnan(base[4]),base[2],base[4])[te];m=np.nan_to_num(m)
print("prevalence",y[te].mean());ev("current amount rule",amt/(1+m));ev("random",np.random.default_rng(1).random(te.sum()))
p=dict(n_estimators=400,num_leaves=31,max_depth=8,learning_rate=.07,min_child_samples=100,random_state=20261126,n_jobs=4,verbose=-1)
nA=A.shape[1]; N=np.array(xn)
S1={"C only":N[:,:14],"D only":N[:,14:29],"M only":Xc,"C+D+M, no card1-6/addr/email history":None}
fold=int(sys.argv[1])
if fold: tr=(day<61); te=(day>=61)&(day<81); print("fold: train days 1-60, test 61-80")
for n,x in S1.items():
    X=np.column_stack([A,x]) if x is not None else np.column_stack([A[:,[0,5]],N,Xc])
    g=lgb.LGBMClassifier(**p).fit(X[tr],y[tr]);ev("+ "+n,g.predict_proba(X[te])[:,1])
g=lgb.LGBMClassifier(**p).fit(A[tr],y[tr],categorical_feature=catA);ev("current",g.predict_proba(A[te])[:,1])
g=lgb.LGBMClassifier(**p).fit(B[tr],y[tr],categorical_feature=catA);q=g.predict_proba(B[te])[:,1];ev("all",q)
