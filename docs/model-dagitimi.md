# Model dosyalarının dağıtımı ve saklanması

**Strateji: modeller depoda tutulur.** `ml/modeller/*.joblib` (6 dosya, her biri ≈ 45 KB) ve `ml/modeller/ozet.json` Git'te takip edilir; `.gitignore` bunları dışarıda bırakmaz. Toplam boyut < 0,5 MB olduğundan harici depolama gerekmez.

- **Yeniden üretilebilirlik:** modeller sabit tohumla (`TOHUM = 2026`) `python -m ml.egitim` ile üretilir (yalnızca `_dev` veritabanında). Aynı veri ve aynı kütüphane sürümüyle aynı sonuçlar çıkar; `docs/model-sonuclari.md` aynı çalıştırmadan yazılır.
- **Sürüm uyumu:** `joblib` dosyaları scikit-learn/XGBoost sürümüne bağlıdır. Kütüphane sürümünü değiştirdiyseniz modelleri yeniden eğitin.
- **Büyürse:** toplam ≈ 50 MB'ı aşarsa Git LFS (`git lfs track "ml/modeller/*.joblib"`) ya da sürümlü bir nesne deposu kullanın; bu durumda `ozet.json` içindeki hedef listesi ile dosya adlarını README'de belgeleyin.
- **Model eksikse (klonlama hatası, silinmiş dosya):** sunucu açılışta uyarı yazar, `GET /` yanıtındaki `modeller` alanı eksikleri gösterir, `GET /api/analiz/{id}` açık bir 503 mesajı döner. Çözüm: depodan geri alın ya da proje kökünde `python -m ml.egitim` çalıştırın. Sonradan eklenen hedefler (`hipertansiyon`) eğitilene kadar analizden sessizce çıkarılır, sistem çalışmaya devam eder.
- **Hangi dosyalar dağıtılmaz:** `ml/veri/` (eğitim ara çıktısı), `.env`, yerel veritabanı dökümleri.
