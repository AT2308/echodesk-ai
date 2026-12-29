let data=[],days=0,service='',bucket=-1,period=[],bins=[],current,epoch=0,version=''
const names={VPN:'VPN',email:'Email','Wi-Fi':'Wi-Fi',Printer:'Printer',Teams:'Teams','Sign-in':'Sign-in'},colors=['#535be2','#19bba6','#fcad48','#ac65e9','#ec637b','#279ade']
const date=(t,opt)=>new Date(t*1000).toLocaleString('en-GB',opt||{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
const signal=r=>r.reports.some(x=>x.scope==='team')?'Team impact':r.sessions>1?'Multiple sessions':'Individual'
const needs=r=>['P1','P2'].includes(r.priority)&&r.status!=='Resolved'
const post=(url,body)=>fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
function locked(){
 epoch++;data=[];period=[];current=null;version='';$('detail').close()
 for(const id of ['list','timeline','metrics','services','bars','title','reason','total','summary','insight','brief','performance','activity'])$(id).replaceChildren()
 $('board').hidden=$('logout').hidden=true;$('gate').hidden=false
}
async function refresh(){
 const seq=++epoch
 try{
  const res=await fetch('/incidents')
  if(seq!==epoch)return
  if(res.status===401)return locked()
  if(!res.ok)throw Error()
  const raw=await res.text()
  if(seq!==epoch)return
  data=JSON.parse(raw);$('gate').hidden=true;$('board').hidden=$('logout').hidden=false
  $('notice').textContent='';$('sync').innerHTML='<i class="dot"></i>Synced '+new Date().toLocaleTimeString()
  const key=raw+Math.floor(Date.now()/60000)
  if(version!==key){render();version=key}
  if(current && $('detail').open){
    const fresh=data.find(r=>r.id===current.id)
    if(!fresh||current.reports.length!==fresh.reports.length||current.history.length!==fresh.history.length){
      $('error').textContent='Incident changed. Reopen before copying or saving.'
      $('brief').replaceChildren()
      for(const b of document.querySelectorAll('.drafts button'))b.disabled=true
      current=null
      $('save').disabled=true
    }
  }
  const act=await fetch('/activity')
  if(seq!==epoch)return
  if(act.status===401)return locked()
  if(act.ok){
    const a=await act.json()
    if(seq!==epoch)return
    const pct=(n,d)=>d?Math.round(100*n/d)+'%':'—'
    $('activity').replaceChildren()
    for(const [label,value] of [['Self-service',pct(a.fixed,a.saved+a.fixed)],['Fixed without ticket',a.fixed],['AI fallback',pct(a.fallbacks,a.requests)],['Mean turn',a.ms==null?'—':a.ms+' ms'],['Turns',a.turns]]){
      const cell=node($('activity'),'div')
      node(cell,'small','',label);node(cell,'strong','',value)
    }
  }
 }catch{if(seq===epoch)$('notice').textContent='Could not sync. Check your local server.'}
}
$('gate').onsubmit=async e=>{
 e.preventDefault()
 try{
 const res=await post('/login',{code:$('code').value});$('code').value=''
 if(!res.ok){$('notice').textContent=(await res.json()).detail;return}
 await refresh()
 }catch{$('notice').textContent='Unable to reach the local server.'}
}
$('logout').onclick=async()=>{
 locked()
 try{if(!(await post('/logout',{})).ok)throw Error()}catch{$('notice').textContent='Sign-out failed. Restart the server to invalidate this session.'}
}
function sla(r){
 const left=r.due-Date.now()/1000
 if(r.status==='Resolved')return r.changed<=r.due?'Met':'Missed'
 return left<=0?'Overdue':left<=900?'Due soon':'On track'
}
function remaining(r){
 const state=sla(r)
 if(r.status==='Resolved')return state
 const mins=Math.ceil(Math.abs(r.due-Date.now()/1000)/60)
 return (mins>=1440?Math.floor(mins/1440)+'d':mins>=60?Math.floor(mins/60)+'h '+mins%60+'m':mins+'m')+(state==='Overdue'?' late':' left')
}
function render(){
 document.querySelectorAll('[data-days]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.days===days))
 const today=new Date();today.setHours(0,0,0,0)
 const now=Math.floor(Date.now()/1000),mid=today.getTime()/1000
 const earliest=data.reduce((min,r)=>Math.min(min,r.reports.at(-1).created),mid)
 const step=days===1?4*3600:days===7?86400:86400*Math.max(1,Math.ceil((mid-earliest+86400)/604800))
 const n=days===1?6:7,end=days===1?now+1:mid+86400,start=end-n*step
 period=data.map(r=>({...r,subset:r.reports.filter(x=>x.created>=start&&x.created<end)})).filter(r=>r.subset.length)
 const reports=period.flatMap(r=>r.subset),total=reports.length
 const linked=period.reduce((v,r)=>v+r.subset.filter(x=>x!==r.reports.at(-1)).length,0)
 $('summary').replaceChildren()
 for(const state of ['On track','Due soon','Overdue','Met','Missed']){
  node($('summary'),'span',state==='Overdue'?'late':'',state+' · '+period.filter(r=>sla(r)===state).length)
 }
 $('metrics').replaceChildren()
 ;[['reports','Reports',total,'#4554db'],['incidents','Incidents',period.length,'#078d80'],['link','Linked reports',linked,'#8650d6'],['flag','Needs review',period.filter(needs).length,'#c66509']].forEach(([key,label,count,c])=>{
 const el=node($('metrics'),'div','card stat'),i=node(el,'i');i.innerHTML=icon(key);i.style.cssText='color:'+c+';background:'+c+'14'
 const div=node(el,'div');node(div,'small','',label);node(div,'strong','',count)
 })
 const done=period.filter(r=>r.status==='Resolved'&&r.changed!=null)
 const mean=done.reduce((sum,r)=>sum+r.changed-r.reports.at(-1).created,0)/(done.length||1)
 const met=done.filter(r=>sla(r)==='Met').length
 const duration=mean<60?Math.round(mean)+'s':mean<3600?Math.round(mean/60)+' min':(mean/3600).toFixed(1)+'h'
 $('performance').replaceChildren()
 for(const [name,value,caption] of [
 ['Active major',period.filter(r=>r.major&&r.status!=='Resolved').length,'Review P1 signals →'],
 ['Active SLA breaches',period.filter(r=>sla(r)==='Overdue').length,'Review overdue →'],
 ['Mean time to resolve',done.length?duration:'—','First report to resolution'],
 ['Resolved SLA compliance',done.length?Math.round(100*met/done.length)+'%':'—',met+' of '+done.length+' resolved on time']]){
 const entry=node($('performance'),name.startsWith('Active')?'button':'div')
 node(entry,'small','',name);node(entry,'b','',value);node(entry,'small','',caption)
 if(name.startsWith('Active'))entry.onclick=()=>{service='';bucket=-1;$('query').value='';$('filter').value=name==='Active major'?'Active major':'Overdue';render();$('list').scrollIntoView({block:'nearest'})}
 }
 const delays=period.filter(x=>x.detect!=null).map(x=>x.detect)
 const secs=delays.length?Math.round(delays.reduce((a,b)=>a+b,0)/delays.length):null
 node($('summary'),'span','', 'Mean time to flag · '+(secs==null?'—':secs+'s'))
 const points=$('plot').selectedIndex?period.map(r=>r.reports.at(-1)):reports
 $('range').textContent=days===1?'4-hour intervals':step===86400?'Daily':step/86400+'-day intervals'
 bins=Array.from({length:n},(_,i)=>{
 const a=start+i*step,b=a+step
 return {a,b,label:date(a,days===1?{hour:'2-digit',minute:'2-digit'}:{day:'numeric',month:'short'}),count:points.filter(x=>x.created>=a&&x.created<b).length}
 })
 const peak=Math.max(1,...bins.map(x=>x.count))
 $('bars').replaceChildren()
 bins.forEach(({a,b,label,count},i)=>{
 const el=node($('bars'),'button',bucket===i?'selected':'')
 el.title=date(a)+' – '+date(b-1);el.disabled=!count
 node(el,'span','',count);node(el,'b').style.height=100*count/peak+'px';node(el,'span','',label)
 el.onclick=()=>{bucket=bucket===i?-1:i;render()}
 })
 $('services').replaceChildren();$('total').textContent=total
 let pos=0
 const stops=Object.keys(names).map((key,i)=>{
 const num=period.reduce((sum,r)=>sum+(r.service===key?r.subset.length:0),0)
 const el=node($('services'),'button','row'+(service===key?' selected':''))
 const left=node(el,'span','flex');node(left,'i').style.background=colors[i];node(left,'span','',names[key]);node(el,'strong','',num)
 el.onclick=()=>{service=service===key?'':key;render()};el.disabled=!num
 const prev=pos;pos+=100*num/(total||1);return colors[i]+' '+prev+'% '+pos+'%'
 })
 $('ring').style.background=total?'conic-gradient('+stops.join(',')+')':'#eef1f7'
 queue()
}
function queue(){
 const q=$('query').value.toLowerCase().trim(),f=$('filter').value,bin=bins[bucket]
 const rows=period.filter(r=>(!service||service===r.service)&&(!bin||($('plot').selectedIndex?[r.reports.at(-1)]:r.subset).some(x=>x.created>=bin.a&&x.created<bin.b))&&
 (r.id+' '+r.service).toLowerCase().includes(q)&&(f==='All incidents'||f===r.priority||(f==="Active major"&&r.major&&r.status!=="Resolved")||f===r.status||f===sla(r)||(f==='Needs review'&&needs(r))))
 $('clear').hidden=!service&&!bin&&!q&&f==='All incidents'
 $('clear').textContent=[names[service],bin&&bin.label,'Clear filters ×'].filter(Boolean).join('  ·  ')
 $('list').replaceChildren();$('count').textContent='('+rows.length+')'
 if(!rows.length)node($('list'),'p','',data.length?'No matching incidents.':'Confirmed reports will appear here.')
 for(const r of rows){
 const el=node($('list'),'button','item')
 node(el,'strong','',r.id);const s=node(el,'span','flex');node(s,'i').innerHTML=icon(r.service);node(s,'span','',names[r.service])
 node(el,'span','',r.reports.length+' / '+r.sessions);const tag=node(el,'span');node(tag,'b',r.priority.toLowerCase(),r.priority);node(tag,'span','',signal(r))
 node(el,'span','tag '+(r.status==='Resolved'?'resolved':r.status==='In review'?'review':''),r.status)
 node(el,'small',sla(r)==='Overdue'?'late':'',remaining(r));node(el,'span').innerHTML=icon('next')
 el.onclick=()=>detail(r)
 }
}
function selectDraft(id){
 for(const b of document.querySelectorAll('.drafts button')){
  b.classList.toggle('primary',b.id===id)
  b.setAttribute('aria-pressed',String(b.id===id))
 }
}
function detail(r){
 draftID++
 selectDraft('generate')
 current=r;$('error').textContent='';$('title').textContent=r.id+' · '+names[r.service];$('reason').textContent=r.reason+(r.major?' · Major incident candidate':'')
 $('brief').replaceChildren();$('generate').disabled=false
 $('insight').replaceChildren()
 node($('insight'),'strong','',r.priority+' priority · '+sla(r)+' · '+remaining(r))
 node($('insight'),'p','small','Target '+(r.target<3600?r.target/60+' min':r.target/3600+' h')+' from first report · Due '+date(r.due))
 if(r.hypothesis)node($('insight'),'p','','Possible cause to verify — '+r.hypothesis)
 $('save').disabled=false
 for(const b of document.querySelectorAll('.drafts button'))b.disabled=false
 node($('insight'),'strong','',r.reports.length+' reports · '+r.sessions+' sessions · '+r.strength)
 node($('insight'),'p','',r.basis+'. '+evidence(r))
 node($('insight'),'small','','Sessions can include repeat callers. Verify any common cause.')
 $('timeline').replaceChildren();$('status').value=r.status
 for(const h of r.history)node($('timeline'),'p','small',date(h.stamp)+' · '+h.status)
 if(r.status==='Open'&&r.reviewed&&r.reviewed<r.reports.length&&r.history[0]?.status==='Resolved')node($('timeline'),'p','small','Reopened after another report')
 for(const x of r.reports){
 const div=node($('timeline'),'div');node(div,'strong','',date(x.created)+' · '+x.channel+' · '+x.urgency+' · '+(x.scope==='team'?'Team':'Individual'))
 node(div,'p','small',[x.symptom,x.site].filter(Boolean).join(' · '))
 if(x.attempt)node(div,'p','','Unsuccessful check · '+x.attempt)
 node(div,'p','small',x.period?'Latest report’s start · '+x.period:x.minutes==null?'Start time unknown':'Started '+x.minutes+' min before reporting')
 }
 $('detail').showModal()
}
$('close').onclick=()=>$('detail').close()
$('save').onclick=async()=>{
 const r=current;$('save').disabled=true
 try{
 const res=await post('/incidents/'+r.id.slice(4),{status:$('status').value,count:r.reports.length,revision:r.history.length})
 if(res.status===401)return locked()
 if(res.status===409){$('detail').close();await refresh();$('notice').textContent='The incident changed. Reopen the incident before saving.';return}
 if(!res.ok)throw Error()
 $('detail').close();await refresh()
 }catch{$('error').textContent='Unable to save. Please retry.'}finally{$('save').disabled=false}
}
$('query').oninput=$('filter').onchange=queue
$('clear').onclick=()=>{service='';bucket=-1;$('query').value='';$('filter').selectedIndex=0;render()}
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>{days=+b.dataset.days;bucket=-1;render()})
window.onpagehide=locked;window.onpageshow=refresh
setInterval(()=>{if(!$('board').hidden&&!document.hidden)refresh()},4000)

$('plot').onchange=()=>{bucket=-1;render()}
$('generate').onclick=async()=>{
 const r=current
 selectDraft('generate')
 const start=performance.now()
 const seq=++draftID
 $('generate').disabled=true;$('brief').textContent='Preparing a handover…'
 try{
 const res=await post('/incidents/'+r.id.slice(4)+'/brief',{})
 if(current!==r||seq!==draftID)return
 if(res.status===401)return locked()
 if(!res.ok)throw Error()
 const d=await res.json()
 if(current!==r||seq!==draftID)return
 const fresh=data.find(x=>x.id===r.id)
 if(d.count!==r.reports.length||d.revision!==r.history.length||fresh?.reports.length!==d.count||fresh.history.length!==d.revision){
 $('brief').textContent='Incident changed. Reopen it to refresh.';return}
 const box=$('brief');box.replaceChildren()
 node(box,'strong','',d.source+' · '+((performance.now()-start)/1000).toFixed(2)+' s')
 if(d.diagnostic)node(box,'p','small diagnostic','Fallback reason · '+d.diagnostic)
 node(box,'p','',r.sessions+' sessions · '+r.strength+' · '+evidence(r));node(box,'p','',d.summary)
 const latest=r.reports[0]
 const onset=latest.period?'Latest report’s start · '+latest.period:latest.minutes==null?'Onset unknown':'Latest report’s estimated start '+date(latest.created-latest.minutes*60)
 node(box,'p','small',r.id+' · '+onset+' · '+(r.status==='Resolved'?'Resolved '+date(r.changed):'Due '+date(r.due)))
 node(box,'strong','','Suggested next step');node(box,'p','',d.recommendation)
 if(r.status!=='Resolved'&&r.hypothesis){
 const steps=[r.hypothesis.split('. ').slice(1).join('. '),'Verify scope with another affected user.','Review recent service changes and document the evidence.']
 node(box,'strong','','Operator checklist')
 const list=node(box,'ul')
 for(const step of steps)if(step&&step!==d.recommendation)node(list,'li','',step)
 }
 const copy=node(box,'button','btn','Copy handover')
 copy.onclick=async()=>{
 try{await navigator.clipboard.writeText(r.id+' · '+r.service+' · '+r.priority+' · '+r.status+'\n'+Array.from(box.children).filter(x=>x!==copy&&!x.classList.contains('diagnostic')).map(x=>x.innerText).join('\n'));copy.textContent='Copied'}
 catch{copy.textContent='Select text to copy manually'}
 }
 }catch{if(current===r&&seq===draftID)$('brief').textContent='No handover available. Retry after refreshing.'}
 finally{if(current===r&&seq===draftID)$('generate').disabled=false}
}

let draftID=0
function evidence(r){
 return [r.symptom.join(', ')||'Symptom unspecified',r.site.join(', ')||'Location unspecified'].join(' · ')
}
function draft(exec){
 selectDraft(exec?'executive':'advisory')
 draftID++
 const r=current
 if(!r)return
 $('generate').disabled=false
 const box=$('brief');box.replaceChildren()
 const resolved=r.status==='Resolved'
 const team=r.reports.some(x=>x.scope==='team')
 const svc=names[r.service]
 const message=exec?
  [r.id+' · '+svc+' · '+r.priority+' · '+r.status,
   r.reports.length+(r.reports.length===1?' report':' reports')+' across '+r.sessions+(r.sessions===1?' session. ':' sessions. ')+(team?'Team impact reported.':'Individual impact reported.'),
   evidence(r)+'. '+r.reason+'.',
   resolved?'Marked resolved '+date(r.changed)+'. Confirm recovery with affected users.':'Resolution target '+date(r.due)+'. Verify impact and service health before wider escalation.'].join('\n'):
  (resolved?'The service desk has marked the '+svc+' issue resolved. If you still have trouble, contact IT and mention '+r.id+'.':
    'We have received reports of trouble with '+svc+'. The scope and cause are unconfirmed. If affected, contact IT and mention '+r.id+'. Please leave out passwords and verification codes.')
 node(box,'strong','','Template draft · review before sharing')
 const area=node(box,'textarea');area.value=message;area.rows=7;area.setAttribute('aria-label','Editable draft')
 const copy=node(box,'button','btn','Copy draft')
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(area.value);copy.textContent='Copied'}catch{area.select();copy.textContent='Press Cmd+C or Ctrl+C'}}
 area.oninput=()=>copy.textContent='Copy draft'
}
$('executive').onclick=()=>draft(true)
$('advisory').onclick=()=>draft(false)
