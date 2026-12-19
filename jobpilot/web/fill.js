/* The same capture runs on an isolated, supported form or a local practice panel.
   Never call click, submit, focus, navigation or fetch. The caller supplies the exact URL. */
function captureJobPilotPage(expected, root) {
  'use strict';
  root = root || document;
  const here = () => window.top === window && location.href === expected;
  if (!here()) throw new Error('Application address changed.');
  const clean = (s,max) => String(s || '').replace(/\s+/g,' ').trim().slice(0,max);
  const excluded = el => el.disabled || el.readOnly ||
    el.matches(':disabled') || el.closest('[hidden],[inert],[aria-hidden="true"],[aria-disabled="true"]') ||
    !el.isConnected || !el.getClientRects().length ||
    (el.checkVisibility && !el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) ||
    getComputedStyle(el).visibility !== 'visible' ||
    Number(getComputedStyle(el).opacity) === 0;
  // A wrapping label may include a textarea's default value or every option in a list.
  // Read text nodes outside of controls without cloning any page elements.
  function caption(node) {
    if (!node || /^(INPUT|TEXTAREA|SELECT|OPTION|BUTTON|SCRIPT|STYLE|NOSCRIPT)$/.test(node.tagName)) return '';
    if (!node.childNodes?.length) return node.nodeType===8 ? '' : node.textContent || '';
    return Array.from(node.childNodes,caption).join('');
  }
  function labelOf(el) {
    const direct = Array.from(el.labels || []).map(caption).join(' ').trim();
    const names = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean)
      .map(id=>caption(document.getElementById(id))).join(' ').trim();
    return clean(direct || names || el.getAttribute('aria-label'),550);
  }
  function discover(){
    const nodes = [...root.querySelectorAll('input,textarea,select')];
    const result=[];
    for (const node of nodes) {
      const kind = node.tagName==='TEXTAREA'?'textarea':node.tagName==='SELECT'?'select':node.type;
      if (['hidden','password','button','submit','reset','image'].includes(kind) || excluded(node)) continue;
      const form = node.form || node.closest('[role="form"]');
      const label=labelOf(node);
      // Never look at password values, copy existing text, or infer meaning from surrounding prose.
      const blocked = !form || !root.contains(form) || !!form.querySelector('input[type="password"]') ||
        !!node.closest('nav,header,footer,[role="search"]') ||
        node.getAttribute('role')==='combobox' || node.hasAttribute('list') ||
        node.getAttribute('aria-autocomplete')==='list' || !!node.multiple ||
        (form.action && new URL(form.action,expected).origin !== location.origin) ||
        (node.autocomplete||'').includes('one-time-code') || label.length>=550;
      const occupied=kind==='file'?!!node.files?.length:
        (kind==='radio'||kind==='checkbox')?node.checked:!!String(node.value||'');
      const meta={
        kind, label, name:clean(node.name,200), ident:clean(node.id,200),
        hint:clean(node.placeholder,200), autocomplete:clean(node.autocomplete,90),
        required:!!node.required || node.getAttribute('aria-required')==='true' || /\*\s*$/.test(label),
        occupied:!!occupied, accept:clean(node.accept,450), maxlength:node.maxLength??-1,
        blocked:!!blocked
      };
      result.push({node,form,meta,action:form?.action||""});
      if(result.length>120)throw new Error('Too many fields. Complete this page manually.');
    }
    return result;
  }
  const seen=discover();
  const fields=seen.map(x=>x.meta);
  let used=false;
  const stillSame=(current,i)=>current[i] && current[i].node===seen[i].node &&
      current[i].form===seen[i].form && current[i].action===seen[i].action && JSON.stringify(current[i].meta)===JSON.stringify(fields[i]);
  function intact(){
    if(used||!here()) return false;
    const current=discover();
    return current.length===seen.length && seen.every((_,i)=>stillSame(current,i));
  }
  function apply(writes){
    if(!intact())throw new Error('Rescan the current page.');
    used=true;
    const seenKeys=new Set();
    for(const w of writes){
      const meta=fields[w.index];
      if(!Number.isInteger(w.index)||!meta||seenKeys.has(w.index)||meta.blocked||meta.occupied)
        throw new Error('Unavailable or duplicate control.');
      seenKeys.add(w.index);
      if(w.file){
        if(meta.kind!=='file'||!(/^(Resume|Cover_Letter)\.(pdf|docx)$/).test(w.file.name))
          throw new Error('Unsupported attachment.');
      }else if(!['text','email','tel','url','textarea'].includes(meta.kind)||typeof w.text!=='string'||
          (meta.maxlength>=0 && w.text.length>meta.maxlength)){
        throw new Error('Unsupported text field.');
      }
    }
    const changed=[],skipped=[];
    for(const w of writes){
      const i=w.index, el=seen[i].node;
      try{
        if(!here() || !stillSame(discover(),i)){skipped.push(i);continue}
        if(w.file){
          const dt=new DataTransfer();
          const bytes=Uint8Array.from(atob(w.file.data), ch=>ch.charCodeAt(0));
          dt.items.add(new File([bytes],w.file.name,{type:w.file.mime}));
          el.files=dt.files;
        }else{
          const proto=fields[i].kind==='textarea'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
          Object.getOwnPropertyDescriptor(proto,'value').set.call(el,w.text);
        }
        el.dispatchEvent(new Event('input',{bubbles:true}));
        el.dispatchEvent(new Event('change',{bubbles:true}));
        if(w.file ? el.files?.[0]?.name===w.file.name : el.value===w.text)changed.push(i);
        else skipped.push(i);
      }catch{skipped.push(i)}
    }
    return {changed,skipped};
  }
  return {fields,intact,apply};
}
