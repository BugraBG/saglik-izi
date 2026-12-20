"""Simülasyon (USE_MOCK_DATA=true) için frontend/js/mock-gecmis-veri.js üretir (mantık: mock-gecmis.js): demo hastaların sağlık geçmişi ve aile tedavi verisi.

Çalıştırma (backend klasöründe, geliştirme veritabanında):  python -m veri.mock_gecmis_aktar
Dosya, backend ile AYNI hesaplamadan (app/gecmis.py) çıkar; böylece simülasyon ve canlı mod aynı sayıları gösterir.
Akraba satırlarında kişi kimliği YOKTUR; yalnızca opaklaştırılmış anahtar `_k` (tuzlu FNV-1a özeti) vardır. Simülasyon, onay durumunu (localStorage)
uygulayabilmek için bu anahtarı kendi bildiği kimliklerin aynı özetiyle eşleştirir (mock-gecmis.js: ozet()). Bu, tarayıcıda çalışan bir
SİMÜLASYONDUR ve bir güvenlik sınırı değildir; gerçek koruma canlı moddaki backend yetkilendirmesindedir.
"""
import json
from pathlib import Path

from app import gecmis
from app.veritabani import SessionLocal

HEDEF = Path(__file__).resolve().parents[2] / "frontend" / "js" / "mock-gecmis-veri.js"
HASTALAR = ["SNT-0045", "SNT-0082"]


def ozet(kimlik: str) -> str:
    """mock-gecmis.js içindeki ozet() ile AYNI: tuzlu FNV-1a (32 bit) — kimliği düz metin olarak veri dosyasına yazmamak için."""
    h = 0x811C9DC5
    for b in ("si-mock:" + kimlik).encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def uret() -> str:
    veri = {}
    with SessionLocal() as db:
        for kid in HASTALAR:
            aile = gecmis.aile_gecmisi(db, kid, _onaylari_yoksay=True)
            for g in aile["gruplar"]:
                for r in g["akrabalar"]:
                    r["_k"] = ozet(r.pop("_id"))
            veri[kid] = {"gecmis": gecmis.kisi_gecmisi(db, kid), "aile": aile}
    govde = json.dumps(veri, ensure_ascii=False, indent=1)
    return ("/* OTOMATİK ÜRETİLDİ: backend/veri/mock_gecmis_aktar.py. Elle düzenlemeyin. Tüm veriler SENTETİKTİR. */\n"
            "window.SaglikIziGecmisVerisi = " + govde + ";\n")


if __name__ == "__main__":
    HEDEF.write_text(uret(), encoding="utf-8")
    print("Yazıldı:", HEDEF)
