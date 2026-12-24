"""Resumable public Hub license census. Never emit repository data in CI logs."""
import concurrent.futures as cf
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import scan

FIRST = scan.hub + '/api/datasets?limit=500&expand=sha&sort=createdAt&direction=1'
ENDPOINT = scan.site.replace('/api/data','/api/audit')
lock = threading.Lock()
next_call = 0.0

def checkpoint(state=None):
    token = scan.identity(ENDPOINT)
    data = None if state is None else json.dumps(state).encode()
    req = urllib.request.Request(ENDPOINT, data, {
        'Authorization':'Bearer '+token, 'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)

def request(path, raw=False):
    global next_call
    if not path.startswith(scan.hub+'/'):
        raise ValueError('Unknown host')
    for attempt in range(3):
        with lock:
            time.sleep(max(0,next_call-time.monotonic()))
            next_call = time.monotonic()+0.62
        try:
            req=urllib.request.Request(path,headers={'User-Agent':'NoClaudeTracker/3.0'})
            with urllib.request.urlopen(req,timeout=20) as res:
                buf=res.read(600001 if raw else 32000001)
                if raw:
                    if not buf or len(buf)>600000 or buf.startswith(b'version https://git-lfs.'):
                        raise ValueError('Unreadable file')
                    return buf.decode('utf8','replace')
                if len(buf)>32000000:
                    raise ValueError('Oversized manifest')
                match=re.search(r'<([^>]+)>; rel="next"',res.headers.get('Link',''))
                return json.loads(buf),match[1] if match else ''
        except urllib.error.HTTPError as exc:
            if exc.code==429:
                seconds=int(exc.headers.get('Retry-After','300'))
                with lock:
                    next_call=max(next_call,time.monotonic()+max(5,seconds))
            elif exc.code<500:
                raise
        except (OSError,json.JSONDecodeError):
            pass
        time.sleep(2**attempt)
    raise RuntimeError('Hub unavailable')

def inspect_repo(repo):
    counts={'listed':0,'withFiles':0,'files':0,'unread':0,'missingList':0}
    found=False
    try:
        if not scan.name.fullmatch(repo):
            raise ValueError()
        info,_=request(scan.hub+'/api/datasets/'+repo+'?expand=siblings&expand=sha')
        sha=info['sha']
        if not re.fullmatch('[a-f0-9]{40}',sha) or not isinstance(info['siblings'],list):
            raise ValueError()
        files=[f['rfilename'] for f in info['siblings'] if scan.license_file(f['rfilename'])]
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):
        counts['missingList']=1
        return counts,False
    counts['listed']=1
    counts['withFiles']=int(bool(files))
    for filename in files:
        try:
            body=request(scan.hub+'/datasets/'+repo+'/raw/'+sha+'/'+urllib.parse.quote(filename),True)
            counts['files']+=1
            if scan.classify(body):
                found=True
        except (OSError,ValueError,RuntimeError):
            counts['unread']+=1
    return counts,found

def step(state,pool,size):
    if not state.get('pending'):
        items,link=request(state.get('next') or FIRST)
        if not isinstance(items,list) or not items or (link and link==state.get('next')):
            raise RuntimeError('Catalog pagination stalled')
        state.update(pending=[item['id'] for item in items],next=link)
    batch=state['pending'][:size]
    results=list(pool.map(inspect_repo,batch))
    if len(batch)>=5 and all(c['missingList'] for c,_ in results):
        raise RuntimeError('No manifests returned, keeping previous checkpoint')
    for repo,(counts,hit) in zip(batch,results):
        for k,v in counts.items():
            state[k]=state.get(k,0)+v
        if hit and repo not in state['hits']:
            state['hits'].append(repo)
    state['processed']+=len(batch)
    del state['pending'][:len(batch)]
    state['done']=not state['pending'] and not state['next']

def run():
    state=checkpoint()
    if state.get('done'):
        return True
    stop=time.monotonic()+330*60
    state.setdefault('started',int(time.time()*1000))
    short=os.getenv('SHORT_SEGMENT')=='true'
    with cf.ThreadPoolExecutor(5) as pool:
        while time.monotonic()<stop and not state.get('done'):
            step(state,pool,12 if short or not state['processed'] else 50)
            state['updated']=int(time.time()*1000)
            state=checkpoint(state)
            print('Checkpoint saved',flush=True)
            if short:
                break
    return bool(state['done'])

if __name__=='__main__':
    done=run()
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as out:
            print('done='+str(done).lower(),file=out)
