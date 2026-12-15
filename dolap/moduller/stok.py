# Stok işlemleri: ekle, listele, güncelle, sil.
# Önemli fonksiyon: stoga_ekle (aynı malzeme varsa miktarı toplar, yeni kayıt açmaz).
# Hatalı giriş olursa ValueError fırlatır; mesajı Türkçedir, view kullanıcıya gösterir.
from ..models import BIRIM_SECENEKLERI, Malzeme, StokKalemi, ad_duzenle
from . import birimler

GECERLI_BIRIMLER = [secenek[0] for secenek in BIRIM_SECENEKLERI]


def _kontrol_et(miktar, birim):
    """Miktar sıfırdan büyük ve birim geçerli mi diye bakar."""
    if miktar <= 0:
        raise ValueError('Miktar sıfırdan büyük olmalı.')
    if birim not in GECERLI_BIRIMLER:
        raise ValueError('Birim "adet" veya "gram" olmalı.')


def stoga_ekle(malzeme_adi, miktar, birim):
    """Malzemeyi stoğa ekler. Zaten varsa miktarı toplar. Bilinmeyen malzemeyse yenisini oluşturur."""
    _kontrol_et(miktar, birim)
    ad = ad_duzenle(malzeme_adi)
    if ad == '':
        raise ValueError('Malzeme adı boş olamaz.')

    malzeme, yeni_mi = Malzeme.objects.get_or_create(ad=ad, defaults={'varsayilan_birim': birim})

    try:
        kalem = StokKalemi.objects.get(malzeme=malzeme)
    except StokKalemi.DoesNotExist:
        return StokKalemi.objects.create(malzeme=malzeme, miktar=miktar, birim=birim)

    # Zaten stokta: eklenen miktarı stoğun birimine çevirip topla
    eklenecek = birimler.birime_cevir(malzeme, miktar, birim, kalem.birim)
    kalem.miktar = kalem.miktar + eklenecek
    kalem.save()
    return kalem


def stok_listesi():
    """Stoktaki tüm kalemleri malzeme adına göre sıralı döndürür."""
    return StokKalemi.objects.select_related('malzeme').order_by('malzeme__ad')


def stok_guncelle(kalem, miktar, birim):
    """Bir stok kaleminin miktarını ve birimini kullanıcının girdiği değerlerle değiştirir."""
    _kontrol_et(miktar, birim)
    kalem.miktar = miktar
    kalem.birim = birim
    kalem.save()
    return kalem


def stok_sil(kalem):
    """Stok kalemini siler (malzeme tanımı silinmez)."""
    kalem.delete()
