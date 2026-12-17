# Alışveriş listesi: ürün ekle (aynı malzeme varsa miktarı topla), işaretle, sil ve "alınanları dolaba ekle".
# Önemli fonksiyonlar: listeye_ekle (tek ürün), eksikleri_listeye_ekle (tarifin eksikleri),
# alinanlari_dolaba_ekle (işaretlileri stoğa taşır; ya hepsi taşınır ya hiçbiri).
# Not: alisveris.py "akıllı öneriyi" hesaplar; bu dosya kullanıcının kendi listesini yönetir.
# Hatalı giriş olursa ValueError fırlatır; mesajı Türkçedir, view kullanıcıya gösterir.
from django.db import transaction

from ..models import AlisverisKalemi, Malzeme, ad_gorunumu
from . import birimler, stok, tarif_eslestirme


def kalemler():
    """Listedeki ürünleri döndürür: önce alınmamışlar, sonra alınanlar; her grup kendi içinde ada göre."""
    return AlisverisKalemi.objects.select_related('malzeme').order_by('alindi', 'malzeme__ad')


def kalem_sayisi():
    """Listedeki toplam ürün sayısı (ana sayfadaki "listede X ürün" kartı için)."""
    return AlisverisKalemi.objects.count()


def listeye_ekle(malzeme, miktar, birim):
    """Malzemeyi listeye ekler. Listede zaten varsa yeni satır açmaz, miktarı toplar."""
    stok._kontrol_et(miktar, birim)   # miktar > 0 ve birim geçerli mi (stok modülündeki kontrol)

    try:
        kalem = AlisverisKalemi.objects.get(malzeme=malzeme)
    except AlisverisKalemi.DoesNotExist:
        return AlisverisKalemi.objects.create(malzeme=malzeme, miktar=miktar, birim=birim)

    # Zaten listede: eklenen miktarı satırın birimine (gram üzerinden) çevirip topla
    eklenecek = birimler.birime_cevir(malzeme, miktar, birim, kalem.birim)
    kalem.miktar = round(kalem.miktar + eklenecek, 6)   # 0.30000000004 gibi kalıntıları temizle
    kalem.save()
    return kalem


def coklu_listeye_ekle(satirlar):
    """[{'malzeme': Malzeme, 'miktar', 'birim'}, ...] listesini ekler. Ya hepsi eklenir ya hiçbiri."""
    with transaction.atomic():
        for satir in satirlar:
            try:
                listeye_ekle(satir['malzeme'], satir['miktar'], satir['birim'])
            except ValueError as hata:
                raise ValueError(f'{ad_gorunumu(satir["malzeme"].ad)}: {hata}')
    return len(satirlar)


def eksikleri_listeye_ekle(tarif, kisi=None):
    """Tarifin stokta yetmeyen malzemelerini (kişi sayısına göre) listeye ekler. Eklenen ürün sayısını döndürür."""
    eksikler = tarif_eslestirme.eksikleri_bul(tarif, stok.stok_sozlugu(), kisi)
    satirlar = []
    for eksik in eksikler:
        malzeme = Malzeme.objects.get(ad=eksik['ad'])
        satirlar.append({'malzeme': malzeme, 'miktar': eksik['eksik'], 'birim': eksik['birim']})
    return coklu_listeye_ekle(satirlar)


def isaretle(kalem):
    """Ürünün "alındı" işaretini tersine çevirir (işaretliyse kaldırır, değilse koyar)."""
    kalem.alindi = not kalem.alindi
    kalem.save()
    return kalem


def sil(kalem):
    """Ürünü listeden siler."""
    kalem.delete()


def alinanlari_dolaba_ekle():
    """İşaretli ürünleri stoğa ekler ve listeden siler. Eklenen ürün sayısını döndürür.

    Hepsi tek transaction içindedir: bir ürün hata verirse (örn. gramajı bilinmeyen malzemede birim farkı)
    ValueError fırlar ve o ana kadar eklenenler geri alınır; liste de olduğu gibi kalır.
    """
    alinanlar = list(AlisverisKalemi.objects.filter(alindi=True).select_related('malzeme').order_by('malzeme__ad'))
    if len(alinanlar) == 0:
        raise ValueError('İşaretli ürün yok. Önce aldığın ürünlerin kutusunu işaretle.')

    with transaction.atomic():
        for kalem in alinanlar:
            try:
                stok.stoga_ekle(kalem.malzeme.ad, kalem.miktar, kalem.birim)
            except ValueError as hata:
                raise ValueError(f'{ad_gorunumu(kalem.malzeme.ad)}: {hata}')
            kalem.delete()
    return len(alinanlar)
