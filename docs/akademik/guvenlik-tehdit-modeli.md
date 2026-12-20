# Güvenlik tehdit modeli (STRIDE, prototip)

Varlıklar: sentetik sağlık kayıtları, aile onayları, hekim oturumları, denetim kayıtları, model dosyaları. Güven sınırları: tarayıcı ↔ API (HTTP), API ↔ PostgreSQL, hekim ↔ hasta verisi, birey ↔ akraba verisi.

| Tehdit | Örnek | Mevcut önlem | Kalan risk |
|---|---|---|---|
| **S** Kimlik sahteciliği | Başkasının T.C. no'su ile giriş; hekim parolası tahmini | Simüle e-Devlet (gerçek doğrulama yok); hekim parolası özetli, 5/20 başarısız deneme kilidi, sicil sızdırmama | T.C. no bilen herkes girer (simülasyon); MFA yok; kilit bellek içi |
| **T** Veri kurcalama | Onay/erişim kayıtlarının değiştirilmesi, URL parametresiyle onay atlatma | Onay DB'den okunur (URL'den değil); denetim tabloları yalnızca ekleme (uygulama düzeyinde) | DB yöneticisi kayıtları değiştirebilir; WORM/imza yok |
| **R** Reddetme | Hekimin "bakmadım" demesi | Her hekim okuması (FHIR, soyağacı, geçmiş, analiz) ve engellenen deneme `hekim_islem_kaydi`'na yazılır | Sicil/oturum gerçek kimliğe bağlı değil (demo hesap); gerekçe alanı yok |
| **I** Bilgi ifşası | Akraba verisi sızması; hekimin engelli hastaya erişmesi; günlüğe sağlık verisi yazılması | Çift taraflı onay, G=0, kimliksiz akraba verisi, ağaç ≠ veri erişimi, engel kontrolü her uçta, hekim erişimi aktif sentetik tedavi ilişkisine bağlı (yoksa 403; hasta engeli ilişkiye üstün; T.C. araması POST, eski GET 405; olmayan ve ilişkisiz hasta aynı 404), log'da içerik/parola yok, API belirteç ister | HTTP (TLS yok); `/docs` açık; tedavi ilişkisi sentetiktir (gerçek klinik yetki değil) ve geniş kapsamlıdır (DR-1001 kohortun ~%22,9'una bağlı); acil erişim (break-glass) beyanı teyitsizdir: hekim gerekçe kodu seçerek ilişkisiz ya da kendisini engellemiş hastanın kaydını 12 saat açabilir (saatte 10 deneme, hastaya görünür, denetimde `acil_erisim`; kurumsal sonradan inceleme yok); CORS yalnızca localhost |
| **D** Hizmet aksatma | Giriş/numara tarama, ağır analiz çağrıları | Giriş ve e-Devlet tarama sınırlaması (bellek içi) | Genel API rate limit yok; model yükleme/analiz maliyeti sınırsız |
| **E** Yetki yükseltme | Birey olarak hekim ucuna erişim; başka bireyin verisi | Rol/kimlik kontrolü (`veri_yetkisi`, `yalniz_kendisi`, `hekim_gerekli`); testlerle (yetkisiz → 401/403) | Merkezi politika motoru yok; kontroller uç noktada elle çağrılır (unutma riski) |
| Model/ML | Eğitim verisi zehirlenmesi, model dosyası değiştirme | Sentetik veri; model dosyaları sürüm kontrolünde/yedekte | Dosya bütünlüğü imzasız; model "yükleme sırasında" doğrulanmaz |
| Tedarik zinciri | Bağımlılık açığı | `backend/requirements-kilit.txt` 17 paketin sürümünü sabitler | Hash/geçişli kilit yok; kilidin üretildiği ortam belgelenmemiş; bağımlılık güvenlik taraması yok |

Test kanıtları: `backend/tests/test_erisim_kaydi.py`, `test_oturum_guvenligi.py`, `test_gecmis.py`, `test_api_analiz.py`, `test_tedavi_iliskisi.py` (ilişki, 403/404 davranışı, GET 405), `test_denetim_paket5.py`.
