"""Risk motoru yapılandırması: tüm ayarlanabilir sayılar ve kurallar TEK yerde.

ÖNEMLİ: Aşağıdaki katsayılar, ağırlıklar, eşikler ve kurallar klinik olarak DOĞRULANMAMIŞ PROTOTİP
VARSAYIMLARIDIR (etiket: VARSAYIM_ETIKETI). Bilimsel olarak doğrulanmış katsayılar değildir; kesin tıbbi
gerçek gibi sunulmamalıdır. Sentetik veriyle çalışan bir karar destek prototipidir; tanı ya da tedavi önerisi vermez.
"""

VARSAYIM_ETIKETI = "doğrulanmamış prototip varsayımı"
MODEL_SURUMU = "1.0.0"
TOHUM = 2026
KOHORT_HEDEF = 10_000

# ------------------------------------------------------------------ #
# G – Ailesel yatkınlık (Ara rapor 3.6, Denklem 1):  G = min(1, Σ wᵢ·Iᵢ) · g
# ------------------------------------------------------------------ #
# wᵢ: yakınlık ağırlığı (rapordaki değerler)
AGIRLIK = {1: 0.50, 2: 0.25, 3: 0.125}

# g: "hastalığın genetik geçiş oranı". Belgelenmiş bir değer olmadığı için TIBBİ DEĞER UYDURULMADI:
# varsayılan 1,0 (yani G = min(1, Σ wᵢ·Iᵢ), 0–1 arası). Hastalığa özel g girilirse burada değişir.
# DİKKAT: frontend/js/mock-data.js'deki "g" (17, 24, 30, 40…) en yüksek ailesel katkı PUANIDIR (arayüz
# simülasyonu); rapordaki genetik geçiş oranı DEĞİLDİR, karıştırılmamalıdır.
G_GECIS = {"kardiyovaskuler": 1.0, "diyabet": 1.0, "kolon": 1.0, "astim": 1.0, "hipotiroidi": 1.0,
           "hiperlipidemi": 1.0, "hipertansiyon": 1.0}

# ------------------------------------------------------------------ #
# Hedefler (etiket = "MEVCUT / TEŞHİS EDİLMEMİŞ sentetik hastalık durumu"; gelecekteki olay insidansı DEĞİL)
#   etiket_hastaliklari: ozellikler.HASTALIK_KODU anahtarları. Etiket = bu hastalıklardan birinin tanı kaydı
#                        olması VEYA gizli_hastalik tablosunda olması (yalnızca eğitimde okunur).
#   Hedefin kendi tanı kaydı (kendi_<hastalık>) ve ondan türeyen her şey girdiden ÇIKARILIR (veri sızıntısı önlemi).
# ------------------------------------------------------------------ #
HEDEFLER = {
    "kardiyovaskuler": {
        "ad": "Kardiyovasküler olay", "sade_ad": "Kalp krizi",
        "etiket_hastaliklari": ("kalp_krizi",),
        "tanim": "Geçirilmiş miyokard enfarktüsü öyküsü (I25.2, I21, I22) — mevcut sentetik hastalık durumu. "
                 "I25.2 'eski miyokard enfarktüsü' kodudur; gelecekteki kardiyovasküler olay insidansı DEĞİLDİR.",
    },
    "diyabet": {
        "ad": "Tip 2 diyabet", "sade_ad": "Şeker hastalığı",
        "etiket_hastaliklari": ("diyabet",),
        "tanim": "Tip 2 diyabet (E11) tanı kaydı OLAN ya da gizli_hastalik tablosunda teşhis edilmemiş diyabeti olan "
                 "kişi (mevcut sentetik durum).",
    },
    "kolon": {
        "ad": "Kolorektal kanser", "sade_ad": "Kalın bağırsak kanseri",
        "etiket_hastaliklari": ("kolon",),
        "tanim": "Kolorektal kanser tanısı (C18–C20) — mevcut sentetik durum.",
    },
    "astim": {
        "ad": "Astım", "sade_ad": "Astım",
        "etiket_hastaliklari": ("astim",),
        "tanim": "Astım tanısı (J45) — mevcut sentetik durum.",
    },
    "hipotiroidi": {
        "ad": "Hipotiroidi", "sade_ad": "Tiroidin az çalışması",
        "etiket_hastaliklari": ("hipotiroidi",),
        "tanim": "Hipotiroidi tanısı (E03) — mevcut sentetik durum.",
    },
    "hipertansiyon": {
        "ad": "Hipertansiyon", "sade_ad": "Yüksek tansiyon",
        "etiket_hastaliklari": ("hipertansiyon",),
        "tanim": "Hipertansiyon (I10) tanı kaydı OLAN ya da gizli_hastalik tablosunda teşhis edilmemiş hipertansiyonu olan "
                 "kişi (mevcut sentetik durum). Hedefin kendi tanısı ve tansiyon tahlilleri girdi DEĞİLDİR.",
    },
    "hiperlipidemi": {
        "ad": "Hiperlipidemi", "sade_ad": "Kanda yağ yüksekliği",
        "etiket_hastaliklari": ("hiperlipidemi",),
        "tanim": "Hiperlipidemi tanısı (E78) — mevcut sentetik durum.",
    },
}

# Ayırt edicilik uyarısı: 5 kat ortalama ROC-AUC bu değerin altındaysa model "zayıf" etiketlenir ve hekim özetinde belirtilir.
# (Etiket bir klinik yeterlilik ölçütü DEĞİLDİR; yalnızca sentetik veride ölçülen ayırt ediciliğin düşük olduğunu işaretler.)
ZAYIF_AUC_ESIGI = 0.65

# Nadir sınıf kuralı: bu koşullar sağlanmazsa 5 katlı doğrulama UYGULANMAZ, metrik UYDURULMAZ, model kaydedilmez.
MIN_POZITIF_TOPLAM = 50
MIN_POZITIF_KAT = 5          # her test katında en az bu kadar pozitif
HEDEF_RECALL = 0.80          # karar eşiği: eğitim verisinde (iç doğrulamayla) bu duyarlılığı sağlayan en yüksek eşik

# ------------------------------------------------------------------ #
# Vücut sistemleri → hedef eşleştirmesi (anahtarlar frontend ile aynı: kalpDamar, solunum, bagisiklik, sindirim)
# frontend/js/mock-data.js BILESEN_HASTALIK'a dayanır:
#   kalpDamar → kalp krizi öyküsü + hipertansiyon + hiperlipidemi (en yüksek düzey), solunum → astım,
#   bagisiklik → hipotiroidi (tiroid), sindirim → kolon kanseri.
# Tanısı kayıtlı hastalık sistem kutusunda en az "Orta" düzeyde gösterilir (bkz. tahmin.gosterim_duzeyi).
# Veri bir sistemi desteklemiyorsa (ör. kolon: çok az pozitif) ML başarısı UYDURULMAZ; kural tabanlı gösterge kullanılır.
# ------------------------------------------------------------------ #
# hedefler: sistem kutusunun baktığı hastalıklar (yoksa yalnızca `hedef`). Kalp-damar: ESC 2021 önleme kılavuzunda
# hipertansiyon ve dislipidemi kalp-damar hastalığının başlıca değiştirilebilir risk etkenleridir.
SISTEMLER = {
    "kalpDamar": {"ad": "Kalp-damar", "hedef": "kardiyovaskuler",
                  "hedefler": ("kardiyovaskuler", "hipertansiyon", "hiperlipidemi")},
    "solunum": {"ad": "Solunum", "hedef": "astim"},
    "bagisiklik": {"ad": "Bağışıklık", "hedef": "hipotiroidi"},
    "sindirim": {"ad": "Sindirim", "hedef": "kolon"},
}
# Hekim/birey ekranındaki hastalık riski listesi (sıra korunur)
HASTALIK_LISTESI = ("kardiyovaskuler", "hipertansiyon", "diyabet", "kolon", "hipotiroidi", "hiperlipidemi", "astim")
# Sonradan eklenen hedefler: model dosyası YOKSA (henüz `python -m ml.egitim` çalıştırılmadıysa) mevcut sistem bozulmaz,
# bu hedef analizden ve listeden sessizce çıkarılır. Eğitimden sonra otomatik devreye girer.
ISTEGE_BAGLI_HEDEFLER = ("hipertansiyon",)

# Sağlık İzi Skoru (0–100, YÜKSEK = DAHA İYİ). Sistem riskleri r_s (0–100, yüksek = kötü) ters yönde birleştirilir:
#   Skor = 100 − (w_en_yuksek · max(r_s) + (1 − w_en_yuksek) · ortalama(r_s))      sonra 0–100'e sınırlanır
# Ara rapor sabit katsayı vermez; bu birleştirme formülü doğrulanmamış prototip varsayımıdır.
SKOR_W_EN_YUKSEK = 0.5

# Risk düzeyi sınırları (yüzde) — mock-data.js riskDuzeyi() ile aynı
DUZEY_YUKSEK = 60
DUZEY_ORTA = 30

# ------------------------------------------------------------------ #
# P – Kişisel geçmiş ve yaşam tarzı:  P = Σ aᵢ·bileşenᵢ / Σ aᵢ  (yalnızca bilinen bileşenler; eksik olan atlanır)
#   yaş bileşeni  : min(yaş, YAS_TAVAN) / YAS_TAVAN
#   sigara        : 1 / 0
#   obezite       : BKİ ≥ OBEZ_BKI → 1, değilse 0
#   tanı yükü     : min(hedef dışı aktif kronik tanı sayısı, TANI_TAVAN) / TANI_TAVAN
# ------------------------------------------------------------------ #
P_AGIRLIK = {"yas": 0.40, "sigara": 0.20, "obezite": 0.20, "tani_yuku": 0.20}
YAS_TAVAN = 90
OBEZ_BKI = 30.0
TANI_TAVAN = 4

# ------------------------------------------------------------------ #
# C – Çapraz etkiler (eşlik eden hastalık kombinasyonları):  C = min(1, Σ kural puanı)
# Her kural: gerekli hastalıklar (HASTALIK_KODU anahtarları) [+ isteğe bağlı BKİ koşulu] → puan.
# Hedef hastalığı içeren kurallar o hedef için ATLANIR (veri sızıntısı önlemi).
# ------------------------------------------------------------------ #
C_KURALLARI = [
    {"id": "ht_hiperlipidemi", "gerekli": ("hipertansiyon", "hiperlipidemi"), "puan": 0.30,
     "aciklama": "Hipertansiyon + hiperlipidemi birlikteliği"},
    {"id": "ht_diyabet", "gerekli": ("hipertansiyon", "diyabet"), "puan": 0.30,
     "aciklama": "Hipertansiyon + tip 2 diyabet birlikteliği"},
    {"id": "diyabet_hiperlipidemi", "gerekli": ("diyabet", "hiperlipidemi"), "puan": 0.30,
     "aciklama": "Tip 2 diyabet + hiperlipidemi birlikteliği"},
    {"id": "uclu_metabolik", "gerekli": ("hipertansiyon", "diyabet", "hiperlipidemi"), "puan": 0.20,
     "aciklama": "Hipertansiyon + diyabet + hiperlipidemi (ek puan)"},
    {"id": "obezite_ht", "gerekli": ("hipertansiyon",), "bki_en_az": 30.0, "puan": 0.15,
     "aciklama": "Obezite (BKİ ≥ 30) + hipertansiyon"},
    {"id": "obezite_diyabet", "gerekli": ("diyabet",), "bki_en_az": 30.0, "puan": 0.15,
     "aciklama": "Obezite (BKİ ≥ 30) + tip 2 diyabet"},
    {"id": "astim_sigara", "gerekli": ("astim",), "sigara": True, "puan": 0.20,
     "aciklama": "Astım + sigara kullanımı"},
    {"id": "mi_ht", "gerekli": ("kalp_krizi", "hipertansiyon"), "puan": 0.25,
     "aciklama": "Geçirilmiş kalp krizi + hipertansiyon"},
]

# ------------------------------------------------------------------ #
# M – Mevsimsel ve bulaşıcı risk:  M = min(1, sezon[ay] · akut_puani · (1 + KRONIK_SOLUNUM_ARTISI·[astım]))
# akut_puani: aktif akut solunum/enfeksiyon tanılarından en yükseği. Tanı tarihi tabloda YOKTUR; bu yüzden
# "aktif" akut tanı bugün de sürüyor sayılır (sahte tarih uydurulmaz). Mevcut kohortta akut enfeksiyon kaydı
# ve ay çeşitliliği olmadığından M, model tarafından ÖĞRENİLEMEZ (bkz. docs/model-sonuclari.md).
# ------------------------------------------------------------------ #
SEZON = {1: 1.0, 2: 1.0, 3: 0.7, 4: 0.4, 5: 0.2, 6: 0.1, 7: 0.1, 8: 0.1, 9: 0.3, 10: 0.5, 11: 0.8, 12: 1.0}
AKUT_ICD = {"J06": 0.8, "J00": 0.5, "J01": 0.6, "J02": 0.6, "J03": 0.6, "J04": 0.6, "J05": 0.7,
            "J09": 0.9, "J10": 0.9, "J11": 0.9, "J12": 0.9, "J13": 0.9, "J15": 0.9, "J18": 0.9,
            "J20": 0.7, "J21": 0.7, "J22": 0.7}
KRONIK_SOLUNUM_ARTISI = 0.5
KRONIK_SOLUNUM_HASTALIK = "astim"

# ------------------------------------------------------------------ #
# Kolorektal kanser: ML için yeterli pozitif örnek yoksa KURAL TABANLI gösterge
#   risk% = taban[yaş bandı] + G · AILE_EK_PUAN         (doğrulanmamış prototip varsayımı; 0–100'e sınırlanır)
# ------------------------------------------------------------------ #
KOLON_KURAL = {"taban": [(0, 40, 0.5), (40, 50, 1.0), (50, 65, 3.0), (65, 200, 6.0)], "aile_ek_puan": 4.0}

# ------------------------------------------------------------------ #
# SHAP grup adları (özellik → grup eşlemesi alt_skorlar.OZELLIK_GRUBU içindedir)
# ------------------------------------------------------------------ #
GRUP_ADLARI = {"G": "Ailesel yatkınlık", "P": "Kişisel geçmiş ve yaşam tarzı", "C": "Çapraz etkiler",
               "M": "Mevsimsel risk"}
# Arayüz (mock-data.js faktorDagilimi) etiketleri
GRUP_ARAYUZ_ADLARI = {"G": "Aileden gelen risk", "P": "Kendi sağlık geçmişiniz", "C": "Hastalıkların birbirine etkisi",
                      "M": "Mevsim etkisi"}
