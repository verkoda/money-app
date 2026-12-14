"use strict";
// Cache only the public repository's static shell. Never intercept API,
 // exports, POST requests, arbitrary URLs, or authenticated ledger data.
const VERSION="0.0.34";
const PREFIX="reserve-shell-";
const CACHE=PREFIX+VERSION;
const versioned=path=>path+"?v="+VERSION;
const HTML=versioned("/index.html");
const ASSETS=new Set([
  "/style.css","/app.js","/assets/reserve-icon.svg","/assets/patina-glass.svg",
  "/assets/blackened-copper.png","/assets/icon-180.png","/assets/manrope.ttf",
  "/assets/inter.ttf"
].map(versioned));
async function populate(){
  const cache=await caches.open(CACHE);
  await cache.addAll([HTML,...ASSETS].map(path=>new Request(path,{cache:"no-store",credentials:"same-origin"})));
}
self.addEventListener("install",event=>event.waitUntil((async()=>{
  try{await populate();}catch(_){} // Push still works if shell prefetch fails.
  await self.skipWaiting();
})()));
self.addEventListener("activate",event=>event.waitUntil((async()=>{
  try{
    for(const name of await caches.keys()){
      if(name.startsWith(PREFIX)&&name!==CACHE)await caches.delete(name);
    }
  }catch(_){}
  await self.clients.claim();
})()));
self.addEventListener("message",event=>{
  const type=event.data?.type;
  if(type!=="prime-shell"&&type!=="repair-shell")return;
  event.waitUntil((async()=>{
    const port=event.ports?.[0];
    try{
      if(type==="prime-shell"){
        const cache=await caches.open(CACHE);
        if(!await cache.match(HTML))await populate();
      }else{
        await populate(); // addAll is atomic; a failed refresh keeps the existing cache.
        for(const name of await caches.keys()){
          if(name.startsWith(PREFIX)&&name!==CACHE)await caches.delete(name);
        }
      }
      port?.postMessage({ok:true});
    }catch(_){port?.postMessage({ok:false});}
  })());
});
self.addEventListener("fetch",event=>{
  const request=event.request,url=new URL(request.url);
  if(request.method!=="GET"||url.origin!==self.location.origin)return;
  const key=url.pathname+url.search;
  if(request.mode==="navigate"&&(key==="/"||key==="/index.html")){
    // Always respect a real server response, including 403 and 503.
    // Only a network failure can fall back to the data-free shell.
    event.respondWith((async()=>{
      try{return await fetch(request,{cache:"no-store"});}
      catch(error){
        const cache=await caches.open(CACHE);
        const shell=await cache.match(HTML);
        if(shell)return shell;
        throw error;
      }
    })());
    return;
  }
  if(!ASSETS.has(key))return;
  event.respondWith((async()=>{
    let cache;
    try{
      cache=await caches.open(CACHE);
      const hit=await cache.match(key);
      if(hit)return hit;
    }catch(_){}
    const response=await fetch(request,{cache:"no-store"});
    if(cache&&response.ok&&!response.redirected){
      try{await cache.put(key,response.clone());}catch(_){}
    }
    return response;
  })());
});
self.addEventListener("push",event=>{
  let data={};
  try{data=event.data?.json()||{};}catch(_){}
  const title=typeof data.title==="string"?data.title.slice(0,100):"RESERVE";
  const body=typeof data.body==="string"?data.body.slice(0,800):"Open RESERVE to review.";
  event.waitUntil(self.registration.showNotification(title,{
    body,tag:typeof data.tag==="string"?data.tag.slice(0,80):"reserve",
    icon:"/assets/icon-192.png"
  }));
});
self.addEventListener("notificationclick",event=>{
  event.notification.close();
  event.waitUntil((async()=>{
    const windows=await self.clients.matchAll({type:"window",includeUncontrolled:true});
    const client=windows.find(c=>new URL(c.url).origin===self.location.origin);
    if(client){await client.focus();return;}
    await self.clients.openWindow("/");
  })());
});
