const allowed=u=>{try{const x=new URL(u);return x.origin==='https://chatgpt.com'&&/^\/dots\/[^/]+/.test(x.pathname)?x.origin+x.pathname:null}catch{return null}};
let host, hostReady=false, tabs=new Set(), storedIds=new Set(), inFlight=new Map();
function badge(t,detail){chrome.action.setBadgeText({text:t}).catch(()=>{});chrome.action.setTitle({title:detail ? 'Dot Local Reader: '+detail : 'Dot Local Reader: '+t}).catch(()=>{});}
function stopHost(){if(host){const p=host;host=null;p.disconnect();}}
function connect(){
 if(host)return host;
 hostReady=false;const p=chrome.runtime.connectNative('local.dotreader.preview');
 host=p;badge('...');
 p.onDisconnect.addListener(()=>{const cause=chrome.runtime.lastError?.message;if(host===p){host=null;hostReady=false;for(const q of inFlight.values())q.resolve({uncertain:true});badge('ERR',cause||'Local host disconnected');}});
 p.onMessage.addListener(x=>{if(host!==p)return;if(x?.state==='ready'){hostReady=true;badge('ON');}if(x?.state==='queued'||x?.state==='queue_full'){const q=inFlight.get(x.id);if(q){if(x.state==='queued'){if(hostReady)badge('ON');storedIds.add(x.id);if(storedIds.size>500)storedIds.delete(storedIds.values().next().value);}q.resolve(x.state==='queued');}}if(x?.state==='error')badge('ERR','Local voice engine did not start or synthesize');});
 p.postMessage({warm:true});
 return p;
}
chrome.action.onClicked.addListener(async tab=>{
 try{
  const page=allowed(tab.url);
  if(!page||!tab.id){badge('DOT');return;}
  if(!await chrome.permissions.request({origins:['https://chatgpt.com/*']})){badge('OFF');return;}
  const old=(await chrome.storage.local.get('page')).page;
  if(page===old&&host){
   await chrome.storage.local.remove('page');tabs.clear();stopHost();badge('OFF');return;
  }

  tabs.clear();stopHost();
  try{await chrome.scripting.unregisterContentScripts({ids:['shuangya-web']});}catch{}
  await chrome.scripting.registerContentScripts([{id:'shuangya-web',matches:[page+'*'],js:['content.js'],runAt:'document_idle',persistAcrossSessions:true}]);
  await chrome.storage.local.set({page});
  await chrome.scripting.executeScript({target:{tabId:tab.id},files:['content.js']});
 }catch(e){badge('ERR',e?.message||'Browser extension setup failed');}
});
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(m?.type!=='shuangya-reply'&&m?.type!=='shuangya-warm')return;
 (async()=>{
  const page=(await chrome.storage.local.get('page')).page;
  if(!page||allowed(s.url)!==page||s.frameId!==0||!Number.isInteger(s.tab?.id)){reply(false);return;}
  if(m.type==='shuangya-reply'&&(typeof m.id!=='string'||m.id.length>200||typeof m.text!=='string'||!m.text.trim()||m.text.length>12000)){reply(false);return;}
  try{
   tabs.add(s.tab.id);
   const port=connect();
   if(m.type!=='shuangya-reply'||storedIds.has(m.id)){reply(true);return;}
   let pending=inFlight.get(m.id);
   if(!pending){
    let resolve;
    const promise=new Promise(r=>{resolve=r;});
    let timer,retry;
    pending={promise,resolve:v=>{if(inFlight.get(m.id)===pending)inFlight.delete(m.id);clearTimeout(timer);clearTimeout(retry);resolve(v);}};
    inFlight.set(m.id,pending);
    retry=setTimeout(()=>{if(host===port&&inFlight.get(m.id)===pending){try{port.postMessage({id:m.id,text:m.text});}catch{}}},1600);
    timer=setTimeout(()=>{badge('ERR','No queue confirmation from local reader');pending.resolve({uncertain:true});},9000);
    try{port.postMessage({id:m.id,text:m.text});}catch{pending.resolve(false);}
   }
   reply(await pending.promise);
  }catch{badge('ERR');reply(false);}
 })();return true;
});
function stopTab(id){if(tabs.delete(id)&&!tabs.size){stopHost();badge('OFF');}}
chrome.tabs.onRemoved.addListener(stopTab);
chrome.tabs.onUpdated.addListener((id,change)=>{if(change.url)chrome.storage.local.get('page').then(x=>{if(allowed(change.url)!==x.page)stopTab(id);});});

async function restoreReader(){
 let page;
 try{
  ({page}=await chrome.storage.local.get('page'));
  if(!page||allowed(page)!==page)return;
  if(!await chrome.permissions.contains({origins:['https://chatgpt.com/*']})){badge('OFF');return;}
  const id='shuangya-web';
  const scripts=await chrome.scripting.getRegisteredContentScripts({ids:[id]});
  if(!scripts.length){
   try{
    await chrome.scripting.registerContentScripts([{id,matches:[page+'*'],js:['content.js'],runAt:'document_idle',persistAcrossSessions:true}]);
   }catch(e){
    if(!(await chrome.scripting.getRegisteredContentScripts({ids:[id]})).length)throw e;
   }
  }
  const list=await chrome.tabs.query({url:[page+'*']});
  for(const tab of list){
   if(allowed(tab.url)!==page||!Number.isInteger(tab.id))continue;
   if((await chrome.storage.local.get('page')).page!==page)return;
   try{await chrome.scripting.executeScript({target:{tabId:tab.id},files:['content.js']});}
   catch(e){if(!host)badge('ERR',e?.message||'Could not restore this Dot tab');}
  }
 }catch(e){if(page&&!host)badge('ERR',e?.message||'Could not restore the Dot reader');}
}
chrome.runtime.onStartup.addListener(()=>{restoreReader();});
chrome.runtime.onInstalled.addListener(()=>{restoreReader();});
