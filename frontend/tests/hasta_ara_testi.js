// hekimHastaAra (canlı mod) testi: node frontend/tests/hasta_ara_testi.js  (bağımlılık yok; sahte fetch)
// T.C. yalnızca POST gövdesinde gider; 404 → null; 403/422 sunucu mesajı ve durum koduyla fırlatılır.
const assert = require('assert');
global.window = global;
const depo = { si_oturum: JSON.stringify({ rol: 'hekim', token: 'BILET' }) };
global.sessionStorage = { getItem: (k) => (k in depo ? depo[k] : null), setItem: () => {}, removeItem: () => {} };
global.location = { replace: () => {} };
const yuklenen = [];
window.SaglikIziData = { profilListesi: () => yuklenen, canliKayitYukle: (id) => yuklenen.push({ id }) };
let son = null, yanit = null;
global.fetch = async (url, secenek) => {
  son = { url, secenek };
  return { ok: yanit.durum < 400, status: yanit.durum, json: async () => yanit.govde };
};
require(require('path').join(__dirname, '..', 'js', 'api-service.js'));
const A = window.SaglikIziApi;
const TC = '00000000045';
(async () => {
  let gecen = 0;
  const test = async (ad, f) => { await f(); gecen += 1; console.log('  GEÇTİ ', ad); };

  await test('başarılı arama: POST, TC yalnızca gövdede, bilet başlıkta, URL temiz', async () => {
    yanit = { durum: 200, govde: { id: 'SNT-0045' } };
    assert.strictEqual(await A.hekimHastaAra(TC), 'SNT-0045');
    assert.strictEqual(son.secenek.method, 'POST');
    assert.ok(son.url.endsWith('/api/hekim/hasta-ara'));
    assert.ok(!son.url.includes(TC) && !son.url.includes('?'));
    assert.deepStrictEqual(JSON.parse(son.secenek.body), { tc: TC });
    assert.strictEqual(son.secenek.headers.Authorization, 'Bearer BILET');
    assert.ok(!JSON.stringify(son.secenek.headers).includes(TC));
  });
  await test('404 (bulunamadı ya da ilişkisiz) → null', async () => {
    yanit = { durum: 404, govde: { detail: 'Bu numara için erişilebilir sentetik kayıt bulunamadı.' } };
    assert.strictEqual(await A.hekimHastaAra(TC), null);
  });
  await test('403 sunucu mesajı ve durumla fırlatılır (hasta engeli / vefat)', async () => {
    yanit = { durum: 403, govde: { detail: 'Hasta, kayıtlarını sizin erişiminize kapatmış.' } };
    await assert.rejects(() => A.hekimHastaAra(TC), (e) => e.durum === 403 && e.message.startsWith('Hasta, kayıtlarını'));
  });
  await test('422 sunucu mesajıyla fırlatılır; mesaj TC içermez', async () => {
    yanit = { durum: 422, govde: { detail: 'T.C. kimlik no 11 haneli olmalı.' } };
    await assert.rejects(() => A.hekimHastaAra('123'), (e) => e.durum === 422 && !e.message.includes('123'));
  });
  console.log(`\n${gecen}/4 test geçti`);
})().catch((e) => { console.error('BAŞARISIZ:', e.message); process.exit(1); });
