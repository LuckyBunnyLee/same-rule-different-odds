import os
from pathlib import Path
from pathlib import Path
import os,sys,atexit,json
ROOT=Path(os.environ['AF_REPO_ROOT']).resolve()
COUNTS=dict(network_attempts=0,blocked_outside_writes=0,blocked_deletes=0)
def audit(event,args):
    if event in ['socket.connect','socket.getaddrinfo','socket.bind','urllib.Request']:
        COUNTS['network_attempts']+=1;raise PermissionError('No network permitted.')
    if event in ['os.remove','os.rmdir']:
        COUNTS['blocked_deletes']+=1;raise PermissionError('No deletion permitted.')
    if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
        mode=args[1] if len(args)>1 else '';flags=args[2] if len(args)>2 else 0
        write=isinstance(mode,str) and any(x in mode for x in 'wax+') or isinstance(flags,int) and bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
        if write:
            path=Path(os.fsdecode(args[0])).resolve()
            if path!=ROOT and ROOT not in path.parents:
                COUNTS['blocked_outside_writes']+=1;raise PermissionError('Writes must stay inside the reproduction repository.')
sys.addaudithook(audit)
def finish():
    out=os.environ.get('ALARM_OUTPUT_DIR')
    if out:
        path=Path(out)/('access-'+Path(sys.argv[0]).stem+'-'+str(os.getpid())+'.json')
        with path.open('x',encoding='utf-8') as f:json.dump(COUNTS,f,indent=2);f.write('\n')
atexit.register(finish)
