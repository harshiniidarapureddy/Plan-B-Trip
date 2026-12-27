'use strict';
const CACHE='plan-b-trip-shell-v2';
const SHELL=['/static/plans/pwa/offline.html','/static/plans/pwa/pwa.css','/static/plans/pwa/icon-192.png','/static/plans/pwa/icon-512.png'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('plan-b-trip-shell-')&&key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{const req=event.request,url=new URL(req.url);if(req.method!=='GET'||url.origin!==self.location.origin)return;if(url.pathname.startsWith('/static/plans/pwa/')){event.respondWith(caches.match(req).then(hit=>hit||fetch(req)));return;}if(req.mode==='navigate' && !navigator.onLine){
    event.respondWith(fetch(req).catch(()=>caches.match('/static/plans/pwa/offline.html')));
}});
