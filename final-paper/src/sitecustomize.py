from pathlib import Path
import os,sys,atexit,json

ROOT=Path(__file__).resolve().parents[1]
allowed=[ROOT,Path(sys.prefix).resolve(),Path(sys.base_prefix).resolve()]
for p in sys.path:
    if p:
        q=Path(p).resolve()
        if q.is_dir() and any(q==x or x in q.parents for x in allowed[1:]):allowed.append(q)
font_roots=[Path(os.environ.get('WINDIR',str(ROOT/'tmp')))/'Fonts',Path(os.environ.get('LOCALAPPDATA',str(ROOT/'tmp')))/'Microsoft/Windows/Fonts']
counts=dict(repository_reads=0,dependency_reads=0,writes=0,blocked=0,network_attempts=0)
bootstrap=os.environ.get('REPRO_BUILD_INPUTS')=='1'
download=bootstrap and os.environ.get('REPRO_DOWNLOAD_ALLOWED')=='1' and os.environ.get('REPRO_DENY_NETWORK')!='1'
parent_input=(ROOT.parent/'data/raw/fiore/rxntime.csv').resolve()
pinned_url='https://raw.githubusercontent.com/ofiore/Thesis/3cf1db7adebb493f3a5c2e957a1b09cf0986a7cd/Data/rxntime.csv'
def audit(event,args):
    if event=='urllib.Request' and (not download or args[0]!=pinned_url):raise PermissionError('Only the pinned third-party request is permitted during rebuilding.')
    if event in ['socket.connect','socket.getaddrinfo','socket.bind']:
        counts['network_attempts']+=1
        if not download or event=='socket.bind':raise PermissionError('Network access is disabled outside the optional pinned input download.')
    if event!='open' or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
    try:p=Path(os.fsdecode(args[0])).resolve()
    except (ValueError,OSError):return
    mode=args[1] if len(args)>1 else 'r';flags=args[2] if len(args)>2 else 0
    write=isinstance(mode,str) and any(x in mode for x in 'wax+') or isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
    inside=p==ROOT or ROOT in p.parents
    if write:
        if not inside:
            counts['blocked']+=1
            raise PermissionError('Writes must stay inside the reproduction repository.')
        counts['writes']+=1
    elif inside or bootstrap and p==parent_input:counts['repository_reads']+=1
    elif any(p==x or x in p.parents for x in allowed[1:]+font_roots):counts['dependency_reads']+=1
    elif str(p).lower() in ['nul','/dev/null'] or p.name.lower()=='nul':return
    else:
        counts['blocked']+=1
        raise PermissionError('Input outside the reproduction repository or Python dependencies.')
sys.addaudithook(audit)
def finish():
    out=os.environ.get('REPRO_OUTPUT_DIR')
    if not out:return
    dest=Path(out)/'access';dest.mkdir(exist_ok=True)
    name=Path(sys.argv[0]).stem or 'python'
    p=dest/(name+'-'+str(os.getpid())+'.json')
    if not p.exists():p.write_text(json.dumps(counts,sort_keys=True)+'\n',encoding='utf-8')
atexit.register(finish)
