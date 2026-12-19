// A tiny in-memory DOM exercises the exact page function used in the Playwright driver.
// No browser, site, account or personal data is involved.
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'..','jobpilot','web','fill.js'),'utf8');
function fixture(){
  const location={origin:'https://example.invalid',href:'https://example.invalid/jobs/1'};
  const form={querySelector(){return null},action:location.href};
  const window={};window.top=window;
  const inputs=[];
  const document={querySelectorAll(){return inputs},contains(obj){return obj===form},getElementById(){return null}};
  class Control{
    constructor(label,type,value='',attrs={}){
      Object.assign(this,{labels:[{textContent:label}],form,type,value,attrs,tagName:'INPUT',isConnected:true,files:[],events:[]});
      if(type==='textarea')this.tagName='TEXTAREA';
    }
    get value(){return this.v}
    set value(v){this.v=v}
    getClientRects(){return [1]}
    getAttribute(k){return this.attrs[k]||null}
    hasAttribute(k){return k in this.attrs}
    closest(){return null}
    matches(){return false}
    dispatchEvent(e){this.events.push(e.type)}
  }
  class Transfer{
    constructor(){this.files=[];this.items={add:f=>this.files.push(f)}}
  }
  const ctx=vm.createContext({window,location,document,Event,File,DataTransfer:Transfer,atob,URL,
    getComputedStyle:()=>({visibility:'visible',opacity:'1'}),HTMLInputElement:Control,HTMLTextAreaElement:Control});
  const capture=vm.runInContext('('+source+')',ctx);
  const add=(...args)=>{const el=new Control(...args);inputs.push(el);return el};
  return {add,inputs,window,location,form,capture:()=>capture(location.href),raw:capture};
}
test('scan carries labels only, excludes hidden and password inputs',()=>{
  const f=fixture();f.add('Full name','text','not sent');f.add('Salary','number');
  f.add('Secret','password','never read');f.add('Hidden','hidden','private');f.add('Inactive','text').disabled=true;
  const shot=f.capture();
  assert.equal(shot.fields.length,2);assert.equal(shot.fields[0].occupied,true);
  assert.doesNotMatch(JSON.stringify(shot.fields),/not sent|never read|private|Hidden|Secret/);
});
test('only the approved subset changes, inputs dispatch events and the token cannot be reused',()=>{
  const f=fixture();const a=f.add('Full name','text'),b=f.add('Email','email'),c=f.add('Question','textarea');
  const shot=f.capture();const writes=[{index:0,text:'Alex'},{index:2,text:'A reviewed answer'}];
  assert.equal(shot.apply(writes).changed.length,2);
  assert.equal(a.value,'Alex');assert.equal(b.value,'');assert.equal(c.value,writes[1].text);
  assert.deepEqual(a.events,['input','change']);assert.throws(()=>shot.apply(writes),/Rescan/);
});
test('new page, new field or existing value invalidates a review',()=>{
  for(const mutate of [(f,n)=>n.value='user entry',(f,n)=>n.labels[0].textContent='Different',
    (f,n)=>n.disabled=true,(f,n)=>n.isConnected=false,(f,n)=>f.location.href+='#step2',
    (f,n)=>f.inputs.splice(0,1,new n.constructor('Email','email')),(f,n)=>f.add('Another','text')]){
    const f=fixture(),n=f.add('Email','email'),shot=f.capture();
    mutate(f,n);
    assert.equal(shot.intact(),false);assert.throws(()=>shot.apply([{index:0,text:'alex@example.invalid'}]),/Rescan/);
    assert.equal(n.events.length,0);
  }
});
test('top-level guard, wrong address, password form and cross-origin form action',()=>{
  const f=fixture();f.add('Email','email');
  assert.throws(()=>f.raw('https://example.invalid/jobs/other'),/address changed/);
  f.window.top={};assert.throws(()=>f.capture(),/address changed/);
  f.window.top=f.window;f.form.querySelector=()=>true;
  assert.equal(f.capture().fields[0].blocked,true);
  f.form.querySelector=()=>false;f.form.action='https://other.invalid';
  assert.equal(f.capture().fields[0].blocked,true);
});
test('a form re-render midway produces a partial result without retry',()=>{
  const f=fixture();const first=f.add('First name','text'),last=f.add('Last name','text');
  first.dispatchEvent=()=>{last.value='changed by portal'};
  const report=f.capture().apply([{index:0,text:'Alex'},{index:1,text:'Morgan'}]);
  assert.equal(report.changed.length,1);assert.equal(report.skipped[0],1);
  assert.equal(last.value,'changed by portal');
});
test('file input accepts only a permitted document name and retains prefilled files',()=>{
  const f=fixture();const resume=f.add('Lebenslauf','file');
  const payload={index:0,file:{name:'PRIVATE_Interview_Guide.pdf',mime:'application/pdf',data:'SGVsbG8='}};
  assert.throws(()=>f.capture().apply([payload]),/Unsupported attachment/);
  payload.file.name='Resume.pdf';const report=f.capture().apply([payload]);
  assert.equal(report.changed.length,1);assert.equal(resume.files[0].name,'Resume.pdf');
  assert.equal(f.capture().fields[0].occupied,true);
  assert.throws(()=>f.capture().apply([payload]),/Unavailable/);
});
test('invalid or duplicate writes are rejected before any changes',()=>{
  const f=fixture(),field=f.add('Email','email');f.add('Consent','checkbox');
  assert.throws(()=>f.capture().apply([{index:0,text:'a'},{index:1,text:'yes'}]));
  assert.throws(()=>f.capture().apply([{index:0,text:'a'},{index:0,text:'b'}]));
  assert.equal(field.value,'');
});
test('wrapping labels never expose existing textarea contents or select options',()=>{
  const f=fixture(),area=f.add('Details','textarea','job notes');
  area.labels=[{tagName:'LABEL',childNodes:[{nodeType:3,textContent:'Describe a project.'},
      {tagName:'TEXTAREA',textContent:'job notes'}, {tagName:'SELECT',textContent:'personal option'}]}];
  const fields=f.capture().fields;
  assert.equal(fields[0].label,'Describe a project.');
  assert.doesNotMatch(JSON.stringify(fields),/job notes|personal option/);
});
test('whitespace, hidden ancestors and a changed form also block writes',()=>{
  const f=fixture(),n=f.add('Email','email');
  n.checkVisibility=()=>false;
  assert.equal(f.capture().fields.length,0);
  n.checkVisibility=()=>true;
  let shot=f.capture();
  n.value=' ';
  assert.equal(shot.intact(),false);
  n.value='';
  shot=f.capture();f.form.action+='/step/2';
  assert.equal(shot.intact(),false);
});
