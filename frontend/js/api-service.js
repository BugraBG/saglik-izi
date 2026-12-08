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

  const USE_MOCK_DATA = true;
  const API_KOKU = 'http://localhost:8000';
  const ERISIM_BELIRTECI = null; // /mock/edevlet/token akışı hazır olunca doldurulacak
  const ZAMAN_ASIMI_MS = 8000;

  async function getir(yol) {
    const iptal = new AbortController();
    const sayac = setTimeout(() => iptal.abort(), ZAMAN_ASIMI_MS);
    try {
      const basliklar = { Accept: 'application/fhir+json, application/json' };
      if (ERISIM_BELIRTECI) basliklar.Authorization = `Bearer ${ERISIM_BELIRTECI}`;
      const yanit = await fetch(API_KOKU + yol, { headers: basliklar, signal: iptal.signal });
      if (!yanit.ok) throw new Error(`${yol} → HTTP ${yanit.status}`);
      return await yanit.json();
    } catch (e) {
      throw new Error(e.message.startsWith('/') ? e.message : `${yol} → bağlantı kurulamadı`);
    } finally {
      clearTimeout(sayac);
    }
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

  /**
   * Hastanın kayıtlarını ekran çizilmeden önce yükler.
   * Aile verisi yalnızca hasta aile analizine katılıyorsa istenir.
   */
  async function hastaYukle(id) {
    if (USE_MOCK_DATA) return;
    const D = root.SaglikIziData;
    const q = encodeURIComponent(id);
    const [hasta, tani, ilac, alerji, aile] = await Promise.all([
      getir(`/mock/enabiz/fhir/Patient/${q}`),
      getir(`/mock/enabiz/fhir/Condition?patient=${q}`),
      getir(`/mock/enabiz/fhir/MedicationStatement?patient=${q}`),
      getir(`/mock/enabiz/fhir/AllergyIntolerance?patient=${q}`),
      D.aileKatilimi(id) ? getir(`/mock/edevlet/soyagaci?patient=${q}`) : null
    ]);
    D.canliKayitYukle(id, Object.assign(hastaCevir(hasta), {
      tanilar: tanilariCevir(tani),
      ilaclar: ilaclariCevir(ilac),
      alerjiler: alerjileriCevir(alerji),
      aile: aile ? aileyiCevir(aile) : []
    }));
  }

  root.SaglikIziApi = Object.freeze({ canli: !USE_MOCK_DATA, hastaYukle });
})(window);
