/**
 * Sağlık İzi – simülasyon (USE_MOCK_DATA = true) için sağlık geçmişi / aile tedavi / karar destek katmanı.
 *
 * Veri: mock-gecmis-veri.js (backend/veri/mock_gecmis_aktar.py ile, backend'deki AYNI hesaptan üretilir; sentetiktir).
 * Burada yalnızca (1) tarayıcıdaki onay durumuna göre akraba filtresi ve (2) simülasyon ekranındaki sayılarla uyumlu
 * karar destek özeti birleştirilir. Canlı modda bunların hepsi backend'den gelir (api-service.js).
 *
 * Kurallar backend ile aynıdır: akraba verisi yalnızca hasta + akraba aile analizine katılıyorsa VE akraba tedavi paylaşımına AYRICA
 * onay verdiyse gösterilir; kimlik/ad gösterilmez.
 */
(function (root) {
  'use strict';

  const VERI = root.SaglikIziGecmisVerisi || {};
  const TEDAVI_ONAY_KEY = 'si_tedavi_onay';
  const ETIKETLER = {
    olumlu: 'Olumlu değişim', olumsuz: 'Olumsuz değişim', yok: 'Belirgin değişim yok',
    yetersiz: 'Değerlendirme için yeterli veri bulunmuyor'
  };

  const kopya = (o) => JSON.parse(JSON.stringify(o));

  /** Tuzlu FNV-1a (32 bit): veri dosyasında kişi kimliği düz yazılmaz (backend/veri/mock_gecmis_aktar.py ozet() ile aynı) */
  function ozet(kimlik) {
    let h = 0x811C9DC5;
    const b = new TextEncoder().encode('si-mock:' + kimlik);
    for (let i = 0; i < b.length; i++) { h ^= b[i]; h = Math.imul(h, 0x01000193) >>> 0; }
    return h.toString(16).padStart(8, '0');
  }
  // Simülasyondaki bilinen kişi kimliklerinin özetleri (kimlik → özet): onay durumu yalnızca bunlar için sorgulanabilir
  const OZET_KIMLIK = {};
  (function kur() {
    const D = root.SaglikIziData;
    if (!D) return;
    for (let i = 1; i < 400; i++) {
      const id = 'SNT-' + String(i).padStart(4, '0');
      try { D.aileKatilimi(id); OZET_KIMLIK[ozet(id)] = id; } catch (e) { /* bu kimlik simülasyonda yok */ }
    }
  })();
  const kimlikOf = (r) => OZET_KIMLIK[r._k] || null;
  const oku = () => { try { return JSON.parse(root.localStorage.getItem(TEDAVI_ONAY_KEY)) || {}; } catch (e) { return {}; } };

  /** Backend'in ürettiği başlangıç değeri: akrabanın tedavi paylaşımı onayı (kullanıcı değiştirince localStorage'a yazılır) */
  function varsayilanOnay(id) {
    return Object.values(VERI).some((h) => (h.aile.gruplar || []).some((g) => g.akrabalar.some((a) => kimlikOf(a) === id && a._tedavi_onayi)));
  }

  function tedaviOnayi(id) {
    const k = oku()[id];
    return typeof k === 'boolean' ? k : varsayilanOnay(id);
  }

  function tedaviOnayiAyarla(id, deger) {
    if (tedaviOnayi(id) !== Boolean(deger)) denetimeOnayYaz(id, 'aile_tedavi', deger);
    const t = oku();
    t[id] = Boolean(deger);
    try { root.localStorage.setItem(TEDAVI_ONAY_KEY, JSON.stringify(t)); } catch (e) { /* depolama kapalı */ }
  }

  /* ---------- Denetim (simülasyon): onay değişiklikleri ve hekim işlemleri tarayıcıda tutulur; canlıda /api/denetim ---------- */
  const DENETIM_KEY = 'si_denetim';
  function denetimOku() {
    try { return JSON.parse(root.localStorage.getItem(DENETIM_KEY)) || {}; } catch (x) { return {}; }
  }
  function denetimYaz(id, alan, kayit) {
    const t = denetimOku();
    const k = t[id] || { hekim_islemleri: [], onay_degisiklikleri: [] };
    k[alan] = [kayit].concat(k[alan]).slice(0, 100);
    t[id] = k;
    try { root.localStorage.setItem(DENETIM_KEY, JSON.stringify(t)); } catch (x) { /* depolama kapalı */ }
  }
  function denetimeOnayYaz(id, tur, onay) {
    denetimYaz(id, 'onay_degisiklikleri', { onay_turu: tur, onay: Boolean(onay), zaman: new Date().toISOString() });
  }
  /** Simülasyonda hekim paneli açıldığında, hastanın kendi denetim listesine bir satır düşer (ad/sicil tutulmaz). */
  function hekimIslemiKaydet(id, islem) {
    denetimYaz(id, 'hekim_islemleri', { sicil: '', doktor: '', islem, zaman: new Date().toISOString() });
  }
  const denetim = (id) => {
    const k = denetimOku()[id] || {};
    return { hekim_islemleri: k.hekim_islemleri || [], onay_degisiklikleri: k.onay_degisiklikleri || [] };
  };

  const gecmis = (profilId) => (VERI[profilId] ? kopya(VERI[profilId].gecmis) : null);

  /** Onay durumuna göre süzülmüş aile tedavi karşılaştırması (kimliksiz). */
  function aileGecmisi(profilId) {
    const D = root.SaglikIziData;
    const ham = VERI[profilId];
    if (!ham) return null;
    const a = kopya(ham.aile);
    delete a.izin.yakin_sayisi_1_3_derece;
    if (!D.aileKatilimi(profilId)) {
      return Object.assign(a, { gruplar: [], izin: { hasta_aile_analizine_katiliyor: false,
        mesaj: 'Hasta aile analizine katılmıyor; akraba verisi kullanılmaz (ailesel katkı G = 0).' } });
    }
    const gorunur = (r) => { const id = kimlikOf(r); return Boolean(id) && D.aileKatilimi(id) && tedaviOnayi(id); };   // bilinmeyen anahtar → gösterilmez
    const gruplar = a.gruplar.map((g) => {
      const akrabalar = g.akrabalar.filter(gorunur).map((r, i) => {
        const y = Object.assign({}, r, { akraba_no: i + 1 });
        delete y._k; delete y._tedavi_onayi;
        return y;
      });
      const sayac = { olumlu: 0, olumsuz: 0, yok: 0, yetersiz: 0 };
      akrabalar.forEach((r) => r.tedaviler.forEach((t) => { sayac[t.sonuc] += 1; }));
      return Object.assign({}, g, { akrabalar, ozet: Object.assign({ akraba_sayisi: akrabalar.length,
        tedavi_donemi_sayisi: Object.values(sayac).reduce((x, y) => x + y, 0), etiketler: ETIKETLER }, sayac) });
    }).filter((g) => g.akrabalar.length);
    const gorunenKisi = new Set();
    ham.aile.gruplar.forEach((g) => g.akrabalar.filter(gorunur).forEach((r) => gorunenKisi.add(r._k)));
    delete a.izin.aile_analizine_katilan; delete a.izin.gosterilmeyen;   // simülasyonda tüm akraba listesi yok; yalnızca görünen sayısı
    return Object.assign(a, { gruplar, izin: Object.assign({}, a.izin, {
      hasta_aile_analizine_katiliyor: true,
      tedavi_paylasimina_onay_veren: gorunenKisi.size,
      mesaj: ham.aile.izin.mesaj
    }) });
  }

  /** Simülasyon ekranındaki sayılarla uyumlu karar destek özeti (canlı modda backend /api/karar-destek kullanılır). */
  function kararDestek(profilId) {
    const D = root.SaglikIziData;
    const g = gecmis(profilId);
    const aile = aileGecmisi(profilId);
    if (!g) return null;
    const p = D.profilGetir(profilId);
    const riskler = D.hastalikRiskleri(profilId);
    const uyarilar = D.ilacUyarilari(profilId);
    const skor = D.skorHesapla(profilId);

    const kronik = riskler.filter((r) => r.duzey !== 'Düşük').sort((a, b) => b.risk - a.risk).map((r) => ({
      ad: r.ad, risk: r.risk, duzey: r.duzey, metin: `${r.ad}: model tahmini %${r.risk} (${r.duzey.toLocaleLowerCase('tr-TR')}). Tanı değildir.` }));
    const akut = g.tanilar.filter((t) => t.seyir_sinifi === 'akut' && t.durum === 'Aktif hastalık')
      .map((t) => ({ ad: t.ad, icd: t.icd, metin: `${t.ad} (${t.icd}): akut sınıflı güncel kayıt.` }));
    const bulasici = [{ metin: 'Mevsimsel/bulaşıcı gösterge: kural tabanlı; bağışıklık sistemi riski ve güncel enfeksiyon kaydı birlikte değerlendirilir.' }];
    if (akut.length) bulasici.push({ metin: 'Güncel enfeksiyon kaydı var; bulaşıcılık ve eşlik eden hastalıklar açısından klinik değerlendirme gerekir.' });
    const kalitsal = [];
    if (!D.aileKatilimi(profilId)) kalitsal.push({ metin: 'Hasta aile analizine katılmıyor; ailesel katkı hesaplanmadı (G = 0).' });
    else {
      const ozet = D.aileDereceOzeti(profilId);
      kalitsal.push({ metin: ozet.length ? 'Onaylı aile öyküsü: ' + ozet.map((o) => `${o.derece}. derece ${String(o.grup).toLocaleLowerCase('tr-TR')}`).join('; ') + '.'
        : 'Aile analizine katılıyor; onaylı akrabalarda ilgili öykü yok.' });
      (aile ? aile.gruplar : []).filter((x) => x.hastada_var).forEach((x) => kalitsal.push({
        metin: `${x.ad}: ailede tedavi geçmişi paylaşan ${x.ozet.akraba_sayisi} yakın var (ayrıntılar aile bölümünde).` }));
    }
    const tedavi = [];
    g.tedavi_analizi.forEach((b) => {
      b.donemler.filter((d) => ['olumlu', 'olumsuz', 'yok'].includes(d.sonuc) && b.izlem_testi).forEach((d) => tedavi.push({
        metin: `${b.ad} / ${d.ilac} ${d.doz || ''} dönemi: ${b.izlem_testi.ad} ${d.once.deger} → ${d.son.deger} ${b.izlem_testi.birim} — ${ETIKETLER[d.sonuc].toLocaleLowerCase('tr-TR')} (gözlem; nedensellik kanıtlanmamıştır).` }));
    });
    ((aile && aile.gruplar) || []).forEach((x) => tedavi.push({
      metin: `Ailede ${x.ad}: ${x.ozet.akraba_sayisi} yakında ${x.ozet.tedavi_donemi_sayisi} tedavi dönemi; olumlu ${x.ozet.olumlu}, olumsuz ${x.ozet.olumsuz}, belirgin değişim yok ${x.ozet.yok}, yetersiz veri ${x.ozet.yetersiz}. Bu hastada aynı sonucu garanti etmez.` }));
    const eksik = g.eksik_veriler.slice();
    eksik.push('Geçmiş skor kaydı yok ya da simülasyon trendi kullanılıyor; gerçek klinik doğrulama yok.');
    const dikkat = uyarilar.map((u) => ({ metin: `${u.klinikBaslik}: ${u.klinikMetin}` }));
    return {
      sentetik: true,
      yontem: 'Simülasyon: şablon tabanlı özet (dil modeli yok). Canlı modda risk tahminleri XGBoost + SHAP çıktısıdır.',
      ayrim: 'Kayıtlı (sentetik) tanılar ile sistemin risk tahmini AYRI bölümlerdedir. Sistem kesin tanı koymaz, tedavi seçmez; klinik doğrulama değildir.',
      bolumler: { kronik_riskler: kronik, akut_bulgular: akut, bulasici_degerlendirme: bulasici, kalitsal_riskler: kalitsal,
        tedavi_gecmisi_bulgulari: tedavi, eksik_veriler: eksik, dikkat_noktalari: dikkat },
      skor: skor.genelSkor
    };
  }

  root.SaglikIziGecmisMock = Object.freeze({ gecmis, aileGecmisi, kararDestek, tedaviOnayi, tedaviOnayiAyarla, denetim, denetimeOnayYaz, hekimIslemiKaydet });
})(window);
