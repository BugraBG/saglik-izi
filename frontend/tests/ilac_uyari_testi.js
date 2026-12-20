// Çevrimdışı (simülasyon) ilaç uyarıları, backend kurallarıyla aynı: node frontend/tests/ilac_uyari_testi.js  (bağımlılık yok)
const assert = require('assert');
const depo = {};
global.window = global;
global.localStorage = { getItem: (k) => (k in depo ? depo[k] : null), setItem: (k, v) => { depo[k] = String(v); }, removeItem: (k) => { delete depo[k]; } };
const D = require(require('path').join(__dirname, '..', 'js', 'mock-data.js'));
let gecen = 0;
const test = (ad, f) => { f(); gecen += 1; console.log('  GEÇTİ ', ad); };
const idler = (p) => D.ilacUyarilari(p).map((u) => u.id);
const temizle = (p) => ['ibuprofen', 'naproksen', 'spironolakton', 'amoksisilin', 'parasetamol', 'propranolol']
  .forEach((i) => D.ekIlacAyarla(p, i, false));

test('ramipril + spironolakton + ibuprofen: üçlü kombinasyon uyarısı, spironolakton varsayım notuyla', () => {
  temizle('SNT-0045');
  D.ekIlacAyarla('SNT-0045', 'spironolakton', true);
  D.ekIlacAyarla('SNT-0045', 'ibuprofen', true);
  const u = D.ilacUyarilari('SNT-0045').find((x) => x.id === 'uclu-bobrek');
  assert.ok(u && u.duzey === 'Yüksek');
  assert.ok(u.klinikBaslik.includes('Spironolakton') && u.klinikBaslik.includes('İbuprofen') && u.klinikBaslik.includes('Ramipril'));
  assert.ok(u.klinikMetin.includes('1,31') && u.klinikMetin.includes('varsayımla'));
  const k = D.ilacUyarilari('SNT-0045').find((x) => x.id === 'k-tutucu');
  assert.ok(k.klinikMetin.includes('NSAİİ') && k.klinikMetin.includes('ACE inhibitörü') && k.klinikMetin.includes('K+ takviyesi'));
});
test('ikili birliktelikte (ramipril + ibuprofen) üçlü uyarı yok', () => {
  temizle('SNT-0045');
  D.ekIlacAyarla('SNT-0045', 'ibuprofen', true);
  assert.ok(!idler('SNT-0045').includes('uclu-bobrek') && idler('SNT-0045').includes('nsaii-tansiyon'));
});
test('böbrek izlem uyarısının klinik başlığı backend ile aynı', () => {
  temizle('SNT-0045');
  const b = D.ilacUyarilari('SNT-0045').find((x) => x.id === 'bobrek');
  assert.strictEqual(b.klinikBaslik, 'Renal izlem: Ramipril');
});
test('spironolakton tek başına (ACEi/ARB/K+/NSAİİ yok) uyarı üretmez', () => {
  temizle('SNT-0082');
  D.ekIlacAyarla('SNT-0082', 'spironolakton', true);
  assert.ok(!idler('SNT-0082').includes('k-tutucu') && !idler('SNT-0082').includes('uclu-bobrek'));
  temizle('SNT-0082');
});
console.log(`OK ${gecen}/4`);
