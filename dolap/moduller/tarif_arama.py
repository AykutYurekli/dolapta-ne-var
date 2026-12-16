# Tarifler sayfasındaki arama kutusu ve kategori filtresi.
# Önemli fonksiyonlar: arama_uyuyor_mu (tek tarif), tarifleri_filtrele (liste).
# Arama tarif adında, açıklamasında ve malzeme adlarında yapılır ("yumurta" -> yumurtalı tarifler).
# Küçük/büyük harf Türkçe kurallarıyla eşitlenir (İ -> i, I -> ı); bu yüzden veritabanında değil Python'da filtrelenir.
from ..models import ad_duzenle


def arama_uyuyor_mu(tarif, arama):
    """Aranan kelime tarifin adında, açıklamasında ya da bir malzemesinin adında geçiyorsa True."""
    aranan = ad_duzenle(arama)
    if aranan == '':
        return True   # boş arama her tarife uyar

    if aranan in ad_duzenle(tarif.ad):
        return True
    if aranan in ad_duzenle(tarif.aciklama):
        return True
    for tarif_malzemesi in tarif.malzemeler.all():
        if aranan in tarif_malzemesi.malzeme.ad:   # malzeme adları zaten küçük harfle kayıtlı
            return True
    return False


def tarifleri_filtrele(tarifler, arama='', kategori=''):
    """Arama ve kategoriye uyan tarifleri liste olarak döndürür. İkisi de boşsa hepsi döner."""
    sonuc = []
    for tarif in tarifler:
        if kategori != '' and tarif.kategori != kategori:
            continue
        if not arama_uyuyor_mu(tarif, arama):
            continue
        sonuc.append(tarif)
    return sonuc
