import os
from pathlib import Path
"""Leave-one-championship-out estimates and athlete-refitted bootstrap. No network or names."""
import sys,importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('windheld_core',Path(__file__).with_name('core-a.py'));c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
import numpy as np,pandas as pd
from scipy import stats
B=2000;SEED=20261128061
z=c.load('repeat-starts-a.csv');p=c.load('pairs-a.csv');p['family']=p.event.map(c.family)
champs=sorted(p.championship.unique());athletes=sorted(p.athlete_id.unique());A=len(athletes);athmap={x:i for i,x in enumerate(athletes)};pai=p.athlete_id.map(athmap).to_numpy()
rng=np.random.default_rng(SEED);W=rng.multinomial(A,np.ones(A)/A,size=B).astype(float)
model_rows=[];boot_beta={};designs={};influence_rows=[]
for fam in c.FAMILIES:
    events=['100mH','110mH'] if fam=='hurdles' else [fam];a,X,y=c.coefficient_design(z,events);ai=a.athlete_id.map(athmap).to_numpy()
    for champ in champs:
        mask=a.championship.ne(champ).to_numpy();fit,inv,xx,err,frame=c.fit_design(a,X,y,mask)
        original,_=c.support.regress(frame,'time_s',['wind'],['athlete_champ_event','round_cell']);assert abs(fit['beta']-original['b'])<1e-9 and abs(fit['se']-original['se'])<1e-8
        model_rows.append(dict(held_out=champ,family=fam,**fit,lo4=f"{fit['lo']:.4f}",hi4=f"{fit['hi']:.4f}"))
        mxx=np.zeros((A,X.shape[1],X.shape[1]));mxy=np.zeros((A,X.shape[1]));np.add.at(mxx,ai[mask],xx[:,:,None]*xx[:,None,:]);np.add.at(mxy,ai[mask],xx* y[mask,None])
        weighted_xx=(W@mxx.reshape(A,-1)).reshape(B,X.shape[1],X.shape[1]);weighted_xy=W@mxy
        betas=np.einsum('bij,bj->bi',np.linalg.pinv(weighted_xx,rcond=1e-11),weighted_xy)[:,0];boot_beta[(champ,fam)]=betas
        # Training-parameter influence, retained for simulation-correlation diagnostics.
        score=np.zeros((A,X.shape[1]));np.add.at(score,ai[mask],xx*err[:,None]);inf=score@inv[:,0]
        for athlete,val in zip(athletes,inf):influence_rows.append(dict(held_out=champ,family=fam,athlete_id=athlete,influence=float(val)))
        print('Fitted',champ,fam,flush=True)
models=c.save('fold-models-a.csv',model_rows);c.save('fold-coefficient-influences-a.csv',influence_rows)
Y=np.zeros((B,len(p)));XO=np.zeros_like(Y);XP=np.zeros_like(Y);weights=W[:,pai].copy();valid=np.zeros(len(p),bool);training_rows=[]
p['y_adjusted']=np.nan;p['own_pred_adjusted']=np.nan;p['published_pred_adjusted']=np.nan;p['training_round_mean']=np.nan;p['training_wind_mean']=np.nan;p['training_published_mean']=np.nan;p['training_beta']=np.nan;p['training_pairs']=0
for champ in champs:
    train=p[p.championship!=champ];test=p[p.championship==champ]
    transitions=sorted(p.transition.unique());tm={x:i for i,x in enumerate(transitions)};T=len(tm)
    count=np.zeros((A,T));sy=np.zeros_like(count);sdw=np.zeros_like(count);spub=np.zeros_like(count)
    at=train.athlete_id.map(athmap).to_numpy();tr=train.transition.map(tm).to_numpy()
    np.add.at(count,(at,tr),1);np.add.at(sy,(at,tr),train.y);np.add.at(sdw,(at,tr),train.dw);np.add.at(spub,(at,tr),train.published_pred)
    den=W@count;by=np.divide(W@sy,den,out=np.zeros_like(den),where=den>0);bw=np.divide(W@sdw,den,out=np.zeros_like(den),where=den>0);bp=np.divide(W@spub,den,out=np.zeros_like(den),where=den>0)
    for transition,a in test.groupby('transition'):
        ix=a.index.to_numpy();j=tm[transition];base=train[train.transition==transition]
        training_rows.append(dict(held_out=champ,transition=transition,test_pairs=len(a),training_pairs=len(base),supported=bool(len(base)),bootstrap_replicates_without_training_cell=int((den[:,j]==0).sum())))
        if not len(base):weights[:,ix]=0;continue
        valid[ix]=True;mu=float(base.y.mean());mw=float(base.dw.mean());mp=float(base.published_pred.mean());fam=a.family.iloc[0];beta=float(models[(models.held_out==champ)&(models.family==fam)].beta.iloc[0])
        p.loc[ix,'y_adjusted']=a.y-mu;p.loc[ix,'own_pred_adjusted']=beta*(a.dw-mw);p.loc[ix,'published_pred_adjusted']=a.published_pred-mp
        p.loc[ix,['training_round_mean','training_wind_mean','training_published_mean','training_beta','training_pairs']]=[mu,mw,mp,beta,len(base)]
        Y[:,ix]=a.y.to_numpy()[None,:]-by[:,j,None]
        XO[:,ix]=boot_beta[(champ,fam)][:,None]*(a.dw.to_numpy()[None,:]-bw[:,j,None]);XP[:,ix]=a.published_pred.to_numpy()[None,:]-bp[:,j,None]
        weights[:,ix]*=(den[:,j]>0)[:,None]
p['supported']=valid;c.save('heldout-pairs-a.csv',p);c.save('fold-round-means-a.csv',training_rows)
c.save('part1-excluded-pairs-a.csv',p[~valid][['pair_id','athlete_id','championship','event','sex','transition']].assign(reason='No training championship contains this round transition'))
def group_meat(keys,score):
    g=pd.factorize(keys,sort=True)[0];G=g.max()+1;sums=np.bincount(g,weights=score)
    return float(sums@sums)*(G/(G-1) if G>1 else 1),G
def ses(a,score,bread):
    if len(a)<2 or bread==0:return dict(se_athlete=np.nan,se_race=np.nan,se_two_way=np.nan,two_way_variance_raw=np.nan)
    ath=a.athlete_id.astype(str).to_numpy();r1=a.race_i.astype(str).to_numpy();r2=a.race_j.astype(str).to_numpy();pair=np.array(['|'.join(sorted((x,y))) for x,y in zip(r1,r2)])
    ma,ga=group_meat(ath,score);mr,gr=group_meat(np.r_[r1,r2],np.r_[score,score]);mp,gp=group_meat(pair,score)
    mar,gar=group_meat(np.r_[np.char.add(np.char.add(ath,'|'),r1),np.char.add(np.char.add(ath,'|'),r2)],np.r_[score,score]);mapair,gap=group_meat(np.char.add(np.char.add(ath,'|'),pair),score)
    finite=len(a)/(len(a)-1)/bread**2;va=ma*finite;vr=(mr-mp)*finite;v=(ma+mr-mp-mar+mapair)*finite
    return dict(se_athlete=np.sqrt(max(va,0)),se_race=np.sqrt(max(vr,0)),se_two_way=np.sqrt(max(v,0)),two_way_variance_raw=v,athlete_clusters=ga,race_clusters=gr,negative_variance_clipped=v<0)
metrics=[];boot_audit=[];foldmetrics={}
for scope,events in c.SCOPES.items():
    for fold in champs+['POOLED']:
        select=valid&p.event.isin(events).to_numpy()&((p.championship==fold).to_numpy() if fold!='POOLED' else True);ix=np.flatnonzero(select);a=p.loc[ix]
        if not len(ix):continue
        w=weights[:,ix];den=w.sum(axis=1);y=a.y_adjusted.to_numpy();yo=Y[:,ix];o=a.own_pred_adjusted.to_numpy();pub=a.published_pred_adjusted.to_numpy();bo=XO[:,ix];bp=XP[:,ix]
        cases=[]
        for method,x,bx in [('heldout',o,bo),('published',pub,bp)]:
            point=float(x@y/(x@x));samples=(w*bx*yo).sum(axis=1)/(w*bx*bx).sum(axis=1)
            cases.append(('calibration_'+method,point,samples,x*(y-point*x),float(x@x),len(a),int(a.athlete_id.nunique())))
        big=a.dw.abs().to_numpy()>=1-1e-9;direction=np.sign(a.published_pred.to_numpy());wins=(direction*y)>0;bwins=(direction[None,:]*yo)>0
        if big.sum():
            point=float(wins[big].mean());samples=(w[:,big]*bwins[:,big]).sum(axis=1)/w[:,big].sum(axis=1)
            aa=a.loc[big];cases.append(('faster_favourable',point,samples,wins[big]-point,float(big.sum()),int(big.sum()),int(aa.athlete_id.nunique())))
        for method,x,bx in [('none',np.zeros(len(a)),np.zeros_like(yo)),('published',pub,bp),('heldout',o,bo)]:
            err=y-x;be=yo-bx
            mae=float(np.mean(abs(err)));bs=(w*abs(be)).sum(axis=1)/den;cases.append(('mae_'+method,mae,bs,abs(err)-mae,float(len(a)),len(a),int(a.athlete_id.nunique())))
            rmse=float(np.sqrt(np.mean(err**2)));bs=np.sqrt((w*be**2).sum(axis=1)/den);cases.append(('rmse_'+method,rmse,bs,(err**2-rmse**2)/(2*rmse),float(len(a)),len(a),int(a.athlete_id.nunique())))
        for metric,point,samples,score,bread,n,na in cases:
            aa=a.loc[big] if metric=='faster_favourable' else a
            samples=samples[np.isfinite(samples)];lo,hi=np.quantile(samples,[.025,.975]);row=dict(scope=scope,fold=fold,metric=metric,estimate=point,lo=float(lo),hi=float(hi),lo4=f'{lo:.4f}',hi4=f'{hi:.4f}',pairs=n,athletes=na,bootstrap_replicates=len(samples),**ses(aa,score,bread))
            if metric=='faster_favourable':row['wins']=int(wins[big].sum())
            metrics.append(row);foldmetrics[(scope,fold,metric)]=point
        if fold=='POOLED':boot_audit.append(dict(scope=scope,original_pairs=len(a),bootstrap_weighted_pairs_min=float(den.min()),bootstrap_weighted_pairs_max=float(den.max()),replicates=B))
out=c.save('part1-metrics-a.csv',metrics);c.save('bootstrap-audit-a.csv',boot_audit)
improve=[]
for scope in c.SCOPES:
    for metric in ('mae','rmse'):
        for method in ('published','heldout'):
            improvements=[foldmetrics[(scope,ch,metric+'_'+method)]<foldmetrics[(scope,ch,metric+'_none')] for ch in champs if (scope,ch,metric+'_none') in foldmetrics]
            improve.append(dict(scope=scope,metric=metric,method=method,folds_improved=sum(improvements),folds=len(improvements),share=sum(improvements)/len(improvements)))
c.save('fold-improvements-a.csv',improve)
c.dump('part1-method-a.json',{'bootstrap_seed':SEED,'bootstrap_replicates':B,'simulation_draws_planned':10000,'championships':champs,'primary_original_pairs':len(p),'primary_supported_pairs':int(valid.sum()),'unseen_transition_pairs_excluded':int((~valid).sum()),'round_offsets':'Training-only means of pair outcome and each predictor within event/sex/round transition. Test outcomes never define offsets.','prediction':'No adjustment predicts training mean change. Published adds its change minus training predictor mean. Own adds training-family beta times wind difference minus training wind-difference mean. Calibration through origin on these adjusted contrasts.','bootstrap':'Resample whole athlete identities globally with replacement; refit each training-fold coefficient and round means. A replicate with an empty training transition excludes that transition in that replicate, matching the primary support rule.','cluster_covariance':'Conditional on fitted fold predictions. Athlete meat + incident-race meat - race-pair meat - athlete/race incidence meat + athlete/race-pair meat, each with CR1 factor; n/(n-1) common factor. Multi-membership accounts for both races in a pair. Raw negative variances stored and clipped to zero for SE display.','intervals':'Percentile athlete-bootstrap, endpoints retained unrounded and as four-decimal strings. No refit on held-out championship.','name_policy':'Anonymous input IDs only; no athlete names written.'})
c.write('PROGRESS.md','# Part 1 complete\n\nThe printed pair counts and in-sample slopes reproduce. Championship-held-out coefficients and round means, athlete-refitted bootstrap intervals, and athlete/race/two-way standard errors are written. Repechage transitions unique to Olympic 2024 are excluded from the primary check because their round changes cannot be learned from the other championships.\n\n| Output | Contents |\n|---|---|\n| part1-metrics-a.csv | Per-fold and pooled calibration, favourable-wind share, MAE and RMSE |\n| fold-models-a.csv | Training-only direct coefficients and standard errors |\n| heldout-pairs-a.csv | Every prediction and support flag, anonymous IDs |\n| part1-excluded-pairs-a.csv | Every unsupported transition pair |\n| fold-improvements-a.csv | Share of folds improved |\n| part1-method-a.json | Fixed seed, bootstrap, clustering and assumptions |\n\nNext: held-out qualifying replay and rule simulation. All prior files retained; no network or names.\n')
print(out[(out.fold=='POOLED')&out.metric.isin(['calibration_heldout','calibration_published','faster_favourable'])][['scope','metric','estimate','lo4','hi4','pairs']].to_string(index=False),flush=True)
