'use strict';
// A single local approval surface. No portal script runs from this dashboard.
const reviewWindow=document.querySelector('#review-window');
let reviewState=null;
function rvButton(action,label,icon='',cls='ghost',extra=''){
  return `<button type="button" class="${cls}" data-rv="${action}" ${extra}>${ic(icon)}${esc(label)}</button>`;
}
function rvStateKey(){return 'jp-window-'+mode+'-'+job.id}
function rvPath(action){return '/jobs/'+job.id+'/review/'+action}
function rvPost(action,fields={}){
  return api(rvPath(action),'POST',action==='start'?fields:{session:reviewState.session,...fields});
}
function rvLabel(j){
  if(demo())return 'Try practice form';
  return j.assist?'Review application':'Manual application review';
}
function reviewButton(j){
  if(j.applied||j.status==='Closed')return '';
  return rvButton('open',rvLabel(j),'shield','primary');
}
function packetLinks(j,kind){
  const labels={resume:'Résumé',letter:'Cover letter'};
  return `<div class="between wrap"><b>${labels[kind]}</b><div class="buttons">${['pdf','docx'].map(ext=>`<a class="btn ghost mini" href="${base()}/jobs/${j.id}/document/${kind}.${ext}" download>${ic('export',14)}${ext==='pdf'?'PDF':'Word'}</a>`).join('')}</div></div>`;
}
function profileCard(j,p){
  const known=Object.entries(j.answers||{});
  const pendingCount=known.filter(([,v])=>!v).length;
  return `<div class="rv-stack">
    <section class="rv-card"><span class="overline">Candidate</span><h3>${esc(p.name||'Review your profile')}</h3>
      <p>${esc([p.email,p.phone,p.location].filter(Boolean).join(' · '))}</p></section>
    <section class="rv-card"><span class="overline">Application documents</span>
      <h3>${esc(j.variant?.name||p.headline)}</h3>
      <p>${j.custom?'Your saved cover letter':'Locally drafted cover letter'}</p>
      ${p.verified?packetLinks(j,'resume')+packetLinks(j,'letter'):'<p>Confirm your profile to enable downloads.</p>'}
      <p class="tiny">Only these two documents can be attached. Private notes and interview guides stay here.</p></section>
    <section class="rv-card"><details><summary>Screening answers · ${known.length-pendingCount} of ${known.length} available</summary>
      ${known.map(([q,v],i)=>`<div class="rv-answer"><b>${esc(q)}</b>
      <p>${esc(v||'Needs your answer')}</p>${v?rvButton('copy','Copy','copy','mini subtle',`data-index="${i}"`):''}</div>`).join('')}
      </details></section>
    ${j.reasons?.length?hint('Check before applying',j.reasons.join(' · '),'gold'):''}
  </div>`;
}
function landing(j,p){
  const manual=!demo()&&(!j.assist||!!j.duplicate_of||!!j.missing||!p.verified);
  const destination=j.assist||j.url;
  const liveLink=`<a class="btn primary" href="${esc(j.url)}" target="_blank" rel="noopener noreferrer">${ic('open')}Open ${j.channel==='LinkedIn'?'LinkedIn':'role'}</a>`;
  if(manual){
    let why=j.channel==='LinkedIn'?'Open Easy Apply yourself and use the copy buttons and individual files here. JobPilot does not read or fill LinkedIn.':
      !p.verified?'Confirm your profile to enable supported form assistance.':
      j.duplicate_of?'Review the possible duplicate before using assisted fill.':
      j.missing?'This role was missing in the latest board scan. Verify the vacancy before continuing.':
      'This application address is outside the supported portals. Complete it directly with the employer.';
    return `<section class="rv-card"><span class="overline">Manual application</span>
    <h2>${esc(j.channel)}</h2><div class="rv-url">${esc(j.url)}</div><p>${esc(why)}</p>
    <div>${liveLink}</div><p class="tiny">Only mark the job as applied after completing the employer’s submission.</p></section>`;
  }
  return `<section class="rv-card"><span class="overline">Selected destination</span>
    <h2>${esc(j.channel)}</h2><div class="rv-url">${esc(destination)}</div>
    <ol class="rv-flow"><li>Open the employer page in a separate Chromium window.</li>
    <li>Navigate to the application form yourself. Return here to scan each page.</li>
    <li>Choose the fields to fill, then review the result in the portal. You control Next and Submit.</li></ol>
    <p>Requires Setup-Browser.cmd. Use only where this employer and site permit browser assistance. The window closes after 30 minutes without a scan or fill from JobPilot.</p>
    ${check('permit','I checked this job address and have permission to use assisted fill.',false,'id="permit-review"')}
    <div>${rvButton('start','Open employer window','open','primary','disabled')}</div></section>`;
}
function practiceFields(step,j){
  if(step===1)return `<div class="grid"><label>Vorname *<input name="first_name" autocomplete="given-name" required></label>
    <label>Last name *<input name="last_name" autocomplete="family-name" required></label></div>
    <label>Email *<input type="email" name="email" autocomplete="email" required></label>
    <label>Telefonnummer<input name="phone" type="tel" autocomplete="tel"></label>
    <label>Current location<input name="location" value="Already entered"></label>`;
  if(step===2)return `<label>Lebenslauf *<input type="file" name="resume" accept=".pdf,.docx" required></label>
    <label>Cover letter<input type="file" name="coverLetter" accept=".docx"></label>
    <label>Portfolio<input type="file" name="portfolio" accept=".pdf"></label>
    <p class="tiny">Practice files stay in this browser. Each attachment needs a separate check.</p>`;
  const questions=(j.questions||'').split(/\r?\n/).map(x=>x.trim()).filter(Boolean).slice(0,6);
  if(!questions.length)questions.push('Describe a Kafka project.');
  if(!questions.includes('Describe a recent delivery challenge.'))questions.push('Describe a recent delivery challenge.');
  return `${questions.map((q,i)=>`<label>${esc(q)}<textarea name="question_${i}" rows="3"></textarea></label>`).join('')}
    <label>Expected salary<input type="text" name="salary"></label>
    <label>Do you need visa sponsorship?<select name="sponsorship"><option value="">Choose</option><option>Yes</option><option>No</option></select></label>
    ${check('agreement','I agree to the practice terms.')}`;
}
function rvPreview(row){
  const selectable=row.category!=='manual';
  const label=row.label||'Unnamed field';
  const doc=row.category==='document';
  const preview=selectable?`<div class="rv-proposed">${esc(row.value)}</div>
    <p class="tiny">${esc(row.source)}${doc?' · May upload immediately':''}</p>`:
    `<p class="tiny">${esc(row.reason)}</p>`;
  const related=(row.suggestions||[]).map(s=>`<details class="rv-answer"><summary>Compare a similar answer</summary>
    <b>${esc(s.question)}</b><p>${esc(s.answer)}</p><small>Adapt manually in the portal.</small></details>`).join('');
  return `<div class="rv-option ${selectable?'':'manual'}">
    <div class="between wrap"><b>${esc(label)}${row.required&&!label.endsWith('*')?' *':''}</b>${pill(
      ({contact:'Profile',answer:'Approved answer',letter:'Letter text',document:'Attachment'})[row.category]||'Manual',
      selectable?(doc?'lav':'mint'):'gray')}</div>
    ${preview}${related}
    ${row.importable?`<label class="check"><input type="checkbox" value="${row.index}" class="rv-new">Save this question in the local kit</label>`:''}
    ${selectable?`<label class="check"><input type="checkbox" class="rv-choice" value="${row.index}" data-doc="${doc}">${doc?'Attach '+esc(row.value):'Use this value'}</label>`:''}
  </div>`;
}
function rvError(message){
  const el=$('#rv-error');if(el){el.textContent=message;el.hidden=!message}
}
function availableSelection(){
  const picked=$$('.rv-choice:checked',reviewWindow);
  return {selected:picked.map(x=>Number(x.value)),documents:picked.filter(x=>x.dataset.doc==='true').map(x=>Number(x.value))};
}
function updateChoices(reset){
  const {selected,documents}=availableSelection();
  const approval=$('#rv-approval');
  if(!approval)return;
  if(reset)approval.checked=false;
  $('#rv-selection').textContent=`${selected.length} selected · ${documents.length} attachments`;
  $('[data-rv="fill"]',reviewWindow).disabled=!selected.length||!approval.checked;
}
function showPlan(plan){
  const matched=plan.rows.filter(r=>r.category!=='manual').length;
  const contacts=plan.rows.some(r=>r.category==='contact');
  const count=plan.rows.filter(r=>r.required&&r.category==='manual'&&r.reason!=='Already filled').length;
  $('#rv-preview').innerHTML=`<div class="rv-stack">
    <div class="rv-url">${esc(plan.address)}</div>
    <div class="between wrap"><h3>${matched} suggested · ${plan.rows.length-matched} manual</h3>
    ${contacts?rvButton('contacts','Select contact details','user','ghost mini'):''}</div>
    ${count?hint('Review required fields',count+' required fields need attention on this page.','gold'):''}
    ${plan.rows.length?plan.rows.map(rvPreview).join(''):hint('No supported controls found','Open the application form and scan again. Embedded or custom forms may need manual entry.','gold')}
    ${plan.rows.some(r=>r.importable)?`<div class="rv-consent"><b>New screening questions</b><p>Select the questions to keep, then answer them in your kit. This action clears the preview and fills nothing.</p>
    ${rvButton('questions','Save questions to kit','add','ghost','disabled')}</div>`:''}
    ${matched?`<div class="rv-consent"><strong id="rv-selection">0 selected · 0 attachments</strong>
    <label class="check"><input type="checkbox" id="rv-approval">${demo()?'I approve these practice entries.':'I approve these exact entries for this page. The site can receive them immediately.'}</label>
    ${rvButton('fill','Fill selected fields','check','primary','disabled')}<p class="tiny">One use · expires in five minutes. No automatic submission.</p></div>`:''}
  </div>`;
}
function activePanel(){
  const state=reviewState;
  $('#rv-left').innerHTML=demo()?`<div class="rv-card">
    <div class="between wrap">${pill('Local practice','mint')}<b>Step ${state.step} / 3</b></div>
    <h2>${['Contact details','Documents','Screening questions'][state.step-1]}</h2>
    <form id="rv-form" class="stack">${practiceFields(state.step,job)}</form>
    <div class="buttons">${state.step<3?rvButton('next','Next practice page','next','ghost'):rvButton('receipt','Record practice application','check','primary')}</div>
    <p class="tiny">This rehearsal records only a demo receipt. No employer is contacted.</p></div>`:
    `<section class="rv-card"><span class="overline">Employer window open</span>
    <div class="rv-url">${esc(job.assist)}</div>
    <p>Navigate to the form in Chromium. Scan again after moving to each page. Check the selected files, every answer and all required fields yourself.</p>
    <p>Back to kit keeps the session open. Close the employer window when finished. Stay in the original tab. This helper never clicks Next or Submit. Review and submit in the employer window.</p>
    <div>${rvButton('end','End session & close window','close','ghost mini')}</div>
    <p class="tiny">The window closes after 30 minutes without a scan or fill from JobPilot. Do not close it before saving your work.</p></section>
    ${profileCard(job,data.profile)}`;
  if(demo())$('#rv-form').onsubmit=e=>e.preventDefault();
  $('#rv-right').innerHTML=`<section class="rv-card">
   <div class="between wrap"><h2>Review this page</h2>${rvButton('scan','Scan page','refresh','primary')}</div>
   <p>Only recognised empty fields can be selected. Choose documents individually.</p>
   <div id="rv-preview">${hint('Ready to scan','Scan the form to review the current fields and available choices.','gray','info')}</div></section>`;
}
async function rvScan(){
  const s=reviewState;
  s.plan=null;
  $('#rv-preview').textContent='Reading field labels…';
  try{
    const payload={};
    if(demo()){
      s.capture=captureJobPilotPage(location.href,$('#rv-left'));
      payload.controls=s.capture.fields;payload.step=s.step;
    }
    s.plan=await rvPost('scan',payload);
    if(!demo())s.changes=s.plan.changed;
    showPlan(s.plan);
  }catch(e){
    $('#rv-preview').textContent='Check the current page or continue manually.';
    throw e;
  }
}
function showResult(plan,result){
  const s=reviewState;
  const count=result.changed.length;
  s.changes+=count;
  const changed=result.changed.map(i=>plan.rows[i].label);
  const skipped=result.skipped.map(i=>plan.rows[i].label);
  const message=demo()?'Inspect the practice form on the left.':'Check the values and uploads in Chromium. Move to the next page yourself, then scan again.';
  $('#rv-preview').innerHTML=`<div class="rv-stack">${hint(count+(count===1?' field filled':' fields filled'),message,'mint','check')}
    ${changed.length?tagList(changed,'mint'):''}
    ${skipped.length?hint('Check manually',skipped.join(', '),'gold'):''}
    <p class="tiny">${s.changes} entries filled in this session. Employer submission is manual.</p></div>`;
}
async function rvApply(){
  const s=reviewState,plan=s.plan,approval=$('#rv-approval');
  if(!plan||!approval?.checked)throw Error('Review the current page first.');
  const selection=availableSelection();
  if(!selection.selected.length)throw Error('Select at least one field.');
  s.plan=null;
  $('#rv-preview').textContent='Applying reviewed fields…';
  try{
    const result=await rvPost('fill',{...selection,revision:plan.revision,confirmed:true});
    showResult(plan,demo()?s.capture.apply(result.practice):result);
    s.capture=null;
  }catch(e){
    $('#rv-preview').textContent='Inspect the form before retrying. Scan again to create a new preview.';
    throw e;
  }
}
function rvOpening(){
  $('#rv-left').innerHTML=profileCard(job,data.profile);
  $('#rv-right').innerHTML=landing(job,data.profile);
}
async function startReview(){
  const s=reviewState;
  if(!demo()&&!$('#permit-review')?.checked)throw Error('Check that this portal permits autofill first.');
  const response=await rvPost('start',{destination:demo()?'':job.assist,confirmed:true});
  s.session=response.session;
  if(!demo())sessionStorage.setItem(rvStateKey(),s.session);
  activePanel();
  if(demo())await rvScan();
}
async function openReview(){
  if(dirty){notify('Save changes before reviewing this application.',true);return}
  if(demo()&&!data.profile.verified){notify('Confirm the practice profile first.',true);return}
  const session=demo()?null:sessionStorage.getItem(rvStateKey());
  reviewState={session,plan:null,step:1,changes:0,capture:null,receipt:{},busy:false};
  reviewWindow.innerHTML=`<div class="head between"><div class="grow"><span class="overline">${demo()?'Practice application':'Application review'}</span>
    <h2>${esc(job.title)}</h2><p>${esc(job.company)} · ${esc(job.location)}</p></div>
    ${rvButton('dismiss','Back to kit','close','ghost mini')}</div>
    <div id="rv-error" role="alert" hidden></div>
    <div class="rv-columns"><div id="rv-left" class="rv-stack"></div><div id="rv-right"></div></div>`;
  reviewWindow.showModal();reviewWindow.scrollTop=0;
  if(session)activePanel();
  else if(demo()){
    reviewState.busy=true;
    try{await startReview()}catch(e){rvError(e.message)}finally{reviewState.busy=false}
  }else rvOpening();
}
async function endReview(){
  if(reviewState.session){
    try{await rvPost('close')}catch(e){
      if(!/closed or expired/.test(e.message))throw e;
    }
  }
  sessionStorage.removeItem(rvStateKey());
  reviewState.session=null;
}
async function rvAction(button){
  const action=button.dataset.rv,s=reviewState;
  if(action==='dismiss'){
    if(demo())await endReview();
    reviewWindow.close();reviewState=null;return;
  }
  if(action==='questions'){
    const selected=$$('.rv-new:checked',reviewWindow).map(el=>Number(el.value));
    if(!selected.length||!s.plan)throw Error('Select a new question to save.');
    const ok=confirm('Save the selected questions locally and return to the kit? This clears the scan. No form data is entered.');
    if(!ok)return;
    const revision=s.plan.revision;s.plan=null;
    try{
      const r=await rvPost('questions',{revision,selected,confirmed:true});
      if(demo())await endReview();
      const id=job.id;
      reviewWindow.close();reviewState=null;tab=1;await load(id,true);
      notify(`Saved ${r.added} question(s). Approve your answers, reopen review and scan again.`);
    }catch(e){
      $('#rv-preview').textContent='Scan the page again before saving any new questions.';throw e;
    }
    return;
  }
  if(action==='start')return startReview();
  if(action==='scan')return rvScan();
  if(action==='fill')return rvApply();
  if(action==='contacts'){
    for(const el of $$('.rv-choice',reviewWindow)){
      if(s.plan.rows[Number(el.value)].category==='contact')el.checked=true;
    }
    updateChoices(true);return;
  }
  if(action==='copy'){
    const answer=Object.values(job.answers)[Number(button.dataset.index)];
    try{await navigator.clipboard.writeText(answer);button.textContent='Copied'}
    catch{const range=document.createRange();range.selectNodeContents(button.parentElement.querySelector('p'));const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);button.textContent='Selected · Ctrl+C'}
    return;
  }
  if(action==='end'){
    if(!confirm('End assistance and close Chromium? Any unsaved portal entries may be lost.'))return;
    await endReview();s.changes=0;s.plan=null;rvOpening();return;
  }
  if(action==='next'&&demo()){
    if(s.step===1){
      const f=$('#rv-form');
      if(!f.reportValidity())return;
      s.receipt={first_name:f.elements.first_name.value,email:f.elements.email.value};
    }
    s.step+=1;s.capture=null;activePanel();reviewWindow.scrollTop=0;return rvScan();
  }
  if(action==='receipt'&&demo()){
    const r=await api('/jobs/'+job.id+'/receipt','POST',s.receipt);
    await endReview();reviewWindow.close();reviewState=null;tab=2;await load(job.id,true);notify(r.message)
  }
}
if(reviewWindow?.addEventListener){
 reviewWindow.addEventListener('click',async e=>{
   const b=e.target.closest('[data-rv]');if(!b||b.disabled||reviewState?.busy)return;
   const s=reviewState;
   s.busy=true;b.disabled=true;rvError('');
   try{await rvAction(b)}catch(err){
     if(!demo()&&s.session&&/closed or expired|application window is closed/.test(err.message)){
       sessionStorage.removeItem(rvStateKey());
       s.session=null;s.plan=null;s.changes=0;rvOpening();
     }
     rvError(err.message);
     if(err.message)$('#rv-error')?.scrollIntoView({block:'center'});
   }finally{
     s.busy=false;
     if(b.isConnected)b.disabled=false;
   }
 });
 reviewWindow.addEventListener('change',e=>{
   if(e.target.id==='permit-review')$('[data-rv="start"]',reviewWindow).disabled=!e.target.checked;
   if(e.target.classList.contains('rv-new')){
     $('[data-rv="questions"]',reviewWindow).disabled=!$('.rv-new:checked',reviewWindow);
     updateChoices(true);
   }
   if(e.target.classList.contains('rv-choice'))updateChoices(true);
   if(e.target.id==='rv-approval')updateChoices(false);
 });
 reviewWindow.addEventListener('cancel',e=>{
   e.preventDefault();
   if(!reviewState?.busy)$('[data-rv="dismiss"]',reviewWindow).click()
 });
}
