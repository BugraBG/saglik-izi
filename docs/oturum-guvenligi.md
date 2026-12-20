# Oturum güvenliği (hekim girişi ve belirteçler)

> Gerçek e-Devlet veya gerçek hekim kimlik doğrulaması **yoktur**. Aşağıdakiler demo prototip için hafifletmelerdir.

## Uygulananlar (backend/app/kimlik.py, parola.py)
- **Parola kaynak kodda düz metin değildir.** Hekim hesabı ortam değişkenlerinden okunur:
  `SAGLIK_IZI_HEKIM_SICIL` (varsayılan DR-1001), `SAGLIK_IZI_HEKIM_AD`, `SAGLIK_IZI_HEKIM_PAROLA_OZETI` (önerilen; PBKDF2-HMAC-SHA256, 240.000 yineleme, rastgele tuz) ya da yalnızca yerel geliştirme için `SAGLIK_IZI_HEKIM_PAROLA` (bellekte hemen özetlenir).
  Özet üretmek: `python -m app.parola` (parola getpass ile sorulur, ekrana yazılmaz).
- **Demo akışı korunur:** hiçbiri tanımlı değilse, giriş ekranında zaten gösterilen demo parolasının *özeti* kullanılır (düz metin kodda yok).
- **Üretim kipi:** `SAGLIK_IZI_ORTAM=uretim` iken özet/parola tanımlı değilse hekim girişi **kapalı** kalır; demo parolası geçmez.
- **Başarısız giriş sınırı:** aynı sicil için 5, aynı istemci adresi için 20 hatada 5 dakika kilit (HTTP 429 + `Retry-After`); kilitliyken doğru parola da reddedilir; başarılı giriş sicil sayacını sıfırlar. Kayıtlı olmayan T.C. denemeleri (`/mock/edevlet/authorize` numara taraması) istemci başına aynı şekilde sınırlıdır.
- **Sicil sızdırmama:** bilinmeyen sicil ve yanlış parola aynı yanıtı ve benzer işlem süresini verir (sahte özetle doğrulama; sabit zamanlı karşılaştırma).
- **Günlük:** parola hiçbir zaman, sicil ise yalnızca kısa SHA-256 öneki olarak yazılır.

## Sınırlar (bilerek yapılmadı / prototip)
- Sayaçlar ve belirteçler **bellektedir**: sunucu yeniden başlayınca silinir, çok işçili çalışmada paylaşılmaz.
- `X-Forwarded-For` işlenmez; ters vekil arkasında tüm istekler tek adres görünür.
- Çok faktörlü doğrulama, parola yenileme/iptal, oturum iptal listesi yoktur. `/docs` ve `/openapi.json` açıktır.

## Üretimde gerekli olanlar
1. **TLS** (1.2+, HSTS) ve güvenli çerez/başlıklar (CSP, X-Content-Type-Options).
2. **Merkezi oturum yönetimi:** paylaşımlı depo (Redis/DB) ya da kısa ömürlü imzalı belirteç + yenileme; iptal, cihaz/oturum listesi, zaman aşımı.
3. **Güvenli kimlik doğrulama:** gerçek e-Devlet (OAuth/OIDC) ve hekim için kurumsal SSO + MFA; parola saklanacaksa Argon2id/scrypt.
4. **Rate limiting:** ağ geçidi/WAF'ta dağıtık, IP + hesap + cihaz bazlı, bot/anomali tespiti.
5. **Erişim kontrolü:** rol/kurum/tedavi ilişkisi, acil erişim gerekçesi, en az ayrıcalık, hizmet hesapları için ayrı anahtarlar.
6. Gizli bilgi yönetimi (vault), bağımlılık taraması, penetrasyon testi, değiştirilemez denetim günlüğü.
