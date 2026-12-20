/* Sağlık İzi – yalnızca görsel efektler (veri/mantık içermez).
   - Sağlık İzi Skoru: sayı sayaç gibi artar, halka dolar (app.js'in yazdığı değer okunur, değiştirilmez).
   - Üst çubuk kaydırınca gölge alır.
   prefers-reduced-motion açıksa animasyon yapılmaz. */
(function () {
  'use strict';
  const azHareket = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const CEVRE = 327; // 2πr, r=52

  function halka(el) {
    const kutu = el.closest('.score-ring');
    return kutu ? kutu.querySelector('.ring-fg') : null;
  }
  function halkaDoldur(el, deger) {
    const fg = halka(el);
    if (fg) fg.style.strokeDashoffset = String(CEVRE * (1 - Math.max(0, Math.min(100, deger)) / 100));
  }

  function sayacKur(id) {
    const el = document.getElementById(id);
    if (!el) return;
    let iptal = 0, gozlem = null;
    // Kendi yazdığımız değişiklikler gözlemciyi tetiklemesin (kayıtlar hemen boşaltılır)
    const yaz = (v) => { el.textContent = v; if (gozlem) gozlem.takeRecords(); };

    function degisti() {
      const hedef = parseFloat(el.textContent);
      if (!isFinite(hedef)) return;
      const metin = el.textContent;
      if (azHareket) { halkaDoldur(el, hedef); return; }
      cancelAnimationFrame(iptal);
      yaz('0');
      halkaDoldur(el, 0);
      const t0 = performance.now(), sure = 1400;
      requestAnimationFrame(() => halkaDoldur(el, hedef));
      (function adim(t) {
        const o = Math.min(1, (t - t0) / sure);
        const e = 1 - Math.pow(1 - o, 4);
        yaz(o >= 1 ? metin : String(Math.round(hedef * e)));
        if (o < 1) iptal = requestAnimationFrame(adim);
      })(t0);
    }
    gozlem = new MutationObserver(degisti);
    gozlem.observe(el, { childList: true, characterData: true, subtree: true });
    degisti();
  }

  // Başlık ikonları: başlık metnine göre (ikon sınıfı yoksa çubuk kalır)
  const IKONLAR = [
    [/vücut|görünüm|sistem|beden/i, 'body'], [/kontrol|tarama|randevu|takvim/i, 'cal'], [/ilaç|tedavi|hap|reçete/i, 'pill'],
    [/not|uyarı|güvenlik|erişim|gizlilik|güvenli/i, 'shield'], [/aile|soygeçmiş|akraba/i, 'users'],
    [/tanı|hastalık|kayıtlı/i, 'clip'], [/test|laboratuvar|sonuç/i, 'flask'], [/yapay|karar|etkileyen|risk|dikkat|iyi bakmak/i, 'brain'],
    [/durum|skor|özet/i, 'pulse']
  ];
  function ikonlariYaz() {
    document.querySelectorAll('.dash-main .card > h2').forEach((h) => {
      if (/(^| )ico-/.test(h.className)) return;
      const e = IKONLAR.find(([re]) => re.test(h.textContent));
      h.classList.add('ico-' + (e ? e[1] : 'heart'));
    });
  }

  // Kartlarda imleç ışığı
  document.addEventListener('pointermove', (ev) => {
    const kart = ev.target.closest && ev.target.closest('.dash-main .card');
    if (!kart) return;
    const r = kart.getBoundingClientRect();
    kart.style.setProperty('--mx', (ev.clientX - r.left) + 'px');
    kart.style.setProperty('--my', (ev.clientY - r.top) + 'px');
  }, { passive: true });

  document.addEventListener('DOMContentLoaded', () => {
    ikonlariYaz();
    // Sonradan eklenen kartlar (ör. erişim kartı) için de çalışsın
    const ana = document.querySelector('.dash-main');
    if (ana) new MutationObserver(() => { ikonlariYaz(); }).observe(ana, { childList: true, subtree: true });
    sayacKur('skor');
    sayacKur('hasta-skor');
    const bar = document.querySelector('.topbar');
    if (bar) {
      const g = () => bar.classList.toggle('scrolled', window.scrollY > 6);
      window.addEventListener('scroll', g, { passive: true });
      g();
    }
  });
})();
