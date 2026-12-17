# Stok işlemleri: ekle, listele, güncelle, sil (ve malzeme bilgisini düzeltme).
# Önemli fonksiyonlar: stoga_ekle (aynı malzeme varsa miktarı toplar, yeni kayıt açmaz)
# ve tariften_dus (yemek yapılınca malzemeleri ya hep birlikte düşer ya hiç düşmez).
# Hatalı giriş olursa ValueError fırlatır; mesajı Türkçedir, view kullanıcıya gösterir.
from django.db import transaction

from ..models import BIRIM_SECENEKLERI, Malzeme, StokKalemi, ad_duzenle
from . import birimler, gecmis, malzeme_listesi, porsiyon, tarif_eslestirme

# Geçerli birim adları: BIRIM_SECENEKLERI içindeki her çiftin ilk elemanı ('adet', 'gram')
GECERLI_BIRIMLER = []
for secenek in BIRIM_SECENEKLERI:
    GECERLI_BIRIMLER.append(secenek[0])


def _kontrol_et(miktar, birim):
    """Miktar sıfırdan büyük ve birim geçerli mi diye bakar."""
    if miktar <= 0:
        raise ValueError('Miktar sıfırdan büyük olmalı.')
    if birim not in GECERLI_BIRIMLER:
        raise ValueError('Birim "adet" veya "gram" olmalı.')


def stoga_ekle(malzeme_adi, miktar, birim):
    """Malzemeyi stoğa ekler. Zaten varsa miktarı toplar. Listede olmayan ad ValueError verir."""
    _kontrol_et(miktar, birim)
    if ad_duzenle(malzeme_adi) == '':
        raise ValueError('Malzeme adı boş olamaz.')
    malzeme = malzeme_listesi.malzeme_bul(malzeme_adi)
    if malzeme is None:
        raise ValueError(malzeme_listesi.listede_yok_mesaji(malzeme_adi.strip()))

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


def stok_sozlugu():
    """Stoğu {malzeme adı: StokKalemi} sözlüğü olarak döndürür (tarif karşılaştırması için)."""
    sozluk = {}
    for kalem in stok_listesi():
        sozluk[kalem.malzeme.ad] = kalem
    return sozluk


def malzeme_adlari():
    """Veritabanındaki tüm malzeme adlarını alfabetik sırayla döndürür (Gemini'ye ipucu olarak)."""
    adlar = []
    for malzeme in Malzeme.objects.order_by('ad'):
        adlar.append(malzeme.ad)
    return adlar


def stok_guncelle(kalem, miktar, birim):
    """Bir stok kaleminin miktarını ve birimini kullanıcının girdiği değerlerle değiştirir."""
    _kontrol_et(miktar, birim)
    kalem.miktar = miktar
    kalem.birim = birim
    kalem.save()
    return kalem


def stok_malzemesini_degistir(kalem, malzeme):
    """Stok satırının malzemesini değiştirir (yanlış seçilen malzemeyi düzeltmek için)."""
    if StokKalemi.objects.filter(malzeme=malzeme).exclude(pk=kalem.pk).exists():
        raise ValueError(f'{malzeme.ad} zaten stokta. O satırı düzenle.')
    kalem.malzeme = malzeme
    kalem.save()
    return kalem


def malzeme_guncelle(malzeme, adet_gram, kalori_100g):
    """Malzemenin 1 adet gramını ve 100 g kalorisini düzeltir (0 = bilinmiyor)."""
    if adet_gram < 0 or kalori_100g < 0:
        raise ValueError('Adet gramı ve kalori eksi olamaz.')
    malzeme.adet_gram = adet_gram
    malzeme.kalori_100g = kalori_100g
    malzeme.save()
    return malzeme


def stok_sil(kalem):
    """Stok kalemini siler (malzeme tanımı silinmez)."""
    kalem.delete()


def tariften_dus(tarif, kisi=None):
    """Tarifin malzemelerini kişi sayısına göre stoktan düşer. Döndürür: (basarili_mi, eksikler).

    kisi verilmezse tarifin kendi porsiyonu kullanılır.

    1. Önce eksik var mı diye bakılır. Eksik varsa HİÇBİR şey değişmez: (False, eksikler).
    2. Eksik yoksa hepsi tek bir transaction içinde düşülür: (True, []).
       Bir hata olursa transaction tüm değişiklikleri geri alır.
    Gramajı bilinmeyen malzeme varsa ValueError fırlatır (stok yine değişmez).
    """
    eksikler = tarif_eslestirme.eksikleri_bul(tarif, stok_sozlugu(), kisi)
    if len(eksikler) > 0:
        return (False, eksikler)

    with transaction.atomic():
        for satir in porsiyon.olcekli_malzemeler(tarif, kisi):
            malzeme = satir['malzeme']
            kalem = StokKalemi.objects.get(malzeme=malzeme)

            # Tarifteki miktarı stoğun birimine çevir (örn. 2 adet yumurta -> 100 gram)
            dusulecek = birimler.birime_cevir(malzeme, satir['miktar'], satir['birim'], kalem.birim)
            kalan = round(kalem.miktar - dusulecek, 6)   # 0.30000000004 gibi kalıntıları temizle

            if kalan <= tarif_eslestirme.PAY:
                kalem.delete()   # bitti, stoktan çıkar
            else:
                kalem.miktar = kalan
                kalem.save()

        # Aynı transaction içinde: stok düştüyse geçmiş kaydı da mutlaka oluşur (ya ikisi ya hiçbiri)
        gecmis.gecmise_kaydet(tarif, kisi)
    return (True, [])


def coklu_stoga_ekle(satirlar):
    """[{'ad', 'miktar', 'birim'}, ...] listesini stoğa ekler. Ya hepsi eklenir ya hiçbiri.

    Bir satır hatalıysa (örn. gramajı bilinmeyen malzemede birim farkı) ValueError fırlatır
    ve transaction sayesinde o ana kadar eklenenler de geri alınır.
    """
    with transaction.atomic():
        for satir in satirlar:
            try:
                stoga_ekle(satir['ad'], satir['miktar'], satir['birim'])
            except ValueError as hata:
                raise ValueError(f'{satir["ad"]}: {hata}')
    return len(satirlar)
