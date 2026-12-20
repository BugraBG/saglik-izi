# Sağlık geçmişi, tedavi geçmişi analizi ve aile karşılaştırması

Tüm kayıtlar **sentetiktir**; gerçek e-Nabız/hastane/PACS entegrasyonu yoktur. Sonuçlar klinik doğrulama değildir, kesin tanı veya tedavi önerisi içermez.

## Veri modeli (yalnızca EK tablolar; mevcut `tani/ilac/tahlil` tablolarına dokunulmaz)
`app/gecmis_modeller.py`: `tani_kaydi` (kayıt türü, kesinlik, durum, seyir + seyir kaynağı), `ilac_donemi`, `basvuru`, `ameliyat`, `goruntuleme_raporu`, `tahlil_gecmisi`, `aile_tedavi_onayi`.
Her kayıtta `kaynak` alanı vardır. Kronik/akut sınıfı ICD'nin ilk harfinden değil, `veri/gecmis_uret.py` içindeki tam ICD kodu kataloğundan gelir; kayıt yoksa "Sınıflandırılmadı".

## Üretim
`python -m veri.gecmis_uret` yalnızca adı `_dev` ile biten veritabanında çalışır (ana DB için `SAGLIK_IZI_GECMIS_ONAYI=evet` ve yedek önerilir). Yalnızca yeni tabloları yeniden yazar; `aile_tedavi_onayi` (kullanıcı tercihi) silinmez. Mock verisi: `python -m veri.mock_gecmis_aktar`.

## Sonuç sınıflaması (`app/gecmis.py`)
Olumlu değişim / Olumsuz değişim / Belirgin değişim yok / "Değerlendirme için yeterli veri bulunmuyor". Eşikler demo değerleridir. Önce = tedavi başlangıcından önceki son ölçüm (≤730 gün); sonra = başlangıçtan ≥28 gün sonraki son ölçüm. Yetersiz veri için sonuç uydurulmaz. Gözlenen değişim, nedensellik kanıtı değildir.

## Uç noktalar
- `GET /api/gecmis/{id}` kişi kendisi veya hekim
- `GET /api/aile-gecmisi/{id}` yalnızca hekim
- `GET/PUT /api/onay/aile-tedavi/{id}` PUT yalnızca kişinin kendisi
- `GET /api/karar-destek/{id}` yalnızca hekim

## Aile gizliliği
Akraba verisi yalnızca üç onay birlikte varsa gelir: hasta aile analizi + akraba aile analizi + akrabanın ayrı "tedavi geçmişi paylaşımı" onayı (kayıt yoksa onay yok). Yanıtta kimlik, ad, doğum tarihi yoktur; yalnızca derece, sıra numarası, yaş aralığı, tanı yaşı. Akrabalık tek başına erişim vermez.

## Gerçek entegrasyon gerektirenler
e-Nabız/hastane verisi, gerçek hekim kimliği, klinik doğrulanmış eşikler, ilaç-etki nedensellik analizi, yasal aile rıza akışı, görüntü/PACS raporları.
