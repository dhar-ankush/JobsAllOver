'use strict';
// Loaded before app.js. All generated markup uses escaped user, API and listing text.
let libraryData=null, libraryView='records', librarySearch='';
const indexed=(act,label,i,icon='',cls='mini ghost')=>btn(act,label,icon,cls,`data-index="${Number(i)}"`);
function sourceLink(url,label){
  try{
    const parsed=new URL(url);
    if(parsed.protocol!=='https:'||parsed.username||parsed.password)return '';
    return `<a href="${esc(parsed.href)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`;
  }catch{return ''}
}
function focusPanel(j){
 const v=j.variant;
 if(!v)return '';
 return `<section class="focus-panel"><div class="between wrap">
 <span class="overline">${v.override==='auto'?'Suggested résumé':'Selected résumé'}</span>${btn('pick-track','Change','edit','mini ghost')}</div>
 <h3>${esc(v.name)}</h3><p>${esc(v.summary)}</p>${tagList(v.focus,'mint')}<p>${esc(v.reason)}. Check the exported résumé before use.</p>
 ${v.highlights.length?`<details><summary>Highlighted experience</summary>${v.highlights.slice(0,2).map(h=>`<p>${esc(h.text)}</p><span class="tiny">${esc(h.source)}</span>`).join('')}</details>`:''}</section>`;
}
function answerButtons(j,q,i){
 const memory=j.reuse;
 if(!memory?.allowed.includes(q))return '';
 const suggestions=memory.suggestions[q]||[];
 return `<div class="answer-actions">${memory.auto[q]?pill('Approved draft · review','mint'):''}
 ${suggestions.length?indexed('compare-answer','Compare saved',i,'copy','mini subtle'):''}
 ${indexed('approve-answer','Approve for reuse',i,'check','mini subtle')}</div>`;
}
function promptCards(cards){
 return `<div class="stack practice-cards">${cards.map((c,i)=>`<details class="exercise">
 <summary><span class="tiny">${i+1} &nbsp; / &nbsp; ${esc(c.topic)}</span>${esc(c.question)}</summary>
 <p>${esc(c.guide)}</p>
 ${c.evidence?`<div class="quote">${esc(c.evidence)}</div>`:''}
 <p><b>Follow-up</b> &nbsp; ${esc(c.follow)}</p></details>`).join('')}</div>`;
}
function researchPanel(company){
 const w=company.web;
 if(!w?.refs?.length)return '';
 const prose=w.segments.map(s=>s.ref?sourceLink(w.refs[s.ref-1]?.url,'['+s.ref+']'):esc(s.text)).join('');
 return `<section class="studybox">
 <div class="between wrap"><b>Web research</b>${pill(stamp(w.stamp),'blue')}</div>
 <div class="reading">${prose}</div><p class="tiny">Check the company identity and claims against the linked sources.</p>
 <ol>${w.refs.map(r=>`<li>${sourceLink(r.url,r.title)}</li>`).join('')}</ol>
 ${btn('clear-research','Remove research','close','mini subtle')}</section>`;
}
function studyTab(){
 const j=job;
 if(!j.company_info)return '';
 const company=j.company_info, own=company.own||{}, ai=j.interview||{};
 return `<div class="content interview">
 <div class="between wrap"><h3>Interview prep</h3>${data.profile.verified?`<a class="btn ghost mini" href="${base()}/jobs/${j.id}/document/interview.pdf" download>${ic('export',15)}Private guide</a>`:''}</div>
 <section class="studybox"><span class="overline">From the job description</span><h3>${esc(j.company)}</h3>
 ${company.excerpts.map(line=>`<p>${esc(line)}</p>`).join('')||'<p>Add a job description to extract employer context.</p>'}
 <div class="buttons">${btn('company-notes',own.text||own.url?'Edit source notes':'Add source notes','edit','mini ghost')}
 ${data.ai?btn('research','Research company','globe','mini primary'):''}</div>
 ${own.text?`<div class="quote">${esc(own.text)}</div>`:''}
 ${own.url?sourceLink(own.url,'Open your source'):''}</section>
 ${researchPanel(company)}
 ${j.gap_plan?.length?`<div><h3>Skill practice</h3>${j.gap_plan.map(g=>`<details class="drill"><summary>${pill(g.level,g.level==='Required'?'gold':'gray')} ${esc(g.skill)}</summary><p>${esc(g.action)}</p></details>`).join('')}</div>`:'<p>No additional skill gaps detected among recognised terms.</p>'}
 <div class="stack"><h3>Practise aloud</h3><p>Try each question before opening its guide. Use a real example and check the facts.</p>
 ${promptCards(j.practice)}</div>
 <div class="stack">
 ${j.old_interview?hint('Practice set needs refreshing','The role, résumé focus or profile changed. Generate a new set or use the local questions.','gold'):''}
 ${ai.cards?`<h3>AI practice · ${stamp(ai.stamp)}</h3>${promptCards(ai.cards)}`:''}
 <div class="buttons">${data.ai?btn('interview',ai.cards?'Generate another set':'Generate 4 AI questions','star','primary mini'):''}
 ${ai.cards||j.old_interview?btn('clear-interview','Clear AI set','close','mini ghost'):''}</div>
 ${data.ai?'':`<p class="tiny">${demo()?'Demo uses local exercises and saved listing text.':'To enable live company research and AI practice, set the optional OpenAI key and model in the server environment.'}</p>`}
 </div></div>`;
}
function libraryBody(){
 const l=libraryData;
 if(!l)return '';
 const isRecords=libraryView==='records', isAnswers=libraryView==='approved', isGaps=libraryView==='trends';
 const summary=isRecords?'Find work examples from your profile or add private stories to practise with.':isAnswers?'Exact matches can be reused in drafts. Related questions always need a review.':isGaps?'Core skills mentioned in active roles and absent from your profile. Counts exclude suspected duplicates.':'Each résumé keeps your work history and highlights different technical skills and examples.';
 const action=isRecords?btn('new-story','Add story','add','primary mini'):!isAnswers&&!isGaps&&data.profile.verified?`<a class="btn primary mini" href="${base()}/variants.zip" download>${ic('export')}All five · PDF & Word</a>`:'';
 const nav=[['records','Experience'],['approved','Answers'],['trends','Skill gaps'],['variants','Résumés']];
 return `<section class="card career-shell">
 <div class="tabs">${nav.map(([key,title])=>btn('shelf-'+key,title,'',libraryView===key?'on':'')).join('')}</div>
 <div class="pad stack">
 <div class="between wrap"><p class="grow">${summary}</p>${action}</div>
 <div class="search">${ic('search')}<input id="shelf-search" value="${esc(librarySearch)}" aria-label="Search career library" placeholder="Search ${isRecords?'employers, skills or examples':isAnswers?'questions or answers':isGaps?'missing skills':'résumé focus'}"></div>
 <div id="shelf-items" class="story-grid"></div>
 </div></section>`;
}
function libraryItem(item,i){
 const x=item;
 if(libraryView==='records'){
    return `<article class="evidence"><div class="between wrap">${pill(x.custom?'Private story':'From profile',x.custom?'lav':'mint')}
    ${x.custom?`<div class="buttons">${indexed('edit-story','Edit',i,'edit','mini subtle')}${indexed('remove-story','Remove',i,'close','mini subtle')}</div>`:indexed('copy-story','Copy',i,'copy','mini subtle')}</div>
    <h3>${esc(x.source)}</h3><div class="quote">${esc(x.text)}</div>${tagList(x.tags,'gray')}
    ${x.custom?indexed('copy-story','Copy story',i,'copy','mini ghost'):''}</article>`
 }
 if(libraryView==='approved'){
    return `<article class="evidence"><div class="buttons">${pill(x.current?'Approved':'Review again',x.current?'mint':'gold')}
    ${pill(x.scope==='*'?'Any employer':x.company,'gray')}</div>
    <h3>${esc(x.question)}</h3><div class="quote">${esc(x.answer)}</div>
    <div class="buttons">${indexed('edit-approval',x.current?'Edit approval':'Review & approve',i,'edit')}${indexed('remove-approval','Revoke',i,'close','mini subtle')}</div></article>`;
 }
 if(libraryView==='trends'){
   return `<article class="evidence"><div class="between wrap"><h2>${esc(x.skill)}</h2>${pill(x.count+' roles','blue')}</div>
   <p>${x.required} marked required · ${x.count-x.required} other core mentions</p><div class="stack match-links">
   ${x.jobs.map(j=>indexed('open-role',esc(j.company+' · '+j.title),j.id,'next','mini subtle')).join('')}</div></article>`;
 }
 return `<article class="evidence"><span class="overline">Focus ${String(i+1).padStart(2,'0')}</span><h3>${esc(x.name)}</h3>
 <p>${esc(x.summary)}</p>${tagList(x.focus,'mint')}${x.highlights.slice(0,2).map(h=>`<div class="quote">${esc(h.text)}</div>`).join('')||'<p>Add supporting examples in Profile before using this focus.</p>'}</article>`;
}
function renderShelf(){
 const values=libraryData[libraryView];
 const terms=librarySearch.toLowerCase().trim().split(/\s+/);
 const result=values.map((x,i)=>terms.every(t=>JSON.stringify(x).toLowerCase().includes(t))?libraryItem(x,i):'').join('');
 const empty=librarySearch?'No matches for this search.':({approved:'Approve an employer question in an application kit to save it here.',records:'Complete your profile or add your first project story.',trends:'No unmatched core skills in the current role list.',variants:'No variants available.'})[libraryView];
 $('#shelf-items').innerHTML=result||`<div class="empty">${esc(empty)}</div>`;
}
async function libraryPage(){
 const seq=++pending;
 const result=await api('/library');
 if(seq!==pending||page!=='library')return;
 libraryData=result;
 $('#workspace').innerHTML=libraryBody();
 $('#shelf-search').oninput=e=>{librarySearch=e.target.value;renderShelf()};
 renderShelf();
}
function storyDialog(existing){
 const x=existing||{};
 dialog(existing?'Edit private story':'Add a private story',
   input('title','Project or employer',x.source,'required maxlength="150"')+
   area('body','Situation, your action and verified result',x.text,7,'required minlength="5" maxlength="2400"')+
   input('tags','Keywords separated by commas',x.tags?.join(', '),'maxlength="300"')+
   '<p class="tiny">A relevant story can appear in your private interview guide. Personal stories are excluded from employer documents and AI requests.</p>',
   'Save story',async v=>{
    await api('/stories'+(existing?'/'+x.id.slice(6):''),existing?'PUT':'POST',v);
    librarySearch='';await libraryPage();notify('Story saved. Prepare again to update private guides.');
   });
}
function approvalDialog(i,record=null){
 const q=record?record.question:Object.keys(job.answers)[i];
 const answer=record?record.answer:$$('.response')[i].value;
 const company=record?record.company:job.company;
 if(!answer.trim())return notify('Enter the answer you want to approve first.',true);
 if(!data.profile.verified)return notify('Check and confirm your profile first.',true);
 const initial=record?record.scope==='*':false;
 dialog('Approve for reuse',
   hint('Question',q)+area('answer','Answer you have verified',answer,6,'required maxlength="4000"')+
   (record?`<p>${initial?'Across employers':'Only for '+esc(company)}</p>`:check('across','Allow this general answer for other employers too.',false))+
   check('confirmed','I checked the facts and approve this for matching questions.',false,'required')+
   `<p class="tiny">${record?'Edited answers saved on individual jobs stay in place.':'Defaults to '+esc(company)+' only. The saved version replaces any previous approval for this question and scope.'} No application is sent.</p>`,
   'Approve answer',async v=>{
    const body={question:q,answer:v.answer,confirmed:!!v.confirmed,across:record?initial:!!v.across};
    if(record){
       await api('/approved/'+record.id,'PUT',body);await libraryPage();
    }else{
       await api('/jobs/'+job.id+'/approve','POST',body);
       const el=$$('.response')[i];el.value=v.answer;dirty=true;
       await saveKit();
    }
    notify('Answer approved. Review exact matches before applying.');
   });
}
function compareAnswers(i){
 const q=Object.keys(job.answers)[i], list=job.reuse.suggestions[q];
 dialog('Compare approved answers',hint('Current question',q)+list.map((a,n)=>`<div class="exercise"><label class="check"><input type="radio" name="pick" value="${n}" required>${esc(a.question)}</label>
 <p>${esc(a.answer)}</p></div>`).join('')+'<p class="tiny">Choose one answer and adapt it before saving.</p>',
 'Use draft',async v=>{const el=$$('.response')[i];el.value=list[Number(v.pick)].answer;el.rows=5;dirty=true});
}
function chooseTrack(){
 const v=job.variant;
 const choices=[{id:'auto',name:'Automatic · '+data.tracks.find(t=>t.id===v.recommended).name},...data.tracks];
 dialog('Résumé focus',`<p>The selected focus changes the target line, skill order and experience highlights. Saved custom letters stay in place.</p>
 ${choices.map(t=>`<label class="check"><input type="radio" name="key" value="${t.id}" ${t.id===v.override?'checked':''}>${esc(t.name)}</label>`).join('')}`,'Apply focus',async v=>{
   await api('/jobs/'+job.id+'/variant','PUT',v);await load(job.id,true);notify('Résumé focus updated.');
 });
}
function studyRequest(kind){
 const j=job, web=kind==='research', activeMode=mode;
 const what=web?`Search public web sources for ${j.company}? The request sends the employer name to the OpenAI API.`:
  `Create four practice questions for ${j.title} at ${j.company}? This sends the role, employer, description, résumé focus, skill gaps and highlighted profile examples to the OpenAI API.`;
 if(!web&&!data.profile.verified)return notify('Confirm your profile before requesting AI questions.',true);
 dialog(web?'Research company':'Generate interview questions',
   `<p>${esc(what)}</p>${!web?j.variant.highlights.map(h=>`<div class="quote">${esc(h.text)}</div>`).join(''):''}
   <p>Check for confidential information. API charges may apply. Success replaces any previous result for this job.</p>
   ${check('confirmed','I have reviewed the request and want to proceed.',false,'required')}`,
   web?'Search web':'Generate questions',async v=>{
     const result=await api('/jobs/'+j.id+'/study/'+kind,'POST',{confirmed:!!v.confirmed,company:j.company,title:j.title});
     if(result.saved&&mode===activeMode&&page!=='library'&&job?.id===j.id&&!dirty)await load(j.id,true);
     notify('Saved to the private interview guide.');
   });
}
async function careerAction(b){
 const a=b.dataset.act,i=Number(b.dataset.index);
 if(a==='load-summaries'){
   const f=$('#profileForm');
   for(const [key,value] of Object.entries(data.suggested_summaries||{})){
      const field=f.elements['resume_'+key];
      if(field&&!field.value.trim())field.value=value;
   }
   dirty=true;f.elements.verified.checked=false;
   notify('Review the summaries and confirm your profile before saving.');return true;
 }
 if(a==='approve-answer'){approvalDialog(i);return true}
 if(a==='compare-answer'){compareAnswers(i);return true}
 if(a==='pick-track'){
   if(dirty)notify('Save your changes before switching focus.',true);else chooseTrack();
   return true;
 }
 if(a==='interview'||a==='research'){studyRequest(a);return true}
 if(a==='clear-interview'||a==='clear-research'){
   if(confirm('Clear the saved result for this role?')){
    await api('/jobs/'+job.id+'/study/'+a.slice(6),'DELETE',{});await load(job.id,true)
   }return true;
 }
 if(a==='company-notes'){
   const x=job.company_info.own||{};
   dialog('Company source notes',area('text','What did you learn?',x.text,6,'maxlength="3000"')+
    input('url','Public source link',x.url,'type="url" placeholder="https://…" maxlength="1700"')+
    '<p class="tiny">Saved locally for this job. Clear both fields to remove your note.</p>','Save notes',async v=>{
      await api('/jobs/'+job.id+'/company','PUT',v);await load(job.id,true);notify('Company notes saved.');
    });return true;
 }
 if(page!=='library')return false;
 if(a.startsWith('shelf-')){libraryView=a.slice(6);librarySearch='';await libraryPage();return true}
 if(a==='open-role'){page='jobs';group='';await load(i);return true}
 if(a==='new-story'||a==='edit-story'){storyDialog(a==='new-story'?null:libraryData.records[i]);return true}
 if(a==='copy-story'){
   const text=libraryData.records[i].text;
   try{await navigator.clipboard.writeText(text);notify('Example copied.')}
   catch{dialog('Copy this example',area('copy','Text',text,6,'readonly'),'Done',async()=>{});$('textarea',modal).select()}
   return true;
 }
 if(a==='edit-approval'){approvalDialog(i,libraryData.approved[i]);return true}
 if(a==='remove-approval'||a==='remove-story'){
    const story=a==='remove-story';
    if(confirm(story?'Remove this private story?':'Revoke this approval? Individually edited job answers will remain.')){
      const path=story?'/stories/'+libraryData.records[i].id.slice(6):'/approved/'+libraryData.approved[i].id;
      await api(path,'DELETE',{});await libraryPage();notify(story?'Story removed.':'Approval revoked.');
    }return true;
 }
 return false;
}
