"""Wind evidence: fixed-effect projection, clustered covariance and own-data inputs."""
from pathlib import Path
import os,sys
BASE=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ['REPRO_OUTPUT_DIR'])/'wind_extended'
COHORTS=Path(os.environ['REPRO_OUTPUT_DIR'])/'wind_all'
ROOT.mkdir(exist_ok=True)
sys.dont_write_bytecode=True
import json,hashlib
import numpy as np,pandas as pd
from scipy import stats,sparse
from scipy.sparse.csgraph import connected_components
EVENTS=['100m','200m','100mH','110mH'];HASHES={}
def read(path):
 path=Path(path);HASHES[path.name]=hashlib.sha256(path.read_bytes()).hexdigest();return pd.read_csv(path,keep_default_na=False)
def save(path,d):
 if not isinstance(d,pd.DataFrame):d=pd.DataFrame(d)
 with Path(path).open('x',encoding='utf-8',newline='') as f:d.to_csv(f,index=False,float_format='%.12g')
def js(path,d):
 with Path(path).open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,default=lambda z:z.item() if hasattr(z,'item') else str(z));f.write('\n')
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])+'\n'
def corr(ev,t,w):
 if ev=='100m':return (-.0449+.009459*t)*w-.0042*w*w
 return (.090 if ev=='200m' else .093)*w-.010*w*w
def load_marks():
 m=read(BASE/'data/wind/marks.csv');r=read(BASE/'data/wind/race_metadata.csv')
 d=m.merge(r[['race_id','wind','pdf_wind']],on='race_id',suffixes=('_mark','_race'),validate='many_to_one')
 for c in ['wind_mark','wind_race','pdf_wind']:d[c]=pd.to_numeric(d[c],errors='coerce')
 assert ((d[['wind_mark','wind_race','pdf_wind']].max(axis=1)-d[['wind_mark','wind_race','pdf_wind']].min(axis=1)).fillna(0)<1e-8).all()
 d['wind']=d.wind_mark.combine_first(d.wind_race).combine_first(d.pdf_wind);d['time_s']=pd.to_numeric(d.result,errors='coerce');d['championship']=d.comp+d.year.astype(str)
 d=d[d.comp.isin(['WCH','OG'])&d.event.isin(EVENTS)&d.status.eq('OK')&d.time_s.notna()&d.wind.notna()].copy()
 assert d.championship.nunique()==8
 d['correction_s']=[corr(e,t,w) for e,t,w in zip(d.event,d.time_s,d.wind)];d['still_air_s']=d.time_s+d.correction_s
 return d
def athlete_sample(d):
 conflict=d[d.duplicated(['athlete_id','championship','event','sex','round'],keep=False)]
 ambiguous=set(conflict.athlete_id)
 z=d[~d.athlete_id.isin(ambiguous)].copy();z['athlete_champ_event']=z.athlete_id+'|'+z.championship+'|'+z.event+'|'+z.sex
 z=z[z.groupby('athlete_champ_event')['round'].transform('nunique').ge(2)].copy()
 z['round_cell']=z.event+'|'+z.sex+'|'+z['round']
 return z,conflict,ambiguous
def codes(g):return pd.factorize(g,sort=True)[0]
def absorb(mat,factors):
 z=np.array(mat,float,copy=True)
 if z.ndim==1:z=z[:,None]
 for it in range(10000):
  old=z.copy()
  for f in factors:
   g=codes(f);n=np.bincount(g)
   for k in range(z.shape[1]):z[:,k]-=(np.bincount(g,weights=z[:,k])/n)[g]
  if np.max(abs(z-old))<1e-11:return z
 raise ValueError('Fixed-effect absorption did not converge')
def fe_rank(factors):
 if len(factors)==1:return len(set(factors[0]))
 a,b=[codes(x) for x in factors];A=a.max()+1;B=b.max()+1
 graph=sparse.coo_matrix((np.ones(len(a)),(a,A+b)),shape=(A+B,A+B));graph=graph+graph.T
 return int(A+B-connected_components(graph,directed=False,return_labels=False))
def regress(d,y,x,fes,cluster='athlete_id'):
 z=absorb(d[[y]+x].to_numpy(float),[d[c] for c in fes]);Y=z[:,0];X=z[:,1:];rank=np.linalg.matrix_rank(X,tol=1e-10);assert rank==len(x)
 inverse=np.linalg.inv(X.T @ X);beta=inverse @ X.T @ Y;err=Y-X @ beta;g=codes(d[cluster]);G=g.max()+1;n=len(d);K=fe_rank([d[c] for c in fes])+rank
 score=np.zeros((G,len(x)));np.add.at(score,g,X*err[:,None]);cov=inverse@(score.T @ score)@inverse*G/(G-1)*(n-1)/(n-K)
 se=np.sqrt(np.diag(cov));crit=stats.t.ppf(.975,G-1)
 result=dict(b=float(beta[0]),se=float(se[0]),lo=float(beta[0]-crit*se[0]),hi=float(beta[0]+crit*se[0]),pairs_or_starts=n,athletes=int(d.athlete_id.nunique()),clusters=int(G),parameter_rank=int(K))
 if X.shape[1]==1:result['correlation']=float(np.corrcoef(X[:,0],Y)[0,1])
 return result,dict(X=X,Y=Y,beta=beta,err=err)
def fmt(r,n=3):return f"{r['b']:.{n}f} [{r['lo']:.{n}f}, {r['hi']:.{n}f}]"
def sparse_absorb(mat,factors):
 from scipy.sparse.linalg import lsmr
 z=np.array(mat,float,copy=True)
 if z.ndim==1:z=z[:,None]
 blocks=[]
 for f in factors:
  g=codes(f);blocks.append(sparse.csr_matrix((np.ones(len(g)),(np.arange(len(g)),g)),shape=(len(g),g.max()+1)))
 design=sparse.hstack(blocks,format='csr')
 for k in range(z.shape[1]):
  answer=lsmr(design,z[:,k],atol=1e-12,btol=1e-12,maxiter=20000)
  assert answer[1] in [1,2,4,5],answer[1]
  z[:,k]-=design @ answer[0]
 assert np.max(np.abs(design.T @ z))<1e-5
 return z
