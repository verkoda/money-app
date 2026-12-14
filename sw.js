"use strict";
// Push only. No fetch handler, offline cache, or storage of financial records.
self.addEventListener("install",event=>event.waitUntil(self.skipWaiting()));
self.addEventListener("activate",event=>event.waitUntil(self.clients.claim()));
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
