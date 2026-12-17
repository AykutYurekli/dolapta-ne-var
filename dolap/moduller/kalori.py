# Kalori hesabı: miktarı grama çevirip 100 g kalorisiyle çarpar.
# Önemli fonksiyonlar: tahmini_kalori (tek kalem), toplam_kalori (liste), tarif_kalorisi (bir yemek).
# Kalori verisi yoksa None döner; ekranda "veri yok" yazılır.
from . import birimler, porsiyon


def tahmini_kalori(malzeme, miktar, birim):
    """Miktarın tahmini kcal değerini tam sayı olarak döndürür. Veri yoksa None."""
    if not malzeme.kalori_100g or malzeme.kalori_100g <= 0:
        return None
    try:
        gram = birimler.gram_cinsinden(malzeme, miktar, birim)
    except ValueError:
        return None   # adetin gramı bilinmiyor
    return round(gram * malzeme.kalori_100g / 100)


def toplam_kalori(kalemler):
    """Stok kalemlerinin tahmini kcal toplamı. Verisi olmayanlar toplama girmez."""
    toplam = 0
    for kalem in kalemler:
        kcal = tahmini_kalori(kalem.malzeme, kalem.miktar, kalem.birim)
        if kcal is not None:
            toplam = toplam + kcal
    return toplam


def tarif_kalorisi(tarif, kisi=None):
    """Tarifin bütün malzemelerinin tahmini kcal toplamı (kisi verilirse o kadar kişilik).

    Verisi olmayan malzeme toplama girmez.
    """
    toplam = 0
    for satir in porsiyon.olcekli_malzemeler(tarif, kisi):
        kcal = tahmini_kalori(satir['malzeme'], satir['miktar'], satir['birim'])
        if kcal is not None:
            toplam = toplam + kcal
    return toplam
