"""Check every changed Hub repository. Only positive signals enter the directory recheck."""
import concurrent.futures as cf
import datetime as dt
import time
import audit
import scan

FIRST = (scan.hub + '/api/datasets?limit=500&expand=cardData&expand=tags'
         '&expand=description&expand=lastModified&sort=lastModified&direction=-1')
OVERLAP = 300000

def begin(since, until):
    return dict(since=since, until=until, pending=[], next=FIRST, candidates=[],
                retry=[], checked=0, listed=0, files=0, unread=0, missingList=0, withFiles=0)

def page(work):
    items, link = audit.request(work['next'])
    if not isinstance(items,list) or not items or link == work['next']:
        raise RuntimeError('Recent catalog unavailable or stalled')
    pending = {}
    for item in items:
        stamp = dt.datetime.fromisoformat(item['lastModified'].replace('Z','+00:00'))
        modified = round(stamp.timestamp()*1000)
        if modified < work['since']-OVERLAP:
            link = ''
            break
        if modified > work['until']:
            continue
        repo = item['id']
        if not scan.name.fullmatch(repo):
            raise ValueError('Invalid repository ID')
        pending[repo] = None
        card = item.get('cardData') or {}
        text = ' '.join(str(v) for v in (card.get('license_name'),card.get('license'),
                                         item.get('tags'),item.get('description')))
        if (scan.signal.search(text) or scan.restriction.search(text)) and repo not in work['candidates']:
            work['candidates'].append(repo)
    work.update(next=link,pending=list(pending))

def batch(work,pool,size):
    if not work['pending'] and work['next']:
        page(work)
    repos=work['pending'][:size]
    results=list(pool.map(audit.inspect_repo,repos))
    if len(repos)>=5 and all(c['missingList'] for c,_ in results):
        raise RuntimeError('No manifests retrieved')
    for repo,(counts,hit) in zip(repos,results):
        if hit and repo not in work['candidates']:
            work['candidates'].append(repo)
        if counts['missingList'] or counts['unread']:
            work['retry'].append([repo,counts])
        for key,value in counts.items():
            work[key]=work.get(key,0)+value
    work['checked']+=len(repos)
    del work['pending'][:len(repos)]

def progress(work):
    stats={k:work[k] for k in ('since','until','checked','listed','files','unread','missingList','withFiles')}
    stats.update(unverified=work.get('unverified',0),cards=work.get('cards',0),
                 noDocs=work.get('noDocs',0),updated=int(time.time()*1000),queued=len(work['pending']),
                 morePages=bool(work['next']),retries=len(work['retry']),complete=not(work['pending'] or work['next'] or work['retry']))
    return stats

def run(coverage,now,save,add,issues):
    work=coverage.get('incrementalState') or begin(coverage.get('delta',now-86400000),now)
    stop=time.monotonic()+2400
    with cf.ThreadPoolExecutor(4) as pool:
        while (work['pending'] or work['next']) and time.monotonic()<stop:
            batch(work,pool,100 if work['checked'] else 20)
            save(work,progress(work))
            print('Incremental checkpoint saved',flush=True)
        while work['retry'] and not (work['pending'] or work['next']) and time.monotonic()<stop:
            retry=work['retry'][:50]
            results=pool.map(audit.inspect_repo,[entry[0] for entry in retry])
            for entry,(counts,hit) in zip(retry,results):
                repo,previous=entry[:2]
                attempt=entry[2] if len(entry)>2 else 1
                if hit and repo not in work['candidates']:
                    work['candidates'].append(repo)
                if counts['listed'] and (previous['missingList'] or counts['unread']<=previous['unread']):
                    for key,value in counts.items():
                        work[key]=work.get(key,0)+value-previous.get(key,0)
                else:
                    counts=previous
                if counts['missingList'] or counts['unread']:
                    if attempt<3:
                        work['retry'].append([repo,counts,attempt+1])
                    else:
                        work['unverified']=work.get('unverified',0)+1
            del work['retry'][:len(retry)]
            save(work,progress(work))
    for repo in work['candidates']:
        add(repo)
    coverage.update(recent=work['checked'],incremental=progress(work))
    if work['pending'] or work['next'] or work['retry']:
        coverage['incrementalState']=work
        issues.append('incremental backlog')
    else:
        coverage.pop('incrementalState',None)
        coverage['delta']=work['until']
