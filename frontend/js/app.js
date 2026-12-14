/* Sağlık İzi – ortak uygulama mantığı */
(function () {
  'use strict';

  const SESSION_KEY = 'si_oturum';

  // rol: 'birey' ya da 'hekim'. Her panelin girişi ayrıdır.
  const GIRIS_SAYFASI = { birey: 'index.html', hekim: 'hekim-giris.html' };
  // Demo hekim hesabı. Gerçek kimlik doğrulama backend'de yapılacak.
  const DEMO_HEKIM = { sicil: 'DR-1001', parola: 'demo1234', ad: 'Dr. Ayşe Kaya' };

  const Oturum = {
    guncelle(ek) {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(Object.assign(Oturum.bilgi(), ek)));
    },
    ac(rol, ek) {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(Object.assign({
        rol, onay: true,
        zaman: new Date().toISOString(),
        simulasyon: true
      }, ek)));
    },
    bilgi() {
      try {
        const o = JSON.parse(sessionStorage.getItem(SESSION_KEY));
        return o && o.onay && GIRIS_SAYFASI[o.rol] ? o : null;
      } catch (e) {
        return null;
      }
    },
    kapat() {
      const o = Oturum.bilgi();
      if (o && o.hastaId) window.SaglikIziData.erisimKaldir(o.hastaId);
      sessionStorage.removeItem(SESSION_KEY);
      location.replace(GIRIS_SAYFASI[o ? o.rol : 'birey']);
    }
  };

  /* ---------- Giriş ekranı ---------- */
  function girisEkraniniKur() {
    const kvkk = document.getElementById('onay-kvkk');
    const riza = document.getElementById('onay-riza');
    const btn = document.getElementById('giris-btn');
    const ipucu = document.getElementById('giris-ipucu');
    const overlay = document.getElementById('oauth-overlay');
    const adim = document.getElementById('oauth-adim');
    const ilerleme = document.getElementById('oauth-ilerleme');
    const dialog = document.getElementById('kvkk-dialog');

    const ADIMLAR = [
      'Yetkilendirme isteği hazırlanıyor',
      'Kimlik doğrulaması simüle ediliyor',
      'Erişim belirteci oluşturuluyor',
      'Sentetik e-Nabız kayıtları yükleniyor'
    ];
    let zamanlayici = null;
    const tc = document.getElementById('tc');
    const tcHata = document.getElementById('tc-hata');

    const onaylandi = () => kvkk.checked && riza.checked;

    function guncelle() {
      btn.disabled = !onaylandi();
      ipucu.textContent = onaylandi()
        ? 'Onaylar tamam. Giriş yapabilirsiniz.'
        : 'Giriş yapmak için aşağıdaki iki kutuyu işaretleyin.';
    }

    async function girisYap() {
      if (!onaylandi()) return;
      const Api = window.SaglikIziApi;
      let profilId;
      let token = null;
      if (Api.canli) {
        // [Backend bağlantısı] T.C. sunucuda aranır (10.000 sentetik kişi) ve giriş bileti alınır
        btn.disabled = true;
        try {
          ({ profilId, token } = await Api.girisYap(tc.value.trim()));
        } catch (hata) {
          tcHata.textContent = hata.message;
          btn.disabled = false;
          tc.focus();
          return;
        }
      } else {
        profilId = window.SaglikIziData.tcIleBul(tc.value.trim());
      }
      if (!profilId) {
        tcHata.textContent = 'Bu numara demo kayıtlarında yok. Gerçek T.C. kimlik numarası girmeyin.';
        tc.focus();
        return;
      }
      tcHata.textContent = '';
      btn.disabled = true;
      overlay.hidden = false;

      let i = 0;
      (function sonraki() {
        if (i === ADIMLAR.length) {
          Oturum.ac('birey', { profilId, token, tcSon: tc.value.trim().slice(-2) });
          location.assign('dashboard.html');
          return;
        }
        adim.textContent = ADIMLAR[i];
        ilerleme.style.width = ((i + 1) / ADIMLAR.length) * 100 + '%';
        i += 1;
        zamanlayici = setTimeout(sonraki, 650);
      })();
    }

    oturumBittiMesaji(document.querySelector('.login-card'), 'index.html');
    if (new URLSearchParams(location.search).has('silindi')) {
      const bilgi = document.createElement('p');
      bilgi.className = 'alert risk-low';
      bilgi.setAttribute('role', 'status');
      bilgi.textContent = 'Bu cihazdaki verileriniz silindi.';
      document.querySelector('.login-card').prepend(bilgi);
      history.replaceState(null, '', 'index.html');
    }

    kvkk.addEventListener('change', guncelle);
    riza.addEventListener('change', guncelle);
    btn.addEventListener('click', girisYap);
    document.getElementById('kvkk-ac').addEventListener('click', () => dialog.showModal());

    // Geri tuşuyla dönüldüğünde yükleme katmanı açık kalmasın
    window.addEventListener('pageshow', () => {
      clearTimeout(zamanlayici);
      overlay.hidden = true;
      ilerleme.style.width = '0';
      guncelle();
    });
  }

  /* [Backend bağlantısı] Bilet geçersiz olduğu için girişe dönüldüyse kullanıcıya söylenir */
  function oturumBittiMesaji(kutu, sayfa) {
    if (!kutu || !new URLSearchParams(location.search).has('oturum')) return;
    const bilgi = document.createElement('p');
    bilgi.className = 'alert risk-medium';
    bilgi.setAttribute('role', 'status');
    bilgi.textContent = 'Oturumunuzun süresi doldu ya da sunucu yeniden başlatıldı. Lütfen yeniden giriş yapın.';
    kutu.prepend(bilgi);
    history.replaceState(null, '', sayfa);
  }

  /* ---------- Hekim girişi (demo hesap) ---------- */
  function hekimGirisiniKur() {
    oturumBittiMesaji(document.getElementById('hekim-formu'), 'hekim-giris.html');
    const onay = document.getElementById('onay-gizlilik');
    const btn = document.getElementById('hekim-giris-btn');
    const guncelle = () => { btn.disabled = !onay.checked; };
    onay.addEventListener('change', guncelle);
    document.getElementById('hekim-formu').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!onay.checked) return;
      const sicil = document.getElementById('sicil').value.trim().toUpperCase();
      const parola = document.getElementById('parola').value;
      if (window.SaglikIziApi.canli) {
        // [Backend bağlantısı] hekim doğrulaması sunucuda; giriş bileti oturuma yazılır
        try {
          const { doktor, token } = await window.SaglikIziApi.hekimGirisi(sicil, parola);
          Oturum.ac('hekim', { doktor, token });
          location.assign('hekim.html');
        } catch (hata) {
          document.getElementById('hekim-hata').textContent = hata.message;
        }
        return;
      }
      if (sicil !== DEMO_HEKIM.sicil || parola !== DEMO_HEKIM.parola) {
        document.getElementById('hekim-hata').textContent = 'Sicil numarası veya parola hatalı. Ekrandaki demo bilgilerini kullanın.';
        return;
      }
      Oturum.ac('hekim', { doktor: DEMO_HEKIM.ad });
      location.assign('hekim.html');
    });
    window.addEventListener('pageshow', guncelle);
    guncelle();
  }

  /** Hekimin erişimi: yalnızca bu oturumun talebi hasta tarafından onaylandıysa.
   *  [Backend bağlantısı] Canlı modda e-Nabız modeli: hekim açtığı hastayı görür; yetkiyi sunucu denetler
   *  (hasta hekimi engellediyse veri istekleri 403 döner). */
  function hekimErisimi() {
    const o = Oturum.bilgi();
    if (window.SaglikIziApi.canli) return (o && o.hastaId) || null;
    const e = o && o.hastaId && window.SaglikIziData.erisimDurumu(o.hastaId);
    return e && e.talepNo === o.talepNo && e.durum === 'onaylandi' ? o.hastaId : null;
  }

  /* ---------- Canlı API (api-service.js) ---------- */
  function canliHata(hata) {
    // [Backend bağlantısı] Hasta bu hekimi engellediyse: hasta kapatılır, hekim sorgu ekranına mesajla döner
    const o = Oturum.bilgi();
    if (hata.durum === 403 && o && o.rol === 'hekim') {
      Oturum.guncelle({ hastaId: null, talepNo: null, sorguMesaji: hata.message });
      location.replace('hekim.html#sorgu');
      if (location.pathname.endsWith('hekim.html')) location.reload();
      return;
    }
    // Simülasyon verisi canlı veri sanılmasın diye ekran kapatılır
    document.querySelector('main').hidden = true;
    const kutu = document.createElement('div');
    kutu.className = 'card api-error';
    kutu.setAttribute('role', 'alert');
    kutu.innerHTML = `<h2>Sunucudan veri alınamadı</h2><p></p><p class="small muted">FastAPI çalışıyor mu ve CORS izni var mı? Simülasyona dönmek için api-service.js içinde USE_MOCK_DATA = true yapın.</p><button type="button" class="btn btn-primary">Yeniden dene</button>`;
    kutu.querySelector('p').textContent = hata.message;
    kutu.querySelector('button').addEventListener('click', () => location.reload());
    document.body.appendChild(kutu);
  }

  function hazirOlunca(id, ciz) {
    const Api = window.SaglikIziApi;
    if (!Api.canli || !id) { ciz(); return; }
    document.querySelectorAll('.pill-demo').forEach((el) => { el.textContent = 'Demo: FastAPI, sentetik veri'; });
    Api.hastaYukle(id).then(ciz, canliHata);
  }

  /* ---------- Panellerin ortak yardımcıları ---------- */
  // Backend geldiğinde sunucudan gelen metinler güvenle basılsın
  const k = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ayYil = (t) => {
    const [y, a] = t.split('-').map(Number);
    return new Intl.DateTimeFormat('tr-TR', { month: 'long', year: 'numeric' }).format(new Date(y, a - 1, 1));
  };
  const RISK_SINIFI = { 'Yüksek': 'risk-high', 'Orta': 'risk-mid', 'Düşük': 'risk-low' };

  /* ---------- Tedavi yanıtı (iki panelde ortak) ---------- */
  const SONUC_SINIFI = { 'Olumlu': 'risk-low', 'Olumsuz': 'risk-high', 'Değişim yok': 'badge-gray', 'Değerlendirilemez': 'badge-gray' };
  const sayi = (v) => v.toLocaleString('tr-TR', { maximumFractionDigits: 2 });
  const SONUC_ETIKETI = {
    hekim: { 'Olumlu': 'Olumlu yanıt', 'Olumsuz': 'Olumsuz', 'Değişim yok': 'Anlamlı değişim yok', 'Değerlendirilemez': 'Değerlendirilemez' },
    birey: { 'Olumlu': 'İyi gidiyor', 'Olumsuz': 'Dikkat', 'Değişim yok': 'Aynı kaldı', 'Değerlendirilemez': 'Henüz bilinmiyor' }
  };
  const sonucRozeti = (s, hekim) => `<span class="badge ${SONUC_SINIFI[s]}">${SONUC_ETIKETI[hekim ? 'hekim' : 'birey'][s]}</span>`;

  /** Her tanı için bir kart. hekim=true: klinik dil ve tedavi seçimi; false: gündelik dil. */
  const hastalikKartlari = (liste, hekim) => liste.map((h) => `
    <article class="card disease">
      <div class="disease-head">
        <h3>${hekim ? `<span class="code">${k(h.kod)}</span> ${k(h.ad)}` : k(h.sadeAd)}</h3>
        <span>${sonucRozeti(h.durum, hekim)}${h.guvenlikUyarisi ? ` <span class="badge risk-high">${hekim ? 'Güvenlik sinyali' : 'Yan etki uyarısı'}</span>` : ''}</span>
      </div>
      <p class="small"><strong>${hekim ? 'Tedavi' : 'Kullandığınız ilaç'}:</strong> ${h.tedaviler.length ? k(h.tedaviler.join(', ')) : 'Henüz yok'}</p>
      ${h.akut && hekim ? `
        <fieldset class="rx">
          <legend>Tedavi uygula (simülasyon)</legend>
          ${[['', 'Tedavi yok'], ['ibuprofen', 'Nurofen (ibuprofen)'], ['parasetamol', 'Parasetamol']].map(([v, ad]) => `
            <label><input type="radio" name="enf-tedavi" value="${v}" ${h.secim === v ? 'checked' : ''}> ${ad}</label>`).join('')}
          <label class="muted"><input type="radio" disabled> Amoksisilin (penisilin alerjisi: kontrendike)</label>
        </fieldset>` : ''}
      ${h.sonuclar.length ? `
        <div class="table-wrap"><table class="values">
          <thead><tr><th scope="col">${hekim ? 'İzlem parametresi' : 'Bakılan değer'}</th><th scope="col">Önce → ${h.akut ? '5. gün' : 'şimdi'}</th><th scope="col">Sonuç</th></tr></thead>
          <tbody>${h.sonuclar.map((r) => `
            <tr>
              <td>${k(hekim ? r.ad : window.SaglikIziData.sadeTestAdi(r.kod))}<div class="muted small">${
                hekim ? r.tur : { 'Etkinlik': 'İlaç işe yarıyor mu?', 'Güvenlik': 'Yan etki kontrolü', 'Seyir': 'Hastalığın gidişi' }[r.tur]
              }${r.ilac ? ', ' + k(r.ilac) : ''}</div></td>
              <td>${sayi(r.once)} → ${sayi(r.son)} <span class="muted">${k(r.birim)}</span></td>
              <td>${sonucRozeti(r.sonuc, hekim)}</td>
            </tr>`).join('')}</tbody>
        </table></div>` : ''}
      <div class="ai-box small">
        <strong>${hekim ? 'Yapay zekâ klinik değerlendirmesi' : 'Yapay zekâ size anlatıyor'} (simülasyon):</strong>
        ${k(hekim ? h.yorum.klinik : h.yorum.sade)}
      </div>
      ${(hekim ? h.notlar : h.sadeNotlar).map((n) => `<p class="muted small note">${k(n)}</p>`).join('')}
      ${h.akut ? `
        <aside class="alert risk-mid antibiotic">
          <h3>${hekim ? 'Antibiyotik yönetimi' : 'Antibiyotik hakkında'}</h3>
          <ul>${window.SaglikIziData.antibiyotikBilgi()[hekim ? 'klinik' : 'sade'].map((m) => `<li>${k(m)}</li>`).join('')}</ul>
        </aside>` : ''}
    </article>`).join('');

  /** Tarih sütunlu test sonuç tablosu (iki panelde, kendi diliyle) */
  function tahlilTablosu(testler, hekim) {
    const tarihler = [...new Set(testler.flatMap((t) => t.olcumler.map((o) => o.tarih)))].sort();
    return `<thead><tr><th scope="col">${hekim ? 'Parametre' : 'Test'}</th>${tarihler.map((d) => `<th scope="col">${ayYil(d)}</th>`).join('')}</tr></thead><tbody>` +
      testler.map((t) => `<tr><th scope="row">${k(hekim ? t.ad : window.SaglikIziData.sadeTestAdi(t.kod))} <span class="muted">(${k(t.birim)})</span></th>` +
        tarihler.map((d) => {
          const o = t.olcumler.filter((x) => x.tarih === d).pop();
          if (!o) return '<td class="muted">–</td>';
          const yuksek = t.ust !== undefined && o.deger > t.ust;
          const dusuk = t.alt !== undefined && o.deger < t.alt;
          const not = yuksek ? (hekim ? ' (H)' : ' (yüksek)') : dusuk ? (hekim ? ' (L)' : ' (düşük)') : '';
          return `<td class="${not ? 'out' : ''}">${sayi(o.deger)}${not}</td>`;
        }).join('') + '</tr>').join('') + '</tbody>';
  }

  /** Hekim görünümü: akraba adı ve tanısı yok; hastalık grubu ve yakınlık derecesi */
  function dereceListesi(profilId) {
    if (!window.SaglikIziData.aileKatilimi(profilId)) return '<li class="muted">Hasta aile analizine katılmıyor.</li>';
    const liste = window.SaglikIziData.aileDereceOzeti(profilId);
    return liste.length ? liste.map((a) => `
      <li><span>${k(a.grup)}</span><span class="badge ${a.derece === 1 ? 'risk-high' : 'risk-mid'}">${a.derece}. derece${a.sayi > 1 ? `, ${a.sayi} kişi` : ''}</span></li>`).join('')
      : '<li class="muted">Paylaşılan aile öyküsü yok.</li>';
  }

  /* =================================================================
   * Birey paneli (dashboard.html)
   * ================================================================= */
  function dashboardKur() {
    const D = window.SaglikIziData;
    const $ = (id) => document.getElementById(id);
    const SEKMELER = ['ozet', 'riskler', 'ilaclar', 'tedavi', 'taramalar', 'aile'];
    let testGrafik = null;
    const FAKTOR_RENKLERI = ['#6d4bb3', '#0b6e75', '#d9822b', '#3d7fc4'];
    const hareketsiz = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const profilId = Oturum.bilgi().profilId || D.aktifProfilId();
    let trendGrafik = null;
    let faktorGrafik = null;
    let bildirimZamani = null;

    function bildir(mesaj) {
      clearTimeout(bildirimZamani);
      $('bildirim').innerHTML = `<div class="toast">${k(mesaj)}</div>`;
      bildirimZamani = setTimeout(() => { $('bildirim').innerHTML = ''; }, 6000);
    }

    /* ---------- Sekmeler ---------- */
    function sekmeAc(ad) {
      if (!SEKMELER.includes(ad)) ad = 'ozet';
      SEKMELER.forEach((s) => {
        const secili = s === ad;
        $('tab-' + s).setAttribute('aria-selected', String(secili));
        $('tab-' + s).tabIndex = secili ? 0 : -1;
        $('panel-' + s).hidden = !secili;
      });
      if (location.hash !== '#' + ad) history.replaceState(null, '', '#' + ad);
      if (ad === 'tedavi' && testGrafik) testGrafik.resize();
    }

    /* ---------- Tedavi takibi ---------- */
    function testGrafigiCiz() {
      const t = D.tahliller(profilId).find((x) => x.kod === $('test-sec').value);
      if (!t) return;
      const tuval = $('test-grafik');
      tuval.setAttribute('aria-label', `${D.sadeTestAdi(t.kod)}: ` + t.olcumler.map((o) => `${ayYil(o.tarih)} ${o.deger}`).join(', '));
      if (typeof Chart === 'undefined') return;
      if (!testGrafik) {
        testGrafik = new Chart(tuval, {
          type: 'line',
          data: { labels: [], datasets: [{ data: [], borderColor: '#0b6e75', borderWidth: 3, pointRadius: 5 }] },
          options: { maintainAspectRatio: false, animation: hareketsiz ? false : { duration: 400 },
                     plugins: { legend: { display: false } }, scales: { y: { grace: '15%' } } }
        });
      }
      testGrafik.data.labels = t.olcumler.map((o) => ayYil(o.tarih) + (o.simule ? ' (simüle)' : ''));
      testGrafik.data.datasets[0].data = t.olcumler.map((o) => o.deger);
      testGrafik.update();
    }

    function tedaviCiz() {
      const testler = D.tahliller(profilId);
      const yanit = D.hastalikTedavileri(profilId);
      $('yanit-ozet').innerHTML = ['Olumlu', 'Olumsuz', 'Değişim yok', 'Değerlendirilemez']
        .map((s) => `${sonucRozeti(s, false)} <strong>${yanit.filter((h) => h.durum === s).length}</strong>`).join(' &nbsp; ');
      $('hastalik-kartlari').innerHTML = hastalikKartlari(yanit, false);

      const onceki = $('test-sec').value;
      $('test-sec').innerHTML = testler.map((t) => `<option value="${t.kod}">${k(D.sadeTestAdi(t.kod))}</option>`).join('');
      if (testler.some((t) => t.kod === onceki)) $('test-sec').value = onceki;

      $('tahlil-tablo').innerHTML = testler.length ? tahlilTablosu(testler, false) : '<tbody><tr><td>Kayıtlı test sonucu yok.</td></tr></tbody>';
      testGrafigiCiz();
    }

    function sekmeleriKur() {
      document.querySelector('[role="tablist"]').addEventListener('click', (e) => {
        const t = e.target.closest('[data-tab]');
        if (t) sekmeAc(t.dataset.tab);
      });
      document.querySelector('[role="tablist"]').addEventListener('keydown', (e) => {
        const yon = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!yon) return;
        const i = SEKMELER.indexOf(e.target.dataset.tab);
        const yeni = SEKMELER[(i + yon + SEKMELER.length) % SEKMELER.length];
        sekmeAc(yeni);
        $('tab-' + yeni).focus();
        e.preventDefault();
      });
      window.addEventListener('hashchange', () => sekmeAc(location.hash.slice(1)));
      sekmeAc(location.hash.slice(1));
    }

    /* ---------- Parçalar ---------- */
    const sistemHtml = (s) => `
      <div class="system">
        <div class="system-head">
          <span>${k(s.ad)}</span>
          <span class="badge ${RISK_SINIFI[s.duzey]}">%${s.risk} ${s.duzey}</span>
        </div>
        <div class="meter ${RISK_SINIFI[s.duzey]}" aria-hidden="true"><span style="width:${s.risk}%"></span></div>
        <p>${k(s.aciklama)}</p>
      </div>`;

    const uyariHtml = (u) => `
      <div class="alert ${u.duzey === 'Yüksek' ? 'risk-high' : 'risk-mid'}">
        <h3>${k(u.baslik)} (${u.duzey} risk)</h3>
        <p>${k(u.metin)}</p>
      </div>`;

    const taramaHtml = (t) => `
      <li class="screening ${t.tamamlandi ? 'done' : ''}">
        <div class="screening-name">${k(t.sadeAd)}</div>
        <div class="muted small">${ayYil(t.tarih)}${t.tamamlandi ? ', tamamlandı' : ''}</div>
        <div class="screening-actions">
          ${t.tamamlandi ? '' : `<button type="button" class="btn btn-ghost" data-takvim="${k(t.ad)}">Takvime Ekle</button>`}
          <button type="button" class="btn ${t.tamamlandi ? 'btn-ghost' : 'btn-primary'}" data-tamamla="${k(t.ad)}">
            ${t.tamamlandi ? 'Geri al' : 'Tamamlandı İşaretle'}
          </button>
        </div>
      </li>`;

    /* ---------- Grafikler ---------- */
    function grafikleriCiz(skor) {
      const trendTuval = $('trend-grafik');
      const faktorTuval = $('faktor-grafik');
      trendTuval.setAttribute('aria-label',
        '12 aylık Sağlık İzi Skoru: ' + skor.trend.etiketler.map((e, i) => `${e} ${skor.trend.degerler[i]}`).join(', '));
      faktorTuval.setAttribute('aria-label',
        'Faktör dağılımı: ' + skor.faktorler.map((f) => `${f.ad} yüzde ${f.oran}`).join(', '));

      if (typeof Chart === 'undefined') return; // grafik kütüphanesi yüklenemezse panel çalışmaya devam eder

      if (!trendGrafik) {
        trendGrafik = new Chart(trendTuval, {
          type: 'line',
          data: { labels: [], datasets: [{
            label: 'Skor', data: [], borderColor: '#0b6e75', backgroundColor: 'rgba(11,110,117,0.12)',
            borderWidth: 3, pointRadius: 3, pointHoverRadius: 6, fill: true, tension: 0.25
          }] },
          options: {
            maintainAspectRatio: false,
            animation: hareketsiz ? false : { duration: 500 },
            interaction: { mode: 'index', intersect: false },
            plugins: { legend: { display: false } },
            scales: { x: { grid: { display: false } }, y: { suggestedMin: 50, suggestedMax: 90 } }
          }
        });
        faktorGrafik = new Chart(faktorTuval, {
          type: 'doughnut',
          data: { labels: [], datasets: [{ data: [], backgroundColor: FAKTOR_RENKLERI, borderWidth: 2 }] },
          options: {
            maintainAspectRatio: false,
            cutout: '62%',
            animation: hareketsiz ? false : { duration: 500 },
            plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => ` %${c.raw}` } } }
          }
        });
      }
      trendGrafik.data.labels = skor.trend.etiketler;
      trendGrafik.data.datasets[0].data = skor.trend.degerler;
      trendGrafik.update();
      faktorGrafik.data.labels = skor.faktorler.map((f) => f.ad);
      faktorGrafik.data.datasets[0].data = skor.faktorler.map((f) => f.oran);
      faktorGrafik.update();
    }

    /* ---------- Ekranı doldur ---------- */
    function skorlariCiz() {
      const skor = D.skorHesapla(profilId);
      $('skor').textContent = skor.genelSkor;
      $('skor-degisim').textContent = `${skor.degisim3Ay >= 0 ? '+' : ''}${skor.degisim3Ay} puan`;
      $('ozet-sistemler').innerHTML = $('risk-sistemler').innerHTML = skor.sistemler.map(sistemHtml).join('');
      dikkatCiz();
      $('faktor-liste').innerHTML = skor.faktorler.map((f, i) =>
        `<li><span class="swatch" style="background:${FAKTOR_RENKLERI[i]}"></span>${f.ad}<strong>%${f.oran}</strong></li>`).join('');
      grafikleriCiz(skor);
    }

    function dikkatCiz() {
      $('dikkat-listesi').innerHTML = D.hastalikRiskleri(profilId).map((r) => `
        <div class="alert ${RISK_SINIFI[r.duzey]}">
          <h3>${k(r.sadeAd)}: %${r.risk} (${r.duzey.toLocaleLowerCase('tr-TR')} risk)</h3>
          <p>${k(r.dikkat)}</p>
        </div>`).join('');
    }

    /** [Backend bağlantısı] Canlı mod: kayıtlarına bakan doktorlar ve engelleme (e-Nabız modeli) */
    function canliErisimCiz() {
      window.SaglikIziApi.erisimOzeti(profilId).then(({ kayitlar, engeller }) => {
        const engelli = new Set(engeller.map((x) => x.sicil));
        const doktorlar = new Map();   // her doktorun en son bakışı (liste en yeniden eskiye gelir)
        kayitlar.forEach((x) => { if (!doktorlar.has(x.sicil)) doktorlar.set(x.sicil, x); });
        engeller.forEach((x) => { if (!doktorlar.has(x.sicil)) doktorlar.set(x.sicil, Object.assign({}, x, { zaman: null })); });
        if (!doktorlar.size) { $('erisim-alani').innerHTML = ''; return; }
        const tarih = (z) => new Date(z).toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' });
        $('erisim-alani').innerHTML = `
          <div class="card access">
            <p><strong>Kayıtlarınıza bakan doktorlar.</strong> e-Nabız'daki gibi doktorlar kayıtlarınızı görebilir;
              istemediğiniz doktoru engelleyebilirsiniz.</p>
            <ul class="list">${[...doktorlar.values()].map((x) => `
              <li><strong>${k(x.doktor)}</strong>${x.zaman ? ` · son bakış ${k(tarih(x.zaman))}` : ''}
                ${engelli.has(x.sicil)
                  ? `<span class="muted">(engellendi)</span>
                     <button type="button" class="btn btn-ghost" data-engel-kaldir="${k(x.sicil)}">Engeli kaldır</button>`
                  : `<button type="button" class="btn btn-ghost" data-engelle="${k(x.sicil)}">Engelle</button>`}
              </li>`).join('')}
            </ul>
          </div>`;
      }).catch((hata) => console.error(hata));
    }

    /** Hekim erişim talebi: onay ver, reddet ya da erişimi kaldır */
    function erisimCiz() {
      if (window.SaglikIziApi.canli) { canliErisimCiz(); return; }
      const e = D.erisimDurumu(profilId);
      $('erisim-alani').innerHTML = !e || e.durum === 'reddedildi' ? '' : e.durum === 'bekliyor' ? `
        <div class="card access">
          <p><strong>${k(e.doktor)}</strong> sağlık kayıtlarınızı görmek istiyor. Onaylarsanız tanılarınızı, ilaçlarınızı ve test sonuçlarınızı görebilir.</p>
          <button type="button" class="btn btn-primary" data-erisim="onayla">Onay veriyorum</button>
          <button type="button" class="btn btn-ghost" data-erisim="reddet">Reddet</button>
        </div>` : `
        <div class="card access">
          <p><strong>${k(e.doktor)}</strong> şu anda kayıtlarınızı görebiliyor.</p>
          <button type="button" class="btn btn-ghost" data-erisim="kaldir">Erişimi kaldır</button>
        </div>`;
    }

    function ilaclariCiz() {
      const uyarilar = D.ilacUyarilari(profilId);
      const html = uyarilar.length
        ? uyarilar.map(uyariHtml).join('')
        : '<p class="muted">Kayıtlı ilaçlarınız için bu demo kural setinde uyarı yok.</p>';
      $('ozet-uyarilar').innerHTML = $('ilac-uyarilar').innerHTML = html;

      $('ilac-liste').innerHTML = D.aktifIlaclar(profilId).map((i) => `
        <li><span>${k(i.ad)} ${i.doz ? k(i.doz) : ''}</span>${i.simule ? '<span class="badge">Simüle eklendi</span>' : ''}</li>`).join('');

      const ekli = D.ekIlacIdleri(profilId);
      $('ilac-katalog').innerHTML = D.ilacKatalogu().map((i) => `
        <label class="choice">
          <input type="checkbox" data-ilac="${i.id}" ${ekli.includes(i.id) ? 'checked' : ''}>
          <span><strong>${k(i.ad)} ${k(i.doz)}</strong><small>${k(i.sadeTur)}</small></span>
        </label>`).join('');
    }

    function taramalariCiz() {
      const liste = D.taramaListesi(profilId);
      const bekleyen = liste.filter((t) => !t.tamamlandi);
      $('ozet-taramalar').innerHTML = bekleyen.length
        ? bekleyen.map(taramaHtml).join('')
        : '<li class="screening">Bekleyen tarama yok. Tamamlananlar Taramalar sekmesinde.</li>';
      $('tum-taramalar').innerHTML = liste.map(taramaHtml).join('');
    }

    function aileCiz() {
      const p = D.profilGetir(profilId);
      const katiliyor = D.aileKatilimi(profilId);
      const dahil = p.aile.filter((a) => a.onayli).length;

      // Özet sekmesinin üstündeki durum kartı
      $('aile-bant').innerHTML = katiliyor ? `
        <div class="card mode on">
          <p><strong>Aile analizi açık.</strong> ${p.aile.length} yakınınızdan ${dahil} tanesi hesaba katılıyor.</p>
          <button type="button" class="btn btn-ghost" data-sekme="aile">Ayrıntıya bak</button>
        </div>` : `
        <div class="card mode">
          <p><strong>Şu an yalnızca kendi bilgileriniz kullanılıyor.</strong> Aile analizine katılırsanız onay veren yakınlarınız da riskinize eklenir.</p>
          <button type="button" class="btn btn-primary" data-sekme="aile">Aile analizine katıl</button>
        </div>`;

      $('aile-katil').checked = katiliyor;
      $('aile-durum').innerHTML = katiliyor
        ? `<span class="badge risk-low">Açık: ${p.aile.length} yakından ${dahil} tanesi dahil</span>`
        : '<span class="badge badge-gray">Kapalı: yalnızca kendi bilgileriniz</span>';

      // Katılmayan kişi yakınlarının onay durumunu da görmez
      $('soy-agaci').innerHTML = !katiliyor ? '' : [1, 2, 3].map((derece) => {
        const grup = p.aile.filter((a) => a.derece === derece);
        if (!grup.length) return '';
        const katilan = grup.filter((a) => a.onayli).length;
        return `
          <article class="card degree">
            <h3>${derece}. derece akraba</h3>
            <p class="degree-count"><strong>${katilan}</strong> / ${grup.length}</p>
            <p>${grup.length} kişiden ${katilan} tanesi onay verdi</p>
            <div class="dots" aria-hidden="true">${grup.map((a) => `<span class="${a.onayli ? 'on' : ''}"></span>`).join('')}</div>
          </article>`;
      }).join('');
    }

    function hepsiniCiz() {
      const p = D.profilGetir(profilId);
      $('kisi-ad').textContent = p.ad;
      $('kisi-bilgi').textContent = `${p.id}, ${p.yas} yaş, ${p.cinsiyet}`;
      $('tani-tablo').innerHTML = D.hastalikTedavileri(profilId).map((h) =>
        `<tr><td>${k(h.sadeAd)}</td><td>${h.akut || p.tanilar.find((t) => t.kod === h.kod).tip === 'Akut' ? 'Geçici' : 'Uzun süreli'}</td></tr>`).join('');
      $('alerji-liste').textContent = p.alerjiler.join(', ') || 'Kayıtlı alerji yok';
      skorlariCiz();
      ilaclariCiz();
      taramalariCiz();
      aileCiz();
      tedaviCiz();
      erisimCiz();
    }

    /* ---------- Takvim dosyası (.ics) ---------- */
    function takvimeEkle(ad) {
      const t = D.taramaListesi(profilId).find((x) => x.ad === ad);
      const gun = t.tarih.replace('-', '') + '15';
      const damga = new Date().toISOString().replace(/[-:]|\.\d{3}/g, '');
      const ics = [
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Saglik Izi//Demo//TR', 'BEGIN:VEVENT',
        `UID:${profilId}-${gun}-${damga}@saglikizi.demo`, `DTSTAMP:${damga}`,
        `DTSTART;VALUE=DATE:${gun}`, `SUMMARY:${t.sadeAd} (Sağlık İzi demo)`,
        `DESCRIPTION:Planlanan ay: ${ayYil(t.tarih)}. Gün temsilidir. Sentetik veri.`,
        'END:VEVENT', 'END:VCALENDAR'
      ].join('\r\n');
      const url = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' }));
      const a = Object.assign(document.createElement('a'), { href: url, download: `tarama-${t.tarih}.ics` });
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      bildir(`${t.sadeAd} için takvim dosyası indirildi.`);
    }

    /* ---------- Aile analizine katılım ---------- */
    function katilimDegisti(katiliyor) {
      const once = D.skorHesapla(profilId);
      D.aileKatilimiAyarla(profilId, katiliyor);
      // [Backend bağlantısı] önce onayı sunucuya kaydet, SONRA verileri yeniden yükle
      // (yoksa yeniden yükleme sunucudaki eski onayı okuyup düğmeyi geri çevirebilir)
      window.SaglikIziApi.aileOnayiKaydet(profilId, katiliyor)
        .catch((hata) => console.error(hata))
        .then(() => hazirOlunca(profilId, () => katilimSonucu(once, katiliyor)));
    }

    function katilimSonucu(once, katiliyor) {
      const sonra = D.skorHesapla(profilId);
      skorlariCiz();
      aileCiz();
      // Hastalık adı yazılmaz: akrabanın tanısı dolaylı yoldan açığa çıkmasın
      const degisen = sonra.sistemler
        .map((s, i) => ({ s, e: once.sistemler[i] }))
        .filter(({ s, e }) => s.risk !== e.risk)
        .map(({ s, e }) => `${s.ad} riski %${e.risk} → %${s.risk}`);
      if (once.genelSkor !== sonra.genelSkor) degisen.unshift(`Skor ${once.genelSkor} → ${sonra.genelSkor}`);
      bildir(`Aile analizi ${katiliyor ? 'açıldı' : 'kapatıldı'}. ` + (degisen.length ? degisen.join(', ') + '.' : 'Skor değişmedi.'));
    }

    /* ---------- Olaylar ---------- */
    $('cikis-btn').addEventListener('click', Oturum.kapat);
    // Hekim başka sekmede tedavi veya test eklerse burası da güncellenir
    window.addEventListener('storage', () => hepsiniCiz());
    window.addEventListener('pageshow', () => hepsiniCiz());

    document.addEventListener('change', (e) => {
      const el = e.target;
      if (el.id === 'aile-katil') {
        katilimDegisti(el.checked);
      } else if (el.dataset.ilac) {
        const id = el.dataset.ilac;
        const onceki = new Set(D.ilacUyarilari(profilId).map((u) => u.id));
        D.ekIlacAyarla(profilId, id, el.checked);
        const yeni = D.ilacUyarilari(profilId).filter((u) => !onceki.has(u.id));
        const ad = D.ilacKatalogu().find((i) => i.id === id).ad;
        ilaclariCiz();
        tedaviCiz();
        document.querySelector(`[data-ilac="${id}"]`).focus();
        bildir(!el.checked ? `${ad} listeden çıkarıldı.`
          : yeni.length ? `${ad} eklendi. Yeni uyarı: ${yeni.map((u) => u.baslik).join('; ')}.`
          : `${ad} eklendi. Demo kural setinde yeni uyarı yok.`);
      }
    });

    document.addEventListener('click', (e) => {
      // [Backend bağlantısı] Doktoru engelle / engeli kaldır
      const engel = e.target.closest('[data-engelle], [data-engel-kaldir]');
      if (engel) {
        const Api = window.SaglikIziApi;
        const kaldir = 'engelKaldir' in engel.dataset;
        const sicil = kaldir ? engel.dataset.engelKaldir : engel.dataset.engelle;
        (kaldir ? Api.engeliKaldir : Api.hekimiEngelle)(profilId, sicil).then(() => {
          erisimCiz();
          bildir(kaldir ? 'Engel kaldırıldı. Doktor kayıtlarınızı yeniden görebilir.'
            : 'Doktor engellendi. Kayıtlarınızı artık göremez.');
        }, (hata) => bildir('İşlem yapılamadı: ' + hata.message));
      }
      const erisim = e.target.closest('[data-erisim]');
      if (erisim) {
        const secim = erisim.dataset.erisim;
        if (secim === 'kaldir') D.erisimKaldir(profilId);
        else D.erisimYanitla(profilId, secim === 'onayla');
        erisimCiz();
        bildir({ onayla: 'Onayınız iletildi.', reddet: 'Talep reddedildi.', kaldir: 'Hekimin erişimi kaldırıldı.' }[secim]);
      }
      const sekme = e.target.closest('[data-sekme]');
      if (sekme) { sekmeAc(sekme.dataset.sekme); $('tab-' + sekme.dataset.sekme).focus(); window.scrollTo(0, 0); }
      const takvim = e.target.closest('[data-takvim]');
      const tamamla = e.target.closest('[data-tamamla]');
      if (takvim) takvimeEkle(takvim.dataset.takvim);
      if (tamamla) {
        const tarama = D.taramaListesi(profilId).find((t) => t.ad === tamamla.dataset.tamamla);
        const yapildi = !tarama.tamamlandi;
        D.taramaTamamla(profilId, tarama.ad, yapildi);
        const ad = tarama.sadeAd;
        taramalariCiz();
        bildir(yapildi ? `${ad} tamamlandı olarak işaretlendi.` : `${ad} yeniden bekleyenlere alındı.`);
      }
    });

    $('test-sec').addEventListener('change', testGrafigiCiz);
    const silDialog = $('sil-dialog');
    $('sil-btn').addEventListener('click', () => {
      silDialog.returnValue = '';
      silDialog.showModal();
    });
    silDialog.addEventListener('close', () => {
      if (silDialog.returnValue !== 'sil') return;
      D.tumVerileriSil();
      location.replace('index.html?silindi=1');
    });

    hepsiniCiz();
    sekmeleriKur();
  }

  /* =================================================================
   * Hekim Karar Destek Paneli (hekim.html)
   * Gizlilik: hasta adı yerine yalnızca baş harfler gösterilir.
   * ================================================================= */
  function hekimKur() {
    const D = window.SaglikIziData;
    const $ = (id) => document.getElementById(id);
    const GORUNUMLER = ['sorgu', 'ozet', 'randevular'];
    let profilId = hekimErisimi();
    let beklemede = false;

    const basHarfler = (ad) => ad.split(' ').map((x) => x[0] + '.').join(' ');

    function gorunumAc(ad) {
      if (!GORUNUMLER.includes(ad)) ad = 'ozet';
      if (!profilId) ad = 'sorgu'; // onay olmadan hasta ekranı açılmaz
      GORUNUMLER.forEach((g) => {
        $('gorunum-' + g).hidden = g !== ad;
        const baglanti = document.querySelector(`[data-gorunum="${g}"]`);
        if (g === ad) baglanti.setAttribute('aria-current', 'page');
        else baglanti.removeAttribute('aria-current');
      });
    }

    /**
     * Şablon tabanlı özet (yapay zekâ modeli bağlı değil).
     * Onayı olmayan akrabaya ait hiçbir bilgi cümlelere girmez.
     */
    function klinikOzet(p) {
      const aile = D.aileDereceOzeti(p.id);
      const var_ = (grup, derece) => aile.some((a) => a.grup === grup && a.derece === derece);
      const c = [];
      if (p.id === 'SNT-0045') {
        c.push(var_('Kalp-damar hastalığı', 1)
          ? 'Birinci derece akrabada kalp-damar hastalığı öyküsü, hastanın mevcut hipertansiyon ve hiperkolesterolemi tanılarıyla birleştiğinde kardiyovasküler risk belirgin biçimde artmaktadır.'
          : 'Hastanın mevcut hipertansiyon ve hiperkolesterolemi tanıları kardiyovasküler risk açısından izlem gerektirmektedir.');
        if (p.etkilesimler.length) {
          c.push('Ramipril ile potasyum takviyesinin birlikte kullanımı hiperkalemi riski taşır; serum potasyum takibi önerilir.');
        }
        c.push(var_('Sindirim sistemi kanseri', 2)
          ? 'Yaş ve ikinci derece akrabadaki kanser öyküsüne göre kolonoskopi taraması gündeme alınabilir.'
          : 'Yaşa göre kolonoskopi taraması gündeme alınabilir.');
      } else if (p.id !== 'SNT-0082') {
        c.push(p.tanilar.length ? `Aktif tanılar: ${p.tanilar.map((t) => t.ad).join(', ')}.` : 'Kayıtlı aktif tanı yok.');
        if (aile.length) c.push(`Soygeçmişte ${[...new Set(aile.map((a) => `${a.derece}. derecede ${a.grup.toLocaleLowerCase('tr-TR')}`))].join(', ')} öyküsü vardır.`);
      } else {
        c.push('Aktif kayıtlarda polene bağlı alerjik rinit ve D vitamini eksikliği bulunmaktadır; belirgin yüksek risk saptanmamıştır.');
        c.push('D vitamini düzeyinin kontrolü ve yaşa uygun taramaların sürdürülmesi önerilir.');
      }
      const eklenen = D.aktifIlaclar(p.id).filter((i) => i.simule).map((i) => i.ad);
      if (eklenen.length) {
        const ilgili = D.ilacUyarilari(p.id).filter((u) => eklenen.some((ad) => u.klinikBaslik.includes(ad)));
        if (ilgili.length) c.push(`Simüle eklenen ilaçlarla ilgili uyarılar: ${ilgili.map((u) => u.klinikBaslik).join('; ')}.`);
      }
      return c.join(' ');
    }

    function ozetiCiz() {
      const p = D.profilGetir(profilId);
      const onayliSayisi = p.aile.filter((a) => a.onayli).length;

      $('hasta-bas').textContent = basHarfler(p.ad);
      $('hasta-bilgi').textContent =
        `${p.yas} yaş, ${p.cinsiyet.toLocaleLowerCase('tr-TR')}. Sentetik profil ${p.id}; ` +
        `kaynak: simüle e-Nabız servisi ve ${onayliSayisi} onaylı akraba`;
      $('hasta-skor').textContent = p.skor.genelSkor;

      $('h-tanilar').innerHTML = p.tanilar.map((t) => `
        <li>
          <span><span class="code">${k(t.kod)}</span> ${k(t.ad)}</span>
          <span class="muted small">${k(t.tip)}</span>
        </li>`).join('');

      const etkilesen = p.etkilesimler.flatMap((e) => e.ilaclar);
      const uyarilar = D.ilacUyarilari(profilId);
      $('h-ilaclar').innerHTML = D.aktifIlaclar(profilId).map((i) => {
        const rozet = etkilesen.includes(i.ad) ? '<span class="badge risk-high">Etkileşim</span>'
          : i.simule && uyarilar.some((u) => u.klinikBaslik.includes(i.ad)) ? '<span class="badge risk-high">Uyarı</span>'
          : '';
        return `<li>
          <span>${k(i.ad)} ${i.doz ? k(i.doz) : ''}${i.simule ? ' <span class="muted small">(simüle eklendi)</span>' : ''}</span>
          ${rozet}
        </li>`;
      }).join('');

      // Penisilin alerjisi kısa adıyla vurgulanır
      const alerji = p.alerjiler.map((a) => a.startsWith('Penisilin') ? 'Penisilin' : a).join(', ');
      $('h-alerji').textContent = alerji ? `Alerji: ${alerji}` : 'Kayıtlı alerji yok';

      $('h-aile').innerHTML = dereceListesi(profilId);

      $('h-riskler').innerHTML = D.hastalikRiskleri(profilId).map((r) => `
        <div class="system">
          <div class="system-head">
            <span>${k(r.ad)}</span>
            <span class="badge ${RISK_SINIFI[r.duzey]}">%${r.risk}</span>
          </div>
          <div class="meter ${RISK_SINIFI[r.duzey]}" aria-hidden="true"><span style="width:${r.risk}%"></span></div>
        </div>`).join('');

      $('h-uyarilar').innerHTML = uyarilar.length ? uyarilar.map((u) => `
        <div class="alert ${u.duzey === 'Yüksek' ? 'risk-high' : 'risk-mid'}">
          <h3>${k(u.klinikBaslik)}</h3>
          <p>${k(u.klinikMetin)}</p>
        </div>`).join('') : '<p class="muted">Demo kural setinde uyarı yok.</p>';

      const testler = D.tahliller(profilId);
      const onceki = $('test-sec').value;
      $('test-sec').innerHTML = testler.map((t) => `<option value="${t.kod}">${k(t.ad)}</option>`).join('');
      if (testler.some((t) => t.kod === onceki)) $('test-sec').value = onceki;
      $('tahlil-tablo').innerHTML = testler.length ? tahlilTablosu(testler, true) : '<tbody><tr><td>Kayıtlı laboratuvar sonucu yok.</td></tr></tbody>';
      $('test-formu').hidden = !testler.length;

      $('h-ozet').textContent = klinikOzet(p);
      $('h-hastalik').innerHTML = hastalikKartlari(D.hastalikTedavileri(profilId), true);
    }

    function randevulariCiz() {
      const harf = basHarfler(D.profilGetir(profilId).ad);
      $('h-randevu-tablo').innerHTML = D.taramaListesi(profilId).map((t) => `<tr>
          <td>${ayYil(t.tarih)}</td>
          <td>${harf} <span class="muted small">${profilId}</span></td>
          <td>${k(t.ad)}</td>
          <td><span class="badge ${t.tamamlandi ? 'risk-low' : 'badge-gray'}">${t.tamamlandi ? 'Tamamlandı' : 'Planlandı'}</span></td>
        </tr>`).join('');
    }

    const hepsiniCiz = () => {
      if (!profilId) return;
      ozetiCiz();
      randevulariCiz();
    };

    /* ---------- Hasta sorgulama ve onay ---------- */
    function sorguCiz(mesaj) {
      const o = Oturum.bilgi();
      const e = o.hastaId && D.erisimDurumu(o.hastaId);
      beklemede = Boolean(e && e.talepNo === o.talepNo && e.durum === 'bekliyor');
      $('onay-bekleme').hidden = !beklemede;
      if (mesaj !== undefined) $('sorgu-durum').textContent = mesaj;
      document.querySelectorAll('[data-gorunum="ozet"], [data-gorunum="randevular"], #hasta-kapat')
        .forEach((el) => { el.hidden = !profilId; });
    }

    /** Hasta onay verdiğinde, reddettiğinde ya da erişimi kaldırdığında çalışır */
    function erisimiKontrolEt() {
      const yeni = hekimErisimi();
      if (profilId && !yeni) { location.hash = 'sorgu'; location.reload(); return; }
      if (!profilId && yeni) {
        hazirOlunca(yeni, () => {
          profilId = yeni;
          D.aktifProfilSec(yeni);
          hepsiniCiz();
          sorguCiz('');
          location.hash = 'ozet';
          gorunumAc('ozet');
        });
        return;
      }
      const o = Oturum.bilgi();
      const e = o.hastaId && D.erisimDurumu(o.hastaId);
      const reddedildi = beklemede && (!e || e.durum === 'reddedildi');
      sorguCiz(reddedildi ? 'Hasta erişim talebini reddetti.' : undefined);
      hepsiniCiz();
    }

    $('doktor-ad').textContent = Oturum.bilgi().doktor;
    if (Oturum.bilgi().sorguMesaji) {   // [Backend bağlantısı] ör. "Hasta, kayıtlarını sizin erişiminize kapatmış."
      sorguCiz(Oturum.bilgi().sorguMesaji);
      Oturum.guncelle({ sorguMesaji: null });
    }
    $('sorgu-formu').addEventListener('submit', async (e) => {
      e.preventDefault();
      const tcNo = $('hasta-tc').value.trim();
      let id;
      if (window.SaglikIziApi.canli) {
        // [Backend bağlantısı] hasta sunucuda aranır (yalnızca hekim bileti ile)
        try {
          id = await window.SaglikIziApi.hekimHastaAra(tcNo);
        } catch (hata) {
          sorguCiz(hata.message);
          return;
        }
      } else {
        id = D.tcIleBul(tcNo);
      }
      if (!id) { sorguCiz('Kayıt bulunamadı. Yalnızca demo numaralarını kullanın.'); return; }
      if (window.SaglikIziApi.canli) {
        // [Backend bağlantısı] e-Nabız modeli: onay beklenmez, hasta doğrudan açılır (açış hastanın listesine yazılır)
        Oturum.guncelle({ hastaId: id, talepNo: null });
        if (profilId) { location.hash = 'ozet'; location.reload(); return; }
        sorguCiz('');
        erisimiKontrolEt();
        return;
      }
      const o = Oturum.bilgi();
      if (o.hastaId) D.erisimKaldir(o.hastaId);
      Oturum.guncelle({ hastaId: id, talepNo: D.erisimTalebiOlustur(id, o.doktor) });
      sorguCiz('Onay talebi hastaya gönderildi. Hasta onaylayana kadar hiçbir bilgi gösterilmez.');
    });
    $('onay-bekleme').addEventListener('click', (e) => {
      const b = e.target.closest('[data-telefon]');
      if (!b) return;
      D.erisimYanitla(Oturum.bilgi().hastaId, b.dataset.telefon === 'onayla');
      erisimiKontrolEt();
    });
    $('hasta-kapat').addEventListener('click', () => {
      D.erisimKaldir(profilId);
      Oturum.guncelle({ hastaId: null, talepNo: null });
      location.hash = 'sorgu';
      location.reload();
    });
    $('cikis-btn').addEventListener('click', Oturum.kapat);
    $('test-formu').addEventListener('submit', (e) => {
      e.preventDefault();
      const girdi = $('test-deger');
      const deger = Number(girdi.value.replace(',', '.'));
      const durum = $('test-durum');
      if (!Number.isFinite(deger) || deger <= 0) { durum.textContent = 'Sıfırdan büyük bir sayı girin.'; return; }
      D.tahlilEkle(profilId, $('test-sec').value, deger);
      girdi.value = '';
      hepsiniCiz();
      durum.textContent = 'Simüle sonuç kaydedildi; değerlendirme güncellendi.';
    });
    $('test-sifirla').addEventListener('click', () => {
      D.tahlilleriSifirla(profilId);
      hepsiniCiz();
      $('test-durum').textContent = 'Eklenen simüle sonuçlar kaldırıldı.';
    });
    $('h-hastalik').addEventListener('change', (e) => {
      if (e.target.name !== 'enf-tedavi') return;
      const secim = e.target.value;
      D.enfeksiyonTedavisiAyarla(profilId, secim);
      hepsiniCiz();
      document.querySelector(`[name="enf-tedavi"][value="${secim}"]`).focus({ preventScroll: true });
    });
    window.addEventListener('hashchange', () => gorunumAc(location.hash.slice(1)));
    // Birey paneli başka sekmede değişirse burası da anında güncellenir
    window.addEventListener('storage', erisimiKontrolEt);
    window.addEventListener('pageshow', erisimiKontrolEt);

    hepsiniCiz();
    sorguCiz();
    gorunumAc(location.hash.slice(1));
  }

  /* =================================================================
   * Tek sayfalık özet (doktor-ozeti.html)
   *   birey : gündelik dille "Sağlık özetim" (doktora götürülür)
   *   hekim : klinik dille hasta özeti (yalnızca baş harfler)
   * Onay vermeyen akrabanın bilgisi sayfaya hiç girmez.
   * ================================================================= */
  function ozetKur(oturum) {
    const D = window.SaglikIziData;
    const hekim = oturum.rol === 'hekim';
    const hastaId = hekim ? hekimErisimi() : oturum.profilId;
    if (!hastaId) { location.replace(hekim ? 'hekim.html' : 'index.html'); return; }
    const p = D.profilGetir(hastaId);
    const hastaliklar = D.hastalikTedavileri(p.id);
    const uyarilar = D.ilacUyarilari(p.id);
    const bugun = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date());
    const baslikAdi = hekim ? p.ad.split(' ').map((x) => x[0] + '.').join(' ') : p.ad;

    // Aynı hastalıkta aynı test iki ilaçta izleniyorsa bir satır yazılır
    const satirlar = hastaliklar.flatMap((h) => h.sonuclar
      .filter((r, i) => h.sonuclar.findIndex((x) => x.kod === r.kod) === i)
      .map((r) => Object.assign({ hastalik: hekim ? h.kod : h.sadeAd }, r)));

    const liste = (ogeler) => `<ul>${ogeler.map((o) => `<li>${o}</li>`).join('')}</ul>`;

    // Sonuçlardan hastanın sorabileceği sorular
    const sorular = [];
    const olumsuz = [...new Set(satirlar.filter((r) => r.sonuc === 'Olumsuz').map((r) => D.sadeTestAdi(r.kod)))];
    if (olumsuz.length) sorular.push(`Şu değerlerim kötüleşmiş görünüyor: ${olumsuz.join(', ')}. Ne yapmalıyız?`);
    if (p.etkilesimler.length) sorular.push(`${p.etkilesimler[0].ilaclar.join(' ve ')} birlikte kullanılmalı mı?`);
    if (satirlar.some((r) => r.sonuc === 'Değişim yok' && r.tur === 'Etkinlik')) {
      sorular.push('Değeri değişmeyen tedavim için bir değerlendirme gerekir mi?');
    }

    const enfeksiyon = hastaliklar.some((h) => h.akut);
    const bilgi = D.antibiyotikBilgi()[hekim ? 'klinik' : 'sade'];

    document.getElementById('ozet-sayfasi').innerHTML = `
      <header class="sheet-head">
        <div>
          <h1>${k(baslikAdi)}</h1>
          <div>${p.yas} yaş, ${k(p.cinsiyet)}, ${p.id}</div>
        </div>
        <div class="right">
          <strong>${hekim ? 'Klinik hasta özeti' : 'Sağlık özetim'}</strong>
          <div>${bugun}</div>
          <div>Sağlık İzi Skoru: ${p.skor.genelSkor}/100</div>
        </div>
      </header>
      <p class="sheet-note">Sentetik veriyle hazırlanmış prototip çıktısıdır; tıbbi belge ya da teşhis değildir.</p>
      ${D.aileKatilimi(p.id) ? '' : `<p class="sheet-note">Aile analizi kapalı: riskler yalnızca kişinin kendi bilgileriyle hesaplandı.</p>`}
      <p class="sheet-allergy">${hekim ? 'İlaç alerjisi / alerji' : 'Alerjim'}: ${k(p.alerjiler.join(', ') || 'Kayıtlı alerji yok')}</p>

      <div class="sheet-cols">
        <section>
          <h2>${hekim ? 'Tanılar (ICD-10)' : 'Hastalıklarım'}</h2>
          ${liste(hekim ? p.tanilar.map((t) => `<strong>${k(t.kod)}</strong> ${k(t.ad)} (${k(t.tip)})`)
                        : hastaliklar.map((h) => k(h.sadeAd)))}
        </section>
        <section>
          <h2>${hekim ? 'Aktif ilaçlar' : 'Kullandığım ilaçlar'}</h2>
          ${liste(D.aktifIlaclar(p.id).map((i) => `${k(i.ad)} ${i.doz ? k(i.doz) : ''}${i.simule ? ' (simüle eklendi)' : ''}`))}
        </section>
      </div>

      <section>
        <h2>${hekim ? 'İlaç güvenliği uyarıları' : 'İlaçlarımla ilgili uyarılar'}</h2>
        ${uyarilar.length ? liste(uyarilar.map((u) => `${k(hekim ? u.klinikBaslik : u.baslik)} (${u.duzey} risk)`)) : '<p>Demo kural setinde uyarı yok.</p>'}
      </section>

      <section>
        <h2>${hekim ? 'Tedavi yanıtı (başlangıç → son ölçüm)' : 'Tedaviden önce ve sonra'}</h2>
        ${satirlar.length ? `<table>
          <thead><tr><th>${hekim ? 'Tanı' : 'Hastalık'}</th><th>${hekim ? 'Parametre' : 'Bakılan değer'}</th><th>Önce → sonra</th>${hekim ? '<th>Δ</th>' : ''}<th>Sonuç</th></tr></thead>
          <tbody>${satirlar.map((r) => `<tr>
            <td>${k(r.hastalik)}</td><td>${k(hekim ? r.ad : D.sadeTestAdi(r.kod))}</td>
            <td>${sayi(r.once)} → ${sayi(r.son)} ${k(r.birim)}</td>
            ${hekim ? `<td>${r.delta > 0 ? '+' : ''}${sayi(r.delta)}</td>` : ''}
            <td class="${r.sonuc === 'Olumsuz' ? 'out' : ''}">${SONUC_ETIKETI[oturum.rol][r.sonuc]}${r.tur === 'Seyir' ? (hekim ? ' (seyir)' : ' (hastalığın gidişi)') : ''}</td>
          </tr>`).join('')}</tbody>
        </table>` : '<p>Karşılaştırılacak test sonucu yok.</p>'}
      </section>

      <div class="sheet-cols">
        <section>
          <h2>${hekim ? 'Soygeçmiş (yakınlık derecesine göre)' : 'Dikkat etmem gerekenler'}</h2>
          ${hekim ? `<ul>${dereceListesi(p.id)}</ul>`
            : liste(D.hastalikRiskleri(p.id).map((r) => `${k(r.sadeAd)}: ${r.duzey.toLocaleLowerCase('tr-TR')} risk (%${r.risk})`))}
        </section>
        <section>
          <h2>${hekim ? 'Planlı tarama ve kontroller' : 'Yaklaşan kontrollerim'}</h2>
          ${liste(D.taramaListesi(p.id).filter((t) => !t.tamamlandi).map((t) => `${k(hekim ? t.ad : t.sadeAd)}: ${ayYil(t.tarih)}`))}
        </section>
      </div>

      ${enfeksiyon ? `<section>
        <h2>${hekim ? 'Antibiyotik yönetimi' : 'Antibiyotik hatırlatması'}</h2>
        <p>${k(bilgi.slice(0, 2).join(' '))}</p>
      </section>` : ''}

      <section>
        <h2>${hekim ? 'Hekim notu' : 'Doktoruma sormak istediklerim'}</h2>
        ${!hekim && sorular.length ? liste(sorular.map(k)) : ''}
        <div class="write-line"></div><div class="write-line"></div>
      </section>`;

    document.getElementById('geri').href = hekim ? 'hekim.html' : 'dashboard.html';
    document.title = `Sağlık İzi özeti ${p.id}`;
    document.getElementById('yazdir').addEventListener('click', () => window.print());
  }

  const sayfa = document.body.dataset.page;
  const oturum = Oturum.bilgi();

  // "Büyük yazı" tercihi her sayfada uygulanır
  try {
    const hesaplar = JSON.parse(localStorage.getItem('si_hesap')) || {};
    const hesap = oturum && hesaplar[oturum.rol === 'hekim' ? 'DR-1001' : oturum.profilId];
    if (hesap && hesap.buyukYazi) document.documentElement.classList.add('big-text');
  } catch (e) { /* depolama kapalı */ }
  const GEREKEN_ROL = { dashboard: 'birey', hekim: 'hekim' };
  if (sayfa === 'login') {
    girisEkraniniKur();
  } else if (sayfa === 'hekim-giris') {
    hekimGirisiniKur();
  } else if (!oturum || (GEREKEN_ROL[sayfa] && oturum.rol !== GEREKEN_ROL[sayfa])) {
    location.replace(GIRIS_SAYFASI[GEREKEN_ROL[sayfa] || 'birey']);
  } else if (window.SaglikIziApi.canli && !oturum.token) {
    // [Backend bağlantısı] Canlı modda biletsiz oturum (ör. sunucu bağlantısından önce açılmış) geçersizdir
    window.SaglikIziApi.oturumBitti();
  } else if (sayfa === 'dashboard') {
    hazirOlunca(oturum.profilId, dashboardKur);
  } else if (sayfa === 'hekim') {
    hazirOlunca(hekimErisimi(), hekimKur);
  } else if (sayfa === 'rapor') {
    hazirOlunca(oturum.rol === 'hekim' ? hekimErisimi() : oturum.profilId, () => ozetKur(oturum));
    if (oturum.rol === 'hekim') window.addEventListener('storage', () => { if (!hekimErisimi()) location.replace('hekim.html'); });
  }

  window.SaglikIziApp = Object.freeze({ Oturum });

  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('sw.js').catch((e) => console.warn('SW kaydedilemedi:', e));
    });
  }
})();
