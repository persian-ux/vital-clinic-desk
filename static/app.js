'use strict';
(() => {
 const toggle=document.querySelector('#sidebar-toggle'), side=document.querySelector('#sidebar'), overlay=document.querySelector('#overlay');
 const mobile=()=>matchMedia('(max-width:900px)').matches;
 const setDrawer=open=>{document.body.classList.toggle('sidebar-mobile-open',open);if(overlay)overlay.hidden=!open;if(toggle)toggle.setAttribute('aria-expanded',String(open));if(side){side.inert=mobile()&&!open;}if(open)side?.querySelector('a')?.focus();else toggle?.focus();};
 if(toggle){
  try { if(localStorage.getItem('vital.sidebar')==='closed')document.body.classList.add('sidebar-closed'); }catch(_){}
  const refresh=()=>{if(mobile()){setDrawer(false);}else{document.body.classList.remove('sidebar-mobile-open');overlay.hidden=true;side.inert=document.body.classList.contains('sidebar-closed');toggle.setAttribute('aria-expanded',String(!side.inert));}};
  toggle.addEventListener('click',()=>{if(mobile())setDrawer(!document.body.classList.contains('sidebar-mobile-open'));else{const closed=document.body.classList.toggle('sidebar-closed');side.inert=closed;toggle.setAttribute('aria-expanded',String(!closed));try{localStorage.setItem('vital.sidebar',closed?'closed':'open');}catch(_){}}});
  overlay?.addEventListener('click',()=>setDrawer(false));
  document.addEventListener('keydown',e=>{if(!document.body.classList.contains('sidebar-mobile-open'))return;if(e.key==='Escape')setDrawer(false);if(e.key==='Tab'){const focusable=[toggle,...side.querySelectorAll('a,button,select')].filter(x=>!x.disabled);const first=focusable[0],last=focusable.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}});
  matchMedia('(max-width:900px)').addEventListener('change',refresh);refresh();
 }
 document.querySelectorAll('[data-print]').forEach(b=>b.addEventListener('click',()=>window.print()));
 const slotHelper=document.querySelector('[data-slot-endpoint]');
 if(slotHelper){document.querySelector('#find-slots').addEventListener('click',async e=>{
  const result=document.querySelector('#slot-results'), start=document.querySelector('#id_start'), button=e.currentTarget;
  const data=new URLSearchParams();['branch','doctor','service','room'].forEach(k=>{const field=document.querySelector('#id_'+k);if(field?.value)data.set(k,field.value);});data.set('date',start.value.slice(0,10));result.textContent='Checking available times…';button.disabled=true;
  try{const resp=await fetch(slotHelper.dataset.slotEndpoint+'?'+data,{headers:{Accept:'application/json'}});const body=await resp.json();if(!resp.ok)throw Error(body.error||'Choose a branch, clinician, service and date first.');result.replaceChildren();if(!body.slots.length)result.textContent='No available times for these details. Try another date or clinician.';body.slots.forEach(slot=>{const b=document.createElement('button');b.type='button';b.textContent=slot.label;b.addEventListener('click',()=>{start.value=slot.value.slice(0,16);result.querySelectorAll('button').forEach(x=>x.classList.remove('selected'));b.classList.add('selected');});result.append(b);});}
  catch(err){result.textContent=err.message||'Unable to contact the clinic server.';}finally{button.disabled=false;}
 });}
 const widget=document.querySelector('[data-chat-url]');
 if(widget){const feed=document.querySelector('#chat-messages'),form=document.querySelector('#chat-form'),input=document.querySelector('#chat-input'),handover=document.querySelector('#handover-form');
  const bubble=(text,role)=>{const p=document.createElement('p');p.className='chat-bubble '+role;p.textContent=text;p.dir='auto';feed.append(p);feed.scrollTop=feed.scrollHeight;};
  const send=async(payload)=>{const csrf=form.querySelector('[name=csrfmiddlewaretoken]').value;try{const r=await fetch(widget.dataset.chatUrl,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(payload)});const data=await r.json();if(!r.ok)throw Error(data.error||'Reception is available to help. Please try again.');bubble(data.answer,'assistant');if(data.action==='handover')handover.hidden=false;if(data.action==='booking'){const a=document.createElement('a');a.href='#id_branch';a.textContent='Choose appointment details ↑';a.className='button secondary';feed.append(a);}return true;}catch(e){bubble(e.message||'The server is unreachable. Your message has not been submitted.','assistant');return false;}};
  form.addEventListener('submit',async e=>{e.preventDefault();const value=input.value.trim();if(!value)return;const button=form.querySelector('button');button.disabled=true;bubble(value,'user');input.value='';await send({message:value});button.disabled=false;input.focus();});
  document.querySelector('#handover-button').addEventListener('click',async e=>{const contact=document.querySelector('#handover-contact').value.trim();if(!contact){document.querySelector('#handover-contact').focus();return;}e.currentTarget.disabled=true;const ok=await send({message:'Please contact me',handover:true,contact});e.target.disabled=false;if(ok)handover.hidden=true;});
 }
 if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
 window.addEventListener('offline',()=>{if(document.querySelector('.offline-message'))return;const box=document.createElement('div');box.className='notice warning offline-message';box.setAttribute('role','status');box.textContent='Connection interrupted. Changes are saved only when the clinic server confirms them.';document.body.append(box);});window.addEventListener('online',()=>document.querySelector('.offline-message')?.remove());
})();
