/**
 * Sağlık geçmişi, tedavi geçmişi analizi, aile tedavi karşılaştırması ve karar destek ekranları.
 * Veri kaynağı: SaglikIziApi.gecmisGetir / aileGecmisiGetir / kararDestekGetir
 *   (canlıda backend /api/gecmis, /api/aile-gecmisi, /api/karar-destek; simülasyonda mock-gecmis.js).
 * Tüm veriler sentetiktir; gözlenen değişim ile kanıtlanmış tedavi etkisi AYRI tutulur.
 */
(function (root) {
  'use strict';

  const e = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tarih = (t) => (t ? t.split('-').reverse().join('.') : '—');
  const yil = (t) => Number(String(t).slice(0, 4));
  const sayi = (v) => (v == null ? '—' : Number(v).toLocaleString('tr-TR', { maximumFractionDigits: 2 }));
  const hareketsiz = () => root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const suresi = (gun) => (gun >= 365 ? `${sayi(gun / 365.25)} yıl` : gun >= 30 ? `${Math.round(gun / 30.4)} ay` : `${gun} gün`);

  const SONUC_SINIF = { olumlu: 'risk-low', olumsuz: 'risk-high', yok: 'badge-gray', yetersiz: 'badge-gray' };
  const SONUC_ETIKET = { olumlu: 'Olumlu değişim', olumsuz: 'Olumsuz değişim', yok: 'Belirgin değişim yok', yetersiz: 'Değerlendirme için yeterli veri bulunmuyor' };
  const SONUC_BIREY = { olumlu: 'Değerler daha iyi görünüyor', olumsuz: 'Doktorunuzla konuşmaya değer', yok: 'Belirgin bir fark görülmedi', yetersiz: 'Henüz yeterli ölçüm yok' };
  const rozet = (s, birey) => `<span class="badge ${SONUC_SINIF[s] || 'badge-gray'}">${e((birey ? SONUC_BIREY : SONUC_ETIKET)[s] || s)}</span>`;
  const TUR_AD = { tani: 'Tanı', ilac_basladi: 'İlaç başladı', ilac_bitti: 'İlaç bitti', basvuru: 'Başvuru', ameliyat: 'Ameliyat', rapor: 'Rapor/görüntüleme', olcum: 'Ölçüm' };
  const TUR_BIREY = { tani: 'Teşhis', ilac_basladi: 'İlaca başlandı', ilac_bitti: 'İlaç bırakıldı/değişti', basvuru: 'Muayene', ameliyat: 'Ameliyat', rapor: 'Tetkik / görüntüleme', olcum: 'Test sonucu' };
  const RENKLER = ['#0a7a83', '#2a9fd4', '#7a6bd0', '#d08a1f', '#3f9a5b', '#c4506b'];

  const grafikler = {};
  function grafigiTemizle(ad) { if (grafikler[ad]) { grafikler[ad].destroy(); delete grafikler[ad]; } }

  /** Seçili ilaç dönemlerini ölçüm grafiğinin arkasında yarı saydam bant olarak çizer */
  const bantEklentisi = {
    id: 'ilacBantlari',
    beforeDatasetsDraw(chart, _a, secenek) {
      const bantlar = (secenek && secenek.bantlar) || [];
      const { ctx, chartArea, scales } = chart;
      if (!chartArea || !scales.x) return;
      ctx.save();
      bantlar.forEach((b, i) => {
        const x1 = Math.max(chartArea.left, scales.x.getPixelForValue(b.bas));
        const x2 = Math.min(chartArea.right, scales.x.getPixelForValue(b.bit));
        if (!(x2 > x1)) return;
        ctx.fillStyle = RENKLER[i % RENKLER.length] + '24';
        ctx.fillRect(x1, chartArea.top, x2 - x1, chartArea.bottom - chartArea.top);
        ctx.fillStyle = RENKLER[i % RENKLER.length];
        ctx.font = '600 10px sans-serif';
        ctx.fillText(b.ad, x1 + 4, chartArea.top + 11 + (i % 3) * 12);
      });
      ctx.restore();
    }
  };

  function olcumGrafigi(tuvalId, analiz, donemler, bugun) {
    const tuval = document.getElementById(tuvalId);
    if (!tuval || typeof Chart === 'undefined' || !analiz.olcumler || analiz.olcumler.length < 2) { if (tuval) tuval.parentElement.hidden = true; return; }
    grafigiTemizle(tuvalId);
    const t = (s) => new Date(s).getTime();
    const bant = (donemler || []).map((d) => ({ ad: d.ilac, bas: t(d.baslangic), bit: d.bitis ? t(d.bitis) : t(bugun) }));
    const test = analiz.izlem_testi || {};
    tuval.setAttribute('aria-label', `${test.ad || 'Ölçüm'} zaman grafiği, ilaç dönemleri arka planda gösterilir`);
    grafikler[tuvalId] = new Chart(tuval, {
      type: 'line',
      data: { datasets: [{ data: analiz.olcumler.map((o) => ({ x: t(o.tarih), y: o.deger })), borderColor: '#0a7a83', backgroundColor: '#0a7a83',
                           borderWidth: 2.5, tension: 0.25, pointRadius: 4, pointBackgroundColor: '#fff', pointBorderColor: '#0a7a83' }] },
      options: {
        maintainAspectRatio: false, animation: hareketsiz() ? false : { duration: 900 },
        plugins: { legend: { display: false }, ilacBantlari: { bantlar: bant },
                   tooltip: { callbacks: { title: (c) => tarih(new Date(c[0].raw.x).toISOString().slice(0, 10)), label: (c) => ` ${sayi(c.raw.y)} ${test.birim || ''}` } } },
        scales: { x: { type: 'linear', ticks: { callback: (v) => { const d = new Date(v); return (analiz.olcumler.length && t(analiz.olcumler[analiz.olcumler.length - 1].tarih) - t(analiz.olcumler[0].tarih) < 7e10) ? `${d.getMonth() + 1}/${d.getFullYear()}` : d.getFullYear(); }, maxTicksLimit: 8 }, grid: { display: false } },
                  y: { title: { display: true, text: `${test.ad || ''} ${test.birim ? '(' + test.birim + ')' : ''}` }, grace: '8%' } }
      },
      plugins: [bantEklentisi]
    });
  }

  /** CSS tabanlı ilaç dönemi çizelgesi (Gantt) */
  function gantt(donemler, bugun) {
    if (!donemler.length) return '<p class="muted">Kayıtlı ilaç dönemi yok.</p>';
    const t = (s) => new Date(s).getTime();
    const bas = Math.min(...donemler.map((d) => t(d.baslangic)));
    const son = t(bugun);
    const aralik = Math.max(son - bas, 1);
    const ilkYil = new Date(bas).getFullYear(), sonYil = new Date(son).getFullYear();
    const adim = Math.max(1, Math.ceil((sonYil - ilkYil) / 6));
    const cetvel = [];
    for (let y = ilkYil; y <= sonYil; y += adim) cetvel.push(`<span style="left:${Math.max(0, (new Date(y, 0, 1).getTime() - bas) / aralik * 100)}%">${y}</span>`);
    const satirlar = donemler.map((d, i) => {
      const sol = (t(d.baslangic) - bas) / aralik * 100;
      const gen = Math.max(1.2, ((d.bitis ? t(d.bitis) : son) - t(d.baslangic)) / aralik * 100);
      return `<div class="gantt-row"><span class="gantt-ad">${e(d.ilac)}${d.doz ? ' ' + e(d.doz) : ''}</span>
        <div class="gantt-track"><i class="gantt-bar ${d.bitis ? '' : 'surerken'}" style="left:${sol}%;width:${gen}%;background:${RENKLER[i % RENKLER.length]}"
          title="${e(d.ilac)}: ${tarih(d.baslangic)} – ${d.bitis ? tarih(d.bitis) : 'devam ediyor'}"></i></div></div>`;
    }).join('');
    return `<div class="gantt" role="img" aria-label="İlaç kullanım dönemleri çizelgesi">${satirlar}<div class="gantt-axis">${cetvel.join('')}</div></div>`;
  }

  /* ---------- Hekim: A/B tanı geçmişi ve zaman çizelgesi ---------- */
  function taniTablosu(g) {
    const kart = (t) => `<article class="tani-kart ${t.kayit_durumu === 'active' ? 'aktif' : ''}">
      <div class="tani-ust"><span class="code">${e(t.icd)}</span><span class="badge ${t.kayit_durumu === 'active' ? 'risk-mid' : 'badge-gray'}">${e(t.durum)}</span>${t.kesinlik_kodu === 'on_tani' ? '<span class="badge badge-gray">Ön tanı</span>' : ''}</div>
      <strong>${e(t.ad)}</strong>
      <dl><dt>Kesinlik</dt><dd>${e(t.kesinlik)}</dd><dt>Kayıt türü</dt><dd>${e(t.kayit_turu)}</dd>
        <dt>İlk kayıt</dt><dd>${tarih(t.ilk_kayit_tarihi)}</dd><dt>Kaydeden</dt><dd>${e(t.kaydeden || '—')}</dd><dt>Kurum</dt><dd>${e(t.kayit_kurumu || '—')}</dd><dt>Seyir</dt><dd>${e(t.seyir_etiketi)}</dd></dl>
      <details class="kaynak-detay"><summary>Kaynak ve sınıflama dayanağı</summary><p class="muted small">${e(t.kaynak)}<br>${e(t.seyir_kaynagi || '')}</p></details>
    </article>`;
    const gor = (liste) => liste.length ? `<div class="tani-grid">${liste.map(kart).join('')}</div>` : '<p class="muted">Kayıt yok.</p>';
    const aktif = g.tanilar.filter((t) => t.kayit_durumu === 'active');
    const diger = g.tanilar.filter((t) => t.kayit_durumu !== 'active');
    return `<h3>Aktif hastalıklar</h3>${gor(aktif)}<h3>Çözülmüş / geçmiş hastalıklar</h3>${diger.length ? gor(diger) : '<p class="muted">Çözülmüş veya pasif kayıt bulunmuyor.</p>'}
      <p class="muted small">${e(g.ayrim_notu)} Hekim tanısı, ön tanı, kesin tanı ve sistem önerisi ayrı alanlardır; kronik/akut sınıfı ICD harfinden değil, kayıtlı katalog sınıflamasından gelir.</p>`;
  }

  /** Dar ekranda tabloları kart düzenine çevirmek için hücrelere başlık etiketi ekler */
  function tabloEtiketle(kok) {
    (kok || document).querySelectorAll('.gecmis-tablo').forEach((tb) => {
      const basliklar = Array.from(tb.querySelectorAll('th')).map((th) => th.textContent);
      tb.querySelectorAll('tbody tr').forEach((tr) => Array.from(tr.children).forEach((td, i) => td.setAttribute('data-etiket', basliklar[i] || '')));
    });
  }

  function zamanCizelgesi(g, kutuId, filtre, birey) {
    const kutu = document.getElementById(kutuId);
    const ad = birey ? TUR_BIREY : TUR_AD;
    const turler = [...new Set(g.zaman_cizelgesi.map((o) => o.tur))];
    const sec = filtre || 'hepsi';
    const olaylar = g.zaman_cizelgesi.filter((o) => sec === 'hepsi' ? o.tur !== 'olcum' : o.tur === sec)
      .slice().sort((a, b) => b.tarih.localeCompare(a.tarih));
    const gruplar = {};
    olaylar.forEach((o) => { (gruplar[yil(o.tarih)] = gruplar[yil(o.tarih)] || []).push(o); });
    const yillar = Object.keys(gruplar).sort((a, b) => b - a);
    kutu.innerHTML = `<div class="filtre" role="group" aria-label="Olay türü">
        <button type="button" class="chip-btn ${sec === 'hepsi' ? 'aktif' : ''}" data-f="hepsi">Tümü</button>
        ${turler.map((t) => `<button type="button" class="chip-btn ${sec === t ? 'aktif' : ''}" data-f="${t}">${e(ad[t] || t)}</button>`).join('')}</div>
      ${yillar.map((y) => `<h4 class="yil-bas">${y}</h4><ul class="timeline olay-liste">${gruplar[y].map((o) => `
        <li class="screening done olay-${e(o.tur)}"><div><strong>${e(o.baslik)}</strong><div class="muted small">${tarih(o.tarih)} · ${e(ad[o.tur] || o.tur)}${o.ayrinti ? ' · ' + e(o.ayrinti) : ''}</div></div></li>`).join('')}</ul>`).join('')}
      ${yillar.length ? '' : '<p class="muted">Bu türde kayıt yok.</p>'}`;
    kutu.querySelectorAll('[data-f]').forEach((b) => b.addEventListener('click', () => zamanCizelgesi(g, kutuId, b.dataset.f, birey)));
  }

  /* ---------- Hekim: C tedavi geçmişi analizi ---------- */
  function donemSatiri(d) {
    const degisim = d.once && d.son ? `${sayi(d.once.deger)} <span class="muted small">(${tarih(d.once.tarih)})</span> → ${sayi(d.son.deger)} <span class="muted small">(${tarih(d.son.tarih)})</span>` : '—';
    return `<tr><td><strong>${e(d.ilac)}</strong>${d.doz ? ' ' + e(d.doz) : ''}</td>
      <td>${tarih(d.baslangic)} – ${d.bitis ? tarih(d.bitis) : 'devam ediyor'}<div class="muted small">${suresi(d.sure_gun)}${d.bitis_nedeni ? ' · ' + e(d.bitis_nedeni) : ''}</div></td>
      <td>${degisim}${d.delta != null ? `<div class="muted small">Δ ${d.delta > 0 ? '+' : ''}${sayi(d.delta)}</div>` : ''}</td>
      <td>${rozet(d.sonuc)}${d.neden ? `<div class="muted small">${e(d.neden)}</div>` : ''}</td></tr>`;
  }

  function tedaviAnalizi(g, bugun) {
    if (!g.tedavi_analizi.length) return '<p class="muted">Tedavi dönemi kaydı bulunmuyor.</p>';
    return g.tedavi_analizi.map((a, i) => `
      <article class="card tedavi-kart">
        <div class="disease-head"><h3><span class="code">${e(a.icd)}</span> ${e(a.ad)}</h3>
          <span class="muted small">İlk kayıt ${tarih(a.ilk_kayit_tarihi)} · ${a.izlem_testi ? 'İzlenen ölçüm: ' + e(a.izlem_testi.ad) : 'İzlenen ölçüm tanımlı değil'}</span></div>
        <p class="muted small">${a.seyir ? e(a.seyir.etiket) : ''}</p>
        <div class="grafik-kutu" ${a.olcumler && a.olcumler.length > 1 ? '' : 'hidden'}><canvas id="h-olcum-${i}" role="img"></canvas></div>
        <div class="table-wrap"><table class="gecmis-tablo"><thead><tr><th>İlaç</th><th>Dönem</th><th>Önce → Sonra</th><th>Gözlenen değişim</th></tr></thead>
          <tbody>${a.donemler.map(donemSatiri).join('')}</tbody></table></div>
        ${a.izlem_testi ? `<p class="muted small">${e(a.izlem_testi.esik_notu)}</p>` : ''}
      </article>`).join('') +
      `<p class="muted small">${e(g.tedavi_notu)} Sistem ilaç veya tedavi seçmez; bu tablo gözlenen değişimi gösterir, kanıtlanmış tedavi etkisini değil.</p>`;
  }

  /* ---------- Hekim: D aile ---------- */
  function akrabaKarti(r, g) {
    const dereceAd = { 1: 'Birinci derece', 2: 'İkinci derece', 3: 'Üçüncü derece' }[r.derece] || r.derece + '. derece';
    const ilk = r.tedaviler[0];
    return `<details class="akraba-detay"><summary>
        <strong>Akraba ${r.akraba_no}</strong> · ${e(dereceAd)} · ${e(r.yas_araligi)} yaş grubu
        <span class="ozet-rozetler">${(r.tedaviler || []).length ? rozetKume(r.tedaviler) : '<span class="badge badge-gray">Tedavi kaydı yok</span>'}</span></summary>
      <div class="akraba-ic">
        <p class="small"><strong>Tanı:</strong> ${tarih(r.ilk_kayit_tarihi)}${r.tani_yasi != null ? ` (tanı yaşı ${r.tani_yasi})` : ''} · <strong>Durum:</strong> ${e(r.durum)} · <strong>Son bilinen:</strong> ${e(r.son_bilinen_durum)}
          · <strong>Eşlik eden kronik hastalık:</strong> ${r.eslik_eden_kronik_hastalik_sayisi}</p>
        <p class="small"><strong>Seyir:</strong> ${r.seyir ? e(r.seyir.etiket) + (r.seyir.olcum_sayisi ? ` (${r.seyir.olcum_sayisi} ölçüm)` : '') : 'Seyir bilgisi yok'}</p>
        ${r.tedaviler.length ? `<div class="table-wrap"><table class="gecmis-tablo"><thead><tr><th>İlaç</th><th>Dönem</th><th>Önce → Sonra</th><th>Gözlenen değişim</th></tr></thead><tbody>${r.tedaviler.map(donemSatiri).join('')}</tbody></table></div>`
          : '<p class="muted">Tedavi kaydı bulunmuyor; bu durumdan sonuç çıkarılmaz.</p>'}
        ${r.olcumler && r.olcumler.length ? `<p class="small muted">Ölçümler: ${r.olcumler.map((o) => `${tarih(o.tarih)}: ${sayi(o.deger)}`).join(' · ')}${r.izlem_testi ? ' ' + e(r.izlem_testi.birim) : ''}</p>` : ''}
        <p class="muted small">Kaynak: ${e(r.kaynak)} · Tanı kaydı ${tarih(r.kayit_tarihleri.tani)}${r.kayit_tarihleri.son_olcum ? ' · Son ölçüm ' + tarih(r.kayit_tarihleri.son_olcum) : ''}</p>
      </div></details>`;
  }
  function rozetKume(tedaviler) {
    const say = {};
    tedaviler.forEach((t) => { say[t.sonuc] = (say[t.sonuc] || 0) + 1; });
    return Object.keys(say).map((s) => `<span class="badge ${SONUC_SINIF[s]}">${e(SONUC_ETIKET[s] || s)}${say[s] > 1 ? ' ×' + say[s] : ''}</span>`).join(' ');
  }

  function aileBolumu(a) {
    if (!a) return '<p class="muted">Aile geçmişi verisi alınamadı.</p>';
    if (!a.gruplar.length) {
      return `<div class="alert risk-mid"><p>${e(a.izin.mesaj || 'Erişilebilir akraba tedavi geçmişi bulunmuyor.')}</p></div>
        <p class="muted small">Akrabalık ilişkisi tek başına veri erişim hakkı vermez: hem hastanın hem akrabanın aile analizi onayı ve akrabanın ayrı "tedavi geçmişi paylaşımı" onayı gerekir. ${e(a.kaynak_notu)}</p>`;
    }
    return `<div class="alert risk-mid"><p><strong>Önemli:</strong> ${e(a.uyari)}</p></div>
      ${a.gruplar.map((gr) => `
      <article class="card aile-grup">
        <div class="disease-head"><h3><span class="code">${e(gr.icd)}</span> ${e(gr.ad)}</h3>
          <span class="muted small">${gr.ozet.akraba_sayisi} akraba · ${gr.ozet.tedavi_donemi_sayisi} tedavi dönemi</span></div>
        <p class="ozet-rozetler">${['olumlu', 'olumsuz', 'yok', 'yetersiz'].filter((s) => gr.ozet[s]).map((s) => `<span class="badge ${SONUC_SINIF[s]}">${e(SONUC_ETIKET[s])}: ${gr.ozet[s]}</span>`).join(' ') || '<span class="badge badge-gray">Değerlendirilebilir dönem yok</span>'}</p>
        ${gr.hastada_var && gr.hasta ? `<div class="hasta-satir"><strong>Bu hasta:</strong> ${e(gr.hasta && gr.hasta.seyir ? gr.hasta.seyir.etiket : 'Seyir bilgisi yok')}${gr.hasta && gr.hasta.donemler.length ? ' · ' + gr.hasta.donemler.map((d) => `${e(d.ilac)} ${tarih(d.baslangic)}${d.bitis ? '–' + tarih(d.bitis) : '–'} (${e(SONUC_ETIKET[d.sonuc])})`).join('; ') : ''}</div>` : '<p class="muted small">Bu hastada bu tanı kaydı yok.</p>'}
        ${gr.akrabalar.map((r) => akrabaKarti(r, gr)).join('')}
      </article>`).join('')}
      <p class="muted small">${e(a.nedensellik_notu)} ${e(a.esik_notu)} ${e(a.kaynak_notu)} Kayıt olmayan tedavi veya tahlil için sonuç üretilmez.</p>`;
  }

  /* ---------- Hekim: E karar destek ---------- */
  const KD_BASLIK = {
    kronik_riskler: 'Kronik hastalık riskleri', akut_bulgular: 'Akut bulgular', bulasici_degerlendirme: 'Bulaşıcı hastalık değerlendirmesi',
    kalitsal_riskler: 'Kalıtsal / ailesel riskler', tedavi_gecmisi_bulgulari: 'Tedavi geçmişinden gözlemler', eksik_veriler: 'Eksik veriler', dikkat_noktalari: 'Hekimin dikkatine sunulan noktalar'
  };
  function kararDestekBolumu(kd) {
    if (!kd) return '<p class="muted">Karar destek özeti alınamadı.</p>';
    return `<p class="muted small">${e(kd.ayrim)}</p><div class="kd-grid">${Object.keys(KD_BASLIK).map((anahtar) => {
      const liste = (kd.bolumler[anahtar] || []);
      return `<article class="card kd-kart"><h3>${e(KD_BASLIK[anahtar])}</h3>${liste.length ? `<ul class="list">${liste.map((o) => `<li><span>${e(typeof o === 'string' ? o : o.metin)}</span></li>`).join('')}</ul>` : '<p class="muted small">Bu başlıkta kayıt yok.</p>'}</article>`;
    }).join('')}</div><p class="muted small">${e(kd.yontem)}</p>`;
  }

  /* ---------- Hekim girişi ---------- */
  async function hekimCiz(profilId) {
    const Api = root.SaglikIziApi;
    const k = (id) => document.getElementById(id);
    const hata = (id, m) => { k(id).innerHTML = `<p class="muted">${e(m)}</p>`; };
    if (!Api.canli && root.SaglikIziGecmisMock) root.SaglikIziGecmisMock.hekimIslemiKaydet(profilId, 'gecmis');
    const [g, a, kd] = await Promise.all([
      Api.gecmisGetir(profilId).catch((x) => ({ _hata: x.message })),
      Api.aileGecmisiGetir(profilId).catch(() => null),
      Api.kararDestekGetir(profilId).catch(() => null)
    ]);
    if (!g || g._hata) {
      ['h-g-tani', 'h-g-zaman-liste', 'h-g-tedavi'].forEach((id) => hata(id, 'Sağlık geçmişi verisi bulunamadı' + (g && g._hata ? ` (${g._hata})` : '. Geçmiş tabloları oluşturulmamış olabilir: python -m veri.gecmis_uret') + '.'));
    } else {
      k('h-g-kaynak').textContent = g.kaynak_notu + ` Referans tarihi: ${tarih(g.referans_tarihi)}.`;
      k('h-g-tani').innerHTML = taniTablosu(g);
      // Üstteki "Aktif Tanılar" kartı: kayıt durumu ve seyir sınıfı kayıtlı veriden (ICD harfinden değil)
      const akt = g.tanilar.filter((t) => t.kayit_durumu === 'active');
      if (akt.length) {
        k('h-tanilar').innerHTML = akt.map((t) => `<li><span><span class="code">${e(t.icd)}</span> ${e(t.ad)}<div class="muted small">${e(t.kesinlik)} · ${tarih(t.ilk_kayit_tarihi)}</div></span><span class="muted small">${e(t.seyir_etiketi)}</span></li>`).join('');
      }
      zamanCizelgesi(g, 'h-g-zaman-liste', 'hepsi', false);
      k('h-g-gantt').innerHTML = gantt(g.ilac_gecmisi, g.referans_tarihi);
      const ek = [];
      if (g.ameliyatlar.length) ek.push('<h3>Ameliyatlar</h3><ul class="list">' + g.ameliyatlar.map((o) => `<li><span>${e(o.ad || o.tur || 'Ameliyat')} <span class="muted small">${tarih(o.tarih)}</span></span></li>`).join('') + '</ul>');
      if (g.raporlar.length) ek.push('<h3>Radyoloji / görüntüleme ve diğer raporlar</h3><ul class="list">' + g.raporlar.map((o) => `<li><span><strong>${e(o.tur)}</strong> <span class="muted small">${tarih(o.tarih)}</span><br><span class="small">${e(o.ozet)}</span></span></li>`).join('') + '</ul>');
      k('h-g-ek').innerHTML = ek.join('') || '<p class="muted">Ameliyat veya rapor kaydı yok.</p>';
      k('h-g-tedavi').innerHTML = tedaviAnalizi(g);
      g.tedavi_analizi.forEach((an, i) => olcumGrafigi('h-olcum-' + i, an, an.donemler, g.referans_tarihi));
      k('h-g-eksik').innerHTML = g.eksik_veriler.length ? '<h3>Eksik / değerlendirilemeyen veriler</h3><ul class="list">' + g.eksik_veriler.map((m) => `<li><span>${e(m)}</span></li>`).join('') + '</ul>' : '';
    }
    k('h-aile-tedavi').innerHTML = aileBolumu(a);
    k('h-kd').innerHTML = kararDestekBolumu(kd);
    tabloEtiketle(document);
    // Bölüm bağlantıları kapalı bölümü de açar; <details> animasyonlu açılır
    document.querySelectorAll('.alt-nav a').forEach((l) => {
      if (l.dataset.bagli) return; l.dataset.bagli = '1';
      l.addEventListener('click', () => { const d = document.querySelector(l.getAttribute('href')); if (d && d.tagName === 'DETAILS') d.open = true; });
    });
  }

  /* ---------- Birey: sakin, sade dil ---------- */
  const SADE = {
    'Sistolik kan basıncı': 'Tansiyon (büyük tansiyon)', 'HbA1c': 'Şeker ortalaması (HbA1c)', 'LDL kolesterol': '“Kötü” kolesterol (LDL)', 'TSH': 'Tiroit hormonu (TSH)'
  };
  async function bireyCiz(profilId) {
    const Api = root.SaglikIziApi;
    const k = (id) => document.getElementById(id);
    const g = await Api.gecmisGetir(profilId).catch(() => null);
    if (!g) { k('b-g-ozet').innerHTML = '<p class="muted">Sağlık geçmişi şu an gösterilemiyor.</p>'; return; }
    const aktif = g.tanilar.filter((t) => t.kayit_durumu === 'active');
    k('b-g-ozet').innerHTML = `<p>Bu sayfa, kayıtlı sağlık geçmişinizi sade bir dille gösterir. Tanı koymaz ve tedavi önermez; sorularınız için hekiminizle konuşabilirsiniz.</p>
      <div class="pill-sirasi">${aktif.map((t) => `<span class="pill-chip">${e(t.ad)}<small>${tarih(t.ilk_kayit_tarihi)} tarihinden beri kayıtlı · ${t.seyir_sinifi === 'kronik' ? 'uzun süreli' : t.seyir_sinifi === 'akut' ? 'kısa süreli' : 'süre belirtilmemiş'}</small></span>`).join('') || '<span class="muted">Güncel kayıtlı hastalık yok.</span>'}</div>`;
    zamanCizelgesi({ zaman_cizelgesi: g.zaman_cizelgesi.filter((o) => o.tur !== 'olcum') }, 'b-g-zaman', 'hepsi', true);
    k('b-g-ilac').innerHTML = gantt(g.ilac_gecmisi, g.referans_tarihi);
    k('b-g-tedavi').innerHTML = g.tedavi_analizi.filter((a) => a.izlem_testi).map((a, i) => {
      const adim = (SADE[a.izlem_testi.ad] || a.izlem_testi.ad);
      return `<article class="card yumusak"><h3>${e(a.ad)}</h3><p class="small muted">İzlenen değer: ${e(adim)}</p>
        <div class="grafik-kutu" ${a.olcumler.length > 1 ? '' : 'hidden'}><canvas id="b-olcum-${i}" role="img"></canvas></div>
        <ul class="list">${a.donemler.map((d) => `<li><span>${e(d.ilac)}${d.doz ? ' ' + e(d.doz) : ''} <span class="muted small">${tarih(d.baslangic)} – ${d.bitis ? tarih(d.bitis) : 'devam ediyor'}</span></span>${rozet(d.sonuc, true)}</li>`).join('')}</ul></article>`;
    }).join('') || '<p class="muted">İzlenebilir test sonucu olan bir tedavi dönemi yok.</p>';
    g.tedavi_analizi.filter((a) => a.izlem_testi).forEach((a, i) => olcumGrafigi('b-olcum-' + i, a, a.donemler, g.referans_tarihi));
    denetimCiz(profilId);
    k('b-g-not').textContent = 'Gördüğünüz değişimler gözlemdir; bir ilacın tek başına sebep olduğu anlamına gelmez. Değerlendirme için hekiminize danışın. Veriler sentetiktir ve klinik doğrulama değildir.';
  }

  /* ---------- Birey: "Kim baktı / onay geçmişi" (sakin dil; hekim adı ve sicil gösterilmez) ---------- */
  const ISLEM_METNI = {
    gecmis: 'Bir hekim sağlık geçmişinizi görüntüledi.', analiz: 'Bir hekim sağlık analizinizi görüntüledi.',
    karar_destek: 'Bir hekim sizin için hazırlanan özeti görüntüledi.', aile_gecmisi: 'Bir hekim aile geçmişi özetini görüntüledi.',
    aile_analizi: 'Bir hekim aile analizi sonucunuzu görüntüledi.',
    fhir_hasta: 'Bir hekim kimlik/özet bilgilerinizi görüntüledi.', fhir_condition: 'Bir hekim tanı kayıtlarınızı görüntüledi.',
    fhir_ilac: 'Bir hekim ilaç kayıtlarınızı görüntüledi.', fhir_alerji: 'Bir hekim alerji kayıtlarınızı görüntüledi.',
    fhir_gozlem: 'Bir hekim tahlil sonuçlarınızı görüntüledi.', soyagaci: 'Bir hekim soy ağacı bilginizi görüntüledi.',
    fhir_risk: 'Bir hekim risk değerlendirmenizi görüntüledi.',
    acil_erisim_baslat: 'Bir hekim acil durum gerekçesiyle kayıtlarınıza süreli erişim açtı.',
    acil_erisim_bitir: 'Hekim açtığı acil erişimi kapattı.'
  };
  const ENGEL_METNI = 'Engellediğiniz bir hekim kayıtlarınıza erişmeyi denedi; erişim reddedildi.';
  const RET_METNI = 'Bir hekim kayıtlarınıza erişmeyi denedi; erişim reddedildi.';
  const HATA_METNI = 'Bir hekim kaydınızı açmak istedi; sistem hatası nedeniyle açılamadı.';
  /** Yalnızca gerçekten açılan kayıt "görüntüledi" diye anlatılır; ret ve hata ayrı yazılır. */
  function islemMetni(i) {
    const islem = String(i.islem);
    if (islem.indexOf('engellendi_') === 0) return ENGEL_METNI;
    if (i.sonuc === 'ret' || islem.indexOf('reddedildi_') === 0) return RET_METNI;
    if (i.sonuc === 'hata') return HATA_METNI;
    return (ISLEM_METNI[islem] || 'Bir hekim kaydınıza baktı.') +
      (i.neden === 'acil_erisim' && islem.indexOf('acil_erisim') !== 0 ? ' (acil durum gerekçesiyle)' : '');
  }
  const ONAY_METNI = {
    aile_analizi: ['Aile analizine katılımı açtınız.', 'Aile analizine katılımı kapattınız.'],
    aile_tedavi: ['Tedavi geçmişinin yakınlarınızın hekimine kimliksiz gösterilmesine izin verdiniz.', 'Tedavi geçmişi paylaşımını kapattınız.']
  };
  // Tarihsiz satır kişinin yaptığı bir değişiklik değil, kaydın başlangıç durumudur
  const ILK_DURUM_METNI = {
    aile_analizi: ['Başlangıç durumu: aile analizine katılım açık.', 'Başlangıç durumu: aile analizine katılım kapalı.'],
    aile_tedavi: ['Başlangıç durumu: tedavi geçmişi paylaşımı açık.', 'Başlangıç durumu: tedavi geçmişi paylaşımı kapalı.']
  };
  const gun = (z) => { if (!z) return 'Tarih kayıtlı değil'; const d = new Date(z); return isNaN(d) ? '' : d.toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' }); };
  async function denetimCiz(profilId) {
    const kutu = document.getElementById('b-denetim');
    if (!kutu) return;
    const d = await root.SaglikIziApi.denetimGetir(profilId).catch(() => null);
    if (!d) { kutu.innerHTML = '<p class="muted">Erişim kayıtları şu an gösterilemiyor.</p>'; return; }
    const SINIR = 15;
    const liste = (satirlar) => satirlar.length
      ? `<ul class="list">${satirlar.slice(0, SINIR).map((s) => `<li><span>${e(s.metin)}</span><span class="muted small">${e(gun(s.zaman))}</span></li>`).join('')}</ul>`
        + (satirlar.length > SINIR ? `<p class="muted small">En yeni ${SINIR} kayıt gösteriliyor.</p>` : '')
      : '<p class="muted">Henüz kayıt yok.</p>';
    kutu.innerHTML = `<h3>Sağlık verinize bakılması</h3>${liste(d.hekim_islemleri.map((i) => ({ metin: islemMetni(i), zaman: i.zaman })))}
      <h3>Verdiğiniz izinlerdeki değişiklikler</h3>${liste(d.onay_degisiklikleri.map((o) => ({ metin: ((o.zaman ? ONAY_METNI : ILK_DURUM_METNI)[o.onay_turu] || ['İzni açtınız.', 'İzni kapattınız.']).at(o.onay ? 0 : 1), zaman: o.zaman })))}`;
  }

  root.SaglikIziGecmisUi = { hekimCiz, bireyCiz, denetimCiz };
})(window);
