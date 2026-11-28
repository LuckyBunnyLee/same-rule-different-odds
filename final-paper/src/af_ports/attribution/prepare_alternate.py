"""Recreate the seat's 15/15 bootstrap arrays, keeping its RNG order."""
from attrib_core_a import *
import importlib.util
B,P=sources()
raw,_=P.load();off=read(VER/'model/offsets.csv').set_index('championship')
namespace=P.__dict__.copy()
exec(compile((ROOT/'bootstrap_15_15_a.py').read_text(),str(ROOT/'bootstrap_15_15_a.py'),'exec'),namespace)
alternate=namespace['bootstrap_limits'];rng=np.random.default_rng(20261126)
for c in off.index:
 if c not in P.TARGET:continue
 g=raw[raw.championship.eq(c)].copy();alt=alternate(g,'L',5000,rng)
 with (ROOT/(c+'-15-15-limits.npz')).open('xb') as f:np.savez_compressed(f,cut=alt[0],low=alt[1],high=alt[2],active=alt[3],start_id=g.start_id.to_numpy(dtype=str))
 print('Alternate bootstrap',c,flush=True)
