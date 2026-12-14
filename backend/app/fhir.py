"""Veritabanı satırlarını HL7 FHIR R4 JSON'a çevirir.

Alan adları frontend/API-SOZLESMESI.md ile uyumludur. Kodlama sistemleri: ICD-10 (tanı),
LOINC (tahlil), UCUM (birim), HL7 terminology (durum kodları).
"""
from .modeller import Alerji, Ilac, Kisi, Tahlil, Tani
from .testler import TESTLER, UCUM

ICD10 = "http://hl7.org/fhir/sid/icd-10"
SENTETIK_ETIKET = {"meta": {"tag": [{"system": "https://saglikizi.demo/etiket", "code": "sentetik",
                                     "display": "Uydurma (sentetik) kayıt"}]}}


def bundle(kaynaklar: list[dict]) -> dict:
    return {
        "resourceType": "Bundle",
        "type": "searchset",
        "total": len(kaynaklar),
        "entry": [{"resource": k} for k in kaynaklar],
    }


def hasta(k: Kisi) -> dict:
    return {
        "resourceType": "Patient",
        "id": k.id,
        **SENTETIK_ETIKET,
        "identifier": [{"system": "https://saglikizi.demo/sentetik-kimlik", "value": k.tc}],
        "name": [{"text": f"{k.ad} {k.soyad}", "given": [k.ad], "family": k.soyad}],
        "gender": k.cinsiyet,
        "birthDate": k.dogum_tarihi.isoformat(),
        "deceasedBoolean": bool(k.vefat),
    }


def tani(t: Tani) -> dict:
    return {
        "resourceType": "Condition",
        "id": f"tani-{t.id}",
        "clinicalStatus": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": t.klinik_durum}]},
        "verificationStatus": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status", "code": t.dogrulama}]},
        "code": {"coding": [{"system": ICD10, "code": t.icd_kodu, "display": t.ad}], "text": t.ad},
        "subject": {"reference": f"Patient/{t.kisi_id}"},
    }


def ilac(i: Ilac) -> dict:
    kaynak = {
        "resourceType": "MedicationStatement",
        "id": f"ilac-{i.id}",
        "status": i.durum,
        "medicationCodeableConcept": {"text": i.ad},
        "subject": {"reference": f"Patient/{i.kisi_id}"},
    }
    if i.doz:
        kaynak["dosage"] = [{"text": i.doz}]
    return kaynak


def alerji(a: Alerji) -> dict:
    return {
        "resourceType": "AllergyIntolerance",
        "id": f"alerji-{a.id}",
        "verificationStatus": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
            "code": "confirmed"}]},
        "code": {"text": a.ad},
        "patient": {"reference": f"Patient/{a.kisi_id}"},
    }


def tahlil(t: Tahlil) -> dict:
    """Observation: bir ölçüm sonucu. LOINC kodunun yanında frontend'in kullandığı kısa kod da var."""
    loinc, ad, birim, alt, ust, kategori = TESTLER[t.test]
    kaynak = {
        "resourceType": "Observation",
        "id": f"tahlil-{t.id}",
        "status": "final",
        "category": [{"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": kategori}]}],
        "code": {"coding": [{"system": "http://loinc.org", "code": loinc, "display": ad},
                            {"system": "https://saglikizi.demo/test", "code": t.test}],
                 "text": ad},
        "subject": {"reference": f"Patient/{t.kisi_id}"},
        "effectiveDateTime": t.tarih.isoformat(),
        "valueQuantity": {"value": t.deger, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]},
    }
    aralik = {}
    if alt is not None:
        aralik["low"] = {"value": alt, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]}
    if ust is not None:
        aralik["high"] = {"value": ust, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]}
    if aralik:
        kaynak["referenceRange"] = [aralik]
        if (alt is not None and t.deger < alt) or (ust is not None and t.deger > ust):
            kaynak["interpretation"] = [{"coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                "code": "H" if ust is not None and t.deger > ust else "L"}]}]
    return kaynak


def aile_oykusu(hasta_id: str, derece: int, onayli: bool, icd_kodlari: list[str]) -> dict:
    """Akrabanın ADI ve YAKINLIK ADI (anne, amca...) bilerek gönderilmez: yalnızca derece.
    Akraba aile analizine katılmıyorsa tanıları da gönderilmez (withheld)."""
    kaynak = {
        "resourceType": "FamilyMemberHistory",
        "status": "completed",
        "patient": {"reference": f"Patient/{hasta_id}"},
        "relationship": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/v3-RoleCode", "code": "FAMMEMB"}]},
        "extension": [{"url": "https://saglikizi.demo/akrabalik-derecesi", "valueInteger": derece}],
    }
    if onayli:
        kaynak["condition"] = [{"code": {"coding": [{"system": ICD10, "code": k}]}} for k in icd_kodlari]
    else:
        # "withheld" FamilyMemberHistory'ye özgü history-absent-reason sistemindedir (data-absent-reason'da yok)
        kaynak["dataAbsentReason"] = {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/history-absent-reason", "code": "withheld",
            "display": "Information Withheld"}]}
    return kaynak
