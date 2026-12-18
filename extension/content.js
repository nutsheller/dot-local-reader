(() => {
 if (window.top!==window||globalThis.__shuangyaReader) return;
 globalThis.__shuangyaReader=true;
 const sel='article.message-row .message-body[data-message-id]';
 let route,anchor,timer,scanning=false,generation=0;
 const seen=new Set(),pending=new Map();
 const current=()=>location.origin+location.pathname;
 function schedule(){if(timer!==undefined)return;timer=setTimeout(()=>{timer=undefined;scan().catch(()=>{});},350);}
 function remember(id){if(seen.has(id))seen.delete(id);seen.add(id);if(seen.size>1400)seen.delete(seen.values().next().value);}
 function reset(){generation++;seen.clear();pending.clear();anchor=undefined;}
 async function scan(){
  if(scanning){schedule();return;}scanning=true;
  try{
   const url=current(), saved=(await chrome.storage.local.get('page')).page;
   if(url!==saved){if(route!==undefined){route=undefined;reset();}return;}
   if(route!==url){route=url;reset();chrome.runtime.sendMessage({type:'shuangya-warm'}).catch(()=>{});}
   const rows=Array.from(document.querySelectorAll(sel));
   if(!rows.length)return;
   const ids=rows.map(r=>r.dataset.messageId);
   let boundary=anchor?ids.lastIndexOf(anchor):-1;
   if(boundary<0&&anchor){
    for(let i=ids.length-1;i>=0;i--){if(seen.has(ids[i])){boundary=i;break;}}
   }
   // No overlap means the visible history changed completely. Treat it as a baseline.
   // Never read a whole pane of historical messages on startup or on a scroll.
   if(boundary<0){for(const id of ids)remember(id);anchor=ids.at(-1);}
   else{
    const now=Date.now();
    for(let i=boundary+1;i<rows.length;i++){
     const body=rows[i],id=ids[i],article=body.closest('article.message-row');
     if(!seen.has(id)&&!article?.classList.contains('self'))pending.set(id,{body,at:now,retry:0});
     remember(id);
    }
    anchor=ids.at(-1);
   }
   const latest=new Map(rows.map((row,i)=>[ids[i],row]));
   const epoch=generation;
   for(const [id,p] of pending){
    if(epoch!==generation||current()!==url)break;
    if(Date.now()-p.at>30000){pending.delete(id);continue;}
    const body=latest.get(id)??p.body;
    const raw=body.querySelector('.message-text')?.innerText.trim();
    if(!raw)continue; // An image, card or incomplete bubble cannot block later text.
    const text=raw.slice(0,12000);
    try{
     const result=await chrome.runtime.sendMessage({type:'shuangya-reply',id,text});
     if(result===true||result?.accepted||result?.uncertain)pending.delete(id);
     else if(++p.retry>=4)pending.delete(id);
    }catch{if(++p.retry>=4)pending.delete(id);}
   }
  }finally{scanning=false;}
 }
 chrome.storage.onChanged.addListener(schedule);
 new MutationObserver(schedule).observe(document.body,{subtree:true,childList:true,characterData:true});
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)schedule();});
 setInterval(schedule,1800);
 schedule();
})();
