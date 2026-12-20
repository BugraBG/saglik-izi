# Sağlık İzi --- Kurulum ve Çalıştırma Rehberi

Bu belge, Sağlık İzi projesini başka bir Windows bilgisayarında
incelemek ve yerel ortamda çalıştırmak için hazırlanmıştır.

> **Proje hakkında:** Sağlık İzi, akademik amaçlı bir simülasyon
> prototipidir. Gerçek e-Devlet/e-Nabız bağlantısı, gerçek hasta verisi
> veya klinik karar/tedavi hizmeti sunmaz. Projede sentetik veriler
> kullanılır.

## 1. Gerekli programlar

Önce aşağıdaki araçları kurun:

1.  **Python:** Projenin `README.md` dosyasında belirtilen sürümü kurun.
    Sürüm belirtilmemişse proje sahibine danışın; Python 3.13 uyumluluğu
    ayrıca doğrulanmış değildir.
2.  **PostgreSQL:** Yerel veritabanı sunucusunu kurun. Kurulum sırasında
    belirlediğiniz veritabanı kullanıcı adı ve parolasını not edin.
3.  **Visual Studio Code (önerilir):** Proje dosyalarını incelemek ve
    düzenlemek için.
4.  **Node.js (gerektiğinde):** Yalnızca frontend testleri veya projede
    Node.js gerektiren araçlar kullanılacaksa gerekir. Normal arayüzü
    açmak için her durumda zorunlu değildir.
5.  **Git (isteğe bağlı):** ZIP üzerinden inceleme ve çalıştırma için
    zorunlu değildir.

## 2. Projeyi bilgisayara çıkarma

1.  WhatsApp üzerinden gelen ZIP dosyasını bilgisayarınıza indirin.
2.  ZIP dosyasına sağ tıklayıp **Tümünü ayıkla** seçeneğini kullanın.
3.  Projeyi örneğin `C:\Projeler\saglik-izi` klasörüne çıkarın.
4.  Çalışma sırasında ZIP dosyasının içinden doğrudan çalıştırmayın;
    önce klasöre çıkarın.

## 3. Gizli ayarlar ve `.env` dosyası

Güvenlik nedeniyle proje ZIP'inde `.env` dosyası bulunmayabilir. Bu
dosya veritabanı bağlantısı gibi bilgisayara özel ayarlar içerebilir.

1.  Proje kökünde veya `backend` klasöründe `.env.example`,
    `.env.template` ya da kurulum açıklaması olup olmadığını kontrol
    edin.
2.  Böyle bir örnek dosya varsa, proje belgelerindeki talimata göre
    `.env` adıyla yerel kopyasını oluşturun.
3.  PostgreSQL bağlantı ayarlarını kendi bilgisayarınızdaki veritabanı
    kullanıcı adı, parola, adres ve veritabanı adına göre düzenleyin.
4.  Gerekli ortam değişkenlerinin adlarını tahmin etmeyin. Örnek dosya
    yoksa proje sahibinden kendi ortamınıza uygun `.env` şablonunu
    isteyin.
5.  `.env` dosyasını WhatsApp, e-posta veya herkese açık depolar
    üzerinden paylaşmayın.

Projenin geliştirme ortamında kullanılan veritabanı adı `saglik_izi_dev`
olarak geçmektedir. Bu, arkadaşınızın bilgisayarında veritabanının
otomatik oluşacağı anlamına gelmez. Veritabanını yerel PostgreSQL
üzerinde, proje belgelerindeki şemaya göre oluşturun.

## 4. Python ortamını hazırlama

Windows'ta Komut İstemi veya PowerShell açın ve proje klasörüne geçin:

``` powershell
cd C:\Projeler\saglik-izi
```

Sanal ortam oluşturun ve etkinleştirin:

``` powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

PowerShell etkinleştirme komutunu engellerse, yalnızca mevcut terminal
oturumu için aşağıdaki komutu kullanabilirsiniz:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Ardından bağımlılıkları kurun. Projede kilitlenmiş bağımlılık dosyası
varsa onu tercih edin:

``` powershell
py -m pip install --upgrade pip
pip install -r requirements-kilit.txt
```

`requirements-kilit.txt` dosyası bulunmuyorsa veya kurulum hatası
veriyorsa rastgele paket/sürüm yüklemeyin; proje sahibine danışın ve
`README.md` içindeki kurulum talimatlarını izleyin.

## 5. Veritabanını hazırlama

1.  PostgreSQL servisinin çalıştığını doğrulayın.
2.  Proje belgelerinde belirtilen adla yerel bir veritabanı oluşturun
    (geliştirme ortamında kullanılan ad: `saglik_izi_dev`).
3.  `.env` dosyasındaki veritabanı bağlantısını bu yerel veritabanına
    göre ayarlayın.
4.  Projenin README/kurulum belgelerinde belirtilen başlangıç veya
    sentetik veri oluşturma adımını izleyin.

**Önemli:** Başka bir kişinin bilgisayarındaki veritabanına bağlanmaya
çalışmayın. Size gönderilen ZIP, PostgreSQL veritabanının kendisini
içermez. Veritabanı yedeği ayrıca ve açıkça paylaşılmadıkça veritabanı
verilerinin ZIP içinde olduğunu varsaymayın. Gerçek kişisel/sağlık
verisi kullanmayın.

## 6. Backend'i başlatma

Projenin backend klasöründeki `README.md` veya kök `README.md` dosyasını
kontrol edin. Mevcut proje düzeninde backend uygulaması Uvicorn/FastAPI
ile çalıştırılmaktadır.

Backend klasörüne geçtikten sonra, proje talimatlarıyla aynıysa şu komut
kullanılır:

``` powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Komut bulunamazsa sanal ortamın etkin olduğundan ve bağımlılıkların
kurulduğundan emin olun. Uygulama farklı bir çalışma dizini veya komut
gerektiriyorsa proje README'sindeki komutu esas alın.

Backend başladıktan sonra tarayıcıda şu adresi kontrol edin:

-   `http://127.0.0.1:8000/`

API dokümantasyonunun açık olması proje yapılandırmasına bağlıdır;
görünmüyorsa bu tek başına kurulumun başarısız olduğu anlamına gelmez.

## 7. Frontend'i başlatma

Frontend dosyaları statik HTML/CSS/JavaScript olarak sunuluyorsa, ikinci
bir PowerShell penceresi açın. Frontend klasörüne geçin ve proje
sahibinin belirttiği komutla statik sunucuyu başlatın.

Mevcut geliştirme düzeninde kullanılan örnek komut:

``` powershell
python -m http.server 8765
```

Komutu frontend dosyalarının bulunduğu klasörde çalıştırın. Sonra
tarayıcıda şu adresi açın:

-   `http://127.0.0.1:8765/`

Eğer ana sayfa açılmazsa yanlış klasörde sunucu başlatılmış olabilir.
`index.html` dosyasının bulunduğu klasörde olduğunuzu kontrol edin.

> Backend ve frontend ayrı sunuculardır. Arayüzün verileri
> yükleyebilmesi için gerekli iki sunucunun da çalışıyor olması gerekir.

## 8. Çalıştırma kontrol listesi

-   [ ] Proje ZIP'ten çıkarıldı.
-   [ ] Python sanal ortamı oluşturuldu ve etkinleştirildi.
-   [ ] `requirements-kilit.txt` bağımlılıkları kuruldu.
-   [ ] PostgreSQL servisi çalışıyor.
-   [ ] Yerel veritabanı ve `.env` ayarları hazırlandı.
-   [ ] Backend `127.0.0.1:8000` adresinde başladı.
-   [ ] Frontend `127.0.0.1:8765` adresinde başladı.
-   [ ] Tarayıcıda arayüz açıldı.
-   [ ] Birey ve hekim ekranları sentetik/demo hesaplarıyla kontrol
    edildi.

Demo kullanıcıları veya giriş bilgileri gerekiyorsa bunları proje
sahibinden güvenli biçimde isteyin. Gerçek kimlik bilgileri kullanmayın.

## 9. Sorun giderme

**`uvicorn` komutu bulunamadı** - Sanal ortamın etkin olduğunu kontrol
edin. - Bağımlılık kurulumunun tamamlandığından emin olun.

**Veritabanına bağlanılamıyor** - PostgreSQL servisinin çalıştığını
kontrol edin. - `.env` içindeki bağlantı bilgilerinin yerel PostgreSQL
ayarlarıyla eşleştiğini doğrulayın. - Veritabanının oluşturulmuş
olduğunu kontrol edin.

**Arayüz açılıyor ama veriler gelmiyor** - Backend sunucusunun da
çalıştığını kontrol edin. - Tarayıcı geliştirici konsolundaki ve backend
terminalindeki hata mesajlarını not edin. - Frontend API adresinin yerel
backend adresini gösterdiğini proje ayarlarından doğrulayın.

**`8765` veya `8000` portu kullanımda** - İlgili portu kullanan başka
bir uygulama olabilir. Önce mevcut uygulamayı kapatın veya proje
sahibine danışarak port ayarını birlikte değiştirin.

**Eksik paket veya sürüm hatası** - Hata mesajını ve Python sürümünü
proje sahibine gönderin. - Rastgele paket sürümleri değiştirmeyin.

## 10. Değişiklik yaparken

-   İlk olarak kendi bilgisayarınızdaki kopyada çalışın.
-   Değişiklik yapmadan önce ayrı bir yedek alın.
-   Hangi dosyaları değiştirdiğinizi ve nedenini not edin.
-   Değişiklikleri proje sahibine göndermeden önce çalıştırıp kontrol
    edin.
-   `.env`, parola, erişim anahtarı veya kişisel veri içeren dosyaları
    paylaşmayın.
-   Ana proje klasörünün üzerine kontrolsüz şekilde dosya kopyalamayın;
    değişiklikleri birlikte inceleyip birleştirin.

------------------------------------------------------------------------

## Kurulum tamamlanmazsa

Proje klasöründeki `README.md` ve `backend/README.md` dosyaları bu
belgeden daha güncel veya ayrıntılı komutlar içeriyorsa onları esas
alın. Hata durumunda terminaldeki tam hata mesajını, Python sürümünü ve
hangi adımda kaldığınızı proje sahibine iletin.

**Not:** Bu rehber genel yerel kurulum akışını açıklar. Bilgisayara özel
`.env` değerleri, demo giriş bilgileri ve varsa ek veri hazırlama
komutları proje sahibi tarafından ayrıca sağlanmalıdır.
