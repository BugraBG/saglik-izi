// Canlı tedavi izlemi ve erişim geçmişi metinleri: node frontend/tests/tedavi_denetim_testi.js  (bağımlılık yok)
const assert = require('assert');
const depo = {};
global.window = global;
global.localStorage = { getItem: (k) => (k in depo ? depo[k] : null), setItem: (k, v) => { depo[k] = String(v); }, removeItem: (k) => { delete depo[k]; } };
const yol = (d) => require('path').join(__dirname, '..', 'js', d);
const D = require(yol('mock-data.js'));
let gecen = 0;
const test = async (ad, f) => { await f(); gecen += 1; console.log('  GEÇTİ ', ad); };

const donem = (ilac, sonuc, ek) => Object.assign({ ilac, doz: '5 mg', bitis: null, sonuc, neden: null, once: null, son: null, delta: null }, ek);
const olcum = (a, b) => ({ once: { tarih: '2026-04-15', deger: a }, son: { tarih: '2026-12-04', deger: b }, delta: Math.round((b - a) * 100) / 100 });
const kisi = (canliTedaviler) => ({
  ad: 'Deneme Kişisi', yas: 73, cinsiyet: 'Kadın', ilaclar: [], alerjiler: [], aile: [], canliTahliller: [], canliTedaviler,
  tanilar: [{ kod: 'I10', ad: 'Hipertansiyon' }, { kod: 'E11', ad: 'Tip 2 diyabet' }, { kod: 'J45.9', ad: 'Astım' }, { kod: 'M81', ad: 'Osteoporoz' }]
});
const sbp = { kod: 'sbp', ad: 'Sistolik kan basıncı', birim: 'mmHg' };
const hba1c = { kod: 'hba1c', ad: 'HbA1c', birim: '%' };

(async () => {
  await test('süren tedavi sunucudan gelir; biten dönem ve kaydı olmayan tanı karışmaz', () => {
    D.canliKayitYukle('SNT-T1', kisi([
      { icd: 'I10', izlem_testi: sbp, donemler: [donem('Amlodipin', 'yok', Object.assign(olcum(150, 149), { bitis: '2020-01-01' })), donem('Ramipril', 'olumlu', olcum(155.7, 128.4))] },
      { icd: 'E11', izlem_testi: hba1c, donemler: [donem('Metformin', 'yok', olcum(7.24, 7.2))] },
      { icd: 'J45.9', izlem_testi: null, donemler: [donem('Salbutamol', 'yetersiz', { doz: null, neden: 'İzlenen ölçüm yok.' })] }
    ]));
    const [ht, dm, astim, kemik] = D.hastalikTedavileri('SNT-T1');
    assert.deepStrictEqual(ht.tedaviler, ['Ramipril 5 mg']);
    assert.strictEqual(ht.durum, 'Olumlu');
    assert.ok(ht.yorum.klinik.includes('155,7→128,4'));
    assert.strictEqual(dm.durum, 'Değişim yok');
    assert.ok(dm.yorum.klinik.includes('HbA1c') && dm.yorum.sade.includes('hemen hemen aynı'));
    assert.deepStrictEqual(astim.tedaviler, ['Salbutamol']);
    assert.strictEqual(astim.durum, 'Değerlendirilemez');
    assert.deepStrictEqual(astim.notlar, ['İzlenen ölçüm yok.']);
    assert.deepStrictEqual(kemik.tedaviler, []);
    assert.ok(!kemik.alinamadi);
  });
  await test('geçmiş alınamadıysa "tedavi yok" denmez', () => {
    D.canliKayitYukle('SNT-T2', kisi(null));
    const ht = D.hastalikTedavileri('SNT-T2')[0];
    assert.ok(ht.alinamadi && ht.yorum.klinik.includes('alınamadı') && !ht.yorum.klinik.includes('tedavi yok'));
  });
  await test('demo kişinin ayrıntılı simülasyon planı korunur', () => {
    const once = JSON.stringify(D.hastalikTedavileri('SNT-0045'));
    D.canliKayitYukle('SNT-0045', { canliTedaviler: [] });
    assert.strictEqual(JSON.stringify(D.hastalikTedavileri('SNT-0045')), once);
  });
  await test('erişim geçmişi: ret ve hata "görüntüledi" diye yazılmaz, tarihsiz kayıt 1970 görünmez', async () => {
    const kutu = { innerHTML: '' };
    global.document = { getElementById: () => kutu };
    const z = '2026-12-20T10:00:00';
    global.SaglikIziApi = { denetimGetir: async () => ({
      hekim_islemleri: [{ islem: 'reddedildi_gecmis', sonuc: 'ret', zaman: z }, { islem: 'analiz', sonuc: 'hata', zaman: z },
        { islem: 'engellendi_gecmis', sonuc: 'ret', zaman: z }, { islem: 'gecmis', sonuc: 'izin', neden: 'acil_erisim', zaman: z }],
      onay_degisiklikleri: [{ onay_turu: 'aile_analizi', onay: false, zaman: null }]
    }) };
    require(yol('gecmis-ui.js'));
    await global.SaglikIziGecmisUi.denetimCiz('SNT-T1');
    const h = kutu.innerHTML;
    assert.ok(h.includes('Bir hekim kayıtlarınıza erişmeyi denedi; erişim reddedildi.'));
    assert.ok(h.includes('sistem hatası nedeniyle açılamadı') && h.includes('Engellediğiniz bir hekim'));
    assert.ok(h.includes('görüntüledi. (acil durum gerekçesiyle)') && !h.includes('kaydınıza baktı'));
    assert.ok(h.includes('Tarih kayıtlı değil') && h.includes('katılım kapalı') && !h.includes('1970'));
  });
  await test('acil erişim yalnızca hasta engelinde önerilir (backend mesajıyla aynı ifade)', () => {
    const kaynak = require('fs').readFileSync(require('path').join(__dirname, '..', '..', 'backend', 'app', 'kimlik.py'), 'utf8');
    const engel = kaynak.match(/ENGELLI_MESAJI = "([^"]+)"/)[1];
    delete global.SaglikIziApi;
    require(yol('api-service.js'));
    const f = global.SaglikIziApi.hastaEngelledi;
    assert.ok(f({ durum: 403, message: engel }));
    assert.ok(!f({ durum: 403, message: 'Bu kayıt vefat etmiş bir kişiye ait.' }) && !f({ durum: 500, message: engel }));
  });
  console.log(`OK ${gecen}/5`);
})().catch((e) => { console.error(e); process.exit(1); });
