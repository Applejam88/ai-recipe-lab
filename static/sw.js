const cacheName='recipe-lab-v4.1'
const files=['/','/static/site.js','/static/style.css','/static/art.js','/static/app.webmanifest','/static/icon.svg','/static/icon-192.png','/static/icon-512.png','/api/catalog']
self.oninstall=e=>e.waitUntil(caches.open(cacheName).then(c=>c.addAll(files)).then(()=>self.skipWaiting()))
self.onactivate=e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('recipe-lab-')&&k!==cacheName).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))
self.onfetch=e=>{let u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin||!files.includes(u.pathname))return
e.respondWith(fetch(e.request).then(async r=>{if(r.ok)await (await caches.open(cacheName)).put(u.pathname,r.clone());return r}).catch(()=>caches.match(u.pathname)))}
