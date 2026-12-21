/**
 * Sağlık İzi (Health Track) – sentetik veri ve simülasyon katmanı
 *
 * Buradaki TÜM kişiler ve kayıtlar uydurmadır. Skorlar klinik bir model değildir;
 * yalnızca arayüzü gerçekçi biçimde çalıştırmak için tanımlanmış sabit katkılardır.
 *
 * FastAPI hazır olduğunda yalnızca bu dosyanın içi fetch() çağrılarıyla
 * değiştirilebilir; arayüz window.SaglikIziData üzerinden konuşur.
 */
(function (root) {
  'use strict';

  const CONSENT_KEY = 'si_aile_onaylari';
  const EK_ILAC_KEY = 'si_ek_ilaclar';
  const TARAMA_KEY = 'si_tamamlanan_taramalar';
  const TAHLIL_KEY = 'si_ek_tahliller';
  const PROFILE_KEY = 'si_aktif_profil';
  const ERISIM_KEY = 'si_erisim';
  const KATILIM_KEY = 'si_aile_katilimi';

  const SADE_DURUM = {
    'Tip 2 diyabet': 'Şeker hastalığı (tip 2)', 'Miyokard enfarktüsü (52 yaş)': 'Kalp krizi (52 yaşında)',
    'Hipertansiyon': 'Yüksek tansiyon', 'Kolon kanseri': 'Kalın bağırsak kanseri',
    'Hipotiroidi': 'Tiroidin az çalışması', 'Hiperlipidemi': 'Kanda yağ yüksekliği', 'Osteoporoz': 'Kemik erimesi', 'Astım': 'Astım'
  };
  const DEFAULT_PROFILE = 'SNT-0045';

  const AY_ETIKETLERI = [
    'Oca 26', 'Şub 26', 'Mar 26', 'Nis 26', 'May 26', 'Haz 26',
    'Tem 26', 'Ağu 26', 'Eyl 26', 'Eki 26', 'Kas 26', 'Ara 26'
  ];

  const SISTEM_ADLARI = {
    kalpDamar: 'Kalp-damar',
    solunum: 'Solunum',
    bagisiklik: 'Bağışıklık',
    sindirim: 'Sindirim'
  };

  /* ------------------------------------------------------------------ *
   * Profiller
   * "temel" = ailesel yatkınlık (G) hiç hesaba katılmadığındaki değer.
   * Ailesel yatkınlık (G) temel değerlerin üzerine eklenir; bkz. AILE_MODELI.
   * ------------------------------------------------------------------ */
  const PROFILLER = {
    'SNT-0045': {
      id: 'SNT-0045',
      tc: '00000000045',
      ad: 'Aytaç Demir',
      yas: 45,
      cinsiyet: 'Erkek',
      temel: {
        genelSkor: 79,
        sistemler: { kalpDamar: 51, solunum: 41, bagisiklik: 35, sindirim: 12 }
      },
      // 12 aylık trend, tüm aile onayları açıkken (son değer 72)
      trend: [61, 63, 60, 64, 66, 65, 68, 67, 69, 70, 71, 72],
      // Proje tanımındaki değer. Not: trend dizisinden hesaplanan fark +3'tür (69 → 72).
      degisim3Ay: 4,
      tanilar: [
        { kod: 'I10', ad: 'Esansiyel hipertansiyon', tip: 'Kronik' },
        { kod: 'J45.9', ad: 'Astım', tip: 'Kronik' },
        { kod: 'E78.0', ad: 'Hiperkolesterolemi', tip: 'Kronik' },
        { kod: 'J06.9', ad: 'Üst solunum yolu enfeksiyonu', tip: 'Akut' }
      ],
      ilaclar: [
        { ad: 'Ramipril', doz: '5 mg', grup: 'ACE_INHIBITORU' },
        { ad: 'Potasyum takviyesi', doz: null, grup: 'POTASYUM' },
        { ad: 'Atorvastatin', doz: '20 mg', grup: 'STATIN' },
        { ad: 'Salbutamol inhaler', doz: null, grup: 'BETA2_AGONIST' }
      ],
      alerjiler: ['Penisilin grubu antibiyotikler'],
      taramalar: [
        { ad: 'Grip aşısı', tarih: '2026-12' },
        { ad: 'Kardiyoloji kontrolü', tarih: '2027-01' },
        { ad: 'HbA1c testi', tarih: '2027-03' },
        { ad: 'Kolonoskopi', tarih: '2027-06' }
      ],
    },

    'SNT-0082': {
      id: 'SNT-0082',
      tc: '00000000082',
      ad: 'Zeynep Kaya',
      yas: 32,
      cinsiyet: 'Kadın',
      temel: {
        genelSkor: 90,
        sistemler: { kalpDamar: 8, solunum: 22, bagisiklik: 24, sindirim: 14 }
      },
      trend: [84, 85, 84, 86, 86, 87, 87, 88, 87, 88, 89, 89],
      degisim3Ay: 2,
      tanilar: [
        { kod: 'J30.1', ad: 'Polene bağlı alerjik rinit', tip: 'Kronik' },
        { kod: 'E55.9', ad: 'D vitamini eksikliği', tip: 'Akut' }
      ],
      ilaclar: [
        { ad: 'Kolekalsiferol (D3 vitamini)', doz: '1000 IU', grup: 'D_VITAMINI' },
        { ad: 'Setirizin', doz: '10 mg', grup: 'ANTIHISTAMINIK' }
      ],
      alerjiler: ['Polen'],
      taramalar: [
        { ad: 'D vitamini kontrol testi', tarih: '2027-02' },
        { ad: 'Servikal kanser taraması', tarih: '2027-04' },
        { ad: 'Yıllık genel kontrol', tarih: '2027-09' }
      ],
    }
  };

  /* ------------------------------------------------------------------ *
   * Ailesel yatkınlık – Rapor Denklem 1:   G = min(1, Σ wᵢ·Iᵢ) · g
   *   wᵢ : yakınlık ağırlığı (1. derece 0,50; 2. derece 0,25; daha uzak 0,125)
   *   Iᵢ : akraba aile analizine katılıyorsa VE ilgili hastalığı varsa 1, aksi halde 0
   *   g  : bileşenin en yüksek ailesel katkısı (yüzde puan)
   *   gSkor : aynı denklemle genel skordan düşülen en yüksek puan
   * w değerleri ara rapor bölüm 3.6'daki gibidir; g değerleri demo değerleridir.
   * ------------------------------------------------------------------ */
  const AGIRLIK = { 1: 0.50, 2: 0.25, 3: 0.125 };

  const BILESEN_HASTALIK = {
    kalpDamar: ['Hipertansiyon', 'Miyokard enfarktüsü (52 yaş)', 'Hiperlipidemi'],
    solunum: ['Astım'],
    bagisiklik: ['Hipotiroidi'],
    sindirim: ['Kolon kanseri'],
    diyabet: ['Tip 2 diyabet'],
    kolorektal: ['Kolon kanseri'],
    hipotiroidi: ['Hipotiroidi'],
    hiperlipidemi: ['Hiperlipidemi'],
    hipertansiyon: ['Hipertansiyon']
  };

  const AILE_MODELI = {
    'SNT-0045': {
      kalpDamar: { g: 17, gSkor: 7 }, sindirim: { g: 24, gSkor: 0 },
      diyabet: { g: 30, gSkor: 0 }, kolorektal: { g: 40, gSkor: 0 }
    },
    'SNT-0082': {
      bagisiklik: { g: 6, gSkor: 0 }, kalpDamar: { g: 8, gSkor: 2 },
      hipotiroidi: { g: 12, gSkor: 0 }, hiperlipidemi: { g: 12, gSkor: 0 },
      hipertansiyon: { g: 14, gSkor: 0 }
    }
  };
  const GENEL_MODEL = {
    kalpDamar: { g: 17, gSkor: 7 }, solunum: { g: 10, gSkor: 0 }, bagisiklik: { g: 6, gSkor: 0 },
    sindirim: { g: 24, gSkor: 0 }, diyabet: { g: 30, gSkor: 0 }, kolorektal: { g: 40, gSkor: 0 },
    hipotiroidi: { g: 12, gSkor: 0 }, hiperlipidemi: { g: 12, gSkor: 0 },
    hipertansiyon: { g: 14, gSkor: 0 }
  };

  /* ------------------------------------------------------------------ *
   * Soy ağacı (sentetik). Her satır: [anahtar, ad, yaş, cinsiyet, anne, baba,
   * tanılar, katılım varsayılanı, T.C.]. Akrabalık derecesi bu bağlardan,
   * giriş yapan kişiye göre hesaplanır.
   * ------------------------------------------------------------------ */
  const E = 'Erkek';
  const K = 'Kadın';
  const AILELER = [
    [
      ['dedeB', 'Mehmet Demir', 92, E, null, null, ['Kolon kanseri'], true, '00000000103'],
      ['babaanne', 'Fatma Demir', 89, K, null, null, [], true, '00000000106'],
      ['dedeA', 'Ali Yıldız', 91, E, null, null, [], true, '00000000105'],
      ['anneanne', 'Ayten Yıldız', 88, K, null, null, ['Osteoporoz'], true, '00000000107'],
      ['baba', 'Hasan Demir', 70, E, 'babaanne', 'dedeB', ['Tip 2 diyabet', 'Miyokard enfarktüsü (52 yaş)'], true, '00000000101'],
      ['amca', 'Hüseyin Demir', 66, E, 'babaanne', 'dedeB', ['Hipertansiyon'], true, '00000000108'],
      ['hala', 'Sevim Aksoy', 63, K, 'babaanne', 'dedeB', ['Hipotiroidi'], true, '00000000109'],
      ['anne', 'Gül Demir', 68, K, 'anneanne', 'dedeA', ['Hipertansiyon'], true, '00000000102'],
      ['teyze', 'Nermin Çetin', 65, K, 'anneanne', 'dedeA', ['Tip 2 diyabet'], true, '00000000110'],
      ['dayi', 'Murat Yıldız', 60, E, 'anneanne', 'dedeA', [], false, '00000000111'],
      ['SNT-0045', null, null, null, 'anne', 'baba', null, false, null],
      ['kardes', 'Emre Demir', 41, E, 'anne', 'baba', [], false, '00000000104'],
      ['kuzen1', 'Burak Demir', 39, E, null, 'amca', ['Kolon kanseri'], true, '00000000112'],
      ['kuzen2', 'Selin Çetin', 36, K, 'teyze', null, ['Astım'], false, '00000000113']
    ],
    [
      ['zDedeA', 'Kemal Arslan', 84, E, null, null, [], true, '00000000208'],
      ['zAnneanne', 'Nuran Arslan', 81, K, null, null, ['Osteoporoz'], false, '00000000203'],
      ['zBabaanne', 'Hatice Kaya', 83, K, null, null, [], true, '00000000204'],
      ['zAnne', 'Derya Kaya', 58, K, 'zAnneanne', 'zDedeA', ['Hipotiroidi'], true, '00000000201'],
      ['zTeyze', 'Pınar Arslan', 55, K, 'zAnneanne', 'zDedeA', ['Hipotiroidi'], true, '00000000205'],
      ['zDayi', 'Okan Arslan', 52, E, 'zAnneanne', 'zDedeA', ['Hiperlipidemi'], true, '00000000206'],
      ['zBaba', 'Serkan Kaya', 60, E, 'zBabaanne', null, ['Hiperlipidemi'], true, '00000000202'],
      ['SNT-0082', null, null, null, 'zAnne', 'zBaba', null, false, null],
      ['zKuzen', 'Ece Arslan', 27, K, null, 'zDayi', ['Astım'], false, '00000000207']
    ]
  ];

  /* Hekim panelindeki hastalık riskleri. "sistem" verilirse o sistemin riski kullanılır. */
  const HASTALIK_RISKLERI = {
    'SNT-0045': [
      { ad: 'Kardiyovasküler olay', sistem: 'kalpDamar' },
      { ad: 'Tip 2 diyabet', temel: 30, bilesen: 'diyabet' },
      { ad: 'Kolorektal kanser', temel: 12, bilesen: 'kolorektal' }
    ],
    'SNT-0082': [
      { ad: 'Alerjik astım', temel: 18 },
      { ad: 'Hipotiroidi', temel: 8, bilesen: 'hipotiroidi' },
      { ad: 'Hiperlipidemi', temel: 10, bilesen: 'hiperlipidemi' },
      { ad: 'Hipertansiyon', temel: 14, bilesen: 'hipertansiyon' }
    ]
  };

  /* İlaç etkileşim kuralları (ilaç gruplarına göre) */
  const ETKILESIM_KURALLARI = [
    {
      gruplar: ['ACE_INHIBITORU', 'POTASYUM'],
      duzey: 'Orta',
      risk: 'Hiperkalemi (kanda potasyum yüksekliği) riski',
      aciklama: 'ACE inhibitörleri potasyum atılımını azaltabilir; potasyum takviyesiyle birlikte kullanım kan potasyumunu yükseltebilir.',
      oneri: 'Hekim değerlendirmesi ve serum potasyum / böbrek fonksiyonu takibi önerilir.'
    }
  ];

  /* Sistem açıklamaları: birey paneli için gündelik dil (aile cümlesi onaya göre eklenir) */
  const ACIKLAMALAR = {
    'SNT-0045': {
      kalpDamar: 'Yüksek tansiyon ve yüksek kolesterol birlikte kalp ve damar hastalığı riskini artırır. Tansiyonunuzu ve kolesterolünüzü düzenli ölçtürün.',
      solunum: 'Astımınız ve şu anki boğaz-burun enfeksiyonunuz nefes darlığı atağı ihtimalini artırabilir.',
      bagisiklik: 'Şu anki enfeksiyon ve yaklaşan kış hesaba katıldı. Grip aşınız henüz yapılmamış görünüyor.',
      sindirim: 'Kayıtlarınızda şu anda bir mide veya bağırsak hastalığı yok.'
    },
    'SNT-0082': {
      kalpDamar: 'Kayıtlarınızda kalp veya damar hastalığı yok.',
      solunum: 'Polen alerjiniz bazı mevsimlerde burun akıntısı ve hapşırık yapabilir.',
      bagisiklik: 'Alerjiniz ve D vitamini düşüklüğünüz hesaba katıldı.',
      sindirim: 'Kayıtlarınızda şu anda bir mide veya bağırsak hastalığı yok.'
    }
  };

  /* Hekime akraba tanısı değil, yalnızca hastalık grubu ve yakınlık derecesi aktarılır */
  const HASTALIK_GRUBU = {
    'Tip 2 diyabet': 'Metabolik hastalık',
    'Miyokard enfarktüsü (52 yaş)': 'Kalp-damar hastalığı',
    'Hipertansiyon': 'Kalp-damar hastalığı',
    'Kolon kanseri': 'Sindirim sistemi kanseri',
    'Hipotiroidi': 'Tiroid hastalığı',
    'Hiperlipidemi': 'Kan yağı bozukluğu',
    'Osteoporoz': 'Kemik hastalığı',
    'Astım': 'Solunum hastalığı'
  };

  /* Birey paneli: riske göre dikkat edilecekler (akraba bilgisi içermez) */
  const DIKKAT = {
    'Kardiyovasküler olay': 'Tansiyon ve kolesterolünüzü düzenli ölçtürün, tuzu azaltın, hareket edin. Göğüs ağrısı veya ani güçsüzlükte 112’yi arayın.',
    'Tip 2 diyabet': 'Şeker testinizi aksatmayın; kilonuza ve şekerli yiyeceklere dikkat edin.',
    'Kolorektal kanser': 'Kontrol zamanını doktorunuzla konuşun. Dışkıda kan veya açıklanamayan kilo kaybında beklemeyin.',
    'Alerjik astım': 'Polen mevsiminde nefes darlığı veya hırıltı olursa doktora başvurun.',
    'Hipotiroidi': 'Sürekli yorgunluk veya kilo artışı olursa tiroid testi isteyin.',
    'Hiperlipidemi': 'Kan yağlarınızı belirli aralıklarla ölçtürün; yağlı beslenmeyi sınırlayın.',
    'Hipertansiyon': 'Tansiyonunuzu düzenli ölçtürün, tuzu azaltın ve hareket edin. Değerlendirme için hekiminize danışın.'
  };
  const SADE_RISK = {
    'Kardiyovasküler olay': 'Kalp krizi',
    'Tip 2 diyabet': 'Şeker hastalığı',
    'Kolorektal kanser': 'Kalın bağırsak kanseri',
    'Alerjik astım': 'Alerjiye bağlı astım',
    'Hipotiroidi': 'Tiroidin az çalışması',
    'Hiperlipidemi': 'Kanda yağ yüksekliği',
    'Hipertansiyon': 'Yüksek tansiyon'
  };
  const SADE_TARAMA = {
    'HbA1c testi': 'Şeker testi (son 3 ayın ortalaması)',
    'Kolonoskopi': 'Kalın bağırsak kontrolü (kolonoskopi)',
    'Servikal kanser taraması': 'Rahim ağzı kanseri taraması',
    'Gaitada gizli kan testi': 'Dışkıda gizli kan testi (kalın bağırsak taraması)',
    'Kemik yoğunluğu ölçümü': 'Kemik erimesi taraması (kemik yoğunluğu ölçümü)',
    'Pnömokok aşısı': 'Zatürre (pnömokok) aşısı'
  };
  const SADE_ILAC_TURU = {
    ibuprofen: 'Ağrı kesici ve ateş düşürücü', naproksen: 'Ağrı kesici', parasetamol: 'Ağrı kesici ve ateş düşürücü',
    amoksisilin: 'Antibiyotik (penisilin grubu)', spironolakton: 'İdrar söktürücü', propranolol: 'Kalp ve tansiyon ilacı'
  };

  const GENEL_ACIKLAMA = {
    kalpDamar: 'Tansiyonunuzu ve kolesterolünüzü düzenli ölçtürün.',
    solunum: 'Nefes darlığı veya uzayan öksürük olursa doktora başvurun.',
    bagisiklik: 'Aşılarınızı ve yıllık kontrolünüzü aksatmayın.',
    sindirim: 'Dışkılama düzeninde kalıcı değişiklik olursa doktora başvurun.'
  };
  const GENEL_FAKTOR = { ailesel: 25, kisisel: 45, capraz: 20, mevsimsel: 10 };
  const GENEL_RISKLER = [
    { ad: 'Kardiyovasküler olay', sistem: 'kalpDamar' },
    { ad: 'Tip 2 diyabet', temel: 15, bilesen: 'diyabet' },
    { ad: 'Kolorektal kanser', temel: 8, bilesen: 'kolorektal' },
    { ad: 'Hipotiroidi', temel: 6, bilesen: 'hipotiroidi' },
    { ad: 'Hiperlipidemi', temel: 10, bilesen: 'hiperlipidemi' },
    { ad: 'Hipertansiyon', temel: 12, bilesen: 'hipertansiyon' }
  ];

  /* Skor faktörlerinin dağılımı (%), ailesel bileşen açıkken */
  const FAKTORLER = {
    'SNT-0045': { ailesel: 30, kisisel: 40, capraz: 20, mevsimsel: 10 },
    'SNT-0082': { ailesel: 15, kisisel: 50, capraz: 10, mevsimsel: 25 }
  };

  /* "İlaçlarım" sekmesinde denemek için eklenebilen ilaçlar */
  const ILAC_KATALOGU = [
    { id: 'ibuprofen', ad: 'İbuprofen', doz: '400 mg', grup: 'NSAII', tur: 'Ağrı kesici (NSAİİ)' },
    { id: 'naproksen', ad: 'Naproksen', doz: '550 mg', grup: 'NSAII', tur: 'Ağrı kesici (NSAİİ)' },
    { id: 'parasetamol', ad: 'Parasetamol', doz: '500 mg', grup: 'PARASETAMOL', tur: 'Ağrı kesici' },
    { id: 'amoksisilin', ad: 'Amoksisilin', doz: '1 g', grup: 'PENISILIN', tur: 'Penisilin grubu antibiyotik' },
    { id: 'spironolakton', ad: 'Spironolakton', doz: '25 mg', grup: 'K_TUTUCU', tur: 'Potasyum tutucu idrar söktürücü' },
    { id: 'propranolol', ad: 'Propranolol', doz: '40 mg', grup: 'SECICI_OLMAYAN_BETA_BLOKER', tur: 'Beta bloker' }
  ];

  /* ------------------------------------------------------------------ *
   * Tedavi yanıtı takibi: sentetik test sonuçları ve değerlendirme kuralları
   *   yon : istenen yön (-1 düşmesi, +1 yükselmesi iyi)
   *   esik: anlamlı sayılan en küçük değişim (DEMO değeri, uzman onayı gerekir)
   *   alt / ust: referans aralığı (güvenlik testlerinde kullanılır)
   * ------------------------------------------------------------------ */
  const TESTLER = {
    sbp:  { ad: 'Sistolik kan basıncı', birim: 'mmHg', esik: 5 },
    ldl:  { ad: 'LDL kolesterol', birim: 'mg/dL', esik: 15 },
    k:    { ad: 'Serum potasyum', birim: 'mmol/L', esik: 0.5, alt: 3.5, ust: 5.1 },
    kre:  { ad: 'Kreatinin', birim: 'mg/dL', esik: 0.3, alt: 0.7, ust: 1.3 },
    alt:  { ad: 'ALT (karaciğer enzimi)', birim: 'U/L', esik: 20, alt: 0, ust: 41 },
    pef:  { ad: 'Tepe akım hızı (PEF)', birim: 'L/dk', esik: 20 },
    dvit: { ad: '25-OH D vitamini', birim: 'ng/mL', esik: 5 }
  };

  const TAHLILLER = {
    'SNT-0045': {
      sbp: [['2026-02', 152], ['2026-06', 142], ['2026-09', 134], ['2026-11', 132]],
      ldl: [['2026-02', 172], ['2026-06', 128], ['2026-09', 108], ['2026-11', 104]],
      k:   [['2026-02', 4.3], ['2026-06', 4.6], ['2026-09', 5.2], ['2026-11', 5.4]],
      kre: [['2026-02', 0.95], ['2026-06', 1.0], ['2026-09', 1.04], ['2026-11', 1.05]],
      alt: [['2026-02', 28], ['2026-06', 31], ['2026-09', 33], ['2026-11', 30]],
      pef: [['2026-02', 430], ['2026-06', 436], ['2026-09', 428], ['2026-11', 432]]
    },
    'SNT-0082': {
      dvit: [['2026-05', 14], ['2026-08', 28], ['2026-11', 33]]
    }
  };

  /* İlaç başlangıçları ve izlenen testler. minAy: etkinin değerlendirilebileceği en erken süre */
  const TEDAVILER = {
    'SNT-0045': {
      'Ramipril':            { baslangic: '2026-03', etkinlik: [['sbp', -1, 1]], guvenlik: [['k', 1], ['kre', 1]] },
      'Atorvastatin':        { baslangic: '2026-04', etkinlik: [['ldl', -1, 2]], guvenlik: [['alt', 2]] },
      'Potasyum takviyesi':  { baslangic: '2026-07', etkinlik: [], guvenlik: [['k', 1]] },
      'Salbutamol inhaler':  { baslangic: '2026-05', etkinlik: [['pef', 1, 1]], guvenlik: [],
                               not: 'Rahatlatıcı ilaçtır; bazal PEF değerinde kalıcı değişim beklenmez.' }
    },
    'SNT-0082': {
      'Kolekalsiferol (D3 vitamini)': { baslangic: '2026-06', etkinlik: [['dvit', 1, 2]], guvenlik: [] },
      'Setirizin': { baslangic: '2026-04', etkinlik: [], guvenlik: [], not: 'Bu ilaç için izlenen bir test tanımlı değil.' }
    }
  };

  /* ------------------------------------------------------------------ *
   * Hastalığa göre tedaviler
   * ------------------------------------------------------------------ */
  const HASTALIK_TEDAVILERI = {
    'SNT-0045': { 'I10': ['Ramipril', 'Potasyum takviyesi'], 'E78.0': ['Atorvastatin'], 'J45.9': ['Salbutamol inhaler'] },
    'SNT-0082': { 'J30.1': ['Setirizin'], 'E55.9': ['Kolekalsiferol (D3 vitamini)'] }
  };

  /* Akut enfeksiyon (J06.9) senaryosu: 5 günlük sentetik izlem. tur: Etkinlik / Güvenlik / Seyir */
  const ENFEKSIYON = {
    olcumler: [
      { kod: 'ates', ad: 'Ateş', birim: '°C', once: 38.4, tur: 'Etkinlik', yon: -1, esik: 0.5 },
      { kod: 'agri', ad: 'Boğaz ağrısı (0–10)', birim: 'puan', once: 7, tur: 'Etkinlik', yon: -1, esik: 2 },
      { kod: 'crp', ad: 'CRP (enfeksiyon göstergesi)', birim: 'mg/L', once: 18, tur: 'Seyir', yon: -1, esik: 5 },
      { kod: 'sbp', ad: 'Sistolik kan basıncı', birim: 'mmHg', once: 132, tur: 'Güvenlik', esik: 5 },
      { kod: 'kre', ad: 'Kreatinin', birim: 'mg/dL', once: 1.05, tur: 'Güvenlik', esik: 0.3, ust: 1.3 },
      { kod: 'k', ad: 'Serum potasyum', birim: 'mmol/L', once: 5.4, tur: 'Güvenlik', esik: 0.5, ust: 5.1 }
    ],
    tedaviler: {
      ibuprofen: {
        ad: 'Nurofen (ibuprofen 400 mg)',
        sonra: { ates: 36.8, agri: 3, crp: 8, sbp: 144, kre: 1.34, k: 5.6 },
        sadeUyari: 'Bu ilaç enfeksiyonu iyileştirmez, yalnızca ağrı ve ateşi hafifletir. Tansiyonunuzu ve böbreklerinizi olumsuz etkileyebilir.',
        uyari: 'İbuprofen enfeksiyonu iyileştirmez, belirtileri hafifletir. Hipertansiyonda ve ramipril ile birlikte tansiyonu ve böbrek değerlerini olumsuz etkileyebilir.'
      },
      parasetamol: {
        ad: 'Parasetamol 500 mg',
        sonra: { ates: 37.0, agri: 4, crp: 8, sbp: 133, kre: 1.06, k: 5.4 },
        sadeUyari: 'Bu ilaç enfeksiyonu iyileştirmez, yalnızca ağrı ve ateşi hafifletir. Doktorunuzun söylediğinden fazla veya uzun süre almayın.',
        uyari: 'Parasetamol enfeksiyonu iyileştirmez, belirtileri hafifletir. Uzun süreli yüksek dozda hipertansif hastalarda tansiyonu yükseltebilir.'
      }
    }
  };

  /* Antibiyotik farkındalığı (bilgilendirme; tedavi kararı hekime aittir) */
  const ANTIBIYOTIK_BILGI = {
    sade: [
      'Boğaz ve burun enfeksiyonlarının çoğuna virüsler yol açar; antibiyotik virüslere etki etmez.',
      'Antibiyotiği yalnızca doktor yazarsa kullanın. Evde kalanı ya da başkasının ilacını almayın.',
      'Yazıldıysa dozunu ve süresini kendiniz değiştirmeyin.',
      'Nefes darlığı, geçmeyen yüksek ateş veya kötüleşme olursa doktora başvurun.'
    ],
    klinik: [
      'Akut üst solunum yolu enfeksiyonlarının çoğu viral etiyolojilidir.',
      'Antibiyotik endikasyonu klinik değerlendirme ve gerekirse testle belirlenmelidir.',
      'Antibiyotik düşünülürse kayıtlı ilaç alerjileri kontrol edilmelidir.'
    ]
  };

  /* ------------------------------------------------------------------ *
   * Aile üyelerinin kendi hesapları ve kişiye göre akrabalık dereceleri
   * ------------------------------------------------------------------ */
  const TANI_KODU = {
    'Tip 2 diyabet': 'E11', 'Miyokard enfarktüsü (52 yaş)': 'I25.2', 'Hipertansiyon': 'I10',
    'Kolon kanseri': 'C18', 'Hipotiroidi': 'E03.9', 'Hiperlipidemi': 'E78.5', 'Osteoporoz': 'M81', 'Astım': 'J45.9'
  };

  function uyeProfili(id, tc, ad, yas, cinsiyet, durumlar) {
    const var_ = (d) => durumlar.includes(d);
    const skor = 90 - 6 * durumlar.length;
    return {
      id, tc, ad, yas, cinsiyet,
      temel: {
        genelSkor: skor,
        sistemler: {
          kalpDamar: 15 + (var_('Hipertansiyon') ? 25 : 0) + (var_('Miyokard enfarktüsü (52 yaş)') ? 30 : 0) +
            (var_('Hiperlipidemi') ? 12 : 0) + (var_('Tip 2 diyabet') ? 10 : 0),
          solunum: var_('Astım') ? 42 : 12,
          bagisiklik: var_('Hipotiroidi') ? 30 : 15,
          sindirim: var_('Kolon kanseri') ? 55 : 10
        }
      },
      trend: [-4, -3, -4, -2, -2, -2, -1, -1, -1, 0, 0, 0].map((f) => skor + f),
      degisim3Ay: 1,
      tanilar: durumlar.map((d) => ({ kod: TANI_KODU[d], ad: d, tip: 'Kronik' })),
      ilaclar: [],
      alerjiler: [],
      taramalar: [{ ad: 'Yıllık genel kontrol', tarih: '2027-03' }]
    };
  }

  /** İki kişinin ortak atalar üzerinden akrabalık katsayısı: 1/2 → 1. derece, 1/4 → 2. derece... */
  function akrabalikDerecesi(agac, a, b) {
    const atalar = (id, uzaklik = 0, liste = []) => {
      if (!id) return liste;
      liste.push([id, uzaklik]);
      atalar(agac[id][0], uzaklik + 1, liste);
      atalar(agac[id][1], uzaklik + 1, liste);
      return liste;
    };
    const xa = atalar(a);
    const xb = atalar(b);
    const ortak = xa.flatMap(([id, n]) => xb.filter(([i]) => i === id).map(([, m]) => ({ id, n: n + m })));
    // Daha yakın bir ortak atanın üzerinden geçen yollar iki kez sayılmaz
    const katsayi = ortak
      .filter((o) => !ortak.some((alt) => alt.id !== o.id && alt.n < o.n && atalar(alt.id).some(([i]) => i === o.id)))
      .reduce((t, o) => t + Math.pow(0.5, o.n), 0);
    return katsayi ? Math.round(Math.log2(1 / katsayi)) : null;
  }

  const TANI_ADI = {
    'SNT-0045': { 'I10': 'Hipertansiyon', 'J45.9': 'Astım', 'E78.0': 'Hiperlipidemi' },
    'SNT-0082': {}
  };

  AILELER.forEach((aile) => {
    const agac = {};   // kimlik → [anne, baba]
    const kimlik = {}; // ağaçtaki anahtar → profil kimliği
    aile.forEach(([anahtar, , , , , , , , tc]) => { kimlik[anahtar] = tc ? 'SNT-0' + tc.slice(-3) : anahtar; });
    aile.forEach(([anahtar, ad, yas, cinsiyet, anne, baba, durumlar, katilim, tc]) => {
      const id = kimlik[anahtar];
      agac[id] = [kimlik[anne] || null, kimlik[baba] || null];
      if (ad) PROFILLER[id] = uyeProfili(id, tc, ad, yas, cinsiyet, durumlar);
      PROFILLER[id].katilimVarsayilan = katilim;
    });
    const uyeler = Object.keys(agac);
    uyeler.forEach((id) => {
      PROFILLER[id].aile = uyeler.filter((x) => x !== id)
        .map((x) => ({ id: x, derece: akrabalikDerecesi(agac, id, x), durumlar: PROFILLER[x].tanilar.map((t) => TANI_ADI[x] ? TANI_ADI[x][t.kod] || t.ad : t.ad) }))
        .filter((x) => AGIRLIK[x.derece]);
    });
  });

  /* ------------------------------------------------------------------ *
   * Depolama (tarayıcı izin vermezse bellekte tutulur)
   * ------------------------------------------------------------------ */
  const bellek = {};

  function oku(anahtar) {
    try {
      const v = root.localStorage.getItem(anahtar);
      return v === null ? null : JSON.parse(v);
    } catch (e) {
      return anahtar in bellek ? bellek[anahtar] : null;
    }
  }

  function yaz(anahtar, deger) {
    bellek[anahtar] = deger;
    try { root.localStorage.setItem(anahtar, JSON.stringify(deger)); } catch (e) { /* bellek yedeği */ }
  }

  /* ------------------------------------------------------------------ *
   * Yardımcılar
   * ------------------------------------------------------------------ */
  const kopya = (o) => JSON.parse(JSON.stringify(o));
  const sinirla = (n) => Math.max(0, Math.min(100, n));

  function profilBul(profilId) {
    const p = PROFILLER[profilId];
    if (!p) throw new Error('Bilinmeyen profil: ' + profilId);
    return p;
  }

  function riskDuzeyi(yuzde) {
    if (yuzde >= 60) return 'Yüksek';
    if (yuzde >= 30) return 'Orta';
    return 'Düşük';
  }

  /* ------------------------------------------------------------------ *
   * Aile onayı
   * ------------------------------------------------------------------ */
  /** Her kişinin tek onayı vardır: aile analizine katılan hem görür hem görülür. */
  function aileKatilimi(profilId) {
    const kayit = (oku(KATILIM_KEY) || {})[profilId];
    return typeof kayit === 'boolean' ? kayit : profilBul(profilId).katilimVarsayilan;
  }

  function aileKatilimiAyarla(profilId, katiliyor) {
    profilBul(profilId);
    const tum = oku(KATILIM_KEY) || {};
    tum[profilId] = Boolean(katiliyor);
    yaz(KATILIM_KEY, tum);
  }

  /** Hesaba katılacak akrabalar: iki taraf da katılıyorsa */
  function onaylar(profilId) {
    const ben = aileKatilimi(profilId);
    const sonuc = {};
    // Canlı API'den gelen akrabada onay bilgisi kayıtla birlikte gelir
    profilBul(profilId).aile.forEach((a) => { sonuc[a.id] = ben && (a.onay !== undefined ? a.onay : aileKatilimi(a.id)); });
    return sonuc;
  }

  /** Aile listesi: arayüze yalnızca derece ve katılım gider; kim olduğu gitmez. */
  function aileAgaci(profilId) {
    const durum = onaylar(profilId);
    return profilBul(profilId).aile
      .map((a) => ({ derece: a.derece, onayli: durum[a.id] }))
      .sort((a, b) => a.derece - b.derece || Number(b.onayli) - Number(a.onayli));
  }

  /** Hekim için: onaylı akrabalardan hastalık grubu + en yakın derece + kişi sayısı */
  function aileDereceOzeti(profilId) {
    const durum = onaylar(profilId);
    const gruplar = {};
    profilBul(profilId).aile.filter((a) => durum[a.id]).forEach((a) => {
      [...new Set(a.durumlar.map((d) => HASTALIK_GRUBU[d]).filter(Boolean))].forEach((grup) => {
        const g = gruplar[grup] || (gruplar[grup] = { grup, sayilar: {} });
        const derece = a.derece;
        g.sayilar[derece] = (g.sayilar[derece] || 0) + 1;
      });
    });
    return Object.values(gruplar)
      .flatMap((g) => Object.entries(g.sayilar).map(([derece, sayi]) => ({ grup: g.grup, derece: Number(derece), sayi })))
      .sort((a, b) => a.derece - b.derece || a.grup.localeCompare(b.grup, 'tr'));
  }

  /* ---------- Hasta onaylı hekim erişimi (simülasyon) ---------- */
  const tcIleBul = (tc) => (Object.values(PROFILLER).find((p) => p.tc === tc) || {}).id || null;
  const erisimDurumu = (profilId) => (oku(ERISIM_KEY) || {})[profilId] || null;

  function erisimKaydet(profilId, kayit) {
    const tum = oku(ERISIM_KEY) || {};
    if (kayit) tum[profilId] = kayit;
    else delete tum[profilId];
    yaz(ERISIM_KEY, tum);
  }

  function erisimTalebiOlustur(profilId, doktor) {
    profilBul(profilId);
    const talepNo = Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
    erisimKaydet(profilId, { talepNo, doktor, durum: 'bekliyor' });
    return talepNo;
  }

  function erisimYanitla(profilId, onay) {
    const e = erisimDurumu(profilId);
    if (e) erisimKaydet(profilId, Object.assign(e, { durum: onay ? 'onaylandi' : 'reddedildi' }));
  }

  /* ------------------------------------------------------------------ *
   * Dinamik skor hesabı
   * ------------------------------------------------------------------ */
  /** Denklem 1: G = min(1, Σ wᵢ·Iᵢ) · alan   (alan: 'g' ya da 'gSkor') */
  const modelBul = (profilId) => AILE_MODELI[profilId] || GENEL_MODEL;
  const hastaMi = (kisi, bilesen) => kisi.durumlar.some((d) => BILESEN_HASTALIK[bilesen].includes(d));

  function aileselG(profilId, bilesen, durum, alan = 'g') {
    const m = modelBul(profilId)[bilesen];
    if (!m) return 0;
    const toplam = profilBul(profilId).aile
      .reduce((t, a) => t + (durum[a.id] && hastaMi(a, bilesen) ? AGIRLIK[a.derece] : 0), 0);
    return Math.min(1, toplam) * m[alan];
  }

  function aciklamaOlustur(p, anahtar, durum) {
    let metin = (ACIKLAMALAR[p.id] || GENEL_ACIKLAMA)[anahtar];
    // Birey panelinde akraba adı ya da hastalığı hiçbir metne yazılmaz
    if (aileselG(p.id, anahtar, durum)) metin += ' Aile öykünüz de hesaba katıldı; bu alana dikkat edin.';
    return metin;
  }

  function faktorDagilimi(profilId, oran) {
    // oran: kullanılan ailesel katkının, tüm onaylar açıkkenki katkıya bölümü (0–1)
    const f = FAKTORLER[profilId] || GENEL_FAKTOR;
    const ailesel = Math.round(f.ailesel * oran);
    const olcek = (100 - ailesel) / (100 - f.ailesel);
    const kisisel = Math.round(f.kisisel * olcek);
    const capraz = Math.round(f.capraz * olcek);
    return [
      { ad: 'Aileden gelen risk', oran: ailesel },
      { ad: 'Kendi sağlık geçmişiniz', oran: kisisel },
      { ad: 'Hastalıkların birbirine etkisi', oran: capraz },
      { ad: 'Mevsim etkisi', oran: 100 - ailesel - kisisel - capraz }
    ];
  }

  /* ------------------------------------------------------------------ *
   * [Canlı analiz] GET /api/analiz/{kisi_id} yanıtı (XGBoost + SHAP + kural tabanlı karar destek), api-service.js
   * tarafından profile `canliAnaliz` olarak yüklenir. Canlı modda simülasyon ASLA canlı sonuç gibi gösterilmez:
   * analiz yüklenmemişse hata fırlatılır. Mock modda (canlı analiz yok) aşağıdaki simülasyon çalışır.
   * ------------------------------------------------------------------ */
  const canliMod = () => Boolean(root.SaglikIziApi && root.SaglikIziApi.canli);
  const testAdlari = {};   // canlı Observation'lardan gelen test adları (sade ad bulunamazsa kullanılır)

  function canliAnaliz(profilId) {
    const p = profilBul(profilId);
    if (p.canliAnaliz) return p.canliAnaliz;
    if (canliMod()) throw new Error('Canlı analiz sonucu yüklenmedi; simülasyon sonucu canlı veri gibi gösterilmez.');
    return null;
  }

  function canliSkor(profilId, a) {
    return {
      profilId,
      canli: true,
      genelSkor: a.saglik_izi_skoru.deger,
      degisim3Ay: null,   // geçmiş skor kaydı yok: sahte değişim/trend uydurulmaz
      trend: { etiketler: [], degerler: [], yeterliGecmis: false, mesaj: a.trend.mesaj },
      sistemler: a.sistemler.map((s) => ({
        anahtar: s.anahtar, ad: s.ad, risk: s.risk, duzey: s.duzey, aileselKatki: s.aileselKatki,
        aciklama: s.aciklama, yontem: s.yontem
      })),
      faktorler: a.faktorler.map((f) => ({ ad: f.ad, oran: f.oran })),
      faktorNotu: a.faktor_notu + (a.m_ogrenildi ? '' : ' Mevsim etkisi, eğitim verisinde değişkenlik olmadığından model tarafından öğrenilmedi.'),
      G: { durum: a.aile.g_durumu, sistemler: {}, genelSkor: 0 }
    };
  }

  function skorHesapla(profilId) {
    const canli = canliAnaliz(profilId);
    if (canli) return canliSkor(profilId, canli);
    const p = profilBul(profilId);
    const durum = onaylar(profilId);
    const hepsiAcik = {};
    p.aile.forEach((a) => { hepsiAcik[a.id] = true; });

    const G = { sistemler: {}, genelSkor: 0 };
    let kullanilan = 0;
    let enFazla = 0;

    const sistemler = Object.keys(SISTEM_ADLARI).map((anahtar) => {
      const katki = aileselG(profilId, anahtar, durum);
      G.sistemler[anahtar] = katki;
      G.genelSkor += aileselG(profilId, anahtar, durum, 'gSkor');
      kullanilan += katki;
      enFazla += aileselG(profilId, anahtar, hepsiAcik);
      const risk = sinirla(Math.round(p.temel.sistemler[anahtar] + katki));
      return {
        anahtar,
        ad: SISTEM_ADLARI[anahtar],
        risk,
        duzey: riskDuzeyi(risk),
        aileselKatki: katki,
        aciklama: aciklamaOlustur(p, anahtar, durum)
      };
    });

    const oran = enFazla ? Math.min(1, kullanilan / enFazla) : 0;
    G.durum = kullanilan === 0 ? 'yok' : oran < 1 ? 'kismi' : 'tam';

    const genelSkor = sinirla(Math.round(p.temel.genelSkor - G.genelSkor));

    // Onay değişince geçmiş aylar da aynı girdilerle yeniden hesaplanmış sayılır
    const fark = genelSkor - p.trend[p.trend.length - 1];

    return {
      profilId,
      genelSkor,
      degisim3Ay: p.degisim3Ay,
      trend: { etiketler: AY_ETIKETLERI.slice(), degerler: p.trend.map((v) => sinirla(v + fark)) },
      sistemler,
      faktorler: faktorDagilimi(profilId, oran),
      G
    };
  }

  function hastalikRiskleri(profilId) {
    const canli = canliAnaliz(profilId);
    if (canli) {
      // Kişinin zaten tanısı olan hastalık "risk" olarak listelenmez (simülasyondaki genel kuralla aynı)
      return canli.hastalik_riskleri.filter((h) => !h.tani_kaydi_var).map((h) => ({
        ad: h.ad, sadeAd: SADE_RISK[h.ad] || h.sade_ad, dikkat: DIKKAT[h.ad] || 'Belirtiler için doktorunuza danışın.',
        risk: h.risk, duzey: h.duzey, yontem: h.yontem,
        shap: h.shap_faktorleri || null,           // yalnızca ML modeli olan hedeflerde (kural tabanlı göstergede SHAP uydurulmaz)
        kanit: h.degerlendirme_kanit || null       // ek model değerlendirmesinden olasılık bilgisi kanıtı (yoksa uyarı gösterilmez)
      })).sort((a, b) => b.risk - a.risk);
    }
    const durum = onaylar(profilId);
    const skor = skorHesapla(profilId);
    // Kişinin zaten tanısı olan hastalık "risk" olarak listelenmez
    const kendi = profilBul(profilId).tanilar.map((t) => t.ad);
    return (HASTALIK_RISKLERI[profilId] || GENEL_RISKLER.filter((h) => !kendi.includes(h.ad))).map((h) => {
      const risk = h.sistem
        ? skor.sistemler.find((x) => x.anahtar === h.sistem).risk
        : sinirla(Math.round(h.temel + (h.bilesen ? aileselG(profilId, h.bilesen, durum) : 0)));
      return { ad: h.ad, sadeAd: SADE_RISK[h.ad] || h.ad, dikkat: DIKKAT[h.ad], risk, duzey: riskDuzeyi(risk) };
    }).sort((a, b) => b.risk - a.risk);
  }

  /* ------------------------------------------------------------------ *
   * Profil, ilaç ve tarama sorguları
   * ------------------------------------------------------------------ */
  function profilListesi() {
    return Object.values(PROFILLER).map(({ id, ad, yas, cinsiyet }) => ({ id, ad, yas, cinsiyet }));
  }

  function etkilesimleriBul(profilId) {
    const canli = canliAnaliz(profilId);
    if (canli) {
      return canli.ilac_uyarilari.filter((u) => u.etkilesim).map((u) => ({
        ilaclar: u.etkilesim.ilaclar, duzey: u.duzey, risk: u.etkilesim.risk, aciklama: u.etkilesim.aciklama, oneri: u.etkilesim.oneri
      }));
    }
    const ilaclar = profilBul(profilId).ilaclar;
    return ETKILESIM_KURALLARI
      .map((kural) => {
        const eslesen = kural.gruplar.map((g) => ilaclar.find((i) => i.grup === g));
        if (eslesen.some((i) => !i)) return null;
        return {
          ilaclar: eslesen.map((i) => i.ad),
          duzey: kural.duzey,
          risk: kural.risk,
          aciklama: kural.aciklama,
          oneri: kural.oneri
        };
      })
      .filter(Boolean);
  }

  /* ---------- Simüle ilaç ekleme ---------- */
  function ekIlacIdleri(profilId) {
    profilBul(profilId);
    return ((oku(EK_ILAC_KEY) || {})[profilId] || []).slice();
  }

  function ekIlacAyarla(profilId, ilacId, ekli) {
    if (!ILAC_KATALOGU.some((i) => i.id === ilacId)) throw new Error('Bilinmeyen ilaç: ' + ilacId);
    const liste = ekIlacIdleri(profilId).filter((id) => id !== ilacId);
    if (ekli) liste.push(ilacId);
    const tum = oku(EK_ILAC_KEY) || {};
    tum[profilId] = liste;
    yaz(EK_ILAC_KEY, tum);
  }

  function aktifIlaclar(profilId) {
    const ekler = ekIlacIdleri(profilId)
      .map((id) => Object.assign({ simule: true }, ILAC_KATALOGU.find((i) => i.id === id)))
      .filter((i) => i.ad);
    return kopya(profilBul(profilId).ilaclar).concat(ekler);
  }

  /**
   * Tüm ilaç uyarıları. Küçük bir demo kural setidir; uyarı çıkmaması
   * ilacın güvenli olduğu anlamına gelmez.
   */
  function ilacUyarilari(profilId) {
    const canli = canliAnaliz(profilId);
    if (canli) {
      return canli.ilac_uyarilari.map(({ id, duzey, baslik, metin, klinikBaslik, klinikMetin }) =>
        ({ id, duzey, baslik, metin, klinikBaslik, klinikMetin }));
    }
    const p = profilBul(profilId);
    const ilaclar = aktifIlaclar(profilId);
    const grupta = (g) => ilaclar.filter((i) => i.grup === g);
    const var_ = (g) => grupta(g).length > 0;
    const tani = (kod) => p.tanilar.some((t) => t.kod === kod);
    const adlar = (g) => grupta(g).map((i) => i.ad).join(', ');
    const u = [];
    // baslik/metin: birey paneli; klinikBaslik/klinikMetin: hekim paneli
    const ekle = (id, duzey, baslik, metin, klinikBaslik, klinikMetin) =>
      u.push({ id, duzey, baslik, metin, klinikBaslik, klinikMetin });

    etkilesimleriBul(profilId).forEach((e) => {
      ekle('ace-k', e.duzey, `Birlikte dikkat: ${e.ilaclar.join(' + ')}`,
        'Bu ikisi birlikte kanınızdaki potasyumu yükseltebilir. Doktorunuz kan testiyle takip etmeli; ilacı kendiniz bırakmayın.',
        `Etkileşim: ${e.ilaclar.join(' + ')}`, `${e.risk}. ${e.aciklama} ${e.oneri}`);
    });

    if (p.alerjiler.some((a) => a.startsWith('Penisilin'))) {
      if (var_('PENISILIN')) {
        ekle('alerji-cakisma', 'Yüksek', `Alerjiniz var: ${adlar('PENISILIN')}`,
          'Kayıtlarınızda penisilin alerjisi var. Bu ilacı almadan önce doktorunuza veya eczacınıza sorun. Nefes darlığı ya da yüzde şişme olursa 112’yi arayın.',
          `Alerji kontrendikasyonu: ${adlar('PENISILIN')}`,
          'Kayıtlı penisilin grubu alerjisi. İlaç uygulanmamalı; reaksiyon öyküsü sorgulanmalı ve alternatif değerlendirilmeli.');
      } else {
        ekle('alerji', 'Yüksek', 'Penisilin alerjiniz var',
          'Size antibiyotik yazılırken doktorunuza ve eczacınıza bu alerjiyi söyleyin.',
          'İlaç alerjisi: Penisilin grubu', 'Antibiyotik seçiminde dikkate alınmalıdır.');
      }
    }

    // ACE inhibitörü ve ARB aynı böbrek kurallarına girer (backend ml/karar_destek.py ile aynı)
    const ras = grupta('ACE_INHIBITORU').concat(grupta('ARB'));
    const rasAdlar = ras.map((i) => i.ad).join(', ');
    if (ras.length) {
      ekle('bobrek', 'Orta', `Böbrek kontrolü gerekli: ${rasAdlar}`,
        `${ras.length > 1 ? 'Bu ilaçları' : 'Bu ilacı'} kullanırken böbrekleriniz kan testiyle düzenli kontrol edilmeli.`,
        `Renal izlem: ${rasAdlar}`, 'Kreatinin, eGFR ve serum K+ takibi önerilir.');
    }

    if (var_('NSAII')) {
      if (ras.length || tani('I10')) {
        ekle('nsaii-tansiyon', 'Yüksek', `Tansiyon ve böbrek uyarısı: ${adlar('NSAII')}`,
          'Bu ağrı kesici tansiyonunuzu yükseltebilir, tansiyon ilacınızın etkisini azaltabilir ve böbreklerinizi yorabilir. Almadan önce doktorunuza sorun.',
          `NSAİİ + hipertansiyon / ACE inhibitörü-ARB: ${adlar('NSAII')}`,
          'Kan basıncında yükselme, antihipertansif etkide azalma ve akut böbrek hasarı riski. Alternatif analjezik değerlendirilmeli.');
      }
      if (tani('J45.9')) {
        ekle('nsaii-astim', 'Orta', `Astım uyarısı: ${adlar('NSAII')}`,
          'Bazı astım hastalarında bu ilaç nefes darlığı atağı başlatabilir.',
          `NSAİİ ve astım: ${adlar('NSAII')}`, 'NSAİİ ile alevlenen solunum yolu hastalığı öyküsü sorgulanmalı.');
      }
      const diuretik = grupta('DIURETIK').concat(grupta('K_TUTUCU'));
      if (ras.length && diuretik.length) {
        const uclu = diuretik.concat(ras, grupta('NSAII')).map((i) => i.ad).join(' + ');
        ekle('uclu-bobrek', 'Yüksek', `Üç ilaç birlikte böbreği zorlayabilir: ${adlar('NSAII')}`,
          'İdrar söktürücü, tansiyon ilacı ve bu ağrı kesici birlikte kullanıldığında böbrekleriniz ani zarar görebilir; risk ilk haftalarda daha yüksektir. Ağrı kesiciyi almadan önce doktorunuza sorun, diğer ilaçlarınızı kendiniz bırakmayın.',
          `Üçlü kombinasyon (diüretik + ACE inhibitörü/ARB + NSAİİ): ${uclu}`,
          'Diüretik, ACE inhibitörü/ARB ve NSAİİ birlikteliği akut böbrek hasarı riskini artırır (Lapi ve ark., BMJ 2013;346:e8525: hız oranı 1,31 [%95 GA 1,12–1,53]; birlikte kullanımın ilk 30 gününde 1,82 [1,35–2,46]; ikili birlikteliklerde artış gösterilmedi). NSAİİ\'den kaçınılmalı ya da kreatinin/eGFR izlenmeli.'
          + (var_('DIURETIK') ? '' : ' Çalışma diüretikleri alt sınıflara ayırmaz; spironolakton bu kurala varsayımla alındı.'));
      }
    }

    if (var_('PENISILIN')) {
      ekle('antibiyotik', 'Orta', `Antibiyotik hatırlatması: ${adlar('PENISILIN')}`,
        'Antibiyotik virüs kaynaklı enfeksiyonlarda işe yaramaz. Yalnızca doktor yazdıysa, söylediği doz ve sürede kullanın.',
        `Antibiyotik yönetimi: ${adlar('PENISILIN')}`, 'Bakteriyel enfeksiyon endikasyonu doğrulanmalı.');
    }

    // Çevrimdışı modda kreatinin/eGFR kuralı yok; yalnızca ilaç birliktelikleri (backend eGFR ≤50'yi de sayar)
    const kNedeni = [['ACE_INHIBITORU', 'ACE inhibitörü'], ['ARB', 'ARB'], ['POTASYUM', 'K+ takviyesi'], ['NSAII', 'NSAİİ']]
      .filter(([g]) => var_(g)).map(([, ad]) => ad);
    if (var_('K_TUTUCU') && kNedeni.length) {
      ekle('k-tutucu', 'Yüksek', `Potasyum uyarısı: ${adlar('K_TUTUCU')}`,
        'Diğer ilaçlarınızla birlikte kanınızdaki potasyumu tehlikeli düzeye çıkarabilir. Doktor onayı ve kan testi gerekir.',
        `Hiperkalemi riski: ${adlar('K_TUTUCU')}`,
        `Hiperkalemi riskini artıran durum: ${kNedeni.join(', ')} (spironolakton prospektüsü; eGFR 30–50'de 25 mg gün aşırı başlamak düşünülmeli). Serum K+ ve kreatinin izlenmeli.`);
    }

    if (var_('SECICI_OLMAYAN_BETA_BLOKER') && tani('J45.9')) {
      ekle('beta-astim', 'Yüksek', `Astımınız için uygun değil: ${adlar('SECICI_OLMAYAN_BETA_BLOKER')}`,
        'Bu ilaç nefes yollarınızı daraltabilir ve nefes açıcınızın etkisini azaltabilir. Doktorunuza sorun.',
        `Astımda kontrendike: ${adlar('SECICI_OLMAYAN_BETA_BLOKER')}`,
        'Seçici olmayan beta blokaj bronkospazma yol açabilir ve salbutamol yanıtını azaltır.');
    }

    const sira = { 'Yüksek': 0, 'Orta': 1, 'Düşük': 2 };
    return u.sort((a, b) => sira[a.duzey] - sira[b.duzey]);
  }

  /* ---------- Tedavi yanıtı takibi ---------- */
  function tahliller(profilId) {
    const p = profilBul(profilId);
    if (p.canliTahliller) {
      // Canlı mod: FHIR Observation'lardan gelen sonuçlar; tedavi eşiği (esik) tanımlı testlerde simülasyon tablosundan eklenir
      return kopya(p.canliTahliller).map((t) => {
        testAdlari[t.kod] = t.ad;
        return Object.assign({}, t, TESTLER[t.kod] ? { esik: TESTLER[t.kod].esik } : {});
      });
    }
    if (canliMod()) return [];   // canlı modda kayıt yoksa simülasyon tahlili gösterilmez
    const ekler = (oku(TAHLIL_KEY) || {})[profilId] || [];
    return Object.entries(TAHLILLER[profilId] || {}).map(([kod, olcumler]) => {
      const tum = olcumler.map(([tarih, deger]) => ({ tarih, deger, simule: false }))
        .concat(ekler.filter((e) => e.kod === kod).map((e) => ({ tarih: e.tarih, deger: e.deger, simule: true })));
      return Object.assign({ kod }, TESTLER[kod], { olcumler: tum.sort((a, b) => a.tarih.localeCompare(b.tarih)) });
    });
  }

  function tahlilEkle(profilId, kod, deger) {
    if (canliMod()) throw new Error('Canlı modda test sonucu simüle edilemez.');
    profilBul(profilId);
    const sayi = Number(deger);
    if (!(TAHLILLER[profilId] || {})[kod] || !Number.isFinite(sayi) || sayi <= 0) throw new Error('Geçersiz test sonucu');
    const tum = oku(TAHLIL_KEY) || {};
    const liste = (tum[profilId] || []).filter((e) => e.kod !== kod);
    liste.push({ kod, tarih: '2026-12', deger: sayi });
    tum[profilId] = liste;
    yaz(TAHLIL_KEY, tum);
  }

  function tahlilleriSifirla(profilId) {
    const tum = oku(TAHLIL_KEY) || {};
    delete tum[profilId];
    yaz(TAHLIL_KEY, tum);
  }

  const aySayisi = (a, b) => {
    const [y1, m1] = a.split('-').map(Number);
    const [y2, m2] = b.split('-').map(Number);
    return (y2 - y1) * 12 + (m2 - m1);
  };

  /**
   * Denklem 2:  Δ = x_son − x_başlangıç ;  s: istenen yön
   *   Etkinlik testi : s·Δ ≥ τ → Olumlu ; s·Δ ≤ −τ → Olumsuz ; aksi halde Değişim yok
   *   Güvenlik testi : referans dışına çıkış ya da τ kadar zararlı değişim → Olumsuz ; aksi halde Değişim yok
   * Başlangıç ölçümü yoksa veya süre kısaysa → Değerlendirilemez
   */
  function testDegerlendir(test, baslangicAyi, tur, yon, minAy) {
    const once = test && test.olcumler.filter((o) => o.tarih <= baslangicAyi).pop();
    const son = test && test.olcumler.filter((o) => o.tarih > baslangicAyi && aySayisi(baslangicAyi, o.tarih) >= minAy).pop();
    if (!once || !son) return null;
    const delta = Math.round((son.deger - once.deger) * 100) / 100;
    let sonuc = 'Değişim yok';
    if (tur === 'Etkinlik') {
      if (yon * delta >= test.esik) sonuc = 'Olumlu';
      else if (yon * delta <= -test.esik) sonuc = 'Olumsuz';
    } else {
      const referansDisi = (son.deger > test.ust && delta > 0) || (son.deger < test.alt && delta < 0);
      if (referansDisi || Math.abs(delta) >= test.esik && delta > 0) sonuc = 'Olumsuz';
    }
    return { kod: test.kod, ad: test.ad, birim: test.birim, tur, once: once.deger, onceTarih: once.tarih,
             son: son.deger, sonTarih: son.tarih, delta, sonuc };
  }

  function tedaviYaniti(profilId) {
    const testler = tahliller(profilId);
    const bul = (kod) => testler.find((t) => t.kod === kod);
    const planlar = TEDAVILER[profilId] || {};
    const ilaclar = aktifIlaclar(profilId);

    return ilaclar.map((ilac) => {
      const plan = !ilac.simule && planlar[ilac.ad];
      if (!plan) {
        return { ilac: ilac.ad, doz: ilac.doz, baslangic: null, sonuclar: [], genel: 'Değerlendirilemez',
                 guvenlikUyarisi: false, notlar: ['Henüz tedavi sonrası test sonucu yok.'] };
      }
      const sonuclar = plan.etkinlik.map(([kod, yon, minAy]) => testDegerlendir(bul(kod), plan.baslangic, 'Etkinlik', yon, minAy))
        .concat(plan.guvenlik.map(([kod, minAy]) => testDegerlendir(bul(kod), plan.baslangic, 'Güvenlik', 0, minAy)))
        .filter(Boolean);

      const notlar = plan.not ? [plan.not] : [];
      sonuclar.filter((r) => r.sonuc !== 'Değişim yok').forEach((r) => {
        const digerleri = Object.entries(planlar)
          .filter(([ad, p]) => ad !== ilac.ad && ilaclar.some((i) => i.ad === ad) &&
            p.etkinlik.concat(p.guvenlik).some(([kod]) => kod === r.kod))
          .map(([ad]) => ad);
        if (digerleri.length) notlar.push(`${r.ad} değişimi tek ilaca bağlanamaz (${digerleri.join(', ')} ile birlikte).`);
      });

      // Genel sonuç: etkinlik testi varsa ona, yoksa güvenlik testine göre
      const esas = sonuclar.filter((r) => r.tur === 'Etkinlik');
      const bakilan = esas.length ? esas : sonuclar;
      const genel = !bakilan.length ? 'Değerlendirilemez'
        : bakilan.some((r) => r.sonuc === 'Olumsuz') ? 'Olumsuz'
        : bakilan.some((r) => r.sonuc === 'Olumlu') ? 'Olumlu' : 'Değişim yok';

      return { ilac: ilac.ad, doz: ilac.doz, baslangic: plan.baslangic, sonuclar, genel,
               guvenlikUyarisi: sonuclar.some((r) => r.tur === 'Güvenlik' && r.sonuc === 'Olumsuz'), notlar };
    });
  }

  /* ---------- Hastalığa göre tedavi sonuçları ---------- */
  function enfeksiyonTedavisi(profilId) {
    const ekli = ekIlacIdleri(profilId);
    // İkisi birden işaretliyse daha riskli olan (ibuprofen) değerlendirilir
    return ['ibuprofen', 'parasetamol'].find((id) => ekli.includes(id)) || '';
  }

  /** Hekimin uyguladığı enfeksiyon tedavisini kaydeder ('' = tedavi yok). */
  function enfeksiyonTedavisiAyarla(profilId, secim) {
    Object.keys(ENFEKSIYON.tedaviler).forEach((id) => ekIlacAyarla(profilId, id, id === secim));
  }

  function enfeksiyonSonuclari(secim) {
    const t = ENFEKSIYON.tedaviler[secim];
    if (!t) return [];
    return ENFEKSIYON.olcumler.map((o) => {
      const son = t.sonra[o.kod];
      const delta = Math.round((son - o.once) * 100) / 100;
      let sonuc = 'Değişim yok';
      if (o.tur === 'Güvenlik') {
        if (delta >= o.esik || (o.ust !== undefined && son > o.ust && delta > 0)) sonuc = 'Olumsuz';
      } else if (o.yon * delta >= o.esik) sonuc = 'Olumlu';
      else if (o.yon * delta <= -o.esik) sonuc = 'Olumsuz';
      return { kod: o.kod, ad: o.ad, birim: o.birim, tur: o.tur, once: o.once, son, delta, sonuc };
    });
  }

  /* Her değerin hekim dili ve gündelik dildeki adı. fiil: [düşünce, yükselince] */
  const ANLATIM = {
    ates: { klinik: 'Ateş', sade: 'ateşiniz', etiket: 'Ateş' },
    agri: { klinik: 'Boğaz ağrısı skoru', sade: 'boğaz ağrınız', etiket: 'Boğaz ağrısı (0–10)', fiil: ['azaldı', 'arttı'] },
    crp:  { klinik: 'CRP', sade: 'enfeksiyon göstergeniz (CRP)', etiket: 'Enfeksiyon göstergesi (CRP)' },
    sbp:  { klinik: 'SKB', sade: 'büyük tansiyonunuz', etiket: 'Büyük tansiyon' },
    kre:  { klinik: 'Kreatinin', sade: 'böbrek değeriniz (kreatinin)', etiket: 'Böbrek değeri (kreatinin)' },
    k:    { klinik: 'K+', sade: 'kanınızdaki potasyum', etiket: 'Kandaki potasyum' },
    ldl:  { klinik: 'LDL-K', sade: 'kötü kolesterolünüz (LDL)', etiket: 'Kötü kolesterol (LDL)' },
    alt:  { klinik: 'ALT', sade: 'karaciğer değeriniz (ALT)', etiket: 'Karaciğer değeri (ALT)' },
    pef:  { klinik: 'PEF', sade: 'nefes üfleme gücünüz', etiket: 'Nefes üfleme gücü (PEF)' },
    dvit: { klinik: '25(OH)D', sade: 'D vitamini düzeyiniz', etiket: 'D vitamini' },
    hba1c: { klinik: 'HbA1c', sade: 'şeker ortalamanız (HbA1c)', etiket: 'Şeker ortalaması (HbA1c)' },
    tsh:  { klinik: 'TSH', sade: 'tiroit hormonunuz (TSH)', etiket: 'Tiroit hormonu (TSH)' }
  };

  const SADE_HASTALIK = {
    'I10': 'Yüksek tansiyon', 'E78.0': 'Yüksek kolesterol', 'J45.9': 'Astım',
    'J06.9': 'Boğaz ve burun enfeksiyonu', 'E11': 'Şeker hastalığı (tip 2)', 'I25.2': 'Geçirilmiş kalp krizi',
    'C18': 'Kalın bağırsak kanseri', 'E03.9': 'Tiroidin az çalışması', 'E78.5': 'Kanda yağ yüksekliği', 'M81': 'Kemik erimesi', 'J30.1': 'Polen alerjisi (saman nezlesi)', 'E55.9': 'D vitamini düşüklüğü'
  };

  const tr = (v) => String(v).replace('.', ',');
  const buyukHarf = (m) => m.charAt(0).toLocaleUpperCase('tr-TR') + m.slice(1);

  /** Aynı test iki ilaçta izleniyorsa en eski başlangıç değeriyle bir kez anlatılır. */
  const tekil = (sonuclar) => sonuclar.filter((r, i) => sonuclar.findIndex((x) => x.kod === r.kod) === i);

  /**
   * Aynı sonucu iki dilde anlatır: klinik (hekim) ve sade (hasta).
   * Kural tabanlı şablondur; bağlı bir yapay zekâ modeli yoktur.
   */
  function yorumOlustur(tani, tedaviler, sonuclar, akut, capraz, alinamadi) {
    const sadeAd = SADE_HASTALIK[tani.kod] || tani.ad;
    if (alinamadi) {
      return {
        klinik: `${tani.kod} ${tani.ad}: tedavi kaydı sunucudan alınamadı; yanıt değerlendirilemiyor.`,
        sade: `${sadeAd} için tedavi kaydınız şu an alınamadı. Bu yüzden bir sonuç söyleyemiyoruz.`
      };
    }
    if (!tedaviler.length) {
      return {
        klinik: `${tani.kod} ${tani.ad}: kayıtlı tedavi yok; yanıt değerlendirilemiyor.`,
        sade: `${sadeAd} için henüz bir tedavi kaydı yok. Bu yüzden bir sonuç söyleyemiyoruz.`
      };
    }
    if (!sonuclar.length) {
      return {
        klinik: `${tani.kod} ${tani.ad}: ${tedaviler.join(' + ')}. İzlem parametresi tanımlı değil; yanıt değerlendirilemiyor.`,
        sade: `${tedaviler.join(' ve ')} kullanıyorsunuz, ama işe yarayıp yaramadığını ölçecek bir test kaydı yok.`
      };
    }

    const r = tekil(sonuclar);
    const grup = (f) => r.filter(f);
    const olumlu = grup((x) => x.sonuc === 'Olumlu' && x.tur !== 'Seyir');
    const olumsuz = grup((x) => x.sonuc === 'Olumsuz');
    const ayni = grup((x) => x.sonuc === 'Değişim yok');
    const seyir = grup((x) => x.tur === 'Seyir');

    /* Hekim dili */
    const k_ = (x) => `${ANLATIM[x.kod].klinik} ${tr(x.once)}→${tr(x.son)} ${x.birim} (Δ ${x.delta > 0 ? '+' : ''}${tr(x.delta)})`;
    let klinik = `${tani.kod} ${tani.ad}: ${tedaviler.join(' + ')}${akut ? ', 5. gün kontrolü' : ''}.`;
    if (olumlu.length) klinik += ` Hedef parametrelerde yanıt: ${olumlu.map(k_).join('; ')}.`;
    if (olumsuz.length) klinik += ` Advers yönde değişim: ${olumsuz.map(k_).join('; ')}.`;
    if (ayni.length) klinik += ` Klinik eşik altında: ${ayni.map(k_).join('; ')}.`;
    if (seyir.length) klinik += ` ${seyir.map(k_).join('; ')}; doğal seyirle uyumlu olabilir, tedaviye atfedilemez.`;
    if (olumsuz.some((x) => x.kod === 'k')) klinik += ' Hiperkalemi açısından serum K+ ve böbrek fonksiyonu takibi önerilir.';

    /* Hastanın anlayacağı dil */
    const s_ = (x) => {
      const a = ANLATIM[x.kod];
      const fiil = a.fiil || ['düştü', 'yükseldi'];
      return `${a.sade} ${fiil[x.delta < 0 ? 0 : 1]} (${tr(x.once)} → ${tr(x.son)})`;
    };
    let sade = `${sadeAd} için ${tedaviler.join(' ve ')} ${akut ? 'aldınız' : 'kullanıyorsunuz'}.`;
    if (olumlu.length) sade += ` İyi haber: ${olumlu.map(s_).join(', ')}.`;
    if (olumsuz.length) sade += ` Dikkat edilmesi gereken: ${olumsuz.map(s_).join(', ')}.`;
    if (ayni.length) sade += ` ${buyukHarf(ayni.map((x) => ANLATIM[x.kod].sade).join(', '))} hemen hemen aynı kaldı.`;
    if (seyir.length) sade += ' Enfeksiyon göstergenizin düşmesi vücudunuzun iyileşmesiyle ilgili olabilir; bunu ilaca bağlayamayız.';
    if (capraz) sade += ' Enfeksiyon için aldığınız ağrı kesici sonrasında tansiyon veya böbrek değerleriniz kötüleşmiş görünüyor.';
    if (olumsuz.length || capraz) sade += ' Bu sonuçları doktorunuzla konuşun; ilacı kendi başınıza bırakmayın veya yenisine başlamayın.';
    if (olumsuz.some((x) => x.kod === 'k') || capraz) sade += ' Çarpıntı ya da kas güçsüzlüğü olursa beklemeden bir sağlık kuruluşuna başvurun.';

    return { klinik, sade };
  }

  const DEGISIM_SONUCU = { olumlu: 'Olumlu', olumsuz: 'Olumsuz', yok: 'Değişim yok' };

  /** Canlı mod: tanının SÜREN tedavi dönemleri, sunucunun (/api/gecmis) hesapladığı önce/son değerleriyle. */
  function canliTedavi(bloklar, icd) {
    const blok = bloklar.find((b) => b.icd === icd);
    const suren = blok ? blok.donemler.filter((d) => !d.bitis) : [];
    const t = blok && blok.izlem_testi;
    return {
      tedaviler: suren.map((d) => `${d.ilac}${d.doz ? ' ' + d.doz : ''}`),
      sonuclar: !t ? [] : suren.filter((d) => DEGISIM_SONUCU[d.sonuc]).map((d) => ({
        ilac: d.ilac, kod: t.kod, ad: t.ad, birim: t.birim, tur: 'Etkinlik', once: d.once.deger, onceTarih: d.once.tarih,
        son: d.son.deger, sonTarih: d.son.tarih, delta: d.delta, sonuc: DEGISIM_SONUCU[d.sonuc]
      })),
      notlar: suren.map((d) => d.neden).filter(Boolean)
    };
  }

  function hastalikTedavileri(profilId) {
    const p = profilBul(profilId);
    const ilacSonuclari = tedaviYaniti(profilId);
    const secim = enfeksiyonTedavisi(profilId);
    const enf = enfeksiyonSonuclari(secim);

    return p.tanilar.map((tani) => {
      let tedaviler = [];
      let sonuclar = [];
      const notlar = [];
      const sadeNotlar = [];
      const akut = tani.kod === 'J06.9';
      // Elle yazılmış tedavi planı yalnızca iki demo kişide var; canlıda diğer herkesin tedavisi sunucudan gelir
      const sunucudan = !akut && !HASTALIK_TEDAVILERI[profilId] && p.canliTedaviler !== undefined;
      const alinamadi = sunucudan && p.canliTedaviler === null;

      if (sunucudan) {
        if (!alinamadi) {
          const c = canliTedavi(p.canliTedaviler, tani.kod);
          tedaviler = c.tedaviler;
          sonuclar = c.sonuclar;
          notlar.push(...c.notlar);
        }
      } else if (akut) {
        if (secim) {
          tedaviler = [ENFEKSIYON.tedaviler[secim].ad];
          sonuclar = enf;
          notlar.push(ENFEKSIYON.tedaviler[secim].uyari);
          sadeNotlar.push(ENFEKSIYON.tedaviler[secim].sadeUyari);
        }
        if (ekIlacIdleri(profilId).includes('amoksisilin')) {
          sadeNotlar.push('Listenizde Amoksisilin var. Penisilin alerjiniz olduğu için bunu doktorunuza sormadan almayın.');
          notlar.push('Amoksisilin listede: penisilin alerjisi nedeniyle kullanılmamalıdır; sonucu simüle edilmez.');
        }
      } else {
        const adlar = (HASTALIK_TEDAVILERI[profilId] || {})[tani.kod] || [];
        const secilen = ilacSonuclari.filter((t) => adlar.includes(t.ilac));
        tedaviler = secilen.map((t) => `${t.ilac}${t.doz ? ' ' + t.doz : ''}`);
        sonuclar = secilen.flatMap((t) => t.sonuclar.map((r) => Object.assign({ ilac: t.ilac }, r)));
        secilen.forEach((t) => notlar.push(...t.notlar));
        // Çapraz etki: enfeksiyon için verilen ilaç kronik hastalığın değerini bozduysa
        if (tani.kod === 'I10') {
          const bozulan = enf.filter((r) => r.tur === 'Güvenlik' && r.sonuc === 'Olumsuz');
          if (bozulan.length) {
            notlar.push(`Çapraz etki: enfeksiyon için verilen ${ENFEKSIYON.tedaviler[secim].ad} sonrasında ` +
              bozulan.map((r) => `${r.ad.toLocaleLowerCase('tr-TR')} ${String(r.once).replace('.', ',')} → ${String(r.son).replace('.', ',')}`).join(', ') + ' oldu.');
          }
        }
      }

      const capraz = notlar.some((n) => n.startsWith('Çapraz etki'));
      const etkinlik = sonuclar.filter((r) => r.tur === 'Etkinlik');
      const bakilan = etkinlik.length ? etkinlik : sonuclar;
      const durum = !bakilan.length ? 'Değerlendirilemez'
        : bakilan.some((r) => r.sonuc === 'Olumsuz') ? 'Olumsuz'
        : bakilan.some((r) => r.sonuc === 'Olumlu') ? 'Olumlu' : 'Değişim yok';

      return {
        kod: tani.kod, ad: tani.ad, akut, tedaviler, sonuclar, durum, alinamadi,
        guvenlikUyarisi: sonuclar.some((r) => r.tur === 'Güvenlik' && r.sonuc === 'Olumsuz') ||
          notlar.some((n) => n.startsWith('Çapraz etki')),
        notlar: [...new Set(notlar)],
        sadeNotlar,
        sadeAd: SADE_HASTALIK[tani.kod] || tani.ad,
        yorum: yorumOlustur(tani, tedaviler, sonuclar, akut, capraz, alinamadi),
        secim: akut ? secim : null
      };
    });
  }

  /* ---------- Taramalar ---------- */
  function taramaListesi(profilId) {
    const yapilan = (oku(TARAMA_KEY) || {})[profilId] || [];
    const canli = canliAnaliz(profilId);
    if (canli) {
      return canli.tarama_takvimi.map((t) => ({ ad: t.ad, tarih: t.tarih, gerekce: t.gerekce, sadeAd: SADE_TARAMA[t.ad] || t.ad,
        tamamlandi: yapilan.includes(t.ad) })).sort((a, b) => a.tarih.localeCompare(b.tarih));
    }
    return kopya(profilBul(profilId).taramalar)
      .sort((a, b) => a.tarih.localeCompare(b.tarih))
      .map((t) => Object.assign(t, { sadeAd: SADE_TARAMA[t.ad] || t.ad, tamamlandi: yapilan.includes(t.ad) }));
  }

  function taramaTamamla(profilId, ad, tamamlandi) {
    profilBul(profilId);
    const tum = oku(TARAMA_KEY) || {};
    const liste = (tum[profilId] || []).filter((x) => x !== ad);
    if (tamamlandi) liste.push(ad);
    tum[profilId] = liste;
    yaz(TARAMA_KEY, tum);
  }

  /* ---------- KVKK: bu cihazdaki tüm kullanıcı verisini sil ---------- */
  function tumVerileriSil() {
    Object.keys(bellek).forEach((k) => delete bellek[k]);
    ['localStorage', 'sessionStorage'].forEach((tur) => {
      try {
        const depo = root[tur];
        Object.keys(depo).filter((k) => k.startsWith('si_')).forEach((k) => depo.removeItem(k));
      } catch (e) { /* depolama kapalı */ }
    });
  }

  /** api-service.js: backend'den gelen kayıtları simülasyon profilinin üzerine yazar */
  function canliKayitYukle(id, kayit) {
    if (!PROFILLER[id]) {
      PROFILLER[id] = Object.assign(uyeProfili(id, null, kayit.ad, kayit.yas, kayit.cinsiyet, []),
        { katilimVarsayilan: false });
    }
    Object.assign(PROFILLER[id], kayit);
  }

  /** Arayüzün ihtiyaç duyduğu her şeyi tek nesnede döndürür. */
  function profilGetir(profilId) {
    const { id, ad, yas, cinsiyet, tanilar, ilaclar, alerjiler, taramalar } = profilBul(profilId);
    return Object.assign(
      kopya({ id, ad, yas, cinsiyet, tanilar, ilaclar, alerjiler, taramalar }),
      {
        aile: aileAgaci(profilId),
        etkilesimler: etkilesimleriBul(profilId),
        skor: skorHesapla(profilId)
      }
    );
  }

  /** Sunucu gecikmesini taklit eder (ileride fetch ile değiştirilecek). */
  function apiProfilGetir(profilId, gecikmeMs = 450) {
    return new Promise((resolve, reject) => {
      setTimeout(() => {
        try { resolve(profilGetir(profilId)); } catch (e) { reject(e); }
      }, gecikmeMs);
    });
  }

  function aktifProfilId() {
    const id = oku(PROFILE_KEY);
    return PROFILLER[id] ? id : DEFAULT_PROFILE;
  }

  function aktifProfilSec(profilId) {
    profilBul(profilId);
    yaz(PROFILE_KEY, profilId);
  }

  const api = {
    profilListesi,
    canliKayitYukle,
    profilGetir,
    apiProfilGetir,
    aktifProfilId,
    aktifProfilSec,
    aileAgaci,
    aileDereceOzeti,
    aileKatilimi,
    aileKatilimiAyarla,
    tcIleBul,
    erisimDurumu,
    erisimTalebiOlustur,
    erisimYanitla,
    erisimKaldir: (profilId) => erisimKaydet(profilId, null),
    skorHesapla,
    etkilesimleriBul,
    riskDuzeyi,
    aileselG: (profilId, bilesen) => aileselG(profilId, bilesen, onaylar(profilId)),
    hastalikRiskleri,
    ilacKatalogu: () => ILAC_KATALOGU.map((i) => Object.assign({ sadeTur: SADE_ILAC_TURU[i.id] }, i)),
    ekIlacIdleri,
    ekIlacAyarla,
    aktifIlaclar,
    ilacUyarilari,
    taramaListesi,
    taramaTamamla,
    tahliller,
    tahlilEkle,
    tahlilleriSifirla,
    tedaviYaniti,
    hastalikTedavileri,
    enfeksiyonTedavisiAyarla,
    hekimOzeti: (profilId) => { const a = profilBul(profilId).canliAnaliz; return a ? a.hekim_ozeti : null; },
    sadeTestAdi: (kod) => (ANLATIM[kod] || {}).etiket || (TESTLER[kod] || {}).ad || testAdlari[kod] || kod,
    antibiyotikBilgi: () => kopya(ANTIBIYOTIK_BILGI),
    tumVerileriSil
  };

  root.SaglikIziData = Object.freeze(api);
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
