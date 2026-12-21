/* Sağlık İzi – service worker (ağ öncelikli, çevrimdışıyken önbellek) */
const CACHE = 'saglik-izi-v32';   // v32: acil erişim formu ve şeridi, alerji yoksa nötr kutu, risk listesi başlığı (hekim.html, app.js, api-service.js, style.css); v31: tedavi izlemi sunucudan, erişim geçmişinde ret/hata ve tarihsiz kayıt metinleri (api-service.js, mock-data.js, app.js, gecmis-ui.js); v30: erişim geçmişinde acil erişim metinleri (gecmis-ui.js); v29: erişim geçmişinde fhir_risk metni (gecmis-ui.js); v28: yeni tarama adlarının sade karşılıkları (mock-data.js); v27: ARB, üçlü kombinasyon ve spironolakton kuralları (mock-data.js); v26: FHIR hatası OperationOutcome olarak okunur (api-service.js); v25: /api ve /mock yanıtları önbelleğe hiç alınmaz (sw.js); v24: hekim sorgu etiketi canlı modda 'Hastayı aç' (hekim.html, app.js), api-service.js yorumu; v23: hasta aramasi POST (api-service.js); v22: Brier 5 basamak (app.js); v21: SHAP açıklamaları ve tek sütun düzeni (app.js, style.css); v20: yönlü SHAP bölümü ve model notu (app.js, mock-data.js, style.css); v19: denetim bölümü (gecmis-ui.js, mock-gecmis.js, api-service.js, mock-data.js, dashboard.html); v18: sağlık geçmişi (gecmis-ui.js, mock-gecmis*.js); v17: arayüz yenileme (style.css, ui-fx.js, HTML'ler); v16: canlı risk analizi (api-service.js, mock-data.js, app.js, dashboard.html değişti)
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
  'js/gecmis-ui.js',
  'js/mock-gecmis.js',
  'js/mock-gecmis-veri.js',
  'js/app.js',
  'js/hesap.js',
  'js/ui-fx.js',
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

// Sağlık verisi taşıyan yollar: API aynı adresten sunulsa bile Cache Storage'a yazılmaz (bu önbellek HTTP no-store'a uymaz)
const SAGLIK_VERISI = /^\/(api|mock)\//;

self.addEventListener('fetch', (e) => {
  const istek = e.request;
  const adres = new URL(istek.url);
  if (istek.method !== 'GET' || adres.origin !== self.location.origin || SAGLIK_VERISI.test(adres.pathname)) return;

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
