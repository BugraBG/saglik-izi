# Ara Rapor ile mevcut uygulama arasındaki farklar

Kaynak: `Saglik_Izi_Ara_Rapor_1.pdf` (12 Kasım 2026 durumu) ve bu klasördeki kod (18.12.2026). Aşağıdaki her satır kodla karşılaştırılmıştır.
Durum: **Aynı** · **Sapma** (rapor ≠ uygulama, son raporda açıklanmalı) · **Eksik** (raporda var, uygulanmadı).

| # | Ara Rapor ifadesi | Uygulama | Durum |
|---|---|---|---|
| 1 | "Tabakalı beş katlı çapraz doğrulama" (§3.7) | `StratifiedGroupKFold(5, groups=aile_no)`: aynı aileden bireyler eğitim ve testte birlikte bulunmaz (aile bazlı sızıntıyı önler). Daha sıkı yöntemdir | **Sapma** (bilinçli; gerekçesiyle belirtilmeli) |
| 2 | Dört alt skor G, P, C, M "XGBoost tarafından öğrenilecek" (§3.6) | G, P, C girdi olarak öğrenilir. **M kohortta sabittir** (referans ay tek; akut kayıt çok az) → model M'den öğrenemez; M yalnızca kural tabanlı gösterge | **Sapma** |
| 3 | Eğitim kohortu hedefleri "uzman danışmanlığı kapsamında hekim ve eczacı görüşüyle gözden geçirilmektedir" (§3.4) | Etiket kuralları ve C/P katsayıları doğrulanmamış prototip varsayımıdır (`ml/yapilandirma.py`); hekim/eczacı incelemesi yapılmadı | **Eksik** |
| 4 | "Tüm istekler TLS ile şifrelenmekte" (§3.3) | API ve arayüz düz HTTP (yerel geliştirme). TLS yok | **Sapma** |
| 5 | "Kimlik alanları geri döndürülemez biçimde özetlenerek (hash) saklanmakta" (§3.5) | `kisi.tc` sentetik T.C. numarasını düz metin saklar (sentetik; gerçek kimlik değil). Yalnızca hekim parolası artık özet (PBKDF2) olarak tutulur | **Sapma** |
| 6 | "Tek dokunuşla tüm verisini silme" (§3.5) | Arayüzde düğme var; sunucuda kişi verisini silen uç nokta **yok** (tek DELETE yolu hekim engelini kaldırır) | **Eksik/kısmi** |
| 7 | Soy ağacı ve onay mantığı | Çift taraflı onay (hasta + akraba), G=0 kuralı, kimliksiz akraba verisi uygulanmıştır | **Aynı** |
| 8 | G formülü `min(1, Σ wᵢ·Iᵢ)·g`, w = 0,50/0,25/0,125 | Aynı ağırlıklar. **g (genetik geçiş oranı) için kaynak yok; tüm hedeflerde 1,0** | **Aynı** (g varsayım) |
| 9 | Simüle e-Devlet OAuth 2.0 + e-Nabız FHIR uç noktaları (Tablo 3) | Uç noktalar var; belirteçler **bellekte**, sunucu yeniden başlayınca düşer. Bilet artık sağlık verisi için zorunlu; hekim erişimi kaydedilir, aktif sentetik tedavi ilişkisine bağlıdır ve hasta tarafından engellenebilir (simüle e-Nabız) | **Aynı + genişletme** |
| 10 | Veri modeli Tablo 5 (Kullanıcılar, Soy ağacı, Sağlık geçmişi, Hastalık kodları, İlaç kullanımı, Etkileşim kuralları, Risk skorları, Tarama takvimi) | Gerçek şema farklıdır (`veri-sozlugu-ve-er.md`): `kisi` (soy ağacı sütunlarıyla), `tani`, `tani_kaydi`, `ilac`, `ilac_donemi`, `tahlil`, `tahlil_gecmisi`, `basvuru`, `ameliyat`, `goruntuleme_raporu`, onay/denetim tabloları. İlaç etkileşim kuralları ve tarama takvimi **tablo değil kodda** (`ml/karar_destek.py`); risk skorları kalıcı saklanmaz (anlık hesaplanır) | **Sapma** |
| 11 | Ölçütler: recall, precision, accuracy, ROC-AUC | Aynı + ek analiz (PR-AUC, Brier, kalibrasyon, çok tohum, ablasyon, baseline, karar eğrisi: `model-degerlendirme-ek.md`) | **Aynı + genişletme** |
| 12 | Yedi hedef hastalık | Kolorektal kanser: yalnızca 9 pozitif → ML modeli **yok**, kural tabanlı gösterge. Diğer altı hedef için XGBoost + LR | **Sapma** |
| 13 | Hastalık hedefi "risk sınıfı" gibi okunabilir | Etiket = mevcut / teşhis edilmemiş **sentetik** hastalık durumu (gelecek olay insidansı değildir) | **Netleştirme** |
| 14 | Hekim paneli "şablon tabanlı kısa özet" | Şablon tabanlı özet + kayıtlı tanı ile risk tahmininin ayrı gösterimi, zaman çizelgesi, ailevi tedavi karşılaştırması eklendi | **Genişletme** |

## Son raporda açıkça yazılması gereken cümleler
1. Doğrulama aile gruplu yapılmıştır (Ara Rapor'daki "tabakalı" ifadesi yerine StratifiedGroupKFold); amaç aile içi sızıntıyı önlemektir.
2. M bileşeni model tarafından öğrenilmemiştir; kural tabanlı göstergedir.
3. Sonuçlar sentetik veride, üretici kurallarıyla oluşturulmuş etiketler üzerinde elde edilmiştir; klinik doğrulama değildir.
4. TLS, merkezi oturum yönetimi ve kimlik özetleme prototipte uygulanmamıştır (bkz. `mimari-ve-uretim-farki.md`).
