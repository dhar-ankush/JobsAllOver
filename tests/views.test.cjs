// Template and form logic tests with in-memory objects, no browser or dependencies.
// Run with node --test tests/views.test.cjs
const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const source=name=>fs.readFileSync(path.join(__dirname,'..','jobpilot','web',name),'utf8');
const sample=require('../examples/profile.json');
function views(){
 const el={};
 const document={
   addEventListener(){},
   querySelector(s){return el[s]??={style:{},innerHTML:"",value:""}}, querySelectorAll(){return []}
 };
 const ctx=vm.createContext({document,URL,window:{addEventListener(){}},localStorage:{getItem:()=>null}});
 const row={...require('../examples/jobs.json')[0],id:1,matched:['Kafka'],gaps:['Docker'],score:85,
   source:'Sample',status:'Ready',visa:'Support mentioned',role:true,place:true,history:[],letter:'Hello',
   created:new Date().toISOString(),evidence:"Sample",answers:{'Full name':sample.name},channel:'LinkedIn'};
 const data={profile:sample,jobs:[row],states:['Ready'],sources:{feeds:[]}};
 ctx.fixture={data,row};
 vm.runInContext(source('today.js'),ctx);
 vm.runInContext(source('followups.js'),ctx);
 vm.runInContext(source('review.js'),ctx);
 vm.runInContext(source('career.js'),ctx);
 vm.runInContext(source('app.js').split('\nload().catch')[0]+'\ndata=fixture.data;job=fixture.row;',ctx);
 return {el,run:s=>vm.runInContext(s,ctx),row,data};
}
test('demo screens and navigation templates',()=>{
 const {el,run}=views();
 run('sidebar();header();renderJob()');
 assert.match(el['#sidebar'].innerHTML,/Demo workspace/);
 assert.match(el['#detail'].innerHTML,/Senior Backend Engineer/);
 assert.match(run('metrics()'),/Strong matches/);
 assert.match(run('listCard(job,1)'),/selected/);
 assert.match(run('kit()'),/packet.zip/);
 assert.match(run('activity()'),/Private notes/);
 run('profilePage()');
 assert.match(el['#workspace'].innerHTML,/Employment history/);
 run('sourcePage()');
 assert.match(el['#workspace'].innerHTML,/Demo sources/);
});
test('render live job text as text, keep LinkedIn manual',()=>{
 const {el,row,run}=views();
 row.title='</h2><script>bad()</script>';
 row.company='<img src=x>';
 row.description='<a href="bad">click</a>';
 row.url='https://www.linkedin.com/jobs/view/123';
 run("mode='live';renderJob();sourcePage()");
 const html=el['#detail'].innerHTML;
 assert.match(html,/Open LinkedIn/);
 assert.doesNotMatch(html,/<script>|<img src=x>|<a href="bad"/);
 assert.doesNotMatch(run('kit()'),/Review autofill/);
 assert.match(el['#workspace'].innerHTML,/Public employer boards/);
});
test('filter by text, sponsorship, stage and score',()=>{
 const {el,row,run}=views();
 run("$('#search').value='northstar';$('#statusFilter').value='All stages';$('#visa').value='All visa types';group='strong'");
 assert.equal(run('filtered().length'),1);
 row.conflict=true;
 assert.equal(run('filtered().length'),0);
 run("group='';$('#visa').value='Blocked'");
 assert.equal(run('filtered().length'),0);
 el['#visa'].value='All visa types';el['#statusFilter'].value='Applied';
 assert.equal(run('filtered().length'),0);
});
test('queue distinguishes prepared jobs, unresolved cases and inactive roles',()=>{
 const {run,row,data}=views();
 Object.assign(row,{rank:1,queue:'Candidate',prepared:true,queue_reason:'Check the draft'});
 data.jobs.push({...row,id:2,rank:null,queue:'Review',prepared:false},{...row,id:3,rank:null,queue:'Inactive',prepared:false});
 run("page='daily';$('#search').value='';$('#statusFilter').value='All stages';$('#routeFilter').value='All decisions';$('#visa').value='All visa types'");
 assert.equal(run('filtered().length'),2);
 assert.equal(run("group='prepared';filtered()[0].id"),1);
 assert.equal(run("group='review';filtered()[0].id"),2);
 assert.match(run('batchInfo()'),/Download batch/);
 assert.match(run('reasonPanel(job)'),/Packet ready/);
 assert.match(run('metrics()'),/Possible repeats/);
 assert.doesNotMatch(run('header();document.querySelector("#top").innerHTML'),/Sync & prepare/);
});
test('controls and score explanation match release settings',()=>{
 const {el,run,row,data}=views();
 Object.assign(row,{reasons:['review <script>bad()</script>'],queue:'Duplicate',duplicate_of:8,queue_reason:'Duplicate',factors:{Salary:null},available:65});
 data.weights={Salary:5};
 assert.match(run('scoreDetails(job)'),/Unknown/);
 assert.match(run('reasonPanel(job)'),/Separate opening/);
 assert.doesNotMatch(run('reasonPanel(job)'),/<script>/);
 run("mode='live';sourcePage()");
 assert.match(el['#workspace'].innerHTML,/Publication window/);
 assert.match(run("feedRow()"),/SmartRecruiters/);
 assert.match(run("feedRow()"),/Ashby/);
 run('profilePage()');
 assert.match(el['#workspace'].innerHTML,/German level/);
 assert.match(el['#workspace'].innerHTML,/minimum_eur/);
});
test('track selection, private guide and research markup remain escaped',()=>{
 const {run,row}=views();
 row.variant={name:'Lead software engineer',focus:['Java'],summary:'Base',reason:'Your choice',highlights:[]};
 row.company_info={excerpts:['<bad>'],own:{text:'<script>alarm</script>'},web:{refs:[{title:'About',url:'https://example.invalid/info'}],segments:[{text:'<img onerror=bad>'},{ref:1}]}};
 row.practice=[{topic:'Test',question:'What did you do?',guide:'Think.',follow:'What next?'}];
 row.gap_plan=[{skill:'Terraform',level:'Required',action:'Try a change.'}];
 const output=run('studyTab()');
 assert.match(output,/Private guide/);
 assert.match(output,/Terraform/);
 assert.match(output,/https:\/\/example.invalid\/info/);
 assert.doesNotMatch(output,/<img|<script>|<bad>/);
 assert.equal('',run("sourceLink('javascript:test','bad')"));
 assert.match(run('kit()'),/Lead software engineer/);
});
test('answer controls require an allowed prompt',()=>{
 const {row,run}=views();
 row.reuse={allowed:['Describe a project'],auto:{'Describe a project':1},suggestions:{'Describe a project':[{}]}};
 assert.equal('',run("answerButtons(job,'Salary?',1)"));
 const text=run("answerButtons(job,'Describe a project',0)");
 assert.match(text,/Compare saved/);
 assert.match(text,/Approve for reuse/);
 assert.match(text,/Approved draft/);
});
test('library has five variants, private story labels and review states',()=>{
 const {run}=views();
 run("libraryData={records:[],approved:[],trends:[],variants:[]};libraryView='variants'");
 assert.match(run("libraryBody()"),/variants.zip/);
 assert.match(run("libraryView='records';libraryItem({custom:true,tags:[],text:'Sample',source:'Me'},0)"),/Private story/);
 assert.match(run("libraryView='approved';libraryItem({current:false,question:'Question',answer:'Old'},0)"),/Review again/);
 assert.match(run("libraryView='trends';libraryItem({count:2,required:1,skill:'Kafka',jobs:[]},0)"),/1 marked required/);
});
test('manual review offers application files without browser actions',()=>{
 const {row,run}=views();
 row.assist=null;row.url='https://www.linkedin.com/jobs/view/342';
 const screen=run("mode='live';landing(job,data.profile)");
 assert.match(screen,/Open LinkedIn/);
 assert.doesNotMatch(screen,/data-rv="start"/);
 assert.match(run("profileCard(job,data.profile)"),/document\/letter.pdf/);
 assert.doesNotMatch(run("profileCard(job,data.profile)"),/interview\.pdf/);
 row.assist='https://jobs.lever.co/board/uuid/apply';
 assert.match(run("landing(job,data.profile)"),/id="permit-review"/);
 assert.match(run("landing(job,data.profile)"),/data-rv="start" disabled/);
});
test('all suggestions start unchecked and unsupported answers stay manual',()=>{
 const {row,run}=views();
 row.field={label:'<img src="bad">',index:0,value:'Resume.pdf',category:'document',source:'Backend',kind:'file',suggestions:[]};
 const html=run('rvPreview(job.field)');
 assert.match(html,/Attach Resume.pdf/);
 assert.doesNotMatch(html,/checked|<img/);
 row.field.category='manual';
 row.field.suggestions=[{question:'Question',answer:'<script>alert</script>'}];
 const manual=run('rvPreview(job.field)');
 assert.doesNotMatch(manual,/rv-choice|<script>/);
 assert.match(manual,/Compare a similar answer/);
});
test('practice pages contain separate contacts, files and protected decisions',()=>{
 const {run}=views();
 assert.match(run('practiceFields(1,job)'),/Vorname/);
 assert.match(run('practiceFields(2,job)'),/accept=".docx"/);
 assert.match(run('practiceFields(3,job)'),/name="sponsorship"/);
 assert.doesNotMatch(run('practiceFields(3,job)'),/type="submit"/);
});
test('selection changes clear approval and require each attachment to be selected',()=>{
 const {run,el}=views();
 const fields=[{value:'0',checked:false,dataset:{doc:'false'}},{value:'1',checked:false,dataset:{doc:'true'}}];
 const display=el['#review-window'],fill={disabled:true};
 display.querySelectorAll=selector=>selector.includes(':checked')?fields.filter(f=>f.checked):fields;
 display.querySelector=()=>fill;
 run('reviewState={plan:{rows:[{category:"contact"},{category:"document"}]}};rvAction({dataset:{rv:"contacts"}})');
 assert.deepEqual(fields.map(x=>x.checked),[true,false]);
 assert.equal(fill.disabled,true);
 run('$("#rv-approval").checked=true;updateChoices(false)');
 assert.equal(fill.disabled,false);
 fields[1].checked=true;
 run('updateChoices(true)');
 assert.equal(el['#rv-approval'].checked,false);
 assert.equal(fill.disabled,true);
 assert.equal(el['#rv-selection'].textContent,'2 selected · 1 attachments');
 assert.deepEqual(JSON.parse(run('JSON.stringify(availableSelection())')),{selected:[0,1],documents:[1]});
});
test('a new screening question can be saved but cannot be selected for fill',()=>{
 const {run}=views();
 const html=run('rvPreview({label:"Describe a project.",category:"manual",importable:true,index:4,reason:"No exact approved answer"})');
 assert.match(html,/rv-new/);
 assert.doesNotMatch(html,/rv-choice/);
});
test('follow-up card escapes external text, labels guesses and marks overdue dates',()=>{
 const {run}=views();
 const html=run('followCard({id:3,suggestion:1,subject:"<img>",sender:"<script>",due:"2026-01-01",state:"Review",kind:"Interview"},"2026-12-01")');
 assert.match(html,/Overdue/);
 assert.match(html,/Suggested job/);
 assert.doesNotMatch(html,/<img>|<script>|Draft follow-up/);
});
test('follow-up navigation and archive filters',()=>{
 const {el,run}=views();
 run("page='followups';sidebar();header();reminders=[{id:1,subject:'Finished',state:'Done',due:'',job:1,kind:'Receipt'}];drawReminders()");
 assert.match(el['#sidebar'].innerHTML,/Follow-ups/);
 assert.match(el['#workspace'].innerHTML,/Load sample emails/);
 assert.doesNotMatch(el['#workspace'].innerHTML,/Finished/);
 run("reminderView='Archive';drawReminders()");
 assert.match(el['#workspace'].innerHTML,/Finished/);
 assert.match(el['#workspace'].innerHTML,/Draft follow-up/);
 run("mode='live';drawReminders()");
 assert.match(el['#workspace'].innerHTML,/Check Gmail/);
});
test('Today handles the initial load, no results, switches and optional integrations',()=>{
 const {run,el,data}=views();
 const p={priorities:[],review:[],interviews:[],last:{},actions:[],screened:0,decisions:{},date:'2026-12-18',runs:[],due:0,pending:0,count:0,employers:[],stats:{channels:[],employers:{},applied:0,interviews:0,offers:0,closed:0}};
 data.plan=p;
 run('sidebar();header();todaysPlan=data.plan;drawPlan()');
 assert.match(el['#top'].innerHTML,/Today/);
 assert.match(el['#workspace'].innerHTML,/Run demo workflow/);
 assert.match(el['#workspace'].innerHTML,/No roles clear/);
 assert.match(run("planResults(todaysPlan)"),/No recorded applications/);
 assert.match(run("planEmployers(todaysPlan)"),/compare employers/);
 run("mode='live';drawPlan()");
 assert.match(el['#workspace'].innerHTML,/Run full workflow/);
 run("sourcePage()");
 for(const key of ['use_preferences','reminders','inbox','reply_sync','download_csv','follow_days','export_brief']){
  assert.match(el['#workspace'].innerHTML,new RegExp('name="'+key+'"'));
 }
});
test('role and audit escape employer data and preserve required checks',()=>{
 const {run,row}=views();
 const unsafe='<img src=x onerror=alert(1)>';
 row.audit={total:3,coverage:33,covered:1,backed:0,missing:['A'],needs_example:['B'],items:[{term:unsafe,example:unsafe,level:'Listed',tier:'Core'}]};
 row.mobility={strength:2,signals:{Conditional:unsafe},action:unsafe,relocation_quote:unsafe,level:'Conditional'};
 row.mobility_question=unsafe;
 row.candidate={...row,why:[unsafe],focus:unsafe,visa:row.mobility,coverage:33,total:3,backed:0,example:unsafe,unanswered:2,reason:unsafe,gap:[unsafe],prompt:unsafe};
 const screen=run("auditBlock(job)+planRole(job.candidate)");
 assert.match(screen,/Visa evidence · 2\/3/);
 assert.match(screen,/2 employer question/);
 assert.match(screen,/Check first/);
 assert.doesNotMatch(screen,/<img/);
 assert.match(screen,/&lt;img/);
});
test('all summary tabs render a complete workflow without inserting raw mail or labels',()=>{
 const {run,row,data,el}=views();
 const unsafe='<script>alert("x")</script>';
 data.plan={date:'2026-12-18',priorities:[],review:[],decisions:{},screened:1,count:1,interviews:[1],due:1,pending:0,
  actions:[{id:1,kind:'Follow-up',subject:unsafe,due:'2026-10-05',job:1}],
  last:{stamp:new Date().toISOString(),duration:1,steps:[{name:unsafe,status:'Check'}],incoming:{files:0,enriched:0,added:0},sync:{added:1,skipped:0},mail:{added:3,duplicates:0},errors:[unsafe],exported:true},
  stats:{applied:1,interviews:1,offers:0,interview_rate:100,offer_rate:0,channels:[{name:unsafe}],employers:{}},runs:[],
  employers:[{name:unsafe,key:'x',roles:[row.id],locations:[unsafe],skills:[[unsafe,1]],process:[{text:unsafe,id:1}]}]};
 run('todaysPlan=data.plan');
 for(const name of ['Plan','Employers','Results']){
  run("planView='"+name+"';drawPlan()");
  assert.doesNotMatch(el['#workspace'].innerHTML,/<script>/);
  assert.match(el['#workspace'].innerHTML,/&lt;script&gt;/);
 }
});
