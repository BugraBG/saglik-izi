/* Sağlık İzi – Hesabım ve ayarlar (ayarlar.html) */
(function () {
  'use strict';

  const D = window.SaglikIziData;
  const Oturum = window.SaglikIziApp.Oturum;
  const oturum = Oturum.bilgi();
  if (!oturum) return; // app.js giriş sayfasına yönlendirir

  const hekim = oturum.rol === 'hekim';
  const kimlik = hekim ? 'DR-1001' : oturum.profilId;
  const $ = (id) => document.getElementById(id);
  const ANAHTAR = 'si_hesap';

  const TERCIHLER = hekim
    ? [['onayBildirimi', 'Hasta onay verdiğinde haber ver'], ['kritikSonuc', 'Kritik laboratuvar sonucu uyarısı'], ['eposta', 'E-posta ile günlük özet']]
    : [['tarama', 'Tarama ve kontrol hatırlatmaları'], ['ilac', 'İlaç uyarıları'], ['erisim', 'Doktor erişim talebi bildirimi'], ['sms', 'SMS ile de bildir']];

  function oku() {
    try { return (JSON.parse(localStorage.getItem(ANAHTAR)) || {})[kimlik] || {}; } catch (e) { return {}; }
  }
  function kaydet(ek) {
    try {
      const tum = JSON.parse(localStorage.getItem(ANAHTAR)) || {};
      tum[kimlik] = Object.assign(tum[kimlik] || {}, ek);
      localStorage.setItem(ANAHTAR, JSON.stringify(tum));
      return true;
    } catch (e) { return false; }
  }

  let zaman = null;
  function bildir(mesaj) {
    clearTimeout(zaman);
    $('bildirim').innerHTML = '<div class="toast"></div>';
    $('bildirim').firstChild.textContent = mesaj;
    zaman = setTimeout(() => { $('bildirim').innerHTML = ''; }, 5000);
  }

  function satir(baslik, deger) {
    const dt = document.createElement('dt');
    const dd = document.createElement('dd');
    dt.textContent = baslik;
    dd.textContent = deger;
    $('kimlik').append(dt, dd);
  }

  function kimlikCiz() {
    $('kimlik').textContent = '';
    if (hekim) {
      satir('Ad soyad', oturum.doktor);
      satir('Sicil numarası', kimlik);
      satir('Birim', 'Dahiliye Polikliniği (demo)');
      $('kimlik-not').textContent = 'Kurum kayıtlarından gelir; buradan değiştirilemez.';
      $('guvenlik').textContent = 'Parolanız kurum sistemi tarafından yönetilir. Çıkış yaptığınızda açık hasta erişimi kapanır.';
      return;
    }
    const p = D.profilGetir(kimlik);
    satir('Ad soyad', p.ad);
    satir('T.C. kimlik no', `*********${oturum.tcSon || '**'}`);
    satir('Yaş', String(p.yas));
    satir('Cinsiyet', p.cinsiyet);
    satir('Kayıt numarası', p.id);
    $('kimlik-not').textContent = 'Simüle e-Devlet ve e-Nabız kayıtlarından gelir; buradan değiştirilemez.';
    $('guvenlik').textContent = 'e-Devlet (simülasyon) ile giriş yapıyorsunuz; Sağlık İzi parola saklamaz.';
  }

  /* ---------- İletişim ve beden formları ---------- */
  const telefonGecerli = (v) => !v || /^0?5\d{9}$/.test(v.replace(/[\s()-]/g, ''));

  function formDoldur(form, veri) {
    [...form.elements].filter((el) => el.name).forEach((el) => { el.value = veri[el.name] || ''; });
  }
  const formVerisi = (form) => Object.fromEntries(
    [...form.elements].filter((el) => el.name).map((el) => [el.name, el.value.trim()]));

  const sayiYap = (v) => Number(String(v || '').replace(',', '.'));
  function vkiCiz() {
    const v = oku();
    const boy = sayiYap(v.boy) / 100;
    const kilo = sayiYap(v.kilo);
    $('vki').textContent = boy && kilo ? `Beden kitle indeksi: ${(kilo / (boy * boy)).toFixed(1).replace('.', ',')}` : '';
  }

  $('iletisim-formu').addEventListener('submit', (e) => {
    e.preventDefault();
    const v = formVerisi(e.target);
    const posta = e.target.elements.eposta;
    const hata = !telefonGecerli(v.telefon) || !telefonGecerli(v.acilTel) ? 'Telefon 05xx xxx xx xx biçiminde olmalı.'
      : v.eposta && !posta.validity.valid ? 'Geçerli bir e-posta adresi girin.' : '';
    $('form-hata').textContent = hata;
    if (!hata) bildir(kaydet(v) ? 'İletişim bilgileri kaydedildi.' : 'Tarayıcı kaydetmeye izin vermiyor.');
  });

  $('beden-formu').addEventListener('submit', (e) => {
    e.preventDefault();
    const v = formVerisi(e.target);
    const aralik = (deger, alt, ust) => !deger || (sayiYap(deger) >= alt && sayiYap(deger) <= ust);
    const hata = !aralik(v.boy, 50, 250) ? 'Boyu santimetre olarak girin (50–250).'
      : !aralik(v.kilo, 2, 300) ? 'Kiloyu 2–300 arasında girin.' : '';
    $('beden-hata').textContent = hata;
    if (hata) return;
    kaydet(v);
    vkiCiz();
    bildir('Beden bilgileri kaydedildi.');
  });

  /* ---------- Tercihler ---------- */
  const kayit = oku();
  TERCIHLER.forEach(([ad, metin]) => {
    const etiket = document.createElement('label');
    etiket.className = 'join pref';
    etiket.innerHTML = '<input type="checkbox" role="switch" class="switch"> <span></span>';
    const kutu = etiket.querySelector('input');
    kutu.checked = kayit[ad] !== undefined ? kayit[ad] : ad !== 'sms' && ad !== 'eposta';
    etiket.querySelector('span').textContent = metin;
    kutu.addEventListener('change', () => { kaydet({ [ad]: kutu.checked }); bildir('Tercih kaydedildi.'); });
    $('bildirim-tercihleri').appendChild(etiket);
  });

  $('buyuk-yazi').checked = Boolean(kayit.buyukYazi);
  $('buyuk-yazi').addEventListener('change', (e) => {
    kaydet({ buyukYazi: e.target.checked });
    document.documentElement.classList.toggle('big-text', e.target.checked);
  });

  /* ---------- Gizlilik (yalnızca kişi) ---------- */
  function onaylariCiz() {
    $('aile-katil').checked = D.aileKatilimi(kimlik);
    if (window.SaglikIziApi.canli) {
      // [Backend bağlantısı] e-Nabız modeli: son bakan doktor; engelleme panelden yapılır
      window.SaglikIziApi.erisimOzeti(kimlik).then(({ kayitlar, engeller }) => {
        const son = kayitlar[0];
        const tarih = son && new Date(son.zaman).toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' });
        $('hekim-erisim').textContent = (son ? `Kayıtlarınıza en son ${son.doktor} baktı (${tarih}). `
          : 'Kayıtlarınıza henüz bakan doktor yok. ')
          + (engeller.length ? `${engeller.length} doktoru engellediniz. ` : '')
          + 'Doktorları panelinizdeki "Kayıtlarınıza bakan doktorlar" bölümünden engelleyebilirsiniz.';
      }).catch((hata) => { $('hekim-erisim').textContent = 'Erişim bilgisi alınamadı: ' + hata.message; });
      return;
    }
    const erisim = D.erisimDurumu(kimlik);
    const alan = $('hekim-erisim');
    alan.textContent = !erisim || erisim.durum === 'reddedildi' ? 'Kayıtlarınıza erişen doktor yok.'
      : erisim.durum === 'bekliyor' ? `${erisim.doktor} erişim onayı bekliyor. Yanıtı panelinizden verin.`
      : `${erisim.doktor} kayıtlarınızı görebiliyor. `;
    if (erisim && erisim.durum === 'onaylandi') {
      const dugme = document.createElement('button');
      dugme.type = 'button';
      dugme.className = 'btn btn-ghost';
      dugme.textContent = 'Erişimi kaldır';
      dugme.addEventListener('click', () => { D.erisimKaldir(kimlik); onaylariCiz(); bildir('Doktorun erişimi kaldırıldı.'); });
      alan.appendChild(dugme);
    }
  }

  function indir() {
    // Yalnızca kişinin kendi verisi; akraba bilgisi dosyaya girmez
    const p = D.profilGetir(kimlik);
    delete p.aile;
    delete p.skor.G;
    const veri = { not: 'Sentetik demo verisi', hesap: oku(), saglik: p, aileAnalizineKatilim: D.aileKatilimi(kimlik) };
    const url = URL.createObjectURL(new Blob([JSON.stringify(veri, null, 2)], { type: 'application/json' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: `saglik-izi-${kimlik}.json` });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    bildir('Veri dosyanız indirildi.');
  }

  /* ---------- Başlat ---------- */
  function baslat() {
    document.querySelectorAll('[data-rol]').forEach((el) => { el.hidden = hekim && el.dataset.rol === 'birey'; });
    $('geri').href = hekim ? 'hekim.html' : 'dashboard.html';
    $('cikis-btn').addEventListener('click', Oturum.kapat);
    kimlikCiz();
    formDoldur($('iletisim-formu'), oku());
    if (hekim) return;

    formDoldur($('beden-formu'), oku());
    vkiCiz();
    onaylariCiz();
    window.addEventListener('storage', onaylariCiz);
    $('aile-katil').addEventListener('change', (e) => {
      D.aileKatilimiAyarla(kimlik, e.target.checked);
      // [Backend bağlantısı] onayı sunucuya da kaydet
      const kutu = e.target;
      window.SaglikIziApi.aileOnayiKaydet(kimlik, kutu.checked).catch((hata) => {
        // Sunucuya yazılamadıysa ekran da eski haline döner (ekran ile sunucu farklı kalmasın)
        D.aileKatilimiAyarla(kimlik, !kutu.checked);
        kutu.checked = !kutu.checked;
        bildir('Onay sunucuya kaydedilemedi, değişiklik geri alındı: ' + hata.message);
      });
      bildir(`Aile analizi ${e.target.checked ? 'açıldı' : 'kapatıldı'}.`);
    });
    $('indir').addEventListener('click', indir);
    const dialog = $('sil-dialog');
    $('sil-btn').addEventListener('click', () => { dialog.returnValue = ''; dialog.showModal(); });
    dialog.addEventListener('close', () => {
      if (dialog.returnValue !== 'sil') return;
      D.tumVerileriSil();
      location.replace('index.html?silindi=1');
    });
  }

  if (window.SaglikIziApi.canli && !hekim) {
    window.SaglikIziApi.hastaYukle(kimlik).then(baslat, (e) => bildir('Sunucudan veri alınamadı: ' + e.message));
  } else {
    baslat();
  }
})();
