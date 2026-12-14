"""Sentetik kişiler için gerçekçi Türkçe isim ve soyadı listeleri.

İsimler DOĞUM DÖNEMİNE göre seçilir: 1950 doğumlu birine "Fatma/Mehmet",
2015 doğumlu birine "Elif/Yusuf" gibi o kuşakta yaygın isimler gelir.
Kaynak: TÜİK Nüfus İstatistikleri Portalı (nip.tuik.gov.tr), 2025 verisi.
  - 2010 sonrası doğanların isimleri ve ilk 30 soyadı: TÜİK tablolarından birebir.
  - Daha eski kuşaklar: portal yıl bazında isim tablosunu yalnızca 2018'den beri verdiği
    için, dönemin bilinen yaygın isimlerinden derlenmiştir (genel eğilim, birebir sıra değil).
Ad + soyad birleşimleri rastgeledir, gerçek kişilerle eşleşme amaçlanmaz.
"""

# (dönemin son doğum yılı, erkek isimleri, kadın isimleri)
DONEMLER = [
    (1959,
     ["Mehmet", "Ahmet", "Mustafa", "Ali", "Hüseyin", "Hasan", "İbrahim", "İsmail", "Osman", "Halil",
      "Süleyman", "Ramazan", "Abdullah", "Mahmut", "Yusuf", "Bekir", "Recep", "Salih", "Kemal", "Yaşar"],
     ["Fatma", "Ayşe", "Emine", "Hatice", "Zeynep", "Şerife", "Elif", "Meryem", "Hanife", "Sultan",
      "Zehra", "Havva", "Hacer", "Fadime", "Hanım", "Döndü", "Saniye", "Nuriye", "Hayriye", "Naciye"]),
    (1979,
     ["Mehmet", "Mustafa", "Ahmet", "Ali", "Hüseyin", "Hasan", "İbrahim", "Murat", "İsmail", "Osman",
      "Yusuf", "Ömer", "Kadir", "Metin", "Kemal", "Orhan", "Erol", "Levent", "Cengiz", "Halil"],
     ["Fatma", "Ayşe", "Emine", "Hatice", "Zeynep", "Elif", "Meryem", "Gülsüm", "Sevgi", "Hülya",
      "Nurcan", "Songül", "Sevim", "Aynur", "Serpil", "Filiz", "Gülay", "Nermin", "Yeter", "Ayten"]),
    (1999,
     ["Mehmet", "Mustafa", "Ahmet", "Murat", "Ali", "Hüseyin", "Emre", "Hakan", "Serkan", "Fatih",
      "Burak", "Gökhan", "Volkan", "Onur", "Uğur", "Yusuf", "Ömer", "Kerem", "Tolga", "Cem"],
     ["Ayşe", "Fatma", "Elif", "Zeynep", "Özlem", "Esra", "Merve", "Yasemin", "Emine", "Derya",
      "Gamze", "Tuğba", "Seda", "Ebru", "Sibel", "Burcu", "Pınar", "Aslı", "Gizem", "Büşra"]),
    (2009,
     ["Mehmet", "Mustafa", "Ahmet", "Yusuf", "Emre", "Burak", "Enes", "Furkan", "Eren", "Berkay",
      "Muhammed", "Ömer", "Hüseyin", "Batuhan", "Oğuzhan", "Kaan", "Mert", "Can", "Yiğit", "Arda"],
     ["Zeynep", "Elif", "Merve", "Büşra", "Kübra", "Esra", "İrem", "Ece", "Dilara", "Melike",
      "Sude", "Ecem", "Beyza", "Rabia", "Şevval", "Selin", "Yağmur", "Gizem", "Cansu", "Damla"]),
    # 2010 sonrası: TÜİK 2025 en çok verilen bebek isimleri, ilk 20
    (9999,
     ["Alparslan", "Göktuğ", "Metehan", "Yusuf", "Kerem", "Miran", "Ömer Asaf", "Ömer", "Atlas", "Aras",
      "Miraç", "Aslan", "Kuzey", "Poyraz", "Alperen", "Yiğit", "Eymen", "Aybars", "Ali Asaf", "Çınar"],
     ["Alya", "Defne", "Gökçe", "Zeynep", "Asel", "Umay", "Asya", "Elisa", "İnci", "Duru",
      "Elif", "Zümra", "Mihra", "Miray", "Lina", "Eflin", "Güneş", "Ela", "Meryem", "Eylül"]),
]

# TÜİK 2025 en çok kullanılan 30 soyadı → taşıyan kişi sayısı = seçilme ağırlığı
# (Yılmaz, Aktaş'tan ~5 kat sık çıkar)
_TUIK_ILK_30 = {
    "Yılmaz": 1177896, "Kaya": 899722, "Demir": 876934, "Çelik": 717655, "Yıldız": 697080,
    "Şahin": 688214, "Yıldırım": 666723, "Öztürk": 586831, "Aydın": 581387, "Özdemir": 556378,
    "Arslan": 521149, "Doğan": 485906, "Kılıç": 450572, "Aslan": 409459, "Çetin": 345329,
    "Kara": 290024, "Kurt": 289723, "Koç": 286207, "Polat": 273871, "Şimşek": 253543,
    "Korkmaz": 250142, "Özkan": 245254, "Yavuz": 236317, "Çakır": 235286, "Özcan": 233820,
    "Erdoğan": 233535, "Can": 230085, "Acar": 228386, "Güneş": 227203, "Aktaş": 222711,
}
# Çeşitlilik için ilk 30'un hemen altındaki yaygın soyadları; TÜİK sayısı alınmadığından
# 30. sıranın biraz altında sabit, temsili ağırlık verildi
_DIGER = ["Şen", "Güler", "Yalçın", "Bozkurt", "Bulut", "Keskin", "Ünal", "Turan", "Gül", "Özer",
          "Işık", "Kaplan", "Avcı", "Sarı", "Tekin", "Taş", "Köse", "Yüksel", "Ateş", "Aksoy",
          "Karaca", "Uçar", "Coşkun", "Duman", "Tunç", "Erdem", "Altun", "Kocabaş", "Sevim", "Önal"]
SOYADLARI = {**_TUIK_ILK_30, **{s: 150_000 for s in _DIGER}}
_SOYAD_LISTE, _SOYAD_AGIRLIK = list(SOYADLARI), list(SOYADLARI.values())


def ad_sec(rnd, cinsiyet: str, dogum_yili: int) -> str:
    for son_yil, erkek, kadin in DONEMLER:
        if dogum_yili <= son_yil:
            return rnd.choice(erkek if cinsiyet == "male" else kadin)
    raise ValueError(dogum_yili)


def soyad_sec(rnd) -> str:
    return rnd.choices(_SOYAD_LISTE, weights=_SOYAD_AGIRLIK)[0]
