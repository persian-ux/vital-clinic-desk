'use strict';
const CACHE='vital-public-static-v1.0.0';
const ASSETS=['/static/app.css','/static/app.js','/static/icon.svg','/static/icons.svg','/static/icon-192.png','/static/icon-512.png','/static/offline.html','/static/fonts/NotoNaskhArabic-Regular.ttf'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)));self.skipWaiting();});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('vital-')&&k!==CACHE).map(k=>caches.delete(k)))));self.clients.claim();});
self.addEventListener('fetch',e=>{const url=new URL(e.request.url);if(e.request.method!=='GET'||url.origin!==self.location.origin)return;
 if(ASSETS.includes(url.pathname)&&!url.search)e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request)));
 else if(e.request.mode==='navigate')e.respondWith(fetch(e.request).catch(()=>caches.match('/static/offline.html')));
 // Authenticated HTML, APIs, files and transcripts are never written to Cache Storage.
});
