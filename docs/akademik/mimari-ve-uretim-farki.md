# Mimari ve prototip ↔ üretim farkları

## Mimari (mevcut prototip)
```mermaid
flowchart LR
  subgraph Istemci["Tarayıcı (HTML/CSS/JS, PWA) — port 8765"]
    B[Birey paneli]
    H[Hekim paneli]
    M[mock-data.js<br/>USE_MOCK_DATA]
  end
  subgraph API["FastAPI — port 8000"]
    K[kimlik.py<br/>simüle e-Devlet OAuth + demo hekim<br/>bellek içi bilet]
    F[FHIR uçları /mock/enabiz/fhir/*<br/>+ soyağacı]
    G[gecmis_api.py<br/>geçmiş, aile karşılaştırma, karar destek]
    A[/api/analiz/]
    D[denetim.py<br/>hekim_islem_kaydi, onay_gecmisi]
  end
  subgraph ML["ml/ paketi"]
    O[ozellikler + alt_skorlar<br/>G, P, C, M]
    X[XGBoost .joblib<br/>+ SHAP]
    R[kural tabanlı: ilaç/alerji,<br/>tarama, M göstergesi]
  end
  DB[(PostgreSQL<br/>saglik_izi_dev)]
  B & H -->|Bearer bilet| K
  B & H --> F & G & A
  F & G & A --> D --> DB
  F & G & A --> DB
  A --> O --> X
  A --> R
  G --> O
  M -.mock modda API yok.-> B
```
Birey ve hekim ekranları aynı backend analizini (`tahmin.analiz_et`, `gecmis.kisi_gecmisi`) kullanır; risk ekranlar arasında ayrı hesaplanmaz.

## Prototip ile üretim sistemi arasındaki farklar
| Alan | Prototip (bu proje) | Üretimde gereken |
|---|---|---|
| Veri | %100 sentetik | Gerçek kişisel sağlık verisi → KVKK özel nitelikli veri rejimi, açık rıza/yasal dayanak |
| Kimlik doğrulama | Simüle e-Devlet (T.C. girmek yeterli), demo hekim hesabı | Gerçek e-Devlet kapısı / kurumsal SSO, çok faktörlü doğrulama, hekim yetki doğrulaması |
| Oturum | Bellek içi rastgele belirteç, tek süreç, 8 saat | Merkezi oturum deposu veya kısa ömürlü imzalı JWT + yenileme, iptal, tek-cihaz politikası |
| Aktarım | HTTP | TLS 1.2+ (HSTS), sertifika yönetimi |
| Rate limiting | Bellek içi, tek süreç (hekim girişi, e-Devlet taraması) | Ağ geçidi/WAF düzeyinde dağıtık sınırlama, anomali tespiti |
| Erişim kontrolü | Hekim yalnızca sentetik tedavi ilişkisi olan hastaları görür (P5-01; ilişki yoksa 403, hasta engeli üstün); sentetik acil erişim beyanı: kodlu gerekçe, 12 saat, hastaya görünür, HBYS teyidi ve kurumsal inceleme yok | Tedavi ilişkisi / acil erişim (break-glass) gerekçesi, rol ve kurum bazlı yetki |
| Denetim | Eklemeli tablolar; değiştirilemezlik DB düzeyinde garanti edilmez | Değiştirilemez (WORM) günlük, merkezi SIEM, bütünlük imzası |
| Veri depolama | Düz metin sütunlar | Alan/diski şifreleme, anahtar yönetimi (KMS), yedek şifreleme |
| Veri silme/taşıma | Sunucu tarafı silme yok | KVKK md. 11 hakları: erişim, düzeltme, silme, taşınabilirlik akışları |
| Model | Sentetik veride eğitildi, klinik doğrulama yok | Gerçek veriyle dış ve zamansal doğrulama, kalibrasyon, izleme/drift, değişiklik yönetimi, adalet analizi |
| Mevzuat | Karar destek prototipi; tanı koymaz | Tıbbi cihaz yazılımı değerlendirmesi (Tıbbi Cihaz Yönetmeliği), klinik değerlendirme |
| FHIR | R4 benzeri JSON; Bundle `fullUrl`/`search.mode`/`self` ve yalnızca sunulanları bildiren `GET /mock/enabiz/fhir/metadata` (CapabilityStatement) var; `meta.profile` bilerek yok; resmî HL7 doğrulayıcıyla veya TR Core ile doğrulanmadı | Profil uyumu (ör. TR Core) ve resmî doğrulayıcı testleri, SMART on FHIR, gerçek e-Nabız bildirimi |
| Dağıtım | Tek makine, `--reload`'suz uvicorn | Konteyner, çok replika, sağlık kontrolü, gizli bilgi yönetimi, `/docs` kapalı |
| Yeniden üretilebilirlik | `requirements.txt` sürümsüz; ayrıca `backend/requirements-kilit.txt` 17 paketin sabit sürümlerini listeler (hangi ortamdan üretildiği dosyada belirtilmemiştir; hash/geçişli kilit ve tam yeniden üretilebilirlik garantisi yoktur) | Tam sürüm/hash kilidi, imajlı derleme; joblib modelleri XGBoost sürümüne duyarlı |
