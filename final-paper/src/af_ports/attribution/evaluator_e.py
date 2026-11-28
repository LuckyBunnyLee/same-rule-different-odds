import os
from pathlib import Path
"""One endpoint-measure evaluator for fixed, uncertain and review decisions."""
from attrib_core_a import *
from scipy.special import ndtr,ndtri
from numpy.polynomial.legendre import leggauss
import pickle
EARLY=['uniform20','uniform10','rising20','exponential5_cut20']
def measure(parts):
 vals=[];weights=[]
 for value,weight in parts:
  value=np.asarray(value,float).ravel();weight=np.broadcast_to(np.asarray(weight,float),value.shape)
  vals.append(value);weights.append(weight)
 values=np.concatenate(vals);ww=np.concatenate(weights);order=np.argsort(values,kind='stable');sv=values[order];starts=np.r_[0,np.flatnonzero(np.diff(sv)!=0)+1];summed=np.add.reduceat(ww[order].astype(np.longdouble),starts).astype(float);unique=sv[starts];keep=np.abs(summed)>1e-18
 return dict(z=unique[keep],w=summed[keep])
def empirical(x):
 x=np.asarray(x,float).ravel();values,counts=np.unique(x,return_counts=True);return dict(z=values,w=counts/len(x))
def point(x):return dict(z=np.array([float(x)]),w=np.array([1.]))
def deficit_cdf(d,kind):
 if kind=='uniform20':return np.clip(d/20,0,1)
 if kind=='uniform10':return np.clip(d/10,0,1)
 x=np.clip(d,0,20)
 if kind=='rising20':return 2*x/20-(x/20)**2
 return -np.expm1(-x/5)/(-np.expm1(-4))
def normal_errors(sd,centre,order=32,right=None):
 # Integrate on the normal variate, avoiding inverse-CDF tail singularities.
 # Missing mass outside +/-10 SD is below 1.6e-23.
 breaks={-10.,10.};z=[-2*sd,2*sd,100-centre-2*sd,100-centre+2*sd]
 for s in [-2*sd,2*sd]:z.extend([(0 if right is None else right-centre)+s-width for width in [20,10,0]])
 for x in z:
  if -10<x/sd<10:breaks.add(x/sd)
 nodes,weights=leggauss(order);xx=[];ww=[]
 for low,high in zip(sorted(breaks)[:-1],sorted(breaks)[1:]):
  value=low+(nodes+1)/2*(high-low);xx.extend(sd*value);ww.extend(weights*(high-low)/2*np.exp(-value**2/2)/np.sqrt(2*np.pi))
 return np.array(xx),np.array(ww)
class Evaluator:
 def __init__(self):
  with (ROOT/'templates-b.pkl').open('rb') as f:self.data=pickle.load(f)
  self.ref=self.data['reference'];self.cache={};self.endpoint_cache={};self.cell_cache={};self.scalar_cache={}
 def cdf(self,sex,x,alpha,comp):
  p=self.ref[sex+'_exgauss']['params']
  if np.ndim(x)==0:
   key=(sex,float(x),alpha,comp)
   if key not in self.scalar_cache:self.scalar_cache[key]=float(stats.exponnorm.cdf((float(x)-alpha-comp)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma']))
   return self.scalar_cache[key]
  return stats.exponnorm.cdf((np.asarray(x)-alpha-comp)/1000,p['tau']/p['sigma'],loc=p['mu'],scale=p['sigma'])
 def measures(self,rule,champ,cell,rho,standard,accuracy):
  if cell['kind']=='static':return cell['F'],cell['P'],cell['B']
  alpha=self.data['offsets'][champ];centre=100+alpha*(1-rho)
  cellkey=(rule,champ,cell['sex'],cell['comp'],rho,standard,accuracy)
  if cellkey in self.cell_cache:return self.cell_cache[cellkey]
  key=(centre,accuracy)
  if key not in self.endpoint_cache:
   error,weight=normal_errors(accuracy,centre,right=100+alpha if standard=='P' else centre);lo=centre+error-2*accuracy;hi=centre+error+2*accuracy;self.endpoint_cache[key]=(lo,hi,np.clip(100,lo,hi),weight)
  lo,hi,b,weight=self.endpoint_cache[key];p=cell['p_active'];value=tuple(measure([(np.array([100.]),np.array([1-p])),(x,p*weight)]) for x in [lo,hi,b]);self.cell_cache[cellkey]=value;return value
 def components(self,rule,champ,standard='P',rho=0.,early='uniform20',accuracy=2.):
  if all(c['kind']=='static' for c in self.data['templates'][rule][champ]):accuracy=0.
  key=(rule,champ,standard,float(rho),early,float(accuracy))
  if key in self.cache:return self.cache[key]
  alpha=self.data['offsets'][champ];T=100+alpha*(1-rho) if standard=='L' else 100+alpha
  W=np.zeros(3);MR=np.zeros(3);M=np.zeros(3);V=0.;field=0
  for cell in self.data['templates'][rule][champ]:
   n=cell['n'];field+=n;F,P,B=self.measures(rule,champ,cell,rho,standard,accuracy);Ft=float(self.cdf(cell['sex'],T,alpha,cell['comp']))
   values=[]
   for item in [F,P,B]:
    if 'q' not in item:item['q']=self.cdf(cell['sex'],item['z'],alpha,cell['comp'])
    values.append((item['q'],item['w'],deficit_cdf(T-item['z'],early)))
   qf,wf,gf=values[0];qp,wp,gp=values[1];qb,wb,gb=values[2]
   flag=float(wf@qf);pas=float(wp@(1-qp));V+=n*max(0,1-flag-pas)
   if standard=='P':
    W+=n*np.array([flag,float(wb@qb),1-pas])
   else:
    flagabove=float(wf@np.maximum(qf-Ft,0));passabove=float(wp@(1-np.maximum(qp,Ft)));fallbackabove=float(wb@np.maximum(qb-Ft,0))
    passbelow=float(wp@np.maximum(Ft-qp,0));fallbackbelow=float(wb@np.maximum(Ft-qb,0));flagbelow=float(wf@np.minimum(qf,Ft))
    W+=n*np.array([flagabove,fallbackabove,1-Ft-passabove]);MR+=n*np.array([passbelow,fallbackbelow,Ft-flagbelow])
   M+=n*np.array([float(wp@gp),float(wb@gb),1-float(wf@(1-gf))])
  result=dict(W=np.maximum(W,0),MR=np.maximum(MR,0),M=np.clip(M/field,0,1),V=V,field=field)
  self.cache[key]=result;return result
 def evaluate(self,rule,champ,standard='P',rho=0.,early='uniform20',resolution=1.,wrong_review=0.,accuracy=2.):
  c=self.components(rule,champ,standard,rho,early,accuracy);weights=np.array([resolution*(1-wrong_review),1-resolution,resolution*wrong_review]);return dict(W=float(c['W']@weights),M=float(c['M']@weights),MR=float(c['MR']@weights),V=float(c['V']))
 def aggregate(self,rule,scope='nine',**scenario):
  cs=self.data['target'] if scope=='nine' else [scope];v=[self.evaluate(rule,c,**scenario) for c in cs];return {k:float(np.mean([r[k] for r in v])) for k in ['W','M','MR','V']}
