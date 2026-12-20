"""Sağlık geçmişi, tedavi sonucu sınıflandırması, aile tedavi karşılaştırması ve onay/gizlilik testleri."""
import json
from datetime import date

from app import gecmis
from app.gecmis import donem_degerlendir, degisim_sinifi, seyir_ozeti
from tests.conftest import baslik

D = date


# ---------------- Saf kurallar ---------------- #
def test_degisim_sinifi_esikleri():
    assert degisim_sinifi(152, 132, -1, 5) == "olumlu"
    assert degisim_sinifi(132, 152, -1, 5) == "olumsuz"
    assert degisim_sinifi(152, 148, -1, 5) == "yok"
    assert degisim_sinifi(152, 147, -1, 5) == "olumlu"          # tam eşik: olumlu


def test_baslangic_oncesi_olcum_yoksa_sonuc_uydurulmaz():
    s = donem_degerlendir(D(2026, 1, 1), None, [(D(2026, 6, 1), 130.0)], -1, 5)
    assert s["sonuc"] == "yetersiz"


def test_tedavi_sonrasi_olcum_yoksa_veya_cok_yeniyse_yetersiz():
    assert donem_degerlendir(D(2026, 3, 1), None, [(D(2026, 2, 1), 150.0)], -1, 5)["sonuc"] == "yetersiz"
    # başlangıçtan yalnızca 10 gün sonra ölçüm: yeterli süre yok
    assert donem_degerlendir(D(2026, 3, 1), None, [(D(2026, 2, 1), 150.0), (D(2026, 3, 11), 130.0)], -1, 5)["sonuc"] == "yetersiz"


def test_donem_sonuclari():
    olc = [(D(2026, 2, 1), 152.0), (D(2026, 6, 1), 140.0), (D(2026, 11, 1), 132.0)]
    assert donem_degerlendir(D(2026, 3, 1), None, olc, -1, 5)["sonuc"] == "olumlu"
    assert donem_degerlendir(D(2026, 3, 1), None, [(D(2026, 2, 1), 130.0), (D(2026, 8, 1), 150.0)], -1, 5)["sonuc"] == "olumsuz"
    assert donem_degerlendir(D(2026, 3, 1), None, [(D(2026, 2, 1), 150.0), (D(2026, 8, 1), 149.0)], -1, 5)["sonuc"] == "yok"


def test_sonlanan_donemde_bitis_sonrasi_olcum_sayilmaz():
    olc = [(D(2026, 2, 1), 152.0), (D(2026, 4, 1), 150.0), (D(2026, 11, 1), 120.0)]
    s = donem_degerlendir(D(2026, 3, 1), D(2026, 5, 1), olc, -1, 5)
    assert s["son"]["deger"] == 150.0 and s["sonuc"] == "yok"       # 2026-11 değeri bu döneme ait değil


def test_seyir_icin_yeterli_olcum_gerekir():
    assert seyir_ozeti([(D(2026, 1, 1), 150.0)], -1, 5)["durum"] == "yetersiz"
    assert seyir_ozeti([(D(2026, 1, 1), 150.0), (D(2026, 1, 20), 120.0)], -1, 5)["durum"] == "yetersiz"   # 90 günden kısa
    assert seyir_ozeti([(D(2025, 1, 1), 150.0), (D(2026, 1, 1), 130.0)], -1, 5)["durum"] == "olumlu"


def test_uretici_esikleri_analiz_esikleriyle_ayni():
    from veri.gecmis_uret import TANI_PROFIL
    for icd, p in TANI_PROFIL.items():
        if p["izlem"]:
            assert gecmis.IZLEM[icd]["test"] == p["izlem"][0] and gecmis.IZLEM[icd]["esik"] == p["izlem"][1], icd


# ---------------- /api/gecmis ---------------- #
def test_gecmis_giris_ister_ve_baskasinin_kaydi_gorunmez(istemci, bilet45):
    assert istemci.get("/api/gecmis/SNT-0045").status_code == 401
    assert istemci.get("/api/gecmis/SNT-0082", headers=baslik(bilet45)).status_code == 403
    assert istemci.get("/api/gecmis/SNT-9999999", headers=baslik(bilet45)).status_code == 403


def test_gecmis_icerigi_kaynak_tarih_ve_ayrim(istemci, bilet45, bilet_hekim):
    for bilet in (bilet45, bilet_hekim):
        g = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet)).json()
        assert g["sentetik"] is True and "sentetik" in g["kaynak_notu"]
        astim = next(t for t in g["tanilar"] if t["icd"] == "J45.9")
        assert astim["ilk_kayit_tarihi"] and astim["kaynak"].startswith("Sentetik")
        assert astim["kesinlik"] == "Kesin tanı" and astim["durum"] == "Aktif hastalık"
        assert "Hekim tanısı" in astim["kayit_turu"]
        assert "risk tahmini" in g["ayrim_notu"]                      # kayıtlı tanı ile sistem tahmini ayrı


def test_kronik_akut_icd_harfinden_cikarilmaz(istemci, bilet_hekim):
    """J45.9 (astım) ve J06.9 (üst solunum yolu enfeksiyonu) aynı harfle başlar ama farklı sınıftadır."""
    g = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet_hekim)).json()
    sinif = {t["icd"]: t["seyir_sinifi"] for t in g["tanilar"]}
    assert sinif["J45.9"] == "kronik" and sinif["J06.9"] == "akut"
    assert all(t["seyir_kaynagi"] for t in g["tanilar"])


def test_tani_kaydi_olmayan_tani_siniflandirilmaz(db):
    """tani_kaydi satırı yoksa seyir 'belirsiz' ve nedeni açıkça yazılır (harften çıkarım yok)."""
    from sqlalchemy import delete
    from app.gecmis_modeller import TaniKaydi
    from app.modeller import Tani
    from sqlalchemy import select
    tani = db.scalar(select(Tani).where(Tani.kisi_id == "SNT-0082", Tani.icd_kodu == "E55.9"))
    kayit = db.get(TaniKaydi, tani.id)
    try:
        db.delete(kayit)
        db.flush()
        g = gecmis.kisi_gecmisi(db, "SNT-0082")
        d = next(t for t in g["tanilar"] if t["icd"] == "E55.9")
        assert d["seyir_sinifi"] == "belirsiz" and d["ilk_kayit_tarihi"] is None
        assert any("E55.9" in x or "D vitamini" in x for x in g["eksik_veriler"])
    finally:
        db.rollback()


def test_demo_hasta_tedavi_gecmisi_ve_nedensellik_notu(istemci, bilet_hekim):
    g = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet_hekim)).json()
    ht = next(b for b in g["tedavi_analizi"] if b["icd"] == "I10")
    ilaclar = {d["ilac"]: d for d in ht["donemler"]}
    assert ilaclar["Amlodipin"]["bitis"] == "2026-03-05" and ilaclar["Amlodipin"]["sonuc"] == "yok"
    assert ilaclar["Ramipril"]["durum"] == "devam ediyor" and ilaclar["Ramipril"]["sonuc"] == "olumlu"
    assert ilaclar["Ramipril"]["once"]["deger"] == 152 and ilaclar["Ramipril"]["son"]["deger"] == 132
    assert any("kanıtlamaz" in u for u in ilaclar["Ramipril"]["uyarilar"])
    assert "kanıtlamaz" in g["tedavi_notu"]
    astim = next(b for b in g["tedavi_analizi"] if b["icd"] == "J45.9")
    assert astim["donemler"][0]["sonuc_etiketi"] == "Değerlendirme için yeterli veri bulunmuyor"


def test_zaman_cizelgesi_siralidir_ve_turleri_icerir(istemci, bilet_hekim):
    g = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet_hekim)).json()
    tarihler = [o["tarih"] for o in g["zaman_cizelgesi"]]
    assert tarihler == sorted(tarihler)
    assert {"tani", "ilac_basladi", "ilac_bitti", "basvuru", "olcum", "rapor"} <= {o["tur"] for o in g["zaman_cizelgesi"]}


# ---------------- /api/aile-gecmisi ---------------- #
def test_aile_gecmisi_yalniz_hekim(istemci, bilet45):
    assert istemci.get("/api/aile-gecmisi/SNT-0045").status_code == 401
    assert istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet45)).status_code == 403   # hasta kendi ekranında bile görmez


def test_hasta_katilmiyorsa_akraba_verisi_yok(istemci, bilet_hekim, onay_koru):
    onay_koru("SNT-0045", False)
    a = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert a["gruplar"] == [] and a["izin"]["hasta_aile_analizine_katiliyor"] is False


def test_aile_gecmisi_kimlik_icermez_ve_ayri_onay_ister(istemci, bilet_hekim, onay_koru, tedavi_onayi_koru):
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)
        tedavi_onayi_koru(akraba, True)
    a = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    ham = json.dumps(a, ensure_ascii=False)
    assert a["gruplar"], "onaylı akraba verisi gelmeli"
    for yasak in ("SNT-01", "SNT-02", "Hasan", "Gül", "Hüseyin", "Nermin", "00000000101", "anne_id", "dogum_tarihi"):
        assert yasak not in ham, yasak
    hastaliklar = {g["icd"]: g for g in a["gruplar"]}
    assert hastaliklar["I10"]["hastada_var"] is True
    assert all(set(r) >= {"akraba_no", "derece", "tedaviler", "kaynak"} for g in a["gruplar"] for r in g["akrabalar"])
    once = a["izin"]["tedavi_paylasimina_onay_veren"]

    # Bir akrabanın AYRI tedavi paylaşım onayı geri alınır → o akrabanın verisi artık görünmez
    tedavi_onayi_koru("SNT-0101", False)
    b = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert b["izin"]["tedavi_paylasimina_onay_veren"] == once - 1
    assert "gosterilmeyen" not in b["izin"] and "aile_analizine_katilan" not in b["izin"]   # kim onay vermedi ima edilmez

    # Akrabanın genel aile analizi onayı kapanınca da görünmez
    onay_koru("SNT-0102", False)
    c = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert c["izin"]["tedavi_paylasimina_onay_veren"] == once - 2


def test_aile_tedavi_karsilastirmasi_sonuc_ve_uyari_icerir(istemci, bilet_hekim, onay_koru, tedavi_onayi_koru):
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)
        tedavi_onayi_koru(akraba, True)
    a = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert "GELMEZ" in a["uyari"] and "kanıtlamaz" in a["nedensellik_notu"]
    ht = next(g for g in a["gruplar"] if g["icd"] == "I10")
    assert ht["hasta"] is not None                                  # hastanın kendi bloğu yan yana
    sonuclar = {t["sonuc"] for r in ht["akrabalar"] for t in r["tedaviler"]}
    assert sonuclar <= {"olumlu", "olumsuz", "yok", "yetersiz"}
    for r in ht["akrabalar"]:
        assert "yas_araligi" in r and "eslik_eden_kronik_hastalik_sayisi" in r      # karıştırıcı faktörler
        assert "dogum" not in json.dumps(r)


# ---------------- Aile tedavi paylaşımı onayı ---------------- #
def test_tedavi_onayi_yalniz_kisinin_kendisi_degistirir(istemci, bilet45, bilet_hekim, tedavi_onayi_koru):
    tedavi_onayi_koru("SNT-0045", False)
    assert istemci.put("/api/onay/aile-tedavi/SNT-0045", json={"onay": True}).status_code == 401
    assert istemci.put("/api/onay/aile-tedavi/SNT-0045", json={"onay": True}, headers=baslik(bilet_hekim)).status_code == 403
    assert istemci.put("/api/onay/aile-tedavi/SNT-0082", json={"onay": True}, headers=baslik(bilet45)).status_code == 403
    assert istemci.put("/api/onay/aile-tedavi/SNT-0045", json={"onay": True}, headers=baslik(bilet45)).json() == {"onay": True}
    assert istemci.get("/api/onay/aile-tedavi/SNT-0045", headers=baslik(bilet45)).json() == {"onay": True}
    assert istemci.put("/api/onay/aile-tedavi/SNT-0045", json={"onay": False}, headers=baslik(bilet45)).json() == {"onay": False}


# ---------------- /api/karar-destek ---------------- #
def test_karar_destek_yalniz_hekim_ve_bolumlu(istemci, bilet45, bilet_hekim):
    assert istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet45)).status_code == 403
    k = istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert set(k["bolumler"]) == {"kronik_riskler", "akut_bulgular", "bulasici_degerlendirme", "kalitsal_riskler",
                                  "tedavi_gecmisi_bulgulari", "eksik_veriler", "dikkat_noktalari"}
    assert k["sentetik"] is True and "tanı koymaz" in k["ayrim"]
    assert any("Ramipril" in x["metin"] and "nedensellik" in x["metin"] for x in k["bolumler"]["tedavi_gecmisi_bulgulari"])
    assert k["bolumler"]["eksik_veriler"], "eksik veriler listelenmeli"


# ---------------- Denetim izi (aşama 1) ---------------- #
def test_hekim_islemleri_ve_onay_degisiklikleri_kaydedilir(istemci, bilet_hekim, bilet45, tedavi_onayi_koru, onay_koru):
    tedavi_onayi_koru("SNT-0045", False)
    onay_koru("SNT-0045", False)
    once = istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()
    for yol in ("/api/gecmis/SNT-0045", "/api/aile-gecmisi/SNT-0045", "/api/karar-destek/SNT-0045", "/api/analiz/SNT-0045"):
        assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 200
    assert istemci.put("/api/onay/aile-tedavi/SNT-0045", json={"onay": True}, headers=baslik(bilet45)).status_code == 200
    assert istemci.put("/api/onay/aile/SNT-0045", json={"katiliyor": True}, headers=baslik(bilet45)).status_code == 200
    sonra = istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()
    yeni = sonra["hekim_islemleri"][:4]          # en yeniden eskiye; liste 100 ile sınırlı olduğundan sayıya değil sıraya bakılır
    assert {i["islem"] for i in yeni} == {"gecmis", "aile_gecmisi", "karar_destek", "analiz"}
    assert all(i["sicil"] == "DR-1001" for i in yeni)
    turler = [(o["onay_turu"], o["onay"]) for o in sonra["onay_degisiklikleri"][:2]]
    assert ("aile_tedavi", True) in turler and ("aile_analizi", True) in turler


def test_denetim_yalniz_kisinin_kendisine_acik(istemci, bilet_hekim, bilet82, bilet45):
    assert istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet_hekim)).status_code == 403
    assert istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet82)).status_code == 403
    assert istemci.get("/api/denetim/SNT-0045").status_code == 401
    # birey kendi verisine bakınca hekim işlemi olarak kaydedilmez
    n = len(istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()["hekim_islemleri"])
    istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet45))
    assert len(istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()["hekim_islemleri"]) == n


# ---------------- Yeniden tanımlanabilirlik (aşama 2) ---------------- #
def test_aile_yanitinda_tam_tarih_yok_ve_kucuk_grup_genellestirilir(istemci, bilet_hekim, onay_koru, tedavi_onayi_koru):
    import re
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)
        tedavi_onayi_koru(akraba, True)
    a = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    tam_tarih = re.compile(r"\d{4}-\d{2}-\d{2}")
    for g in a["gruplar"]:
        assert g["akrabalar"]
        for r in g["akrabalar"]:
            # akrabanın kendi bloğunda tam tarih bulunmaz (yalnızca yıl)
            assert not tam_tarih.search(json.dumps(r, ensure_ascii=False)), (g["icd"], r)
            assert re.fullmatch(r"\d{4}", r["ilk_kayit_tarihi"])
            if len(g["akrabalar"]) < 3:
                assert r["genellestirildi"] is True
                lo, hi = map(int, r["yas_araligi"].split("-"))
                assert hi - lo == 19 and lo % 20 == 0
                assert r["eslik_eden_kronik_hastalik_sayisi"] in ("0", "1+")


# ---------------- Tanı alanları (aşama 4) ---------------- #
def test_tani_kaydeden_kurum_ve_on_tani_ayri_alanlar(istemci, bilet45, bilet_hekim):
    g = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet45)).json()
    for t in g["tanilar"]:
        assert t["kaydeden"].endswith("(sentetik)") and t["kayit_kurumu"].startswith("Sentetik")
        assert t["kesinlik_kodu"] in ("kesin", "on_tani")
    solunum = next(t for t in g["tanilar"] if t["icd"] == "J06.9")
    assert solunum["kesinlik"] == "Ön tanı" and "Aile hekimi" in solunum["kayit_turu"]
    assert next(t for t in g["tanilar"] if t["icd"] == "I10")["kesinlik"] == "Kesin tanı"
    # karar destek ön tanıyı kesinleşmemiş olarak hekimin dikkatine sunar; sistem önerisi tanı alanlarına karışmaz
    kd = istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet_hekim)).json()
    assert any("Ön tanı" in d["metin"] and "kesinleştirilmemiş" in d["metin"] for d in kd["bolumler"]["dikkat_noktalari"])
    assert all("risk" not in t for t in g["tanilar"])


def test_uretici_kayit_cesitliligi(db):
    from sqlalchemy import func, select
    from app.gecmis_modeller import TaniKaydi
    turler = {r[0] for r in db.execute(select(TaniKaydi.kayit_turu).distinct())}
    assert {"hekim_tanisi", "hastane_tanisi"} <= turler
    assert db.scalar(select(func.count()).select_from(TaniKaydi).where(TaniKaydi.kesinlik == "on_tani")) > 0
    assert db.scalar(select(func.count()).select_from(TaniKaydi).where(TaniKaydi.kaydeden.is_(None))) == 0


# ---------------- ICD alt kodları (aşama 5) ---------------- #
def test_izlem_alt_kodlara_genisler_ama_harfe_bakmaz():
    assert gecmis.izlem_bul("E11.9")["test"] == "hba1c" and gecmis.izlem_bul("E11.2")["test"] == "hba1c"
    assert gecmis.izlem_bul("E03.8")["test"] == "tsh" and gecmis.izlem_bul("I11.0")["test"] == "sbp"
    assert gecmis.izlem_bul("E78.2")["test"] == "ldl" and gecmis.izlem_bul("E78.0")["test"] == "ldl"
    # açık listede olmayanlar izlemsiz: E78.1 (trigliserid), E10 (tip 1), I20, aynı harfli başka kodlar
    for kod in ("E78.1", "E10.9", "E66.9", "I20.0", "I25.2", "J06.9", None, ""):
        assert gecmis.izlem_bul(kod) is None, kod
    assert gecmis.izlem_bul("I10") == gecmis.IZLEM["I10"]


def test_katalog_alt_kod_profili_ve_ilac_eslesmesi():
    from veri.gecmis_uret import ilac_uygun, profil_bul
    assert profil_bul("E11.9")["seyir"] == "kronik" and profil_bul("E78.2")["seyir"] == "kronik"
    assert profil_bul("J45.0")["seyir"] == "kronik"
    assert profil_bul("J06.0") is None and profil_bul("E55.0") is None       # aynı harf/rakam öneki ≠ aynı sınıf
    assert profil_bul("J06.9")["seyir"] == "akut"
    assert ilac_uygun("Metformin", "E11.9") and not ilac_uygun("Metformin", "E10.9")
    assert ilac_uygun("Atorvastatin", "E78.2")


# ---------------- Soy ağacı ile model tutarlılığı (aşama 6) ---------------- #
def _agac_kumeleri(istemci, bilet):
    from ml.ozellikler import hastalik_adi
    paket = istemci.get("/mock/edevlet/soyagaci", params={"patient": "SNT-0045"}, headers=baslik(bilet)).json()
    sonuc = []
    for e in paket["entry"]:
        r = e["resource"]
        if "condition" not in r:               # onay vermeyen akraba: "withheld" (hastalık bilgisi yok)
            continue
        d = next(x["valueInteger"] for x in r["extension"])
        kodlar = [c["code"]["coding"][0]["code"] for c in r.get("condition", [])]
        sonuc.append((d, frozenset(h for h in map(hastalik_adi, kodlar) if h)))
    return sorted(sonuc, key=lambda x: (x[0], sorted(x[1])))


def test_soy_agaci_ve_model_ayni_akraba_hastaligi_kuralini_kullanir(istemci, bilet45, db, onay_koru):
    from ml.ozellikler import girdileri_yukle
    from app.modeller import Tani
    from sqlalchemy import select
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)

    def model_kumeleri():
        db.expire_all()
        g = girdileri_yukle(db, ["SNT-0045"])[0]
        return sorted([(d, h) for d, h in g.akrabalar], key=lambda x: (x[0], sorted(x[1])))

    assert _agac_kumeleri(istemci, bilet45) == model_kumeleri()
    # Bir akrabanın onaylı kronik tanısını "şüpheli (unconfirmed)" yap → ikisi de artık o hastalığı saymamalı
    satir = db.scalars(select(Tani).where(Tani.kisi_id.in_(("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110")),
                                           Tani.icd_kodu.in_(("I10", "E11", "E78.5", "I25.2")))).first()
    assert satir is not None
    eski = satir.dogrulama
    try:
        satir.dogrulama = "provisional"
        db.commit()
        assert _agac_kumeleri(istemci, bilet45) == model_kumeleri()
    finally:
        satir.dogrulama = eski
        db.commit()
    assert _agac_kumeleri(istemci, bilet45) == model_kumeleri()


# ---------------- Tutarlılık testleri (aşama 7) ---------------- #
def test_tarih_tutarliligi_tum_kayitlarda(db):
    from sqlalchemy import select
    from app.gecmis_modeller import Basvuru, IlacDonemi, TaniKaydi, TahlilGecmisi
    from app.modeller import Kisi
    bugun = gecmis.BUGUN
    dogum = {k.id: k.dogum_tarihi for k in db.scalars(select(Kisi))}
    ilk = {(r.kisi_id, r.tani_id): r.ilk_kayit_tarihi for r in db.scalars(select(TaniKaydi))}
    tani_tarih = {}
    for r in db.scalars(select(TaniKaydi)):
        assert r.ilk_kayit_tarihi >= dogum[r.kisi_id], "tanı doğumdan önce olamaz"
        assert r.ilk_kayit_tarihi <= bugun, "tanı gelecekte olamaz"
    from app.modeller import Tani
    for kid, icd, tid in db.execute(select(Tani.kisi_id, Tani.icd_kodu, Tani.id)):
        if (kid, tid) in ilk:
            tani_tarih.setdefault((kid, icd), ilk[(kid, tid)])
    hatalar = []
    for d in db.scalars(select(IlacDonemi)):
        if d.bitis and d.bitis < d.baslangic:
            hatalar.append(("bitis<baslangic", d.kisi_id, d.ilac_ad))
        if d.baslangic > bugun or (d.bitis and d.bitis > bugun):
            hatalar.append(("gelecek", d.kisi_id, d.ilac_ad))
        if d.baslangic < dogum[d.kisi_id]:
            hatalar.append(("dogumdan_once", d.kisi_id, d.ilac_ad))
        t = tani_tarih.get((d.kisi_id, d.endikasyon_icd))
        if d.endikasyon_icd and t and d.baslangic < t:
            hatalar.append(("tanidan_once", d.kisi_id, d.ilac_ad))
    for b in db.scalars(select(Basvuru)):
        if b.tarih < dogum[b.kisi_id] or b.tarih > bugun:
            hatalar.append(("basvuru_tarihi", b.kisi_id, str(b.tarih)))
    for o in db.scalars(select(TahlilGecmisi)):
        if o.tarih < dogum[o.kisi_id] or o.tarih > bugun:
            hatalar.append(("olcum_tarihi", o.kisi_id, str(o.tarih)))
    assert not hatalar, hatalar[:10]


def test_ilac_donemleri_ayni_ilacta_cakismaz(db):
    from sqlalchemy import select
    from app.gecmis_modeller import IlacDonemi
    gruplar = {}
    for d in db.scalars(select(IlacDonemi).order_by(IlacDonemi.baslangic)):
        gruplar.setdefault((d.kisi_id, d.ilac_ad), []).append(d)
    for (kid, ad), liste in gruplar.items():
        for a, b in zip(liste, liste[1:]):
            assert a.bitis is not None and a.bitis <= b.baslangic, (kid, ad)


def test_engelli_hekim_hicbir_gecmis_ucunda_veri_alamaz_ve_kayit_olusmaz(istemci, bilet_hekim, bilet45):
    istemci.get("/mock/enabiz/fhir/Patient/SNT-0045", headers=baslik(bilet_hekim))     # hekim bir kez bakar (engellenebilsin)
    assert istemci.put("/api/erisim/SNT-0045/engel/DR-1001", headers=baslik(bilet45)).status_code == 200
    try:
        once = istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()["hekim_islemleri"]
        for yol in ("/api/gecmis/SNT-0045", "/api/aile-gecmisi/SNT-0045", "/api/karar-destek/SNT-0045", "/api/analiz/SNT-0045"):
            r = istemci.get(yol, headers=baslik(bilet_hekim))
            assert r.status_code == 403, yol
            assert "SNT-0045" not in r.text.replace("Hasta, kayıtlarını", "")   # yanıtta veri yok
        sonra = istemci.get("/api/denetim/SNT-0045", headers=baslik(bilet45)).json()["hekim_islemleri"]
        # reddedilen istekler BAŞARILI erişim olarak kaydedilmez; yalnızca ayrı 'engellendi_*' işlem türüyle yazılır (Y1)
        yeni = sonra[:4]                       # en yeniden eskiye
        assert {i["islem"] for i in yeni} == {"engellendi_gecmis", "engellendi_aile_gecmisi",
                                              "engellendi_karar_destek", "engellendi_analiz"}
    finally:
        assert istemci.delete("/api/erisim/SNT-0045/engel/DR-1001", headers=baslik(bilet45)).status_code == 204


def test_onay_kaldirilinca_karar_destek_ailevi_icerik_vermez(istemci, bilet_hekim, db, onay_koru, tedavi_onayi_koru):
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)
        tedavi_onayi_koru(akraba, True)
    acik = istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet_hekim)).json()["bolumler"]
    assert any(m["metin"].startswith("Ailede ") for m in acik["tedavi_gecmisi_bulgulari"])
    onay_koru("SNT-0045", False)                     # hasta aile analizinden ayrılır
    kapali = istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet_hekim)).json()["bolumler"]
    assert not any(m["metin"].startswith("Ailede ") for m in kapali["tedavi_gecmisi_bulgulari"])
    assert any("G = 0" in m["metin"] for m in kapali["kalitsal_riskler"])
    ham = json.dumps(kapali, ensure_ascii=False)
    assert "ailede tedavi geçmişi paylaşan" not in ham
    # akrabaların tedavi onayı kalkınca da ailevi tedavi içeriği kalmaz
    onay_koru("SNT-0045", True)
    from sqlalchemy import select
    from app.modeller import Kisi
    aile_no = db.get(Kisi, "SNT-0045").aile_no
    for uye in db.scalars(select(Kisi.id).where(Kisi.aile_no == aile_no)):      # üretici bazı akrabalara tedavi onayı tohumlamıştır
        if uye != "SNT-0045":
            tedavi_onayi_koru(uye, False)
    son = istemci.get("/api/karar-destek/SNT-0045", headers=baslik(bilet_hekim)).json()["bolumler"]
    assert not any(m["metin"].startswith("Ailede ") for m in son["tedavi_gecmisi_bulgulari"])


def test_yeni_hastalik_katalogda_eklenince_analiz_kodu_degismeden_calisir():
    from app import hastalik_katalogu as hk
    from veri.gecmis_uret import ilac_uygun, profil_bul
    yeni = hk.HastalikTanimi("deneme_hastaligi", "Deneme hastalığı", ("Z99.1",), ("Z99",), "kronik", (30, 50), "Dahiliye",
                             hk.Izlem("sbp", -1, 7, 3.0, 130, 0), ("Deneme-ilaç",))
    assert gecmis.izlem_bul("Z99.1") is None and profil_bul("Z99.8") is None       # eklenmeden önce yok
    hk.kaydet(yeni)
    try:
        assert gecmis.izlem_bul("Z99.1") == {"test": "sbp", "yon": -1, "esik": 7}
        assert gecmis.izlem_bul("Z99.8")["esik"] == 7                              # açık ana kod → alt kod
        assert profil_bul("Z99.8")["seyir"] == "kronik" and ilac_uygun("Deneme-ilaç", "Z99.8")
        assert gecmis.izlem_bul("Z98.1") is None and not ilac_uygun("Deneme-ilaç", "Z98.1")   # komşu kod eşleşmez
    finally:
        hk.kaldir("deneme_hastaligi")
    assert gecmis.izlem_bul("Z99.1") is None


def test_katalogdaki_desteklenen_hastaliklar_ve_ilac_eslesmeleri():
    from app import hastalik_katalogu as hk
    anahtarlar = {h["anahtar"] for h in hk.desteklenen_hastaliklar()}
    assert {"hipertansiyon", "diyabet", "hiperlipidemi", "hipotiroidi", "astim"} <= anahtarlar
    assert hk.ilac_uygun("Ramipril", "I10") and not hk.ilac_uygun("Ramipril", "E11")
    assert hk.ilac_uygun("Metformin", "E11.9") and hk.ilac_uygun("Rosuvastatin", "E78.5")
    assert not hk.ilac_uygun("Metformin", None)


def test_kisisel_ve_ailevi_tedavi_gecmisi_ayri_bloklardir(istemci, bilet_hekim, onay_koru, tedavi_onayi_koru):
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0101", "SNT-0102", "SNT-0108", "SNT-0110"):
        onay_koru(akraba, True)
        tedavi_onayi_koru(akraba, True)
    kisisel = istemci.get("/api/gecmis/SNT-0045", headers=baslik(bilet_hekim)).json()
    aile = istemci.get("/api/aile-gecmisi/SNT-0045", headers=baslik(bilet_hekim)).json()
    i10 = next(g for g in aile["gruplar"] if g["icd"] == "I10")
    kisisel_i10 = next(b for b in kisisel["tedavi_analizi"] if b["icd"] == "I10")
    assert i10["hasta"]["donemler"] == kisisel_i10["donemler"]                    # hasta bloğu = kişisel geçmiş
    kisisel_ilaclar = {(d["ilac"], d["baslangic"]) for d in kisisel_i10["donemler"]}
    for r in i10["akrabalar"]:                                                     # akraba blokları kişisel dönemleri içermez
        assert not any((d["ilac"], d["baslangic"]) in kisisel_ilaclar for d in r["tedaviler"])
    assert i10["ozet"]["tedavi_donemi_sayisi"] == sum(len(r["tedaviler"]) for r in i10["akrabalar"])   # özet yalnızca akrabaları sayar


# ---------------- Simülasyon (mock) katmanı: node testi ---------------- #
def test_mock_gecmis_katmani_node_testi():
    import shutil
    import subprocess
    from pathlib import Path
    if not shutil.which("node"):
        import pytest
        pytest.skip("node yok")
    betik = Path(__file__).resolve().parents[2] / "frontend" / "tests" / "mock_gecmis_testi.js"
    s = subprocess.run(["node", str(betik)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    assert s.returncode == 0, s.stdout + s.stderr
    import re
    assert re.search(r"OK (\d+)/\1", s.stdout) and "OK 0/0" not in s.stdout  # ASCII işaretçi: konsol kod sayfasından bağımsız
