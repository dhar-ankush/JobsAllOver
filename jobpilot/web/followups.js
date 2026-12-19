'use strict';
let reminders=[],reminderView='Open';
function dateKey(d=new Date()){
 return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
}
function followJob(id){return data.jobs.find(j=>j.id===id)}
function followLabel(j){return j.company+' · '+j.title+' · '+j.location+' · #'+j.id}
function followOptions(id){
 return '<option value="">Choose a job</option>'+data.jobs.map(j=>`<option value="${j.id}" ${j.id===id?'selected':''}>${esc(followLabel(j))}</option>`).join('');
}
function followButton(action,label,id,cls='ghost mini'){
 return btn('follow-'+action,label,'',cls,`data-id="${id}"`);
}
function followCard(r,today){
 const j=followJob(r.job),guess=followJob(r.suggestion);
 const late=r.due&&r.due<today&&['Review','Planned'].includes(r.state);
 return `<article class="card follow-card">
 <div class="between wrap"><div class="buttons">${pill(r.kind,'lav')}${pill(r.state,r.state==='Review'?'gold':'gray')}</div>
 ${pill((late?'Overdue · ':r.due===today?'Today · ':'')+(r.due||'Check date'),late?'rose':'blue')}</div>
 <h3>${esc(r.subject)}</h3><p>${esc(r.source)}${r.sender?' · '+esc(r.sender):''}</p>
 <p>${j?esc(followLabel(j))+' · '+esc(j.status):guess?'Suggested job · '+esc(followLabel(guess)):'No job linked'}</p>
 <div class="buttons">${followButton('edit',r.state==='Review'?'Review item':'Edit',r.id,'primary mini')}
 ${j?followButton('open','Open job',r.id)+followButton('draft','Draft follow-up',r.id):''}
 ${r.state==='Planned'?followButton('done','Mark done',r.id):''}
 ${followButton('delete','Delete',r.id,'subtle mini')}</div></article>`;
}
function drawReminders(){
 const today=dateKey();
 const open=reminders.filter(r=>['Review','Planned'].includes(r.state));
 const groups={Open:open,Review:open.filter(r=>r.state==='Review'),
 'Due now':open.filter(r=>r.due&&r.due<=today),Planned:open.filter(r=>r.state==='Planned'),
 Archive:reminders.filter(r=>!open.includes(r))};
 const rows=groups[reminderView];
 $('#workspace').innerHTML=`<div class="stack">
 <section class="card follow-card"><div class="between wrap"><h3>Application inbox</h3><div class="buttons">
 ${btn('follow-add','Add reminder','add','ghost')}${btn('follow-import',demo()?'Load sample emails':'Check Gmail','inbox','primary')}</div></div>
 <p>${demo()?'Try three fictional emails without connecting an account.':'Check up to 40 inbox matches from the last 10 days. Only sender and subject headers are requested with message IDs.'}
 Check the original message before acting. Suggested dates may be event dates or deadlines. Dates use your computer’s local calendar.</p></section>
 <div class="buttons">${Object.entries(groups).map(([k,v])=>followButton('view',k+' · '+v.length,k,k===reminderView?'primary mini':'ghost mini')).join('')}</div>
 ${rows.length?rows.map(r=>followCard(r,today)).join(''):hint('No items in this view','Add a date for a saved role or check for application updates.','mint','check')}
 </div>`;
}
async function followPage(seq){
 const rows=await api('/followups');
 if(seq!==pending||page!=='followups')return;
 reminders=rows;drawReminders();
}
function followEdit(r){
 const j=followJob(r.job||r.suggestion);
 dialog('Review next step',`<b>${esc(r.subject)}</b>
 <label>${r.suggestion?'Suggested job · verify before saving':'Linked job'}<select name="job">${followOptions(j?.id)}</select></label>
 <div class="grid">${input('due','Action date',r.due,'type="date"')}
 <label>Reminder status<select name="state">${opts(['Review','Planned','Done','Dismissed'],r.state)}</select></label></div>
 <p>Planned items need a job and date. Done and dismissed items move to Archive.</p>
 <label>Optional application stage<select name="stage"><option value="">Keep current stage</option>${opts(['Applied','Interview','Offer','Closed'])}</select></label>
 <p>Only change the stage after checking the employer’s message. This updates your local tracker.</p>`,'Save next step',async v=>{
  const selected=followJob(Number(v.job));
  if(v.stage&&!selected)throw Error('Choose a job first.');
  if(v.stage&&!confirm(`Confirm ${followLabel(selected)} from ${selected.status} to ${v.stage}? Applied, Interview and Offer record an application. Verify you already submitted it.`))throw Error('Stage update cancelled.');
  await api('/followups/'+r.id,'PUT',{job:selected?.id||null,state:v.state,due:v.due||null,revision:r.revision,stage:v.stage,expected:selected?.status||'',confirmed:!!v.stage});
  reminderView=['Done','Dismissed'].includes(v.state)?'Archive':'Open';await load();
 });
}
async function followAction(b){
 const action=b.dataset.act.slice(7),id=b.dataset.id;
 if(action==='view'){reminderView=id;drawReminders();return}
 if(action==='add'||action==='role'){
   if(dirty)throw Error('Save your notes first.');
   const role=action==='role'?job:null;
   const next=new Date();next.setDate(next.getDate()+(data.sources.follow_days||7));
  dialog('Add a reminder',input('subject','Task or email subject',role?'Follow up with '+role.company:'','required maxlength="350"')+
    `<label>Job (optional)<select name="job">${followOptions(role?.id)}</select></label>`+
    input('due','Action date',role?dateKey(next):'','type="date"')+'<p>Keep private links and access codes out of the subject. Review the new item before planning it.</p>','Add to review',async v=>{
      const result=await api('/followups','POST',{subject:v.subject,due:v.due||null,job:Number(v.job)||null});
      page='followups';reminderView='Open';await load();notify(result.added?'Added for review.':'Already saved. Check Archive too.');
    });return;
 }
 if(action==='import'){
   if(!demo()&&!confirm('Read up to 40 matching Gmail inbox messages from the last 10 days? Sender, subject and a hash of the ID will be saved locally. No messages will be sent or marked read.'))return;
   const workspace=mode;
   const r=await api('/followups/import','POST',{confirmed:true});
   if(workspace!==mode||page!=='followups')return;
   reminderView='Open';await load();notify(`${r.added} added · ${r.duplicates} already saved · ${r.skipped} skipped${r.more?' · More results available in Gmail':''}`);return;
 }
 const r=reminders.find(x=>x.id===Number(id));if(!r)return;
 const j=followJob(r.job);
 if(action==='edit')return followEdit(r);
 if(action==='open'){page='jobs';group='';await load(r.job);return}
 if(action==='draft'){
   const text=`Hello,\n\nI’m following up on my application for the ${j.title} position at ${j.company}. I remain interested in the role. Could you share an update on the hiring timeline or any next steps?\n\nThank you,\n${data.profile.name||'[Your name]'}`;
   dialog('Follow-up draft',area('draft','Check and edit before copying',text,9)+'<p>This draft stays local. You decide where and when to send it.</p>','Copy draft',async v=>{
    try{await navigator.clipboard.writeText(v.draft);notify('Copied. No email sent.')}catch{$('textarea',modal).select();throw Error('Use Ctrl+C to copy the draft.')}
   });return;
 }
 const workspace=mode;
 if(action==='delete'){
   if(!confirm('Delete this local reminder? Its email can appear again on the next import. Existing job history stays intact.'))return;
   await api('/followups/'+r.id+'?revision='+r.revision,'DELETE',{});
 }else if(action==='done'){
   await api('/followups/'+r.id,'PUT',{revision:r.revision,job:r.job,state:'Done',due:r.due||null});
 }
 if(workspace===mode&&page==='followups')await load();
}
