import os
from pathlib import Path
from _inputs import *
SEED=2026112706
d=legal(load_starts());o=offsets()
limits=output('model/mens_limits.csv').set_index('championship').barrier_ms
rows=[dict(row_id='F_settings',kind='metadata',seed=SEED,championships=len(o)),
dict(row_id='F_printed',kind='printed',offset_span_ms=34,limit_low_ms=93,limit_high_ms=124)]
sets={'before_2003':[c for c in o.index if int(c[-4:])<2003],
      '2003_2009':[c for c in o.index if 2003<=int(c[-4:])<2010],
      'since_2010':[c for c in o.index if int(c[-4:])>=2010],
      'since_2015':[c for c in o.index if int(c[-4:])>=2015]}
for name,champs in sets.items():
    v=o.loc[champs]
    rows.append(dict(row_id='F_'+name,kind='regime',variant=name,championships=len(v),minimum_ms=v.min(),maximum_ms=v.max(),span_ms=v.max()-v.min(),sample_sd_ms=v.std(ddof=1),population_sd_ms=v.std(ddof=0),fastest=v.idxmin(),slowest=v.idxmax()))
for name,year in [('since_2010',2010),('since_2015',2015)]:
    sub=d[d.year.ge(year)]
    oo,se,fit=fit_offsets(sub)
    original=o.loc[oo.index]
    centered=original-original.mean()
    changes=oo-centered
    rows.append(dict(row_id='F_refit_'+name,kind='refit',variant=name,championships=len(oo),starts=len(sub),largest_aligned_change_ms=float(changes.abs().max()),largest_change_championship=changes.abs().idxmax(),correlation=float(np.corrcoef(oo,centered)[0,1]),refit_span_ms=float(np.ptp(oo)),original_origin_shift_ms=float(original.mean()),largest_unaligned_change_ms=float((oo-original).abs().max()),converged=fit.converged))
    for c in oo.index:rows.append(dict(row_id='F_offset_'+name+'_'+c,kind='offset',variant=name,championship=c,full_offset_ms=o[c],aligned_full_offset_ms=centered[c],refit_offset_ms=oo[c],change_ms=changes[c],refit_se_ms=se[c]))
v=limits.loc[sets['since_2010']]
rows.append(dict(row_id='F_limits_since_2010',kind='limit_range',championships=len(v),minimum_ms=v.min(),maximum_ms=v.max(),span_ms=v.max()-v.min(),lowest_championship=v.idxmin(),highest_championship=v.idxmax()))
save_check('f',rows,'Rule-regime ranges, standard deviations, common-origin restricted refits and modern limit range completed.')
