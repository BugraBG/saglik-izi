/* Sağlık İzi – service worker (ağ öncelikli, çevrimdışıyken önbellek) */
const CACHE = 'saglik-izi-v15';
const DOSYALAR = [
  './',
  'index.html',
  'hekim-giris.html',
  'dashboard.html',
  'ayarlar.html',
  'hekim.html',
  'doktor-ozeti.html',
  'css/style.css',
  'js/mock-data.js',
  'js/api-service.js',
  'js/app.js',
  'js/hesap.js',
  'js/vendor/chart.umd.min.js',
  'manifest.json',
  'icons/icon.svg',
  'icons/icon-192.png',
  'icons/icon-512.png'
];

self.addEventListener('install', (e) => {
  // [Backend bağlantısı] cache: 'reload' → kurulumda tarayıcının HTTP önbelleğindeki eski kopyalar alınmaz
  e.waitUntil(caches.open(CACHE)
    .then((c) => c.addAll(DOSYALAR.map((f) => new Request(f, { cache: 'reload' }))))
    .then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((adlar) => Promise.all(adlar.filter((a) => a !== CACHE).map((a) => caches.delete(a))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const istek = e.request;
  if (istek.method !== 'GET' || new URL(istek.url).origin !== self.location.origin) return;

  e.respondWith(
    // [Backend bağlantısı] cache: 'no-cache' → her seferinde sunucuya sorulur (değişmediyse 304, hızlı);
    // yoksa tarayıcı önbelleği eski JS dosyasını sorgusuz verebiliyordu
    fetch(istek, { cache: 'no-cache' })
      .then((yanit) => {
        if (yanit.ok) {
          const kopya = yanit.clone();
          e.waitUntil(caches.open(CACHE).then((c) => c.put(istek, kopya)));
        }
        return yanit;
      })
      .catch(() => caches.match(istek).then((y) => y || Response.error()))
  );
});
