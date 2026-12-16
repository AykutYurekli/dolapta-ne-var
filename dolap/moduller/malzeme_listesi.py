# Malzeme listesi: stoğa sadece Malzeme tablosundaki adlar girebilir (yenisi admin panelinden eklenir).
# Önemli fonksiyonlar: malzeme_bul (büyük/küçük harf ve Türkçe karakter farkını yok sayar),
# oneriler (formlardaki datalist için).
from ..models import Malzeme, ad_duzenle, ad_gorunumu

# "sogan" yazınca "soğan" bulunsun diye Türkçe harfler sade karşılıklarına çevrilir
SADE_HARFLER = str.maketrans('çğıöşüâîû', 'cgiosuaiu')


def sadelestir(ad):
    """Adı karşılaştırma için sadeleştirir: '  SOĞAN ' -> 'sogan'."""
    ad = ' '.join(ad.split())   # fazla boşlukları at
    return ad_duzenle(ad).translate(SADE_HARFLER)


def malzeme_bul(ad):
    """Listeden adı uyan Malzeme'yi döndürür, yoksa None. Önce birebir, sonra sadeleştirilmiş ada bakar."""
    birebir = Malzeme.objects.filter(ad=ad_duzenle(ad)).first()
    if birebir is not None:
        return birebir
    aranan = sadelestir(ad)
    for malzeme in Malzeme.objects.order_by('ad'):
        if sadelestir(malzeme.ad) == aranan:
            return malzeme
    return None


def listede_yok_mesaji(ad):
    """Listede olmayan ad için gösterilecek hata yazısı."""
    return f"'{ad}' malzeme listesinde yok. Listeden bir malzeme seç."


def oneriler():
    """Datalist seçenekleri: [{'deger': 'Soğan', 'sade': 'sogan'}, ...].

    Tarayıcı yazılanı hem 'deger' hem 'sade' yazısında arar; böylece "sogan" yazınca "Soğan" önerilir.
    """
    sonuc = []
    for malzeme in Malzeme.objects.order_by('ad'):
        sonuc.append({'deger': ad_gorunumu(malzeme.ad), 'sade': sadelestir(malzeme.ad)})
    return sonuc
