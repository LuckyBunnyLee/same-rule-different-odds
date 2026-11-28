import os
from pathlib import Path
"""Whole-race bootstrap-t contrast, allowing the nine-race line's wide SE."""
from start_models_v02 import *

def one(d,B,seed):
    g=codes(d.race_id);x=center(d.lane,g);y=center(d.rt_ms,g);G=g.max()+1
    sx=np.bincount(g,weights=x*x);sy=np.bincount(g,weights=x*y);n_g=np.bincount(g)
    ix=np.random.default_rng(seed).integers(0,G,(B,G))
    counts=np.zeros((B,G),int);np.add.at(counts,(np.arange(B)[:,None],ix),1)
    xx=counts@sx;n=counts@n_g;bs=(counts@sy)/xx
    scores=sy[None,:]-bs[:,None]*sx[None,:]
    variances=(counts*scores**2).sum(1)/xx**2*G/(G-1)*(n-1)/(n-G-1)
    return slope(d),bs,variances

def main():
    allstarts,t=load_starts();h=allstarts[allstarts.champ.eq('WCH2025')&allstarts.line.eq('110mH_line')]
    B=20000;a,ba,va=one(t,B,2026112801);b,bb,vb=one(h,B,2026112802)
    delta=a['b']-b['b'];se=np.hypot(a['se_race'],b['se_race']);z=delta/se
    tb=(ba-bb-delta)/np.sqrt(va+vb)
    assert np.isfinite(tb).all()
    qlo,qhi=np.quantile(tb,[.025,.975]);p=(1+np.sum(np.abs(tb)>=abs(z)))/(B+1)
    save([dict(contrast='100m_line_minus_110mH_line',b=delta,se=se,lo=delta-qhi*se,hi=delta-qlo*se,
      p_bootstrap_t=p,t_observed=z,bootstrap=B,seed100=2026112801,seed110=2026112802,
      t_q025=qlo,t_q975=qhi,method='whole-race resampling independently by line; bootstrap-t with resampled CR1 SE and centered contrast')],
      'part1_line_difference_studentized-v01.csv')
    save(pd.DataFrame({'replicate':np.arange(B),'difference':ba-bb,'se':np.sqrt(va+vb),'t_centered':tb}),
      'part1_difference_studentized_draws-v01.csv')
    js(READS,'inputs-studentized-contrast-v01.json')
    print(pd.read_csv(ROOT/'part1_line_difference_studentized-v01.csv').to_string(index=False))

if __name__=='__main__':main()
