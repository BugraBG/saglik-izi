// Simülasyon (USE_MOCK_DATA=true) geçmiş katmanı testi: node frontend/tests/mock_gecmis_testi.js  (bağımlılık yok)
const assert = require('assert');
const depo = {};
global.window = global;
global.localStorage = { getItem: (k) => (k in depo ? depo[k] : null), setItem: (k, v) => { depo[k] = String(v); }, removeItem: (k) => { delete depo[k]; } };
const yol = (d) => require('path').join(__dirname, '..', 'js', d);
const D = require(yol('mock-data.js'));
require(yol('mock-gecmis-veri.js'));
require(yol('mock-gecmis.js'));
const M = window.SaglikIziGecmisMock;
let gecen = 0;
const test = (ad, f) => { f(); gecen += 1; console.log('  GEÇTİ ', ad); };
const hepsiniAc = () => {
  const t = {};
  for (let i = 1; i < 400; i++) { const id = 'SNT-' + String(i).padStart(4, '0'); try { D.aileKatilimiAyarla(id, true); M.tedaviOnayiAyarla(id, true); } catch (e) { /* yok */ } }
};
const hamMetin = () => JSON.stringify(M.aileGecmisi('SNT-0045'));

test('hasta aile analizine katılmıyorsa akraba verisi yok (G = 0)', () => {
  D.aileKatilimiAyarla('SNT-0045', false);
  const a = M.aileGecmisi('SNT-0045');
  assert.strictEqual(a.gruplar.length, 0);
  const kd = M.kararDestek('SNT-0045');
  assert.ok(kd.bolumler.kalitsal_riskler.some((m) => m.metin.includes('G = 0')));
  assert.ok(!kd.bolumler.tedavi_gecmisi_bulgulari.some((m) => m.metin.startsWith('Ailede ')));
});
test('tüm onaylar açıkken akraba verisi gelir; kimlik/anahtar sızmaz', () => {
  hepsiniAc();
  const a = M.aileGecmisi('SNT-0045');
  assert.ok(a.gruplar.length > 0);
  const ham = hamMetin();
  for (const yasak of ['"_id"', '"_k"', '"_tedavi_onayi"', 'SNT-01', 'SNT-02', 'Hasan', 'Gül']) assert.ok(!ham.includes(yasak), yasak);   // kisi_id (hastanın kendisi) serbest
  assert.ok(!('aile_analizine_katilan' in a.izin) && !('gosterilmeyen' in a.izin) && !('yakin_sayisi_1_3_derece' in a.izin));
  assert.ok(!/\d{4}-\d{2}-\d{2}/.test(JSON.stringify(a.gruplar.flatMap((g) => g.akrabalar))), 'akraba bloklarında tam tarih yok');
});
test('akrabanın tedavi paylaşımı onayı kalkınca o akraba görünmez', () => {
  hepsiniAc();
  const once = M.aileGecmisi('SNT-0045').izin.tedavi_paylasimina_onay_veren;
  M.tedaviOnayiAyarla('SNT-0101', false);
  assert.strictEqual(M.aileGecmisi('SNT-0045').izin.tedavi_paylasimina_onay_veren, once - 1);
});
test('akrabanın genel aile onayı kalkınca da görünmez', () => {
  hepsiniAc();
  const once = M.aileGecmisi('SNT-0045').izin.tedavi_paylasimina_onay_veren;
  D.aileKatilimiAyarla('SNT-0102', false);
  assert.strictEqual(M.aileGecmisi('SNT-0045').izin.tedavi_paylasimina_onay_veren, once - 1);
});
test('tüm onaylar kalkınca karar destekte ailevi içerik kalmaz', () => {
  hepsiniAc();
  D.aileKatilimiAyarla('SNT-0045', false);
  assert.ok(!hamMetin().includes('Salbutamol'));
  assert.ok(!M.kararDestek('SNT-0045').bolumler.tedavi_gecmisi_bulgulari.some((m) => m.metin.startsWith('Ailede ')));
});
test('geçmiş: tanılarda kaynak, kesinlik, kaydeden ayrı alanlar; kronik/akut ICD harfinden değil', () => {
  const g = M.gecmis('SNT-0045');
  assert.ok(g.tanilar.every((t) => t.kaydeden && t.kayit_kurumu && ['kesin', 'on_tani', 'belirtilmemis'].includes(t.kesinlik_kodu)));
  assert.strictEqual(g.tanilar.find((t) => t.icd === 'J45.9').seyir_sinifi, 'kronik');
  assert.strictEqual(g.tanilar.find((t) => t.icd === 'J06.9').seyir_sinifi, 'akut');
  assert.strictEqual(g.tanilar.find((t) => t.icd === 'J06.9').kesinlik, 'Ön tanı');
});
test('bilinmeyen kişi için null döner (ekran kırılmaz)', () => {
  assert.strictEqual(M.gecmis('SNT-9999'), null);
  assert.strictEqual(M.aileGecmisi('SNT-9999'), null);
});
test('denetim: onay değişikliği kaydedilir, değişmeyen onay kaydedilmez; hekim adı/sicil tutulmaz', () => {
  const id = 'SNT-0082';
  const once = M.denetim(id).onay_degisiklikleri.length;
  const simdi = M.tedaviOnayi(id);
  M.tedaviOnayiAyarla(id, simdi);
  assert.strictEqual(M.denetim(id).onay_degisiklikleri.length, once);
  M.tedaviOnayiAyarla(id, !simdi);
  const d = M.denetim(id);
  assert.strictEqual(d.onay_degisiklikleri.length, once + 1);
  assert.strictEqual(d.onay_degisiklikleri[0].onay_turu, 'aile_tedavi');
  assert.strictEqual(d.onay_degisiklikleri[0].onay, !simdi);
  M.hekimIslemiKaydet(id, 'gecmis');
  const h = M.denetim(id).hekim_islemleri[0];
  assert.strictEqual(h.islem, 'gecmis'); assert.strictEqual(h.doktor, ''); assert.strictEqual(h.sicil, '');
  assert.deepStrictEqual(M.denetim('SNT-9999'), { hekim_islemleri: [], onay_degisiklikleri: [] });
});
test('risk radarında hipertansiyon: tanısı olmayanda var, tanısı olanda yok', () => {
  const ad = (id) => D.hastalikRiskleri(id).map((r) => r.ad);
  assert.ok(ad('SNT-0082').includes('Hipertansiyon'));
  assert.ok(!ad('SNT-0045').includes('Hipertansiyon'));
  const r = D.hastalikRiskleri('SNT-0082').find((x) => x.ad === 'Hipertansiyon');
  assert.ok(r.risk >= 0 && r.risk <= 100 && r.sadeAd && r.dikkat);
});
console.log(`${gecen} test geçti`);
console.log(`OK ${gecen}/${gecen}`);
