"""Duman testi: çalışan sunucuya gerçek istekler atar ve temel kuralları kontrol eder.

Ön koşul: veri üretilmiş (python -m veri.fabrika) ve sunucu çalışıyor (port 8000).
Çalıştırma (backend klasöründe):  python -m tests.duman_testi
Ek paket gerektirmez. Çıkış kodu: tüm testler geçerse 0, aksi halde 1.
"""
import json
import sys
import urllib.error
import urllib.request

ADRES = "http://localhost:8000"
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
    # --- FHIR uç noktaları ve demo verisi ---
    durum, p = iste("/mock/enabiz/fhir/Patient/SNT-0045")
    kontrol(durum == 200 and p["name"][0]["text"] == "Aytaç Demir" and p["deceasedBoolean"] is False,
            "Demo hasta kartı (Aytaç Demir, yaşıyor)")
    kontrol(iste("/mock/enabiz/fhir/Patient/YOK")[0] == 404, "Olmayan hasta → 404")
    _, c = iste("/mock/enabiz/fhir/Condition?patient=SNT-0045")
    kontrol(sorted(e["resource"]["code"]["coding"][0]["code"] for e in c["entry"]) == ["E78.0", "I10", "J06.9", "J45.9"],
            "Demo tanılar mock-data.js ile aynı")
    _, o = iste("/mock/enabiz/fhir/Observation?patient=SNT-0045&code=sbp")
    kontrol([e["resource"]["valueQuantity"]["value"] for e in o["entry"]] == [152, 142, 134, 132],
            "Demo tansiyon serisi mock-data.js ile aynı")
    vq = o["entry"][0]["resource"]["valueQuantity"]
    kontrol(vq.get("system") == "http://unitsofmeasure.org" and vq.get("code") == "mm[Hg]", "Birim UCUM kodlu")
    _, d = iste("/mock/enabiz/fhir/Observation?patient=SNT-0082&code=62292-8")
    kontrol(d["total"] == 3, "Tahlil LOINC koduyla aranabiliyor (D vitamini 62292-8)")
    kontrol(iste("/mock/enabiz/fhir/Condition?patient=YOK")[1]["total"] == 0, "Kayıt yoksa boş Bundle")

    # --- Giriş ---
    bilet45 = birey_girisi("00000000045")
    kontrol(iste("/api/ben", bilet=bilet45)[1]["kisi_id"] == "SNT-0045", "e-Devlet girişi: bilet doğru kişiye ait")
    _, k = iste("/mock/edevlet/authorize", {"tc": "00000000082"})
    iste("/mock/edevlet/token", {"code": k["code"]})
    kontrol(iste("/mock/edevlet/token", {"code": k["code"]})[0] == 400, "Yetkilendirme kodu tek kullanımlık")
    kontrol(iste("/mock/edevlet/authorize", {"tc": "123"})[0] == 422, "Hatalı T.C. biçimi reddedilir")
    kontrol(iste("/mock/edevlet/authorize", {"tc": "12345678901"})[0] == 404, "Kayıtta olmayan T.C. reddedilir")
    kontrol(iste("/api/ben", bilet="uydurma")[0] == 401, "Sahte bilet reddedilir")
    kontrol(iste("/api/hekim/giris", {"sicil": "DR-1001", "parola": "yanlis"})[0] == 401, "Hekim yanlış parola")
    hekim = iste("/api/hekim/giris", {"sicil": "DR-1001", "parola": "demo1234"})[1]["access_token"]
    kontrol(iste("/api/hekim/hasta-ara?tc=00000010051", bilet=hekim)[1] == {"id": "SNT-10051"}, "Hekim T.C. ile hasta bulur")
    kontrol(iste("/api/hekim/hasta-ara?tc=00000010051", bilet=bilet45)[0] == 403, "Birey hasta arayamaz")
    kontrol(iste("/api/hekim/hasta-ara?tc=00000010051")[0] == 403, "Biletsiz hasta araması reddedilir")

    # --- Aile onayı ve soy ağacı ---
    onceki = iste("/api/onay/aile/SNT-0045", bilet=bilet45)[1]["katiliyor"]
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, yontem="PUT")[0] == 401, "Biletsiz onay değişikliği reddedilir")
    bilet82 = birey_girisi("00000000082")
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": False}, bilet=bilet82, yontem="PUT")[0] == 403,
            "Başkasının onayı değiştirilemez")
    kontrol(iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, bilet=hekim, yontem="PUT")[0] == 403,
            "Hekim hastanın onayını değiştiremez")
    kontrol(iste("/api/onay/aile/SNT-0045", bilet=hekim)[0] == 200, "Hekim onay durumunu okuyabilir")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": True}, bilet=bilet45, yontem="PUT")
    _, s = iste("/mock/edevlet/soyagaci?patient=SNT-0045")
    acik = sum("condition" in e["resource"] for e in s["entry"])
    kontrol(s["total"] == 13 and acik == 10, "Katılınca 13 akraba / 10 onaylı (demo ile aynı)")
    gizli = [e["resource"] for e in s["entry"] if "dataAbsentReason" in e["resource"]]
    kontrol(all(r["dataAbsentReason"]["coding"][0]["system"].endswith("history-absent-reason") for r in gizli),
            "Gizli akraba kodu doğru FHIR sisteminde (history-absent-reason)")
    kontrol(not any("name" in e["resource"] for e in s["entry"]), "Soy ağacında akraba adı yok")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": False}, bilet=bilet45, yontem="PUT")
    _, s = iste("/mock/edevlet/soyagaci?patient=SNT-0045")
    kontrol(sum("condition" in e["resource"] for e in s["entry"]) == 0, "Katılmayan akrabalarının hastalığını göremez")
    iste("/api/onay/aile/SNT-0045", {"katiliyor": onceki}, bilet=bilet45, yontem="PUT")   # eski hale getir

    # --- Hekim erişimi (yetki kuralları) ---
    kontrol(iste("/api/erisim/SNT-0082", {"talepNo": "t1"}, bilet=bilet82, yontem="POST")[0] == 403,
            "Birey erişim talebi açamaz")
    durum, e = iste("/api/erisim/SNT-0082", {"talepNo": "t1", "doktor": "Sahte Ad"}, bilet=hekim, yontem="POST")
    kontrol(durum == 200 and e["doktor"] == "Dr. Ayşe Kaya", "Talepteki doktor adı istemciden değil girişten alınır")
    kontrol(iste("/api/erisim/SNT-0082", {"onay": True}, bilet=hekim, yontem="PUT")[0] == 403, "Hekim kendi talebini onaylayamaz")
    kontrol(iste("/api/erisim/SNT-0082", {"onay": True}, bilet=bilet82, yontem="PUT")[1]["durum"] == "onaylandi",
            "Hasta talebi onaylar")
    kontrol(iste("/api/erisim/SNT-0082", bilet=hekim, yontem="DELETE")[0] == 204, "Erişim kaldırılabilir")

    # --- Teşhis edilmemiş hastalık (veritabanından bir örnek seçilir) ---
    from sqlalchemy import select
    from app.modeller import GizliHastalik
    from app.veritabani import SessionLocal
    with SessionLocal() as db:
        ornek = db.scalar(select(GizliHastalik.kisi_id).where(GizliHastalik.hastalik == "diyabet").limit(1))
    _, c = iste(f"/mock/enabiz/fhir/Condition?patient={ornek}")
    kontrol(not any(e["resource"]["code"]["coding"][0]["code"] == "E11" for e in c["entry"]),
            "Teşhis edilmemiş diyabetlide E11 tanısı yok")
    _, o = iste(f"/mock/enabiz/fhir/Observation?patient={ornek}&code=hba1c")
    kontrol(o["entry"] and o["entry"][0]["resource"]["valueQuantity"]["value"] >= 6.0,
            "Teşhis edilmemiş diyabetlinin HbA1c'si yüksek")
    yollar = json.dumps(iste("/openapi.json")[1]["paths"])
    kontrol("gizli" not in yollar, "Teşhis edilmemiş hastalık bilgisi hiçbir uç noktada yok")

    # --- Vefat ---
    durum, v = iste("/mock/edevlet/authorize", {"tc": "00000010002"})
    kontrol(durum == 403, "Vefat etmiş kişi adına giriş yapılamaz")

    # --- Sonuç ---
    gecen = sum(g for g, _ in sonuclar)
    for g, a in sonuclar:
        print(("  GEÇTİ  " if g else "  KALDI  ") + a)
    print(f"\n{gecen}/{len(sonuclar)} test geçti")
    return 0 if gecen == len(sonuclar) else 1


if __name__ == "__main__":
    sys.exit(main())
