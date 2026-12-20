"""Duman testi: çalışan sunucuya gerçek istekler atar ve temel kuralları kontrol eder.

Ön koşul: veri üretilmiş (python -m veri.fabrika) ve sunucu çalışıyor (port 8000).
Çalıştırma (backend klasöründe):  python -m tests.duman_testi
Ek paket gerektirmez. Çıkış kodu: tüm testler geçerse 0, aksi halde 1.
"""
import json
import sys
import urllib.error
import urllib.request

# "localhost" yerine 127.0.0.1: Windows'ta Python önce IPv6 (::1) dener, sunucu yalnızca IPv4'te
# dinlediği için istek başına ~2 sn gecikme oluyordu.
ADRES = "http://127.0.0.1:8000"
sonuclar: list[tuple[bool, str]] = []


def iste(yol, govde=None, bilet=None, yontem=None):
    basliklar = {"Content-Type": "application/json"}
    if bilet:
        basliklar["Authorization"] = f"Bearer {bilet}"
    veri = json.dumps(govde).encode() if govde is not None else None
    istek = urllib.request.Request(ADRES + yol, data=veri, headers=basliklar, method=yontem)
    try:
        with urllib.request.urlopen(istek) as yanit:
            icerik = yanit.read()
            return yanit.status, json.loads(icerik) if icerik else None
    except urllib.error.HTTPError as e:
        icerik = e.read()
        return e.code, json.loads(icerik) if icerik else None


def kontrol(kosul, aciklama):
    sonuclar.append((bool(kosul), aciklama))


def birey_girisi(tc):
    _, k = iste("/mock/edevlet/authorize", {"tc": tc})
    _, b = iste("/mock/edevlet/token", {"code": k["code"]})
    return b["access_token"]


def main():
    # --- Giriş ---
    bilet45 = birey_girisi("00000000045")
    kontrol(iste("/api/ben", bilet=bilet45)[1]["kisi_id"] == "SNT-0045", "e-Devlet girişi: bilet doğru kişiye ait")
    _, k = iste("/mock/edevlet/authorize", {"tc": "00000000082"})
    iste("/mock/edevlet/token", {"code": k["code"]})
    kontrol(iste("/mock/edevlet/token", {"code": k["code"]})[0] == 400, "Yetkilendirme kodu tek kullanımlık")
    kontrol(iste("/mock/edevlet/authorize", {"tc": "123"})[0] == 422, "Hatalı T.C. biçimi reddedilir")
    kontrol(iste("/mock/edevlet/authorize", {"tc": "12345678901"})[0] == 404, "Kayıtta olmayan T.C. reddedilir")
    kontrol(iste("/mock/edevlet/authorize", {"tc": "00000010002"})[0] == 403, "Vefat etmiş kişi adına giriş yapılamaz")
    kontrol(iste("/api/ben", bilet="uydurma")[0] == 401, "Sahte bilet reddedilir")
    kontrol(iste("/api/hekim/giris", {"sicil": "DR-1001", "parola": "yanlis"})[0] == 401, "Hekim yanlış parola")
    hekim = iste("/api/hekim/giris", {"sicil": "DR-1001", "parola": "demo1234"})[1]["access_token"]
    bilet82 = birey_girisi("00000000082")
    kontrol(iste("/api/hekim/hasta-ara", {"tc": "00000010005"}, bilet=hekim)[1] == {"id": "SNT-10005"}, "Hekim T.C. ile (ilişkili) hasta bulur")
    kontrol(iste("/api/hekim/hasta-ara", {"tc": "00000010005"}, bilet=bilet45)[0] == 403, "Birey hasta arayamaz")
    kontrol(iste("/api/hekim/hasta-ara", {"tc": "00000010005"})[0] == 403, "Biletsiz hasta araması reddedilir")

    # --- Sağlık verisi yetkisi ---
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=SNT-0045")[0] == 401, "Biletsiz sağlık verisi okunamaz")
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=SNT-0045", bilet=bilet82)[0] == 403,
            "Birey başkasının sağlık verisini okuyamaz")
    kontrol(iste("/mock/edevlet/soyagaci?patient=SNT-0045", bilet=bilet82)[0] == 403, "Birey başkasının soy ağacını okuyamaz")

    # --- FHIR uç noktaları ve demo verisi (kişinin kendi bileti ile) ---
    durum, p = iste("/mock/enabiz/fhir/Patient/SNT-0045", bilet=bilet45)
    kontrol(durum == 200 and p["name"][0]["text"] == "Aytaç Demir" and p["deceasedBoolean"] is False,
            "Demo hasta kartı (Aytaç Demir, yaşıyor)")
    _, c = iste("/mock/enabiz/fhir/Condition?patient=SNT-0045", bilet=bilet45)
    kontrol(sorted(e["resource"]["code"]["coding"][0]["code"] for e in c["entry"]) == ["E78.0", "I10", "J06.9", "J45.9"],
            "Demo tanılar mock-data.js ile aynı")
    _, o = iste("/mock/enabiz/fhir/Observation?patient=SNT-0045&code=sbp", bilet=bilet45)
    kontrol([e["resource"]["valueQuantity"]["value"] for e in o["entry"]] == [152, 142, 134, 132],
            "Demo tansiyon serisi mock-data.js ile aynı")
    vq = o["entry"][0]["resource"]["valueQuantity"]
    kontrol(vq.get("system") == "http://unitsofmeasure.org" and vq.get("code") == "mm[Hg]", "Birim UCUM kodlu")
    _, d = iste("/mock/enabiz/fhir/Observation?patient=SNT-0082&code=62292-8", bilet=bilet82)
    kontrol(d["total"] == 3, "Tahlil LOINC koduyla aranabiliyor (D vitamini 62292-8)")
    kontrol(iste("/mock/enabiz/fhir/Patient/YOK", bilet=hekim)[0] == 404, "Olmayan hasta → 404")
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=YOK", bilet=hekim)[1]["total"] == 0, "Kayıt yoksa boş Bundle")

    # --- Aile onayı ve soy ağacı ---
    onceki = iste("/api/onay/aile/SNT-0045", bilet=bilet45)[1]["katiliyor"]
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, yontem="PUT")[0] == 401, "Biletsiz onay değişikliği reddedilir")
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": False}, bilet=bilet82, yontem="PUT")[0] == 403,
            "Başkasının onayı değiştirilemez")
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, bilet=hekim, yontem="PUT")[0] == 403,
            "Hekim hastanın onayını değiştiremez")
    kontrol(iste("/api/onay/aile/SNT-0045", bilet=hekim)[0] == 200, "Hekim onay durumunu okuyabilir")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, bilet=bilet45, yontem="PUT")
    _, s = iste("/mock/edevlet/soyagaci?patient=SNT-0045", bilet=bilet45)
    acik = sum("condition" in e["resource"] for e in s["entry"])
    kontrol(s["total"] == 13 and acik == 10, "Katılınca 13 akraba / 10 onaylı (demo ile aynı)")
    gizli = [e["resource"] for e in s["entry"] if "dataAbsentReason" in e["resource"]]
    kontrol(all(r["dataAbsentReason"]["coding"][0]["system"].endswith("history-absent-reason") for r in gizli),
            "Gizli akraba kodu doğru FHIR sisteminde (history-absent-reason)")
    kontrol(not any("name" in e["resource"] for e in s["entry"]), "Soy ağacında akraba adı yok")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": False}, bilet=bilet45, yontem="PUT")
    _, s = iste("/mock/edevlet/soyagaci?patient=SNT-0045", bilet=bilet45)
    kontrol(sum("condition" in e["resource"] for e in s["entry"]) == 0, "Katılmayan akrabalarının hastalığını göremez")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": onceki}, bilet=bilet45, yontem="PUT")   # eski hale getir

    # --- Hekim erişimi (e-Nabız modeli): görür, kaydedilir, hasta engelleyebilir ---
    iste("/api/erisim/SNT-0082/engel/DR-1001", bilet=bilet82, yontem="DELETE")   # önceki testten kalan engel varsa
    kontrol(iste("/mock/enabiz/fhir/Patient/SNT-0082", bilet=hekim)[0] == 200, "Hekim hastayı onay beklemeden açar")
    _, oz = iste("/api/erisim/SNT-0082", bilet=bilet82)
    kontrol(oz["kayitlar"] and oz["kayitlar"][0]["doktor"] == "Dr. Ayşe Kaya", "Hasta 'kim baktı' listesinde hekimi görür")
    kontrol(iste("/api/erisim/SNT-0082", bilet=hekim)[0] == 403, "Erişim listesini yalnızca hasta görür")
    kontrol(iste("/api/erisim/SNT-0082/engel/DR-1001", bilet=hekim, yontem="PUT")[0] == 403, "Hekim kendini engelleyemez/kaldıramaz")
    kontrol(iste("/api/erisim/SNT-0082/engel/DR-9999", bilet=bilet82, yontem="PUT")[0] == 404,
            "Hiç bakmamış hekim engellenemez (sicil doğrulaması)")
    kontrol(iste("/api/erisim/SNT-0082/engel/DR-1001", bilet=bilet82, yontem="PUT")[0] == 200, "Hasta hekimi engeller")
    durum, h = iste("/mock/enabiz/fhir/Condition?patient=SNT-0082", bilet=hekim)
    kontrol(durum == 403 and "kapatmış" in h["detail"], "Engellenen hekim veriyi göremez")
    kontrol(iste("/api/hekim/hasta-ara", {"tc": "00000000082"}, bilet=hekim)[0] == 403, "Engellenen hekim hastayı arayamaz")
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=SNT-0082", bilet=bilet82)[0] == 200, "Hasta kendi verisini görmeye devam eder")
    kontrol(iste("/api/erisim/SNT-0082/engel/DR-1001", bilet=bilet82, yontem="DELETE")[0] == 204, "Hasta engeli kaldırır")
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=SNT-0082", bilet=hekim)[0] == 200, "Engel kalkınca hekim yine görür")

    # --- Teşhis edilmemiş hastalık (veritabanından bir örnek seçilir) ---
    from sqlalchemy import select
    from app.modeller import GizliHastalik
    from app.veritabani import SessionLocal
    with SessionLocal() as db:
        ornek = db.scalar(select(GizliHastalik.kisi_id).where(GizliHastalik.hastalik == "diyabet").limit(1))
    _, c = iste(f"/mock/enabiz/fhir/Condition?patient={ornek}", bilet=hekim)
    kontrol(not any(e["resource"]["code"]["coding"][0]["code"] == "E11" for e in c["entry"]),
            "Teşhis edilmemiş diyabetlide E11 tanısı yok")
    _, o = iste(f"/mock/enabiz/fhir/Observation?patient={ornek}&code=hba1c", bilet=hekim)
    kontrol(o["entry"] and o["entry"][0]["resource"]["valueQuantity"]["value"] >= 6.0,
            "Teşhis edilmemiş diyabetlinin HbA1c'si yüksek")
    yollar = json.dumps(iste("/openapi.json")[1]["paths"])
    kontrol("gizli" not in yollar, "Teşhis edilmemiş hastalık bilgisi hiçbir uç noktada yok")

    # --- Yapay zekâ risk motoru: GET /api/analiz/{kisi_id} ---
    durum, a45 = iste("/api/analiz/SNT-0045", bilet=bilet45)
    kontrol(durum == 200 and 0 <= a45["saglik_izi_skoru"]["deger"] <= 100, "Analiz: kişi kendi analizini alır, Sağlık İzi Skoru 0-100")
    kontrol(iste("/api/analiz/SNT-0045")[0] == 401, "Analiz: biletsiz istek reddedilir (401)")
    kontrol(iste("/api/analiz/SNT-0045", bilet=bilet82)[0] == 403, "Analiz: birey başkasının analizini göremez (403)")
    kontrol(iste("/api/analiz/YOK", bilet=hekim)[0] == 404, "Analiz: olmayan hasta → 404")
    kontrol(iste("/api/analiz/SNT-0082", bilet=hekim)[0] == 200, "Analiz: hekim hastanın analizini alır")
    kontrol(sum(f["oran"] for f in a45["faktorler"]) == 100, "Analiz: SHAP faktör payları toplamı 100")
    kontrol("gizli" not in json.dumps(a45).lower(), "Analiz: teşhis edilmemiş hastalık bilgisi yanıtta yok")

    # --- Sonuç ---
    gecen = sum(g for g, _ in sonuclar)
    for g, a in sonuclar:
        print(("  GEÇTİ  " if g else "  KALDI  ") + a)
    print(f"\n{gecen}/{len(sonuclar)} test geçti")
    return 0 if gecen == len(sonuclar) else 1


if __name__ == "__main__":
    sys.exit(main())
