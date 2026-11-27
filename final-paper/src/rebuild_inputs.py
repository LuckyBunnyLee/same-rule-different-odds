"""Rebuild ignored inputs from a verified, separately obtained third-party file."""
from pathlib import Path
import argparse,csv,hashlib,io,json,os,urllib.request

ROOT=Path(__file__).resolve().parents[1]
COMMIT='3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd'
URL='https://raw.githubusercontent.com/ofiore/Thesis/'+COMMIT+'/Data/rxntime.csv'
SHA256='5b8d3144a5771e90019ff8283fc4f884ac70577d30193bdcb1047d69f0a607cf'
SOURCE_FIELDS=['Year','Stage','TotalTime','ReactionTime','Gender','Batch','Event']
KEY_FIELDS=['fiore_row','championship','event','sex','round','race_id','athlete_id','lane']
FIORE_FIELDS=SOURCE_FIELDS+['comp','year','event','sex','round_guess','race_id','athlete','lane']
HISTORY_FIELDS=['race_id','comp','year','event','sex','round','heat','lane','rt_s','result','status','athlete_id']
START_FIELDS=['championship','sex','event','event_type','round','heat','race_id','athlete','date','rt','ruling','start_id','lane']

def digest(blob):return hashlib.sha256(blob).hexdigest()
def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='')as f:
        r=csv.DictReader(f);return r.fieldnames,list(r)
def csv_bytes(fields,rows):
    f=io.StringIO(newline='');w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows);return f.getvalue().encode('utf-8')
def instructions():
    return 'Run python scripts/fetch_third_party.py from the parent repository root, place the pinned file at ../data/raw/fiore/rxntime.csv or data/raw/fiore/rxntime.csv, or run python run_all.py without --no-download.'

def obtain(no_download=False):
    locations=[('parent',ROOT.parent/'data/raw/fiore/rxntime.csv'),('in-folder',ROOT/'data/raw/fiore/rxntime.csv')]
    for label,path in locations:
        if path.is_file():
            blob=path.read_bytes()
            if digest(blob)!=SHA256:raise ValueError('Third-party sha256 mismatch at '+label+' location; expected '+SHA256+', got '+digest(blob)+'. '+instructions())
            return blob,label
    if no_download:raise FileNotFoundError('Third-party input missing; --no-download forbids fetching it. '+instructions())
    request=urllib.request.Request(URL,headers={'User-Agent':'repro/1.0'})
    # A fixed URL, no environment proxy/authentication, no redirect and no cookies.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('Unexpected third-party download redirect.')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(request,timeout=30)as response:blob=response.read(10_000_001)
    if len(blob)>10_000_000 or digest(blob)!=SHA256:raise ValueError('Downloaded third-party input failed its pinned sha256 check.')
    dest=locations[1][1];dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb')as f:f.write(blob)
    print('Downloaded Data/rxntime.csv from the pinned commit because no local copy was present; this third-party input is not redistributed.',flush=True)
    return blob,'downloaded'

def reconstruct(blob):
    reader=csv.DictReader(io.StringIO(blob.decode('utf-8-sig')));assert reader.fieldnames==SOURCE_FIELDS
    raw=list(reader);fields,keys=read_csv(ROOT/'data/keys/fiore_rows.csv');assert fields==KEY_FIELDS and len(raw)==len(keys)
    normalized=[];history=[];old={f'WCH{y}'for y in range(1999,2014,2)}
    for i,(r,k)in enumerate(zip(raw,keys),1):
        assert int(k['fiore_row'])==i
        rt='0.0'if r['ReactionTime']and float(r['ReactionTime'])==0 else r['ReactionTime']
        row={c:r[c]for c in SOURCE_FIELDS};row['ReactionTime']=rt
        row.update(comp=k['championship'][:3],year=k['championship'][3:],event=k['event'],sex=k['sex'],round_guess=k['round'],race_id=k['race_id'],athlete=k['athlete_id'],lane=k['lane']);normalized.append(row)
        if k['championship']in old:
            assert not k['race_id']and not k['athlete_id']and not k['lane']
            rid=f"{k['championship']}-{k['event']}-{k['sex']}-{k['round']}-B{r['Batch']}"
            history.append(dict(race_id=rid,comp='WCH',year=row['year'],event=k['event'],sex=k['sex'],round=k['round'],heat=r['Batch'],lane=k['lane'],rt_s=rt,result=r['TotalTime'],status='DNS'if r['TotalTime']=='DNS'else'OK',athlete_id=k['athlete_id']))
    fields,selected=read_csv(ROOT/'data/keys/fiore_starts.csv');assert fields==['fiore_row','start_id']
    starts=[]
    for link in selected:
        i=int(link['fiore_row'])-1;k=keys[i];r=raw[i];assert k['championship']in old
        x=float(r['ReactionTime'])if r['ReactionTime']else None;rt=''if x is None or x==0 else str(x)
        ruling='FS'if (x is not None and x!=0 and x<.1 or x==0 and r['TotalTime'].upper()=='DQ')else'valid'
        rid=f"{k['championship']}-{k['event']}-{k['sex']}-{k['round']}-B{r['Batch']}"
        starts.append(dict(championship=k['championship'],sex=k['sex'],event=k['event'],event_type={'100m':'flat','200m':'200m','100mH':'hurdles','110mH':'hurdles'}[k['event']],round=k['round'],heat=r['Batch'],race_id=rid,athlete='',date='',rt=rt,ruling=ruling,start_id=link['start_id'],lane=''))
    public=(ROOT/'data/public/starts.csv').read_bytes();assert public.endswith(b'\n')and public.splitlines()[0].decode()==','.join(START_FIELDS)
    output={'data/derived/rt_fiore.csv':csv_bytes(FIORE_FIELDS,normalized),'data/lanes/historical.csv':csv_bytes(HISTORY_FIELDS,history),'data/starts.csv':public+csv_bytes(START_FIELDS,starts).split(b'\n',1)[1]}
    targets=json.loads((ROOT/'data/runtime_manifest.json').read_text());verified=[]
    for target in targets:
        value=output[target['path']]
        if len(value)!=target['bytes']or digest(value)!=target['sha256']:raise ValueError('Rebuilt input differs from the registered candidate baseline: '+target['path']+'; sha256 '+digest(value))
        verified.append(dict(path=target['path'],bytes=len(value),sha256=digest(value),rows=target['rows']))
    return output,verified

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--no-download',action='store_true');a=ap.parse_args()
    try:
        blob,location=obtain(a.no_download);tables,verified=reconstruct(blob)
        for rel,value in tables.items():
            p=ROOT/rel
            if p.exists():
                if p.read_bytes()!=value:raise ValueError('Existing runtime input differs; use a fresh copy: '+rel)
            else:
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb')as f:f.write(value)
        result=dict(passed=True,source_location=location,source_sha256=SHA256,downloaded=location=='downloaded',rebuilt=verified)
        out=Path(os.environ['REPRO_OUTPUT_DIR']);(out/'input_rebuild.json').write_text(json.dumps(result,indent=2)+'\n')
        print('Verified pinned third-party input at '+location+' location; rebuilt three ignored tables byte-identical to the registered baseline.',flush=True)
        return 0
    except (OSError,ValueError,AssertionError)as e:
        print('Input rebuild stopped: '+str(e),flush=True);return 2
if __name__=='__main__':raise SystemExit(main())
