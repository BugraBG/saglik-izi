"""Akrabalık derecesi: iki kişinin ortak ataları üzerinden genetik yakınlık.

frontend/js/mock-data.js içindeki akrabalikDerecesi() ile aynı mantık:
  katsayı 1/2 → 1. derece (anne, baba, kardeş, çocuk)
  katsayı 1/4 → 2. derece (dede, nine, amca, hala, teyze, dayı)
  katsayı 1/8 → 3. derece (kuzen)
"""
import math

# agac: kişi kimliği → (anne kimliği, baba kimliği)
Agac = dict[str, tuple[str | None, str | None]]


def _atalar(agac: Agac, kisi: str | None, uzaklik: int = 0, liste=None):
    """Kişinin kendisi + tüm ataları, her biri kaç kuşak yukarıda olduğuyla."""
    if liste is None:
        liste = []
    if not kisi or kisi not in agac:
        return liste
    liste.append((kisi, uzaklik))
    anne, baba = agac[kisi]
    _atalar(agac, anne, uzaklik + 1, liste)
    _atalar(agac, baba, uzaklik + 1, liste)
    return liste


def derece(agac: Agac, a: str, b: str) -> int | None:
    xa = _atalar(agac, a)
    xb = _atalar(agac, b)
    ortak = [(i, n + m) for i, n in xa for j, m in xb if i == j]
    # Daha yakın bir ortak atanın üzerinden geçen yollar iki kez sayılmaz
    secili = [
        (i, n) for i, n in ortak
        if not any(
            alt != i and altn < n and any(x == i for x, _ in _atalar(agac, alt))
            for alt, altn in ortak
        )
    ]
    katsayi = sum(0.5 ** n for _, n in secili)
    return round(math.log2(1 / katsayi)) if katsayi else None
