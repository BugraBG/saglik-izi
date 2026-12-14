/**
 * Sağlık İzi – backend köprüsü
 *
 *   USE_MOCK_DATA = true  → tarayıcıdaki simülasyon (js/mock-data.js)
 *   USE_MOCK_DATA = false → FastAPI servislerinden HL7 FHIR (R4) JSON alınır,
 *                           arayüz biçimine çevrilip veri katmanına yüklenir.
 *
 * Canlı modda gelenler: demografi, tanılar, ilaçlar, alerjiler, aile öyküsü.
 * Skor ve risk modeli, tahliller, tedavi takibi, taramalar ve onay kayıtları
 * henüz simülasyondur. Beklenen yanıt biçimleri: API-SOZLESMESI.md
 */
(function (root) {
  'use strict';

  const USE_MOCK_DATA = false;
  const API_KOKU = 'http://localhost:8000';
  // [Backend bağlantısı] Giriş bileti (erişim belirteci) oturumda saklanır; her isteğe eklenir
  const belirtec = () => {
    try { return (JSON.parse(sessionStorage.getItem('si_oturum')) || {}).token || null; } catch (e) { return null; }
  };
  const ZAMAN_ASIMI_MS = 8000;

  /* [Backend bağlantısı] Bilet geçersizse (ör. sunucu yeniden başladı) kullanıcı giriş ekranına döner */
  function oturumBitti() {
    let rol = 'birey';
    try { rol = (JSON.parse(sessionStorage.getItem('si_oturum')) || {}).rol || rol; } catch (e) { /* yok */ }
    sessionStorage.removeItem('si_oturum');
    location.replace((rol === 'hekim' ? 'hekim-giris.html' : 'index.html') + '?oturum=bitti');
  }

  /** Sunucu hatasını, sunucunun Türkçe açıklamasıyla (detail) ve durum koduyla birlikte fırlatır.
   *  401 yalnızca bilet GÖNDERİLDİYSE "oturum bitti" sayılır (giriş ekranındaki yanlış parola da 401 döner). */
  async function hataFirlat(yol, yanit, biletliydi) {
    const veri = await yanit.json().catch(() => ({}));
    if (yanit.status === 401 && biletliydi) oturumBitti();
    const hata = new Error(veri.detail || `${yol} → HTTP ${yanit.status}`);
    hata.durum = yanit.status;
    throw hata;
  }

  async function getir(yol) {
    const iptal = new AbortController();
    const sayac = setTimeout(() => iptal.abort(), ZAMAN_ASIMI_MS);
    let yanit;
    const biletli = Boolean(belirtec());
    try {
      const basliklar = { Accept: 'application/fhir+json, application/json' };
      if (biletli) basliklar.Authorization = `Bearer ${belirtec()}`;
      yanit = await fetch(API_KOKU + yol, { headers: basliklar, signal: iptal.signal });
    } catch (e) {
      throw new Error(`${yol} → bağlantı kurulamadı. Backend çalışıyor mu?`);
    } finally {
      clearTimeout(sayac);
    }
    if (!yanit.ok) await hataFirlat(yol, yanit, biletli);
    return yanit.json();
  }

  /* Beklenmeyen yanıt "kayıt yok" sayılmaz; hata verilir (ör. alerji sessizce kaybolmasın) */
  function kaynaklar(paket, tur) {
    if (!paket || paket.resourceType !== 'Bundle') throw new Error(`${tur}: FHIR Bundle bekleniyordu`);
    return (paket.entry || []).map((e) => e.resource).filter((r) => r && r.resourceType === tur);
  }

  const kodlar = (kavram) => (kavram && kavram.coding) || [];
  const metin = (kavram, tur) => {
    const m = kavram && (kavram.text || (kodlar(kavram).find((c) => c.display) || {}).display);
    if (!m) throw new Error(`${tur}: ad alanı eksik (code.text veya coding.display)`);
    return m;
  };
  const icdKodu = (kavram) =>
    (kodlar(kavram).find((c) => /icd/i.test(c.system || '')) || kodlar(kavram)[0] || {}).code || '';
  const durumu = (kavram) => (kodlar(kavram)[0] || {}).code;

  /* ---------- FHIR → arayüz biçimi ---------- */
  function hastaCevir(r) {
    if (!r || r.resourceType !== 'Patient') throw new Error('Patient kaynağı bekleniyordu');
    const ad = (r.name || [])[0] || {};
    const dogum = new Date(r.birthDate);
    const bugun = new Date();
    let yas = bugun.getFullYear() - dogum.getFullYear();
    if (bugun < new Date(bugun.getFullYear(), dogum.getMonth(), dogum.getDate())) yas -= 1;
    return {
      ad: ad.text || [...(ad.given || []), ad.family].filter(Boolean).join(' '),
      yas: Number.isFinite(yas) ? yas : '?',
      cinsiyet: { male: 'Erkek', female: 'Kadın' }[r.gender] || 'Belirtilmemiş'
    };
  }

  function tanilariCevir(paket) {
    return kaynaklar(paket, 'Condition')
      .filter((r) => !['inactive', 'resolved', 'remission'].includes(durumu(r.clinicalStatus)))
      .filter((r) => !['entered-in-error', 'refuted'].includes(durumu(r.verificationStatus)))
      .map((r) => {
        const kod = icdKodu(r.code);
        return { kod, ad: metin(r.code, 'Condition'), tip: /^(J0|E55)/.test(kod) ? 'Akut' : 'Kronik' };
      });
  }

  /* İlaç uyarı kuralları grup adıyla çalışır */
  const ILAC_GRUPLARI = [
    [/pril\b/i, 'ACE_INHIBITORU'], [/potasyum|potassium/i, 'POTASYUM'], [/statin/i, 'STATIN'],
    [/salbutamol/i, 'BETA2_AGONIST'], [/ibuprofen|naproksen|naproxen/i, 'NSAII'], [/parasetamol|paracetamol/i, 'PARASETAMOL'],
    [/amoksisilin|amoxicillin|penisilin/i, 'PENISILIN'], [/spironolakton|spironolactone/i, 'K_TUTUCU'],
    [/propranolol/i, 'SECICI_OLMAYAN_BETA_BLOKER']
  ];

  function ilaclariCevir(paket) {
    return kaynaklar(paket, 'MedicationStatement')
      .filter((r) => !r.status || ['active', 'intended', 'recorded'].includes(r.status))
      .map((r) => {
        const ad = metin(r.medicationCodeableConcept || (r.medication && r.medication.concept), 'MedicationStatement');
        const grup = (ILAC_GRUPLARI.find(([desen]) => desen.test(ad)) || [])[1] || 'DIGER';
        return { ad, doz: ((r.dosage || [])[0] || {}).text || null, grup };
      });
  }

  function alerjileriCevir(paket) {
    return kaynaklar(paket, 'AllergyIntolerance')
      .filter((r) => durumu(r.verificationStatus) !== 'entered-in-error')
      .map((r) => {
        const ad = metin(r.code, 'AllergyIntolerance');
        return /penisilin|penicillin|amoksisilin|amoxicillin/i.test(ad) ? 'Penisilin grubu antibiyotikler' : ad;
      });
  }

  /* Akrabalık derecesi: önce eklenti, yoksa HL7 v3 RoleCode */
  const ROL_DERECESI = {
    1: ['FTH', 'MTH', 'NFTH', 'NMTH', 'SIB', 'BRO', 'SIS', 'CHILD', 'SON', 'DAU'],
    2: ['GRPRN', 'GRFTH', 'GRMTH', 'MGRFTH', 'MGRMTH', 'PGRFTH', 'PGRMTH', 'UNCLE', 'AUNT', 'MUNCLE', 'PUNCLE',
        'MAUNT', 'PAUNT', 'NEPHEW', 'NIECE', 'GRNDCHILD', 'HSIB', 'HBRO', 'HSIS'],
    3: ['COUSN', 'MCOUSN', 'PCOUSN', 'GGRPRN']
  };
  const ICD_HASTALIK = [
    [/^E11/, 'Tip 2 diyabet'], [/^(I21|I22|I25\.2)/, 'Miyokard enfarktüsü (52 yaş)'], [/^I1[0-5]/, 'Hipertansiyon'],
    [/^C(18|19|20)/, 'Kolon kanseri'], [/^E03/, 'Hipotiroidi'], [/^E78/, 'Hiperlipidemi'],
    [/^M8[01]/, 'Osteoporoz'], [/^J45/, 'Astım']
  ];

  /* Akrabanın adı ya da yakınlık adı okunmaz: yalnızca derece, onay ve hastalık grubu */
  function aileyiCevir(paket) {
    return kaynaklar(paket, 'FamilyMemberHistory').map((r, i) => {
      const eklenti = (r.extension || []).find((e) => /akrabalik-derecesi$/.test(e.url));
      const rol = (kodlar(r.relationship)[0] || {}).code;
      const derece = eklenti ? eklenti.valueInteger
        : Number(Object.keys(ROL_DERECESI).find((d) => ROL_DERECESI[d].includes(rol)));
      const onay = !r.dataAbsentReason;
      const durumlar = !onay ? [] : (r.condition || [])
        .map((c) => (ICD_HASTALIK.find(([desen]) => desen.test(icdKodu(c.code))) || [])[1])
        .filter(Boolean);
      return { id: `fhir-${i}`, derece, onay, durumlar: [...new Set(durumlar)] };
    }).filter((a) => [1, 2, 3].includes(a.derece));
  }

  /* ---------- [Backend bağlantısı] Giriş (simüle e-Devlet OAuth + demo hekim) ---------- */
  /** POST isteği; hata olursa sunucunun Türkçe açıklamasını (detail) fırlatır */
  async function gonder(yol, govde, { biletsiz = false } = {}) {
    const basliklar = { 'Content-Type': 'application/json', Accept: 'application/json' };
    const biletli = !biletsiz && Boolean(belirtec());
    if (biletli) basliklar.Authorization = `Bearer ${belirtec()}`;
    let yanit;
    try {
      yanit = await fetch(API_KOKU + yol, { method: 'POST', headers: basliklar, body: JSON.stringify(govde) });
    } catch (e) {
      throw new Error('Sunucuya bağlanılamadı. Backend çalışıyor mu?');
    }
    if (!yanit.ok) await hataFirlat(yol, yanit, biletli);
    return yanit.json();
  }

  /** PUT/DELETE gibi istekler (biletle); hata olursa sunucunun açıklamasını fırlatır */
  async function istek(yontem, yol, govde) {
    const basliklar = { Accept: 'application/json' };
    const biletli = Boolean(belirtec());
    if (biletli) basliklar.Authorization = `Bearer ${belirtec()}`;
    if (govde !== undefined) basliklar['Content-Type'] = 'application/json';
    let yanit;
    try {
      yanit = await fetch(API_KOKU + yol, {
        method: yontem, headers: basliklar, body: govde === undefined ? undefined : JSON.stringify(govde)
      });
    } catch (e) {
      throw new Error('Sunucuya bağlanılamadı. Backend çalışıyor mu?');
    }
    if (!yanit.ok) await hataFirlat(yol, yanit, biletli);
    return yanit.status === 204 ? null : yanit.json();
  }

  /* ---------- [Backend bağlantısı] Hekim erişimi (e-Nabız modeli) ----------
   * Hekim hastayı onay beklemeden görür; her açış kaydedilir; hasta istediği hekimi engelleyebilir. */
  const erisimOzeti = (id) => getir(`/api/erisim/${encodeURIComponent(id)}`);   // { kayitlar, engeller }
  const hekimiEngelle = (id, sicil) =>
    istek('PUT', `/api/erisim/${encodeURIComponent(id)}/engel/${encodeURIComponent(sicil)}`);
  const engeliKaldir = (id, sicil) =>
    istek('DELETE', `/api/erisim/${encodeURIComponent(id)}/engel/${encodeURIComponent(sicil)}`);

  /** Birey girişi: 1) gişe (kod)  2) kod → bilet. Sonuç: { profilId, token } */
  async function girisYap(tc) {
    const { code } = await gonder('/mock/edevlet/authorize', { tc, client_id: 'saglik-izi' }, { biletsiz: true });
    const bilet = await gonder('/mock/edevlet/token', { grant_type: 'authorization_code', code, client_id: 'saglik-izi' },
      { biletsiz: true });
    return { profilId: bilet.patient, token: bilet.access_token };
  }

  /** Hekim girişi. Sonuç: { doktor, token } */
  async function hekimGirisi(sicil, parola) {
    const yanit = await gonder('/api/hekim/giris', { sicil, parola }, { biletsiz: true });
    return { doktor: yanit.doktor, token: yanit.access_token };
  }

  /** Hekim T.C. ile hastayı bulur. Tıbbi bilgi gelmez; yalnızca boş bir yer tutucu profil açılır
   *  (onay gelince hastaYukle asıl kayıtları doldurur). */
  async function hekimHastaAra(tc) {
    let yanit;
    try {
      yanit = await getir(`/api/hekim/hasta-ara?tc=${encodeURIComponent(tc)}`);
    } catch (e) {
      if (e.durum === 404) return null;
      throw e;
    }
    const D = root.SaglikIziData;
    if (!D.profilListesi().some((p) => p.id === yanit.id)) {
      D.canliKayitYukle(yanit.id, { ad: 'Hasta', yas: '?', cinsiyet: 'Belirtilmemiş', tanilar: [], ilaclar: [], alerjiler: [], aile: [] });
    }
    return yanit.id;
  }

  /* ---------- Aile analizine katılım onayı (sunucuda saklanır) ---------- */
  // [Backend bağlantısı] Onayın asıl kaydı sunucudadır; tarayıcıdaki kopya ondan güncellenir.
  async function aileOnayiOku(id) {
    const yanit = await getir(`/api/onay/aile/${encodeURIComponent(id)}`);
    return Boolean(yanit.katiliyor);
  }

  async function aileOnayiKaydet(id, katiliyor) {
    if (USE_MOCK_DATA) return;
    const yanit = await fetch(`${API_KOKU}/api/onay/aile/${encodeURIComponent(id)}`, {
      method: 'PUT',
      headers: Object.assign({ 'Content-Type': 'application/json', Accept: 'application/json' },
        belirtec() ? { Authorization: `Bearer ${belirtec()}` } : {}),
      body: JSON.stringify({ katiliyor: Boolean(katiliyor) })
    });
    if (!yanit.ok) await hataFirlat('/api/onay/aile', yanit, Boolean(belirtec()));
  }

  /**
   * Hastanın kayıtlarını ekran çizilmeden önce yükler.
   * Aile verisi yalnızca hasta aile analizine katılıyorsa istenir.
   */
  async function hastaYukle(id) {
    if (USE_MOCK_DATA) return;
    const D = root.SaglikIziData;
    const q = encodeURIComponent(id);
    // [Backend bağlantısı] Katılım onayı önce sunucudan okunur (soy ağacı isteği buna göre yapılır)
    const katiliyor = await aileOnayiOku(id);
    const [hasta, tani, ilac, alerji, aile] = await Promise.all([
      getir(`/mock/enabiz/fhir/Patient/${q}`),
      getir(`/mock/enabiz/fhir/Condition?patient=${q}`),
      getir(`/mock/enabiz/fhir/MedicationStatement?patient=${q}`),
      getir(`/mock/enabiz/fhir/AllergyIntolerance?patient=${q}`),
      katiliyor ? getir(`/mock/edevlet/soyagaci?patient=${q}`) : null
    ]);
    D.canliKayitYukle(id, Object.assign(hastaCevir(hasta), {
      tanilar: tanilariCevir(tani),
      ilaclar: ilaclariCevir(ilac),
      alerjiler: alerjileriCevir(alerji),
      aile: aile ? aileyiCevir(aile) : []
    }));
    // Profil artık tarayıcıda var (kohorttan gelen kişide ilk kez burada oluşur) → onay ona yazılır
    D.aileKatilimiAyarla(id, katiliyor);
  }

  root.SaglikIziApi = Object.freeze({
    canli: !USE_MOCK_DATA, hastaYukle, aileOnayiKaydet, girisYap, hekimGirisi, hekimHastaAra, oturumBitti,
    erisimOzeti, hekimiEngelle, engeliKaldir
  });
})(window);
