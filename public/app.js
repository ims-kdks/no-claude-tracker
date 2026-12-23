const $=s=>document.getElementById(s), labels=['Unconfirmed','MITNC','Custom'],base='https://huggingface.co/datasets/'
let catalogSize=0, lastSeen=0,rows=seed,page=0,shown=[]
$('wave').innerHTML=Array.from({length:33},(_,i)=>'<path fill="none" stroke="#a6dc77" stroke-width=".85" d="M0 '+(140+i*3)+' C130 '+(185-i*5)+' 146 '+(-150+i*12)+' 280 '+(90+i*3)+' S400 '+(40+i*4)+' 505 '+(12+i*6)+'"/>').join('')
function draw(){
let a=rows.filter(x=>x[1]&&!x[5]),n=a.filter(x=>x[1]==1).length
$('stats').innerHTML=[a.length,n,a.length-n,new Set(a.map(x=>x[0].split('/')[0])).size].map((v,i)=>'<article><b>'+v+'</b>'+['Datasets with restrictions','Using MITNC','Custom terms','Publishers'][i]+'</article>').join('')
const f=$('filter').value,s=$('sort').selectedIndex
shown=rows.filter(([id,k,,,,stale,,,,,kind])=>(f==='all'||(stale?f==='0':f==='file'?k&&kind==='file':f==='card'?k&&kind!=='file':f==='yes'?k>0:k==f))&&id.toLowerCase().includes($('q').value.trim().toLowerCase()))
if(s)shown.sort((a,b)=>s===3?(b[6]??-1)-(a[6]??-1):s===1?b[2]-a[2]:a[0].localeCompare(b[0]))
$('list').innerHTML='<div class="line"><div>Publisher / Dataset</div><div>License</div><div>Likes / 30d</div><div style="text-align:right">Source</div></div>'+ (shown.slice(page*10,page*10+10).map(([id,k,l,file,at,stale,dl,sha,,,kind])=>'<div class="line"><a target="_blank" href="'+base+id+'">'+id+'</a><em class="s'+k+'">'+labels[k]+(file==='LICENSE-MITNC'?' · additional':'')+(stale?' · recheck':k&&kind&&kind!=='file'?' · declared':'')+'</em><span>♡ '+l+'<br>↓ '+(dl??'—')+'</span><a target="_blank" href="'+base+id+(k&&(!kind||kind==='file')?'/blob/'+(sha||'main')+'/'+(file||'LICENSE'):'')+'">'+(k&&!/^readme/i.test(file)?'License':'Card')+' ↗</a></div>').join('')||'<p style="text-align:center">No results. Try a different filter.</p>')
$('count').textContent=shown.length+' results · Page '+(page+1)+' / '+Math.max(1,Math.ceil(shown.length/10))+' '
$('prev').disabled=!page;$('next').disabled=(page+1)*10>=shown.length
}
function reset(){page=0;draw()}
for(let id of ['q','filter','sort'])$(id).oninput=reset
$('prev').onclick=()=>{page--;draw()};$('next').onclick=()=>{page++;draw()}
$('csv').onclick=()=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeffDataset,Class,Likes,Downloads30d,Revision,Evidence,Link\n'+shown.map(([id,k,l,,,stale,dl,sha,,,kind])=>[id,labels[k],l,dl,sha,stale?"unverified":kind,base+id].join(',')).join('\n')],{type:'text/csv'}));a.download='no-claude-datasets.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
let stamp='2026-12-21 · Initial snapshot'
function note(msg=''){$('status').textContent=stamp+' / '+rows.length+' candidates · '+rows.filter(x=>!x[1]||x[5]).length+' unconfirmed '+msg}
const fmt=t=>new Date(t).toLocaleString('en-US',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})
function panels(d){
let c=new Map()
for(let [id,k,,,,stale] of rows)if(k&&!stale){let u=id.split('/')[0];c.set(u,(c.get(u)||0)+1)}
let ranks=[...c].sort((a,b)=>b[1]-a[1]).slice(0,5)
$('rank').innerHTML=ranks.map(([u,n])=>'<div class="rank"><span><a href="https://huggingface.co/'+u+'" target="_blank">'+u+'</a></span><meter max="'+ranks[0][1]+'" value="'+n+'"></meter>'+n+'</div>').join('')
$('log').innerHTML=d.events.slice(0,100).map(([t,id,k,action,sha,prev])=>'<div>'+fmt(t)+' <em>'+ (action||'First seen')+'</em> <a target="_blank" href="'+base+id+'">'+id+'</a> · '+(prev?labels[prev]+' → ':'')+(k?labels[k]:'No match')+(sha?' · <a target="_blank" href="'+base+id+'/commit/'+sha+'">Commit '+sha.slice(0,7)+' ↗</a>':'')+'</div>').join('')||'No changes yet'
let m=d.coverage||{},a=rows.filter(x=>x[1]&&!x[5]&&Number.isFinite(x[6]))
let metrics=[[m.count,'Catalog entries screened'],[m.recent,'Recent entries screened'],[m.docs,'Files read in candidate recheck'],[m.cards,'READMEs in candidate recheck'],[a.length?a.reduce((v,x)=>v+x[6],0):null,'30d downloads · '+a.length+' datasets'],[m.completed?fmt(m.completed):'In progress','Last full catalog pass'],[m.delta?fmt(m.delta):'Pending','Last incremental scan']]
if(m.evidenceVersion===2)metrics.splice(1,0,[rows.filter(r=>r[1]&&!r[5]&&r[10]==='file').length,'License file matches'],[rows.filter(r=>r[1]&&!r[5]&&r[10]!=='file').length,'Card declarations only'])
$('coverage').replaceChildren(...metrics.map(([v,l])=>{let e=document.createElement('div'),n=document.createElement('b');n.textContent=v?.toLocaleString('en-US')??'—';e.append(n,l);return e}))
if(m.issues?.length)$('status').textContent+=' · Incomplete: '+m.issues.join(', ')
let h=d.history.filter(x=>x[0]>Date.now()-604800000)
let max=Math.max(1,...h.map(x=>x[1]))
$('trend').innerHTML=h.length<2?'<p>Scans recorded: '+h.length+' . Two scans are needed for a trend.</p>':'<svg viewBox="0 0 460 120">'+h.map(([t,v],i)=>'<rect rx="3" fill="#448766" x="'+(460*i/h.length)+'" y="'+(120-v/max*95)+'" width="'+Math.min(50,430/h.length)+'" height="'+v/max*95+'"><title>'+fmt(t)+' · '+v+'</title></rect>').join('')+'</svg><div class="row"><span>'+fmt(h[0][0])+' · '+h[0][1]+'</span><span>'+fmt(h.at(-1)[0])+' · '+h.at(-1)[1]+'</span></div>'
}
async function update(){
$('refresh').disabled=true
try{let d=await (await fetch('/api/data',{cache:'no-store'})).json()
if(!d.rows)throw Error()
catalogSize=d.coverage?.lastCount||0; refreshAudit();lastSeen=d.at;rows=d.rows;if(d.at)stamp='Last scan '+fmt(d.at)
note((d.storage==='snapshot'?' · Saved snapshot':' · Hourly schedule')+(d.remaining?' · Scanning':'')+(d.errors?' · '+d.errors+' repositories unverified':'')+(d.sources===1?' · Partial search':''))
panels(d);reset()
}catch{note('Unable to reach server. Showing saved results.')}finally{$('refresh').disabled=false}
}
$('refresh').onclick=update;panels({history:[],events:[]});draw();update()
setInterval(()=>{if(!document.hidden&&!$('q').value&&!page)update()},300000)
$('methods').open=location.hash==='#methods';document.querySelector('a[href="#methods"]').onclick=()=>{$('methods').open=true}

async function refreshAudit(){
  try {
    const response=await fetch('/api/audit',{cache:'no-store'})
    if(!response.ok)throw Error()
    const d=await response.json()
    if(!d.processed){$('progressLabel').textContent='Awaiting first checkpoint';return}
    const n=x=>x.toLocaleString('en-US')
    const ratio=d.done?1:Math.min(.9999,d.processed/Math.max(1,catalogSize))
    $('auditBar').value=ratio
    $('progressLabel').textContent=n(d.processed)+(catalogSize?' / ~'+n(catalogSize)+' · '+(ratio*100).toFixed(2)+'%':'')+(d.done?' · Finished':'')
    const elapsed=(d.updated-d.started)/1000
    const rate=3600*d.processed/Math.max(1,elapsed)
    const stale=Date.now()-d.updated>300000
    $('pace').textContent=elapsed>=30?n(Math.round(rate))+' repos/hour · average':'Measuring speed…'
    const eta=d.updated+3600000*(catalogSize-d.processed)/rate
    $('arrival').textContent=d.done?'Finished '+fmt(d.updated):stale?'Waiting for next checkpoint':elapsed>=30&&catalogSize>d.processed?'Estimated finish ~ '+new Date(eta).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):'Estimating finish…'
    $('outcomes').textContent=n(d.listed)+' file lists read · '+n(d.withFiles)+' repos with license files · '+n(d.files)+' files read · '+n(d.matched)+' matching repos in this pass'
    $('checkpoint').textContent='Saved '+fmt(d.updated)+' · '+n(d.missingList)+' unavailable lists · '+n(d.unread)+' unreadable files · Directory updated separately each hour'
  } catch { $('progressLabel').textContent='Progress unavailable · retrying' }
}
setInterval(()=>{if(!document.hidden)refreshAudit()},60000)
