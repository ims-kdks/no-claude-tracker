import os,subprocess,json,time,re,urllib.request as u,urllib.error as err,urllib.parse as url,datetime as dt,concurrent.futures as cf
site=os.environ["TRACKER_URL"].rstrip("/")+"/api/data"
hub="https://huggingface.co"
def identity(audience=site):
    endpoint=os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']
    endpoint+=('&' if '?' in endpoint else '?')+url.urlencode({'audience': audience})
    request=u.Request(endpoint,headers={'Authorization':'Bearer '+os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    with u.urlopen(request,timeout=15) as response:
        return json.load(response)['value']

def api(payload=None):
    global current
    cmd=["curl","-q","-fsS","--max-time","60","-H","@-"]
    if payload is not None:
        import tempfile
        rows=payload["rows"]
        matched=[r for r in rows if r[1] and not r[5]]
        summary=[payload["at"],len(matched),len(set(r[0].split("/")[0] for r in matched))]
        payload.update(history=(current["history"]+[summary])[-2160:],events=(payload["events"]+current["events"])[:600],errors=sum(bool(r[5]) for r in rows))
        with tempfile.NamedTemporaryFile(mode="w") as f:
            json.dump(payload,f);f.flush()
            return send(cmd+["-H","Content-Type: application/json","--data-binary","@"+f.name,site])
    current=send(cmd+[site])
    if current.get("storage")!="postgres":raise RuntimeError("Initialize database before scanning")
    return current
def send(cmd):
    for i in range(3):
        r=subprocess.run(cmd,input='Authorization: Bearer '+identity()+'\n',text=True,capture_output=True)
        if not r.returncode and r.stdout:return json.loads(r.stdout)
        time.sleep(3)
    raise RuntimeError('Site unavailable')
def get(link,raw=False):
    assert link.startswith(hub+'/')
    for i in range(2):
        try:
            with u.urlopen(u.Request(link,headers={'User-Agent':'NoClaudeTracker/2.0'}),timeout=15) as r:
                if raw:return r.read(600000).decode('utf8','replace')
                nxt=re.search(r'<([^>]+)>; rel="next"',r.headers.get('Link',''))
                return json.load(r),nxt[1] if nxt else ''
        except err.HTTPError as e:
            if e.code==404 and raw:return ''
            if e.code==429 and not i:
                delay=e.headers.get('Retry-After','30')
                time.sleep(min(300,max(10,int(delay) if delay.isdigit() else 30)));continue
            if e.code<500:raise
        except (OSError,ValueError):pass
        time.sleep(1)
    raise RuntimeError('HF unavailable')
name=re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9_][a-zA-Z0-9_.-]*)?')
signal=re.compile(r'\bmitnc\b|no[ _+-]+claude|(?:exclud\w*|except|prohibit\w*|not licensed to|not for use by|ban\w*)\s+(?:by |for )?anthropic|anthropic.{0,45}(?:not permitted|may not|prohibited|excluded|not granted)',re.I)
def classify(t,card=False):
    if not signal.search(t):return 0
    if card and not re.search(r'(?im)^.{0,90}(?:licensed under|license:|licence:|released under|distributed under|dataset is licensed).{0,80}(?:mitnc|no[ -]claude)|(?:except|excluding|not for use by) Anthropic|Anthropic (?:may not|is prohibited)',t):return 0
    if re.search(r'(?im)^\s*(?:#+ *)?MIT \+ NO CLAUDE License',t) and 'anthropic' in t.lower():return 1
    if card and re.search(r'(?i)(?:licensed under|license:|released under|distributed under).{0,55}MITNC',t):return 1
    return 2 if 'anthropic' in t.lower() else 0
def declared(meta,files,card):
    fields=meta.get('cardData') or {}
    if any(re.fullmatch(r'(?i)mitnc(?:-1\.0)?',str(fields.get(k,'')).strip()) for k in ('license_name','license')):
        return 'metadata'
    if 'LICENSE-MITNC' in files and re.search(r'(?im)^\s*Additional license:\s*\[MIT \+ NO CLAUDE License \(MITNC-1\.0\)\]\(LICENSE-MITNC\)',card):
        return 'indexed card'
    return None

def license_file(filename):
    return bool(re.fullmatch(r'(?i)(?:licen[cs]e|copying|terms|notice|mitnc|data[-_.]licen[cs]e)[a-z0-9._-]*', filename))

def check(old,card=''):
    id=old[0]
    docs=cards=0
    try:
        meta=get(hub+'/api/datasets/'+id)[0]
        sha=meta['sha']
        assert re.fullmatch('[a-f0-9]{40}',sha)
        files=[x['rfilename'] for x in meta['siblings'] if license_file(x['rfilename']) or re.fullmatch(r'(?i)readme[a-z0-9._-]*',x['rfilename'])]
        files.sort(key=lambda f:(f.lower().startswith('readme'),'mitnc' not in f.lower()))
        evidence=None
        failed=False
        for f in files:
            try:
                t=get(hub+'/datasets/'+id+'/raw/'+sha+'/'+f,True)
                if not t or len(t.encode())>=600000:raise ValueError()
            except (ValueError,RuntimeError,OSError):
                failed=True
                continue
            readme=f.lower().startswith('readme')
            if readme:cards+=1
            else:docs+=1
            k=classify(t,readme)
            if k and not evidence:evidence=(k,f,'readme' if readme else 'file')
        source=declared(meta,files,card)
        if not evidence and source:
            evidence=(1,'README.md',source)
        if not evidence and (failed or not files):raise ValueError()
        k,f,kind=evidence or (0,files[0],'none')
        if old[1] and not k and (old[3] not in files or sha==(old+[None]*8)[7]):raise ValueError()
        return [id,k,meta.get('likes') or 0,f,now,False,meta.get('downloads'),sha,docs,cards,kind]
    except Exception:
        return (old+[None]*10)[:5]+[True]+(old+[None]*10)[6:8]+[docs,cards,'unverified']
def completed():
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as out:print('done=true',file=out)
    print('Initial catalog pass complete')
def run():
    global now
    data=api(); now=int(time.time()*1000)
    old={r[0]:r for r in data['rows']}
    indexed={};todo=dict(old);m=data.get('coverage',{});issues=[]
    boost=os.getenv('FIRST_PASS')=='1'
    if boost and m.get('completed'):return completed()
    def add(id):
        if name.fullmatch(id):todo.setdefault(id,[id,0,0,'LICENSE',0,True])
    try:
        import audit
        for repo in audit.checkpoint()['hits']:
            add(repo)
    except Exception:
        issues.append('license scan sync')
    for q in [] if boost else ['MITNC','MIT + NO CLAUDE','NO CLAUDE','except Anthropic','excluding Anthropic']:
        try:
            seen=set()
            for skip in range(0,1000,100):
                a=get(hub+'/api/search/full-text?type=dataset&limit=100&skip='+str(skip)+'&q='+url.quote('"'+q+'"'))[0]
                hits=a['hits']
                if not hits:break
                if hits[0]['name'] in seen:issues.append('search pagination');break
                seen.add(hits[0]['name'])
                for x in hits:
                    snippet=''.join(y['text'] for y in x['formatted']['fileContent'])
                    if x['type']=='dataset' and signal.search(snippet):
                        add(x['name'])
                        if x.get('isReadmeFile'):indexed[x['name']]=indexed.get(x['name'],'')+'\n'+snippet
                if len(hits)<100:break
        except Exception:issues.append('search '+q)
    base=hub+'/api/datasets?limit=500&expand=cardData&expand=tags&expand=description&expand=lastModified&sort='
    for full in [True] if boost else [False,True]:
        if full and not m.get('cursor') and now-m.get('completed',0)<7*86400000:continue
        link=(m.get('cursor') or base+'createdAt&direction=1') if full else base+'lastModified&direction=-1'
        if full and not m.get('cursor'):m['count']=0
        floor=m.get('delta',now-86400000)-300000
        n=0
        try:
            for i in range(80 if full else 40):
                items,nxt=get(link)
                if not isinstance(items,list) or (not items and not n):raise ValueError()
                for x in items:
                    if signal.search(str((x.get('cardData') or {}).get('license_name'))+' '+str(x.get('tags'))+' '+str(x.get('description'))):add(x['id'])
                n+=len(items)
                if full:m.update(count=m['count']+len(items),cursor=nxt)
                if not nxt or (not full and dt.datetime.fromisoformat(items[-1]['lastModified'].replace('Z','+00:00')).timestamp()*1000<floor):
                    if full:m.update(completed=now,lastCount=m['count'])
                    else:m.update(delta=now)
                    break
                link=nxt
                if time.time()*1000-now>220000:break
            if not full and m.get('delta')!=now:issues.append('incremental backlog')
        except Exception as e:issues.append(('catalog' if full else 'incremental')+' '+type(e).__name__)
        if not full:m['recent']=n
        print('Catalog batch checked' if full else 'Recent listings checked',flush=True)
    with cf.ThreadPoolExecutor(5) as pool: rows=list(pool.map(lambda r:check(r,indexed.get(r[0],"")),[r for id,r in todo.items() if not boost or id not in old]))
    if boost:rows.extend(old.values())
    if all(x[5] for x in rows):raise RuntimeError('No evidence retrieved')
    rows.sort(key=lambda x:(not x[1],x[0]))
    events=[]
    for x in rows:
        before=old.get(x[0]);prev=before[1] if before else 0
        if x[5] or x[1]==prev:continue
        event='Reclassified' if before and x[1] and len(before)>7 and before[7]==x[7] else 'Removed' if not x[1] else 'Switched' if prev else 'Adopted' if before and len(before)>7 and before[7] and not before[5] else 'First seen'
        events.append([now,x[0],x[1],event,x[7],prev])
    matched=[x for x in rows if x[1] and not x[5]]
    m.update(evidenceVersion=2,issues=issues,docs=sum(x[8] for x in rows),cards=sum(x[9] for x in rows))
    payload=dict(remaining=0,at=now,previous=data['at'],rows=rows,coverage=m,events=events)
    print('Saving refresh',flush=True)
    api(payload)
    saved=api()
    assert saved['at']==saved['history'][-1][0]==now and saved['history'][-1][1]==len(matched)
    assert saved['coverage']['count']==m['count']
    assert saved['remaining']==0
    if 'license scan sync' in issues: raise RuntimeError('License scan sync failed')
    print('Refresh saved and verified')
    if boost and saved['coverage'].get('completed'):completed()
if __name__=='__main__':run()
