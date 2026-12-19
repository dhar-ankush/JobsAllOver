'use strict';
const $ = (selector, root=document)=>root.querySelector(selector);
const $$ = (selector, root=document)=>[...root.querySelectorAll(selector)];
const esc = (s='')=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icons={
 inbox:'M3 13l3-9h12l3 9v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M3 13h5l2 3h4l2-3h5',
 chart:'M4 3v17h17 M8 16v-4m5 4V6m5 10V9',
 user:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2',
 sources:'M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4',
 export:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
 upload:'M12 16V3m-5 5 5-5 5 5 M4 15v5h16v-5',
 add:'M12 5v14 M5 12h14', close:'M5 5l14 14M5 19 19 5',
 work:'M5 7h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V9q0-2 2-2z M8 7V4h8v3 M3 12q9 4 18 0M12 12v4',
 star:'M12 3l2.9 6 6.6.9-4.8 4.7 1.2 6.5-5.9-3-5.9 3 1.2-6.5-4.8-4.7L9.1 9z',
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M2 12h20M12 2q-9 10 0 20 9-10 0-20z',
 plane:'M2 10 22 2l-8 20-3-9z M11 13 22 2',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0 M16 16l5 5',
 swap:'M3 7h18l-4-4M21 17H3l4 4',
 info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 11v6M12 7v.3',
 check:'M5 12l4 4L19 6',
 next:'M5 12h14M13 6l6 6-6 6',
 edit:'M4 16 17 3l4 4L8 20H4z M15 5l4 4',
 copy:'M9 9h12v12H9z M5 15H3V3h12v2',
 open:'M14 4h6v6M20 4 10 14 M10 4H4v16h16v-6',
 refresh:'M20 10a8 8 0 0 0-14-4l-3 4m0-6v6h6 M4 14a8 8 0 0 0 14 4l3-4m0 6v-6h-6',
 shield:'M12 2 4 5v6q0 6 8 11 8-5 8-11V5z M8.5 11l2.5 2.5 4-4.5',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 6v6l4 2',
};
const ic=(k,s=17)=>k?`<svg aria-hidden="true" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${icons[k]}"/></svg>`:'';
const btn=(id,label,icon='',cls='ghost',extra='')=>`<button type="button" class="${cls}" data-act="${id}" ${extra}>${ic(icon)}${label}</button>`;
const opts=(values,current)=>values.map(v=>`<option ${current===v?'selected':''}>${esc(v)}</option>`).join('');
const initials=n=>n.split(/\s+/).slice(0,2).map(w=>w.charAt(0).toUpperCase()).join('');
const stamp=s=>new Date(s).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});
const pill=(txt,c)=>`<span class="pill ${c}">${esc(txt)}</span>`;
const statusStyle={Inbox:'gray',Shortlisted:'blue',Ready:'mint',Applied:'lav',Interview:'gold',Offer:'mint',Closed:'gray'};
const visaStyle={'Support mentioned':'mint',Blocked:'rose','Check eligibility':'gold',Unclear:'gray'};
const visaShort={'Support mentioned':'Visa support',Blocked:'No sponsorship','Check eligibility':'Check work rights',Unclear:'Visa unclear'};
const tagList=(tags,color='mint')=>`<div class="tags">${tags.map(t=>`<span class="tag ${color}">${esc(t)}</span>`).join('')}</div>`;
const hint=(title,body,color='gray',icon='info')=>`<div class="hint ${color}">${ic(icon,19)}<div><b>${esc(title)}</b><p>${esc(body)}</p></div></div>`;
const modal=$('#modal');
let mode=localStorage.getItem('jp-mode')==='live'?'live':'demo';
const demo=()=>mode==='demo';
let page='today', tab=0, data, job, group='', pending=0, timer, dirty=false;
const base=()=>'/api/'+mode;
async function api(path,method='GET',body){
  const raw=body instanceof File;
  const r=await fetch(base()+path,{method,headers:{'X-JobPilot':'local','Content-Type':raw?'application/octet-stream':'application/json'},body:raw?body:JSON.stringify(body)});
  if(!r.ok){let msg;try{msg=(await r.json()).detail}catch{}throw Error(msg||'JobPilot could not complete this step. Check the local server.')}
  return r.json();
}
function notify(text,bad=false){
  if(bad&&modal.open){$('.error-text',modal).textContent=text;return}
  const el=$('#toast');el.hidden=false;el.textContent=text;el.className=bad?'error':'';
  clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,bad?8000:4600);
}
function confirmLeave(){
  return !dirty||confirm('Discard unsaved edits on this screen?');
}
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true}});
function sidebar(){
 const p=data.profile;
 const nav=(id,text,icon)=>btn('nav-'+id,text,icon,page===id?'current':'');
 $('#sidebar').innerHTML=`<div class="brand"><img alt="" src="/static/mark.svg">JobPilot<span>AI</span></div>
 <div class="cap">Workspace</div><div class="navgroup">${nav('today','Today','star')}${nav('jobs','Opportunities','work')}${nav('daily','Daily queue','clock')}${nav('tracker','Applications','chart')}${nav('followups','Follow-ups'+(data.followups_due?' · '+data.followups_due:''),'inbox')}</div>
 <div class="cap">Manage</div><div class="navgroup">${nav('library','Career library','sources')}${nav('profile','Profile','user')}${nav('sources','Sources','sources')}
 <a class="btn" href="${base()}/tracker.csv" download>${ic('export')}Export CSV</a></div>
 <div class="push"></div>${btn('switch',demo()?'My workspace':'Try demo','swap','switch')}
 <div class="identity"><span class="avatar">${esc(initials(p.name)||'?')}</span><div class="grow"><b>${esc(p.name||'Your profile')}</b><small>${demo()?'Demo workspace':'Local workspace'}</small></div></div>`;
}
function reportText(r){
 return `${r.added} added · ${r.enriched||0} completed · ${r.duplicates} duplicates · ${r.skipped} skipped${r.errors.length?' · '+r.errors.join(' '):''}`
}
function header(){
 const titles={today:['Today','Your priority roles, preparation and next actions.'],followups:['Follow-ups','Review employer replies and plan your next step.'],library:['Career library','Find examples, review reusable answers and see which skills come up most.'],daily:['Daily queue','Review your shortlist, check uncertain roles and download drafts.'],jobs:['Opportunities','Review matches and prepare your next application.'],tracker:['Applications','Track submitted roles, interviews and next steps.'],profile:['Profile','Check the facts used in your drafts and screening answers.'],sources:['Sources','Choose how jobs arrive in your workspace.']};
 const [title,subtitle]=titles[page];
 const action=page==='daily'?btn('prepare','Prepare saved jobs','work',demo()?'primary':'ghost')+(demo()?'':btn('daily','Sync & prepare','refresh','primary')):page==='jobs'?btn('import','Import','upload')+btn('add','Add job','add','primary'):page==='tracker'?`<a class="btn ghost" href="${base()}/tracker.csv" download>${ic('export')}Export CSV</a>`:
 page==='sources'&&!demo()?btn('sync','Sync saved sources','refresh','primary'):'';
 let banner=demo()?`<div class="banner">${ic('info')}<div class="grow"><b>Demo workspace</b> &nbsp; Practice with fictional roles. Nothing is sent to employers.</div>${btn('switch','Use my profile','next','mini subtle')}</div>`:
 !data.profile.verified&&page!=='profile'?`<div class="banner warning">${ic('shield')}<div class="grow"><b>Review your profile</b> before exporting documents or filling a form.</div>${btn('nav-profile','Review profile','next','mini ghost')}</div>`:'';
 $('#top').innerHTML=`<div class="bar"><div><h1>${title}</h1><p>${subtitle}</p></div><div class="buttons">${action}</div></div>${banner}`;
}
function queueLabel(j){
 if(j.prepared)return 'Packet ready';
 if(j.rank)return 'Shortlist #'+j.rank;
 return j.queue==='Candidate'?'Reserve':j.queue;
}
const queueTone=j=>j.rank?'mint':j.queue==='Review'?'gold':j.queue==='Duplicate'?'lav':j.queue==='Excluded'?'rose':'gray';
function batchInfo(){
 const r=data.preparation, c=data.sources;
 const ready=data.jobs.filter(j=>j.prepared).length;
 const cutoff=c.age_hours?`${c.age_hours} hours`:'All dates';
 const last=r?`Last run ${stamp(r.stamp)} · ${r.prepared} prepared · ${r.reused} reused`:'Choose Prepare saved jobs to create local drafts.';
 const errors=r?.errors||[];
 return `<section class="dailycard">
 <div class="between wrap"><div><h3>${ready} current ${ready===1?'packet':'packets'}</h3><p>${esc(last)}</p></div>
 ${ready?`<a class="btn primary" id="batchZip" download href="${base()}/daily.zip">${ic('export')}Download batch</a>`:''}</div>
 <div class="between wrap"><span>Up to ${c.daily_limit??10} roles · ${c.minimum_score??80}% minimum · ${cutoff}${c.first_seen&&c.age_hours?' · first seen if undated':''}</span>
 ${demo()?'':btn('nav-sources','Settings','sources','subtle mini')}</div>
 ${r?.sync?`<p>${r.sync.added} new · ${r.sync.duplicates} already saved · ${r.sync.skipped} skipped · ${r.questions||0} questions imported</p>`:''}
 ${errors.length?hint('Some steps need attention',errors.join(' '),'gold'):''}
 </section>`;
}
function reasonPanel(j){
 if(!j.queue)return '';
 const list=[...new Set([j.queue_reason,...(j.reasons||[])].filter(Boolean))];
 return `<div class="reasonbox">
 <div class="between wrap">${pill(queueLabel(j),queueTone(j))}<span class="tiny">${esc(j.date_source)} ${stamp(j.published||j.created)}</span></div>
 <ul>${list.map(reason=>`<li>${esc(reason)}</li>`).join('')}</ul>
 ${j.duplicate_of?`<div class="buttons">${btn('compare','Open #'+Number(j.duplicate_of),'next','mini ghost')}${btn('distinct','Separate opening','check','mini ghost')}</div>`:''}
 ${j.distinct?btn('recheck','Restore duplicate checks','refresh','mini ghost'):''}
 </div>`;
}
function scoreDetails(j){
 const pieces=Object.entries(j.factors||{}).map(([k,n])=>`<div class="between"><span>${esc(k)}</span><b>${n==null?'Unknown':n+' / '+data.weights[k]}</b></div>`).join('');
 return `<details class="explain"><summary>How this score works</summary>
 <div class="factors">${pieces}</div>
 <p>Points are divided by the ${j.available||0} measurable points. The review cap is 79%, and the exclusion cap is 49%. Unknown requirements need your own checks.</p>
 ${j.languages?.length?`<p>${esc(j.languages.join(' · '))}</p>`:''}
 ${j.minimum_years?`<p>Experience mentioned · ${j.minimum_years}+ years</p>`:''}
 ${j.max_eur?`<p>Detected pay ceiling · €${j.max_eur.toLocaleString()}</p>`:''}
 </details>`;
}
function metrics(){
 const j=data.jobs, applied=j.filter(x=>x.applied);
 const a=page==='daily'?
 [['queue','Shortlist',j.filter(x=>x.rank).length,'star','mint'],['prepared','Prepared',j.filter(x=>x.prepared).length,'work','blue'],['review','To review',j.filter(x=>x.queue==='Review').length,'info','gold'],['duplicates','Possible repeats',j.filter(x=>x.queue==='Duplicate').length,'sources','lav']]:
 page==='tracker'?
 [['applied','Applied',applied.length,'plane','lav'],['Interview','Interviews',j.filter(x=>x.status==='Interview').length,'clock','gold'],['Offer','Offers',j.filter(x=>x.status==='Offer').length,'star','mint'],['Closed','Closed',j.filter(x=>x.status==='Closed').length,'inbox','gray']]:
 [['','Saved jobs',j.length,'work','blue'],['strong','Strong matches',j.filter(strong).length,'star','mint'],['support','Visa support',j.filter(x=>x.visa==='Support mentioned').length,'globe','gold'],['applied','Applied',applied.length,'plane','lav']];
 return a.map(([k,t,n,i,c])=>`<button class="stat ${k&&group===k?'active':''}" data-act="filter" data-group="${k}" title="${k==='strong'?'Meets the score and eligibility rules':k==='support'?'Sponsorship language detected. Confirm with employer.':t}"><div><p>${t}</p><strong>${n}</strong></div><div class="stat-icon ${c}">${ic(i,21)}</div></button>`).join('');
}
const strong=j=>j.queue?j.queue==='Candidate':j.score>=80&&!j.conflict;
async function load(pick,keepTab=false){
 const seq=++pending;
 const result=await api('/state');
 if(seq!==pending)return;
 data=result;dirty=false;sidebar();header();
 if(page==='today')return planPage(seq);
 if(page==='followups')$('#workspace').innerHTML='<p>Loading reminders…</p>';
 if(page==='followups')return followPage(seq);
 if(page==='library')return libraryPage();
 if(page==='profile')return profilePage();
 if(page==='sources')return sourcePage();
 if(!keepTab)tab=0;
 $('#workspace').innerHTML=`${page==='daily'?batchInfo():''}<div class="stats">${metrics()}</div>
 <div class="filters">
 <div class="search">${ic('search')}<input id="search" aria-label="Search jobs" placeholder="Search roles, companies or cities"></div>
 <select id="statusFilter" aria-label="Filter status">${opts(['All stages',...data.states])}</select>
 <select id="visa" aria-label="Filter sponsorship">${opts(['All visa types',...Object.keys(visaStyle)])}</select>
 <select id="routeFilter" ${page==='daily'?'hidden':''} aria-label="Filter queue decision">${opts(['All decisions','Candidate','Review','Duplicate','Excluded','Below threshold','Older','Inactive','Outside filters','Tracked'])}</select>
 <select id="order" aria-label="Sort jobs">${opts(['Priority','Best match','Latest added','Last updated'],page==='tracker'?'Last updated':'Priority')}</select></div>
 <div id="applied-filter"></div><div class="split"><div id="queue"></div><article id="detail" class="card"></article></div>`;
 const batch=$('#batchZip');
 if(batch)batch.onclick=e=>{if(dirty){e.preventDefault();notify('Save edits and prepare again before downloading.',true)}};
 $('#search').oninput=()=>refreshList(job?.id).catch(e=>notify(e.message,true));
 $$('.filters select').forEach(el=>el.onchange=()=>refreshList(job?.id).catch(e=>notify(e.message,true)));
 await refreshList(pick);
}
function filtered(){
 const term=$('#search').value.trim().toLowerCase(),v=$('#visa').value,s=$('#statusFilter').value;
 const route=$('#routeFilter')?.value;
 const list=data.jobs.filter(j=>{
   if(route&&route!=='All decisions'&&j.queue!==route)return false;
   if(page==='daily'){
     if(!group&&!j.rank&&j.queue!=='Review'&&j.queue!=='Duplicate')return false;
     if(group==='queue'&&!j.rank||group==='prepared'&&!j.prepared||group==='review'&&j.queue!=='Review'||group==='duplicates'&&j.queue!=='Duplicate')return false;
   }
   if(page==='tracker'&&!j.applied&&j.status!=='Closed')return false;
   if(group==='strong'&&!strong(j)||group==='support'&&j.visa!=='Support mentioned'||group==='applied'&&!j.applied||data.states.includes(group)&&j.status!==group)return false;
   return (v==='All visa types'||j.visa===v)&&(s==='All stages'||j.status===s)&&[j.title,j.company,j.location,...j.matched,...j.gaps].join(' ').toLowerCase().includes(term);
 });
 const order=$('#order').value;
 if(order==='Best match')list.sort((a,b)=>(b.score??-1)-(a.score??-1));
 if(order==='Latest added')list.sort((a,b)=>b.id-a.id);
 if(order==='Last updated')list.sort((a,b)=>b.updated.localeCompare(a.updated)||b.id-a.id);
 return list;
}
function listCard(j,id){
 const c=['teal','blue','gold','lav','rose','mint'][j.id%6];
 return `<button class="card job ${id===j.id?'selected':''}" data-act="select" data-id="${j.id}">
 <div class="jobline"><div class="company ${c}">${esc(initials(j.company))}</div><div class="grow"><h3 title="${esc(j.title)}">${esc(j.title)}</h3><p class="ellipsis">${esc(j.company)} · ${esc(j.location||'Location pending')}</p></div><span class="score ${j.score<80?'low':''}">${j.score===null?'—':j.score+'%'}</span></div>
 <div class="between bottom"><div class="wrap">${pill(j.status,statusStyle[j.status])}${page==='tracker'?pill(visaShort[j.visa],visaStyle[j.visa]):pill(queueLabel(j)||visaShort[j.visa],j.queue?queueTone(j):visaStyle[j.visa])}</div><span class="tiny">${j.source==='Sample'?'Sample':esc(j.channel)}</span></div></button>`;
}
async function refreshList(pick){
 const list=filtered();
 const id=list.find(x=>x.id===pick)?.id||list[0]?.id;
 if(dirty && job?.id!==id && !confirmLeave())return;
 const q=$('#queue');
 const old=q.scrollTop;
 $('#applied-filter').innerHTML=group?`<div class="buttons" style="margin-bottom:12px">${btn('clear',esc(({queue:'Shortlist',prepared:'Prepared',review:'To review',duplicates:'Possible repeats',strong:'Strong matches',support:'Visa support',applied:'Applied'})[group]||group),'close','mini ghost')}<span class="tiny">${list.length} results</span></div>`:'';
 $('#detail').hidden=!list.length;
 $('.split').style.display=list.length?'grid':'block';
 if(!id){
   ++pending;job=null;dirty=false;
   q.innerHTML=`<div class="card empty"><span class="stat-icon mint">${ic('inbox',21)}</span><h2>${!data.jobs.length?'Add your first opportunity':page==='daily'?'No jobs in this queue view':page==='tracker'?'No applications in this view':'No matching jobs'}</h2>
   <p>${!data.jobs.length?'Paste a job description, import a saved LinkedIn alert or sync a public job board.':page==='tracker'?'Mark a role as Applied after submitting it to an employer.':page==='daily'?'Check Opportunities for exclusions and older jobs, or change the window in Sources.':'Change the search or clear your filters to see more roles.'}</p>
   <div class="buttons">${!data.jobs.length?btn('add','Add job','add','primary')+btn('nav-sources','Sources','sources'):btn('clear','Clear filters','refresh')+(page==='tracker'?btn('nav-jobs','Opportunities','work'):'')}</div></div>`;
   return;
 }
 q.innerHTML=list.map(j=>listCard(j,id)).join('');q.scrollTop=old;
 const chosen=$('.selected',q);
 if(chosen.offsetTop-q.offsetTop<old||chosen.offsetTop-q.offsetTop+chosen.offsetHeight>old+q.clientHeight)q.scrollTop=chosen.offsetTop-q.offsetTop;
 if(dirty&&job?.id===id)return;
 const seq=++pending;
 const result=await api('/jobs/'+id);
 if(seq!==pending)return;
 if(job?.id!==id)tab=0;
 job={...data.jobs.find(j=>j.id===id),...result};dirty=false;renderJob();
}
function overview(){
 const j=job;
 const conflict=j.conflict?'Sponsorship conflicts with your profile':({'Support mentioned':'Visa support mentioned','Blocked':'Sponsorship unavailable','Unclear':'Visa sponsorship unclear','Check eligibility':'Check work eligibility'})[j.visa];
 return `<div class="content">
 ${reasonPanel(j)}
 ${j.score===null?hint('Add the full description','Use Edit job to confirm the title, company and location. Paste at least 50 characters of the listing to get a match score.','gold'):''}
 ${hint(conflict,j.evidence,visaStyle[j.visa],'globe')}
 ${auditBlock(j)}
 <div><h3>Skills in common ${j.matched.length?' · '+j.matched.length:''}</h3>${j.matched.length?tagList(j.matched):'<p>No matching skills detected yet.</p>'}
 ${j.gaps.length?`<div style="margin-top:13px"><p class="tiny" style="margin-bottom:6px">Core terms absent from profile</p>${tagList(j.gaps,'gray')}</div>`:''}</div>
 ${j.optional?.length?`<div><h3>Optional skills</h3>${tagList(j.optional,'blue')}<p class="tiny">These terms do not reduce your score.</p></div>`:''}
 ${j.variant?`<div class="between wrap"><div class="grow"><p class="tiny">Résumé focus</p><b>${esc(j.variant.name)}</b></div>${btn('tab3','Interview prep','next','mini ghost')}</div>`:''}
 <div><div class="between" style="margin-bottom:6px"><h3 style="margin:0">Job description</h3>${btn('edit','Edit job','edit','subtle mini')}</div>
 <div class="reading">${esc(j.description||'No description yet.')}</div></div>
 ${scoreDetails(j)}
 <div class="between"><div class="tiny">${esc(j.source)} · Added ${stamp(j.created)}</div>${j.status==='Inbox'?btn('shortlist','Shortlist','star','mini ghost'):''}</div>
 </div>`;
}
function draftButton(q,i){
 const custom=job.questions.split(/\r?\n/).map(s=>s.trim()).includes(q);
 return custom&&data.ai&&data.profile.verified?btn('suggest-answer','Suggest answer','star','mini subtle','data-index="'+i+'"'):'';
}
function kit(){
 const j=job;
 const links=kind=>['pdf','docx'].map(ext=>`<a class="btn ghost mini" href="${base()}/jobs/${j.id}/document/${kind}.${ext}" download>${ic('export',14)}${ext==='docx'?'Word':'PDF'}</a>`).join('');
 const docs=data.profile.verified?`<div class="stack tools">
 <div class="between wrap"><b>Application files</b><a class="btn primary mini" href="${base()}/jobs/${j.id}/packet.zip" download>${ic('export',14)}Download all</a></div>
 <div class="between wrap"><b>Résumé</b><div class="buttons">${links('resume')}</div></div>
 <div class="between wrap"><b>Cover letter</b><div class="buttons">${links('letter')}</div></div></div>`:
 `<div>${hint('Review profile first','Add your email and confirm your profile to enable document downloads.','gold')}${btn('nav-profile','Go to profile','next','subtle')}</div>`;
 return `<div class="content">
 ${!j.applied&&j.status!=='Closed'?`<div class="rv-entry"><div><h3>${demo()?'Three-page practice':'Application review'}</h3><p>${demo()?'Try contact details, documents and questions.':j.assist?'Review the proposed fields and attachments page by page.':'Keep answers and documents handy while you apply manually.'}</p></div>${reviewButton(j)}</div>`:''}
 ${focusPanel(j)}
 ${docs}
 <p>The ZIP includes private screening notes and an interview guide. Upload only the requested documents. Save changes before downloading.</p>
 <div class="stack"><label>Cover letter ${j.custom?'· saved copy':'· draft'}<textarea id="letter" maxlength="8000" rows="9">${esc(j.letter)}</textarea></label><div class="buttons">
 ${btn('savekit','Save changes','check','primary mini')}${btn('reset-letter','Rebuild locally','refresh','ghost mini')}${data.ai?btn('ai','Draft with AI','star','ghost mini'):''}</div></div>
 <div><h3>Screening answers</h3><p>Check each question before copying. Blank answers need your input. Use Edit job to add employer questions.</p></div>
 <div class="stack">${Object.entries(j.answers).map(([q,v],i)=>`<div><div class="answer"><label>${esc(q)}<textarea rows="${v.length>75?4:1}" maxlength="4000" class="response" placeholder="Needs your review">${esc(v)}</textarea></label>${btn('copy','','copy','icon ghost',`title="Copy answer" aria-label="Copy answer ${i+1}" data-index="${i}"`)}</div>${draftButton(q,i)}${answerButtons(j,q,i)}</div>`).join('')}</div>
 <div class="buttons">${btn('savekit','Save changes','check','primary mini')}${btn('edit','Edit job','edit','mini ghost')}</div>

 </div>`;
}
function activity(){
 return `<div class="content"><label>Private notes<textarea id="notes" rows="5" maxlength="8000" placeholder="Recruiter, follow-up date or interview notes">${esc(job.notes)}</textarea></label>
 <div>${btn('savekit','Save notes','check','ghost mini')} ${btn('follow-role','Plan follow-up','clock','ghost mini')}</div>
 <div><h3>History</h3>${job.history.map(h=>`<div class="activity">${esc(h.action)}<span class="tiny">${stamp(h.stamp)}</span></div>`).join('')}</div></div>`;
}
function renderJob(){
 const j=job;
 const link=`<a class="btn ghost" href="${esc(j.url)}" target="_blank" rel="noopener noreferrer">${ic('open')}${j.channel==='LinkedIn'?'Open LinkedIn':'Open role'}</a>`;
 const next=tab===0?btn('tab1','Application kit','next','primary'):
 demo()?(tab===1?'':btn('tab1','Application kit','next','primary')):
 j.applied?btn('tab2','Activity','clock','ghost'):btn('applied','Mark applied','check','primary');
 $('#detail').innerHTML=`<div class="panehead"><div class="grow">
 ${pill(j.status,statusStyle[j.status])}
 <h2>${esc(j.title)}</h2><p>${esc(j.company)}<span class="dot"> · </span>${esc(j.location||'Confirm location')}</p></div>
 <div class="ring" style="--angle:${(j.score||0)*3.6}deg"><div><b>${j.score===null?'—':j.score+'%'}</b><small>match</small></div></div></div>
 <div class="tabs">${['Overview','Application kit','Activity','Interview'].map((t,i)=>btn('tab'+i,t,'',i===tab?'on':'')).join('')}</div>
 <div class="footer"><select class="status" id="stage" aria-label="Application stage">${opts(data.states,j.status)}</select><div class="buttons">${demo()?'':link}${next}</div></div>
 ${[overview,kit,activity,studyTab][tab]()}`;
 $('#stage').onchange=e=>{const v=e.target.value;e.target.value=job.status;changeStage(v).catch(err=>notify(err.message,true))};
 $$('#detail textarea').forEach(el=>el.oninput=()=>dirty=true);
 $$('#detail a[download]').forEach(a=>a.onclick=e=>{if(dirty){e.preventDefault();notify('Save changes before downloading.',true)}});
}
const input=(key,label,value='',extra='')=>`<label>${esc(label)}<input name="${key}" value="${esc(value)}" ${extra}></label>`;
const area=(key,label,value,rows,extra='')=>`<label>${esc(label)}<textarea name="${key}" rows="${rows}" ${extra}>${esc(value)}</textarea></label>`;
const check=(key,label,value=false,extra='')=>`<label class="check"><input type="checkbox" name="${key}" ${value?'checked':''} ${extra}>${esc(label)}</label>`;
const submit=t=>`<button type="submit" class="primary">${t}</button>`;
function profilePage(){
 const p=data.profile;
 const field=(k,label,extra)=>input(k,label,p[k],extra);
 const level=(key,title)=>`<label>${title} level<select name="${key}">${opts(['Unconfirmed','None','A1','A2','B1','B2','C1','C2'],p[key])}</select></label>`;
 $('#workspace').innerHTML=`<form class="stack center" id="profileForm">
 <section class="card pad stack"><h2>Contact & location</h2><div class="grid">${field('name','Full name')}${field('email','Email','type="email"')}${field('phone','Phone with country code')}${field('linkedin','LinkedIn profile')}${field('location','Current location')}${field('target','Target country','required')}</div>${field('headline','Professional headline')}</section>
 <section class="card pad stack"><h2>Application preferences</h2>
 <div class="grid">${field('years','Total years of experience')}${field('notice','Notice period')}${field('salary','Gross salary expectation (include currency)')}
 <label>Work authorisation in target country<select name="authorised">${opts(['Unconfirmed','Yes','No'],p.authorised)}</select></label></div>
 <div class="grid">${level('german','German')}${level('english','English')}</div>
 ${field('minimum_eur','Optional minimum annual gross salary in EUR','type="number" min="1" max="10000000"')}
 <p class="tiny">For ranking only. Your screening answers use the separate salary expectation field.</p>
 ${check('sponsor','I need employer visa sponsorship.',p.sponsor)}${check('relocate','I am open to relocating.',p.relocate)}
 <p class="sm">Leave uncertain answers blank. Sponsorship and current work authorisation are separate questions.</p></section>
 <section class="card pad stack"><h2>Résumé content</h2>${area('skills','Skills, separated by commas',p.skills.join(', '),4)}
 ${area('summary','Professional summary',p.summary,5)}
 <details class="exercise"><summary>Custom summaries for the five résumé variants</summary><p>Leave a field blank to use your main summary. These statements appear on your résumé. Check each one before confirming the profile.</p>
 ${Object.keys(data.suggested_summaries||{}).length?btn('load-summaries','Fill empty summaries from this release','add','mini ghost'):''}
 <div class="stack" style="margin-top:15px">${(data.tracks||[]).map(t=>area('resume_'+t.id,t.name,p.summaries?.[t.id]||'',4,'maxlength="1200"')).join('')}</div></details>
 <div>${area('experience','Employment history',p.experience,14)}<p class="tiny">One heading per role, followed by one bullet per line. Leave a blank line between roles. Keep jobs in reverse chronological order.</p></div>
 ${area('education','Education and certifications',p.education,4)}
 ${check('verified','I have checked these facts and contact details. Enable document exports and assisted fill.',p.verified)}
 <p class="sm">Changes update scores and generated drafts. Review previously saved letters and edited answers separately.</p>
 <div>${submit('Save profile')}</div></section></form>`;
 const form=$('#profileForm');
 form.oninput=e=>{dirty=true;if(e.target.name!=='verified')form.elements.verified.checked=false};
 form.onsubmit=async e=>{
   e.preventDefault();
   const payload=Object.fromEntries(new FormData(form));payload.minimum_eur=payload.minimum_eur?Number(payload.minimum_eur):null;payload.skills=payload.skills.split(',').map(x=>x.trim()).filter(Boolean);
   payload.summaries={};
   for(const t of data.tracks||[]){
     if(payload['resume_'+t.id]?.trim())payload.summaries[t.id]=payload['resume_'+t.id];
     delete payload['resume_'+t.id];
   }
   for(const key of ['verified','sponsor','relocate'])payload[key]=form.elements[key].checked;
   try{await api('/profile','PUT',payload);dirty=false;page='jobs';group='';await load();window.scrollTo(0,0);notify('Profile saved locally.')}catch(e){notify(e.message,true)}
 };
}
function feedRow(f={}){
 return `<div class="feed"><label>Board<select name="kind">${opts(['Greenhouse','Lever','Lever EU','Ashby','SmartRecruiters'],f.kind)}</select></label>${input('company','Employer',f.company,'required')}${input('token','Board token',f.token,'required pattern="[a-zA-Z0-9_\\-]+"')}${btn('remove','','close','icon ghost','aria-label="Remove board"')}</div>`;
}
function sourcePage(){
 const c=data.sources;
 if(demo()){
   $('#workspace').innerHTML=`<div class="card pad stack"><h2>Demo sources</h2><p>Try the example CSV and .eml files from the project folder here. Use your personal workspace to configure public boards and Gmail.</p><div class="buttons">${btn('import','Import','upload')}${btn('switch','Use my profile','next','primary')}</div></div>`;return
 }
 $('#workspace').innerHTML=`<div class="stack center">
 ${data.last?hint('Last sync · '+stamp(data.last.stamp),reportText(data.last),data.last.errors.length?'gold':'mint','refresh'):''}
 <form class="stack" id="sourceForm"><section class="card pad stack"><h2>Public employer boards</h2>
 <p>Use the company slug in a board URL. For job-boards.eu.greenhouse.io/parloa/jobs/… enter <b>parloa</b>. Ashby and SmartRecruiters use the employer slug. Sync refreshes untouched listings and keeps your edits.</p>
 <div id="feeds" class="stack">${c.feeds.map(feedRow).join('')}</div><div>${btn('feed','Add board','add')}</div>
 ${area('titles','Title keywords',c.titles,2)}${area('locations','Location keywords',c.locations,2)}
 <p class="tiny">Filters apply only to employer feeds. Use commas for alternatives and leave a field blank to match all.</p></section>
 <section class="card pad stack"><h2>Daily shortlist</h2>
 <div class="grid"><label>Publication window<select name="age_hours">${[24,48,72,168,0].map(n=>`<option value="${n}" ${c.age_hours===n?'selected':''}>${n?n+' hours':'All dates'}</option>`).join('')}</select></label>
 ${input('daily_limit','Packets per run',c.daily_limit,'type="number" min="1" max="10" required')}
 ${input('minimum_score','Minimum match (%)',c.minimum_score,'type="number" min="50" max="100" required')}</div>
 ${check('first_seen','Use the date first seen when the employer gives no publication date.',c.first_seen)}
 ${check('gh_questions','Read public Greenhouse questions for shortlisted roles during daily sync.',c.gh_questions)}
 <p class="tiny">Incomplete profiles can still see matches. Confirm your profile to prepare files. The scheduler never submits an application.</p></section>
 <section class="card pad stack"><h2>LinkedIn alerts</h2><p>Import a downloaded .eml file or enable read-only Gmail access with the optional setup script. JobPilot reads up to 50 alerts from the last 10 days. Paste the full description before evaluating each role.</p>
 ${check('gmail','Include Gmail alerts when syncing',c.gmail)}<div>${btn('import','Import email or CSV','upload')}</div></section>
 <section class="card pad stack"><h2>Workflow settings</h2>
 ${check('use_preferences','Prioritise enterprise AI, Java, streaming, finance, relocation and English-friendly roles.',c.use_preferences)}
 <p class="tiny">Preferences reorder each group. Your minimum match and eligibility checks still apply.</p>
 ${check('inbox','Import CSV and .eml files from private/inbox each run.',c.inbox)}
 ${check('download_csv','Also import JobPilot*.csv from the Downloads folder in my home directory.',c.download_csv)}
 ${check('reply_sync','Include read-only application email checks on each run, including scheduled runs.',c.reply_sync)}
 <p class="tiny">Requires Setup-Gmail.cmd. This separate check stores sender and subject plus an ID hash for up to 40 inbox matches over 10 days. Check dates and suggested roles yourself.</p>
 ${check('reminders','Plan one local reminder for each recorded application.',c.reminders)}
 ${input('follow_days','Calendar days after applying',c.follow_days,'type="number" required min="1" max="60"')}
 ${check('export_brief','Refresh the private daily brief, planned dates and draft ZIP in private/daily.',c.export_brief)}
 <p class="tiny">This folder contains personal data. Each run replaces the generated snapshots. Earlier downloads stay where you saved them.</p></section>
 <div>${submit('Save sources')}</div></form>
 <section class="card pad stack"><h3>Daily automation & AI drafts</h3><p>Run Enable-Daily.cmd for 9 AM local time, or select another time with Schedule-Daily.ps1. The scheduled task uses the saved workflow settings. Today shows the latest results. See the README for setup and removal.</p><p>${data.ai?'AI drafts, public company research and interview questions are available on request.':'Local practice is active. For live company research and AI questions configure OPENAI_API_KEY and JOBPILOT_MODEL. See the README for supported features.'}</p></section></div>`;
 const form=$('#sourceForm');form.oninput=()=>dirty=true;
 form.onsubmit=async e=>{
  e.preventDefault();
  const feeds=$$('.feed').map(el=>Object.fromEntries($$('input,select',el).map(v=>[v.name,v.value])));
  try{await api('/sources','PUT',{feeds,titles:form.elements.titles.value,locations:form.elements.locations.value,gmail:form.elements.gmail.checked,
   use_preferences:form.elements.use_preferences.checked,download_csv:form.elements.download_csv.checked,
   reply_sync:form.elements.reply_sync.checked,inbox:form.elements.inbox.checked,export_brief:form.elements.export_brief.checked,
   reminders:form.elements.reminders.checked,follow_days:Number(form.elements.follow_days.value),
   daily_limit:Number(form.elements.daily_limit.value),minimum_score:Number(form.elements.minimum_score.value),
   age_hours:Number(form.elements.age_hours.value),first_seen:form.elements.first_seen.checked,gh_questions:form.elements.gh_questions.checked});dirty=false;await load();notify('Saved. Choose Sync saved sources to fetch jobs.')}catch(e){notify(e.message,true)}
 };
}
function dialog(title,html,action,handler){
 modal.innerHTML=`<div class="between head"><h2>${esc(title)}</h2>${btn('cancel','','close','icon','aria-label="Close"')}</div>
 <form class="stack">${html}<div role="alert" class="error-text"></div><div class="end">${btn('cancel','Cancel')}${submit(action)}</div></form>`;
 const form=$('form',modal);
 form.onsubmit=async e=>{
  e.preventDefault();const b=$('[type="submit"]',form);b.disabled=true;
  const previous=b.textContent; b.textContent='Working…';
  const block=e=>e.preventDefault();
  modal.addEventListener('cancel',block);
  const cancels=$$('[data-act="cancel"]',modal);cancels.forEach(x=>x.disabled=true);
  try{await handler(Object.fromEntries(new FormData(form)),form);modal.close()}catch(err){notify(err.message,true)}
  finally{modal.removeEventListener('cancel',block);cancels.forEach(x=>x.disabled=false);b.disabled=false;b.textContent=previous}
 };
 modal.showModal();
}
function jobForm(edit){
 const j=edit?job:{};
 dialog(edit?'Edit job':'Add opportunity',`
 ${input('url','Job link',j.url,'type="url" required placeholder="https://www.linkedin.com/jobs/view/…" '+(edit?'readonly':''))}
 <div class="grid">${input('title','Job title',j.title,'required maxlength="180"')}${input('company','Company',j.company,'required maxlength="140"')}</div>
 ${input('location','Location',j.location)}
 ${input('published','Publication date if known (ISO date or timestamp)',j.published,'placeholder="YYYY-MM-DD"')}
 ${area('description','Job description',j.description,7,'placeholder="Paste the full job text here. JobPilot does not visit the link." maxlength="40000"')}
 ${area('questions','Additional screening questions, one per line',j.questions,3,'maxlength="4000"')}
 <p class="tiny">Add public job links only. Remove invitation tokens and any sensitive URL parameters first.</p>`,edit?'Save job':'Add job',async v=>{
  const result=await api('/jobs'+(edit?'/'+j.id:''),edit?'PUT':'POST',v);
  group='';page='jobs';await load(result.id);
  notify(result.duplicate?'Already saved. Opened the existing job.':edit?'Listing updated. Check previously saved drafts.':'Opportunity added.');
 });
}
function importForm(){
 dialog('Import jobs',`<p>Use a LinkedIn job alert saved as .eml, or a UTF-8 CSV with columns <b>url, title, company</b> and optional location, description, questions and published. See the examples folder.</p><label>File (up to 3 MB)<input name="upload" type="file" accept=".csv,.eml" required></label>
 <p class="tiny">Only direct job links are extracted from email. A CSV can complete a matching, untouched LinkedIn alert. Other existing URLs are skipped. The original file stays on this computer.</p>`,'Import',async v=>{
  const r=await api('/import?filename='+encodeURIComponent(v.upload.name),'POST',v.upload);
  page='jobs';group='';await load();notify(`${r.added} added · ${r.enriched||0} completed · ${r.duplicates} duplicates`);
 });
}
async function changeStage(status){
 if(!confirmLeave())return;
 const confirmed=['Applied','Interview','Offer'].includes(status);
 if(confirmed&&!confirm(demo()?'Update this sample application in Demo?':'Confirm that you already submitted this application outside JobPilot. This only updates your records.'))return;
 await api('/jobs/'+job.id+'/status','POST',{status,confirmed});dirty=false;
 await load(job.id,true);notify('Stage updated · '+status);
}
async function saveKit(reset=false){
 const rows=$$('.response'),changes={};
 if(tab===1)Object.keys(job.answers).forEach((q,i)=>{if(rows[i].value!==job.answers[q])changes[q]=rows[i].value});
 const payload={letter:reset?'':(tab===1?$('#letter').value:job.letter),answers:changes,notes:tab===2?$('#notes').value:job.notes};
 if(payload.letter===job.letter&&!job.custom)payload.letter='';
 job=await api('/jobs/'+job.id+'/kit','POST',payload);dirty=false;
 await load(job.id,true);notify('Saved locally.');
}
async function act(b){
 const a=b.dataset.act;
 if(a==='cancel')return modal.close();
 if(a.startsWith('plan-'))return planAction(b);
 if(a.startsWith('follow-'))return followAction(b);
 if(await careerAction(b))return;
 if(a==='copy'){
   const field=$$('.response')[Number(b.dataset.index)];
   if(!field.value.trim())return notify('Enter an answer first.',true);
   try{await navigator.clipboard.writeText(field.value);notify('Answer copied.')}catch{field.select();notify('Press Ctrl+C to copy the selected answer.')}
   return;
 }
 if(a==='savekit')return saveKit();
 if(a==='reset-letter'){if(confirm('Replace the current letter with a fresh local draft?'))await saveKit(true);return}
 if(a==='suggest-answer'){
   const i=Number(b.dataset.index), field=$$('.response')[i], question=Object.keys(job.answers)[i];
   if(!confirm('Send this question, job title, employer, profile summary and work history to the OpenAI API? Check the question for sensitive information. API charges may apply.'))return;
   const r=await api('/jobs/'+job.id+'/answer','POST',{confirmed:true,question});
   if(!field.isConnected)return;
   if(!r.answer)return notify('No supporting profile excerpt found. Please answer manually.',true);
   dialog('Check suggested answer',hint('Profile excerpt',r.evidence,'mint','shield')+area('proposal',question,r.answer,6,'required maxlength="4000"')+'<p>Verify all claims. This changes the draft only.</p>','Use draft',async v=>{field.value=v.proposal;field.rows=5;dirty=true});
   return;
 }
 if(a==='ai'){
   if(!confirm('Send role, employer, job description, profile summary, skills, work history, relocation and sponsorship preferences to the OpenAI API to replace this draft? API charges may apply. Review the result before saving.'))return;
   const id=job.id, target=$('#letter');
   const r=await api('/jobs/'+id+'/ai','POST',{confirmed:true});
   if(target.isConnected&&job.id===id){target.value=r.letter;dirty=true;notify('Review the draft and save changes.')}
   return;
 }
 if(a==='remove'){b.closest('.feed').remove();dirty=true;return}
 if(a==='feed'){$('#feeds').insertAdjacentHTML('beforeend',feedRow());dirty=true;return}
 if(a==='shortlist'||a==='applied')return changeStage(a==='applied'?'Applied':'Shortlisted');
 if(['daily','prepare','sync'].includes(a)&&dirty)return notify('Save your changes before continuing.',true);
 if(!confirmLeave())return;
 if(a==='prepare'||a==='daily'){
   const current=mode, initial=b.innerHTML;
   b.textContent=a==='daily'?'Syncing…':'Preparing…';
   try{
     const r=await api('/'+a,'POST',{});
     if(current===mode&&page==='daily'&&!dirty){group='';await load()}
     notify(`${r.prepared} packets ready · ${r.review} to review${r.verification_needed?' · Confirm profile to export':''}${r.errors.length?' · Check the run report':''}`,!!r.errors.length);
   }finally{b.innerHTML=initial}
   return;
 }
 if(a==='distinct'||a==='recheck'){
   await api('/jobs/'+job.id+'/distinct','PUT',{distinct:a==='distinct'});group='';page='jobs';return load(job.id)
 }
 if(a==='compare'){page='jobs';group='';return load(job.duplicate_of)}
 if(a==='add'||a==='edit')return jobForm(a==='edit');
 if(a==='import')return importForm();
 dirty=false;
 if(a==='switch'){
   todaysPlan=null;planView='Plan';cohort='0';reminders=[];reminderView='Open';libraryData=null;libraryView='records';librarySearch='';mode=demo()?'live':'demo';localStorage.setItem('jp-mode',mode);
   group='';page='today';job=null;window.scrollTo(0,0);return load();
 }
 if(a.startsWith('nav-')){
   if(a==='nav-today'){planView='Plan';cohort='0'}
   group='';page=a.slice(4);window.scrollTo(0,0);return load();
 }
 if(a==='select'){
   tab=0;await refreshList(Number(b.dataset.id));
   if(matchMedia('(max-width:740px)').matches)$('#detail').scrollIntoView({behavior:'smooth',block:'start'});
   return;
 }
 if(a==='filter'||a==='clear'){
   group=group===b.dataset.group?'':b.dataset.group||'';return load();
 }
 if(a.startsWith('tab')){tab=Number(a.slice(3));renderJob();return}
 if(a==='sync'){
   b.textContent='Syncing…';let r; try{r=await api('/sync','POST',{})}finally{b.textContent='Sync saved sources'}
   if(!demo()&&page==='sources'&&!dirty)await load();
   notify(reportText(r),!!r.errors.length);return
 }
}
document.addEventListener('click',async e=>{
 const review=e.target.closest('[data-rv="open"]');
 if(review){await openReview().catch(err=>notify(err.message,true));return}
 const b=e.target.closest('[data-act]');if(!b||b.disabled)return;
 b.disabled=true;
 try{await act(b)}catch(err){notify(err.message,true)}
 finally{b.disabled=false}
});
load().catch(e=>notify(e.message,true));

