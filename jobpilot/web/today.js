'use strict';
let todaysPlan=null, planView='Plan', cohort='0';
function jump(id,label,section=0,cls='ghost mini'){
 return btn('plan-job',esc(label),'',cls,`data-id="${Number(id)}" data-section="${Number(section)}"`);
}
const rate=n=>n==null?'—':n+'%';
function auditBlock(j){
 const a=j.audit,m=j.mobility;
 if(!a||!m)return '';
 return `<section class="insight stack">
 <div class="between wrap"><h3>Résumé evidence</h3>${pill(rate(a.coverage)+' coverage','mint')}</div>
 <p>${a.covered} of ${a.total} recognised core terms appear in the selected résumé. ${a.backed} appear in work examples. Optional terms do not affect coverage.</p>
 ${a.missing.length?hint('Check these requirements',a.missing.join(' · '),'gold'):''}
 ${a.needs_example.length?hint('Find a project example',a.needs_example.join(' · '),'gray'):''}
 ${a.items.length?`<details><summary>Compare requirements with résumé</summary>${a.items.map(r=>`<div class="audit-row"><div class="between wrap"><b>${esc(r.term)}</b>${pill(r.tier+' · '+r.level,r.level==='Example'?'mint':'gray')}</div>${r.example?`<p>${esc(r.example)}</p><small>${esc(r.source)}</small>`:''}</div>`).join('')}</details>`:''}
 <h3>Visa evidence · ${m.strength}/3 · ${esc(m.level)}</h3>
 <p>${esc(m.action)}</p>
 ${Object.values(m.signals).map(s=>`<div class="quote">${esc(s)}</div>`).join('')}
 <p><b>Relocation · ${esc(m.relocation)}</b> ${esc(m.relocation_quote)}</p>
 <small>0 means no usable support, 1 company only, 2 conditional and 3 explicit in this listing. Verify eligibility with the employer.</small>
 ${j.preference?.check?hint('Check specialist experience',j.preference.check,'gold'):''}
 ${j.mobility_question?`<details><summary>Question for the recruiter</summary><p class="recruiter">${esc(j.mobility_question)}</p>${btn('plan-copy','Copy question','copy','ghost mini')}</details>`:''}
 </section>`;
}
function planRole(r){
 const m=r.visa;
 return `<article class="card plan-role">
 <div class="between wrap">${pill(r.rank?'#'+r.rank+' · '+(r.prepared?'Drafts ready':'Shortlist'):'Check first',r.rank?'mint':'gold')}<b>${rate(r.score)} match</b></div>
 <h3>${esc(r.title)}</h3><p>${esc(r.company)} · ${esc(r.location)}</p>${tagList(r.why,'gray')}
 <div class="plan-rule"><b>Visa ${m.strength}/3 · ${esc(m.level)}</b> &nbsp; <span>Relocation · ${esc(m.relocation)}</span>
 <p>${esc(m.evidence)}</p></div>
 <p><b>${esc(r.focus)}</b> · ${rate(r.coverage)} coverage · ${r.backed}/${r.total} with examples</p>
 ${r.gap.length?`<p>Check evidence for ${esc(r.gap.join(', '))}.</p>`:''}
 ${r.unanswered?`<p>${r.unanswered} ${r.unanswered===1?'employer question needs':'employer questions need'} your answer.</p>`:''}
 ${!r.rank?hint('Review first',r.reason,'gold'):''}
 <details><summary>Interview exercise</summary><p>${esc(r.prompt)}</p>${r.example?`<div class="quote">${esc(r.example)}</div>`:''}</details>
 <div class="buttons">${jump(r.id,'Inspect fit')}${jump(r.id,'Application kit',1,r.rank?'primary mini':'ghost mini')}${jump(r.id,'Interview',3)}</div></article>`;
}
function planMain(p){
 const j=id=>data.jobs.find(x=>x.id===id);
 const last=p.last;
 return `<div class="plan-columns"><div class="stack">
 <div class="between wrap"><h2>Priority roles</h2>${p.priorities.some(r=>r.prepared)?`<a class="btn ghost mini" href="${base()}/daily.zip" download>${ic('export',15)}Download batch</a>`:''}</div>
 ${p.priorities.map(planRole).join('')||hint('No roles clear the filters yet','Check sources and the Daily queue for exclusions and applications that need review.','gray')}
 ${p.review.length?`<h2>Verify before applying</h2>${p.review.map(planRole).join('')}`:''}
 </div><div class="stack">
 <h2>Next actions</h2><section class="card plan-role">
 <div class="between wrap"><b>${p.due} due now · ${p.pending} to review</b>${btn('nav-followups','Open inbox','inbox','mini ghost')}</div>
 ${p.actions.map(a=>`<div class="audit-row">${pill(a.due||'Check date',a.due&&a.due<=p.date?'gold':'gray')} <b>${esc(a.kind)}</b><p>${esc(a.subject)}</p>${a.job&&j(a.job)?jump(a.job,'Open role'):''}</div>`).join('')||'<p>No pending actions.</p>'}
 <small>Showing ${p.actions.length} of ${p.count}. Check dates against the original messages.</small>
 <div class="buttons"><a class="btn ghost mini" href="${base()}/reminders.ics" download>Planned dates · ICS</a></div></section>
 ${p.interviews.length?`<section class="card plan-role"><h3>Prepare for interviews</h3>${p.interviews.map(id=>j(id)?jump(id,j(id).company+' · '+j(id).title,3):'').join('')}</section>`:''}
 <section class="card plan-role"><h3>Last workflow</h3>
 ${last.stamp?`<p>${stamp(last.stamp)} · ${last.duration} s</p>${last.steps.map(s=>`<div class="between wrap">${esc(s.name)}${pill(s.status,s.status==='Done'?'mint':'gold')}</div>`).join('')}
 <p>${last.incoming.files} input files · ${last.incoming.enriched} alerts completed · ${last.questions} questions · ${last.reminders} new reminders</p>
 ${last.sync?`<p>${last.sync.added} new from sources · ${last.incoming.added} new from files · ${last.sync.skipped} skipped</p>`:''}
 ${last.mail?`<p>${last.mail.added} new messages · ${last.mail.duplicates} already saved</p>`:''}
 ${last.exported?`<small>Local snapshots in private/${demo()?'practice':'daily'}</small>`:''}`:'<p>Run the workflow to prepare your shortlist and save a daily brief.</p>'}
 <div class="buttons">${btn('nav-sources','Sources & settings','sources','ghost mini')}<a class="btn ghost mini" href="${base()}/brief.html" download>Save brief</a></div></section>
 ${data.ai&&p.verified&&p.priorities.length?`<section class="card plan-role"><h3>Optional AI preparation</h3><p>Review up to three roles together. API charges may apply.</p>${btn('plan-ai','Review AI requests','star','ghost mini')}</section>`:''}
 </div></div>`;
}
function planEmployers(p){
 return `<div class="stack"><p>Grouped by saved employer. Counts reflect the listings in your current search window. Always verify support for the individual role.</p>
 <div class="employer-grid">${p.employers.map(g=>{
  const stats=p.stats.employers[g.key];
  return `<section class="card plan-role"><h3>${esc(g.name)}</h3><p>${esc(g.locations.join(' · '))}</p>
  <div class="buttons">${pill(g.roles.length+' roles','gray')}${pill(g.supported+' explicit visa','mint')}${pill(g.relocation+' relocation','blue')}</div>
  ${tagList(g.skills.map(([s,n])=>s+' × '+n),'gray')}
  ${g.process.map(x=>`<div class="quote">${esc(x.text)} ${jump(x.id,'Source #'+x.id)}</div>`).join('')}
  ${stats?`<p>${stats.applied} applied · ${stats.interviews} interviewed · ${stats.offers} offers</p>`:''}
  ${g.roles.length?`<details><summary>Compare openings</summary>${g.roles.map(id=>{const j=data.jobs.find(x=>x.id===id);return j?`<div class="audit-row">${jump(id,j.title)}<p>${esc(j.location)} · ${esc(j.visa)} · ${esc(j.queue)}</p></div>`:''}).join('')}</details>`:''}
  </section>`;
 }).join('')||'<p>Sync sources or add jobs to compare employers.</p>'}</div></div>`;
}
function planResults(p){
 const s=p.stats;
 const counts=[['Applications',s.applied,s.applied?100:0],['Reached interview',s.interviews,s.interview_rate],['Reached offer',s.offers,s.offer_rate]];
 return `<div class="plan-columns"><section class="card plan-role"><h2>Application outcomes</h2>
 <div class="buttons">${['0','30','90'].map(d=>btn('plan-days',d==='0'?'All time':d+' days','',cohort===d?'mini primary':'mini ghost',`data-days="${d}"`)).join('')}</div>
 ${counts.map(([label,n,pct])=>`<div><div class="between"><b>${label}</b><span>${n} · ${rate(pct)}</span></div><div class="plan-bar"><span style="width:${Number(pct)||0}%"></span></div></div>`).join('')}
 <p>${s.closed} now closed · Median time to interview ${s.median_days==null?'unavailable':s.median_days+' days'}</p>
 <p>Each rate uses distinct applications first recorded in the period. Later stages count once, including roles subsequently closed. An offer alone does not imply an interview was logged.</p>
 <h3>By application channel</h3>${s.channels.map(r=>`<div class="audit-row"><b>${esc(r.name)}</b><p>${r.applied} applications · ${rate(r.interview_rate)} reached interview · ${rate(r.offer_rate)} reached offer</p></div>`).join('')||'<p>No recorded applications yet.</p>'}</section>
 <section class="card plan-role"><h2>Recent runs</h2>${p.runs.map(r=>`<div class="audit-row"><b>${stamp(r.stamp)}</b><p>${r.new} new roles · ${r.prepared} prepared · ${r.replies} emails · ${r.errors} issues</p></div>`).join('')||'<p>Run the workflow to start recording results.</p>'}</section></div>`;
}
function drawPlan(){
 const p=todaysPlan;
 $('#workspace').innerHTML=`<div class="stack"><section class="plan-heading"><div><small>${esc(p.date)} · ${demo()?'PRACTICE':'MY WORKSPACE'}</small>
 <h2>${p.priorities.length} shortlisted <span>·</span> ${p.due} due now</h2>
 <p>${p.screened} saved roles · ${p.decisions.Review||0} need review · ${p.decisions.Duplicate||0} possible repeats</p></div>
 ${btn('plan-run',demo()?'Run demo workflow':'Run full workflow','refresh','primary')}</section>
 ${!p.screened&&!demo()?`<div class="buttons">${btn('nav-jobs','Add or import jobs','add','ghost')}${btn('nav-sources','Choose job sources','sources','ghost')}</div>`:''}
 ${p.last.errors?.length?hint('Some steps need attention',p.last.errors.join(' '),'gold'):''}
 <div class="buttons">${['Plan','Employers','Results'].map(k=>btn('plan-tab',k,'',planView===k?'primary':'ghost',`data-view="${k}"`)).join('')}</div>
 ${planView==='Plan'?planMain(p):planView==='Employers'?planEmployers(p):planResults(p)}</div>`;
}
async function planPage(seq){
 $('#workspace').innerHTML='<p>Building your plan…</p>';
 const p=await api('/today?days='+cohort);
 if(seq!==pending||page!=='today')return;
 todaysPlan=p;drawPlan();
}
async function planAction(b){
 const action=b.dataset.act.slice(5);
 if(action==='copy'){
   const el=b.closest('details').querySelector('.recruiter');
   try{await navigator.clipboard.writeText(el.textContent);b.textContent='Copied'}
   catch{const range=document.createRange();range.selectNodeContents(el);const s=window.getSelection();s.removeAllRanges();s.addRange(range);notify('Use Ctrl+C to copy the selected question.')}
   return;
 }
 if(action==='job'){
   const id=Number(b.dataset.id);page='jobs';group='';await load(id);
   if(page==='jobs'&&job?.id===id){tab=Number(b.dataset.section);renderJob();if(matchMedia('(max-width:740px)').matches)$('#detail').scrollIntoView()}
   return;
 }
 if(action==='tab'){planView=b.dataset.view;drawPlan();return}
 if(action==='days'){cohort=b.dataset.days;return load()}
 if(action==='ai')return planAI();
 if(action==='run'){
   const workspace=mode;
   b.textContent='Working…';
   try{
     const r=await api('/workflow','POST',{});
     if(mode===workspace&&page==='today'){planView='Plan';await load();notify(`${r.prepared} draft packets ready · ${r.errors.length} issues`,!!r.errors.length)}
   }finally{if(b.isConnected)b.textContent=demo()?'Run demo workflow':'Run full workflow'}
 }
}
// One opt-in review for a bounded set. The daily task never enters this branch.
async function planAI(){
 if(demo()||!data.ai||!data.profile.verified)return;
 const session=mode,seq=pending;
 const list=await Promise.all(todaysPlan.priorities.slice(0,3).map(j=>api('/jobs/'+j.id)));
 if(mode!==session||page!=='today'||seq!==pending)return;
 dialog('Review AI requests',`<p>Select individual requests. Public research sends the employer name to OpenAI and uses web search. Interview practice shares the selected job information and profile excerpts below with OpenAI. API charges may apply.</p>
 ${list.map((j,i)=>`<div class="stack insight"><b>${esc(j.title)} · ${esc(j.company)}</b>
 ${j.company_info.web.stamp?'<small>Company research already saved</small>':check('research'+i,'Research employer')}
 ${j.interview.cards?'<small>Practice already saved</small>':check('interview'+i,'Generate four interview questions')}
 <details><summary>Review interview input</summary><p>${esc(j.variant.name)}</p><p>${esc(j.description.slice(0,8500))}</p>
 ${tagList(j.gap_plan.slice(0,8).map(g=>g.skill))}${j.variant.highlights.map(h=>`<p>${esc(h.text)}</p>`).join('')}</details></div>`).join('')}
 ${check('confirmed','I checked the selected inputs and approve sending them for this run.',false,'required')}
 <p class="tiny" id="ai-progress"></p>`,'Run selected requests',async v=>{
   const tasks=list.flatMap((j,i)=>['research','interview'].filter(k=>v[k+i]).map(k=>[j,k]));
   if(!tasks.length)throw Error('Select at least one request or close this window.');
   const failed=[];let n=0;
   for(const [j,k] of tasks){
     $('#ai-progress').textContent=`Working on ${++n} of ${tasks.length} · ${j.company}`;
     try{await api('/jobs/'+j.id+'/study/'+k,'POST',{title:j.title,company:j.company,version:j.context_version,confirmed:true})}
     catch{failed.push(j.company+' '+k)}
   }
   if(n>failed.length){
     try{await api('/prepare','POST',{})}catch{failed.push('Packet refresh')}
   }
   await load();
   notify(failed.length?'Check individually · '+failed.join(', '):'Saved. Open Interview to review results.',!!failed.length);
 });
}
