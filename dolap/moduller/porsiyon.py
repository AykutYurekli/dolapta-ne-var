# Porsiyon ayarı: tarifin miktarlarını seçilen kişi sayısına göre büyütür ya da küçültür.
# Önemli fonksiyonlar: kisi_sayisi_oku (adresteki ?kisi=4 değerini güvenle okur),
# olcekle (tek miktarı ölçekler ve yuvarlar), olcekli_malzemeler (tarifin tüm malzemeleri).
# Kişi sayısı tarifin kendi porsiyonuna eşitse miktarlar HİÇ değişmez (eski davranış korunur).
import math

EN_AZ_KISI = 1
EN_COK_KISI = 6


def kisi_secenekleri():
    """Ekranda gösterilecek kişi sayıları: [1, 2, 3, 4, 5, 6]."""
    secenekler = []
    for kisi in range(EN_AZ_KISI, EN_COK_KISI + 1):
        secenekler.append(kisi)
    return secenekler


def kisi_sayisi_oku(deger, varsayilan):
    """Adresten/formdan gelen kişi sayısını okur. Boş, sayı değil ya da 1-6 dışındaysa varsayılanı döndürür."""
    try:
        kisi = int(deger)
    except (TypeError, ValueError):
        return varsayilan
    if kisi < EN_AZ_KISI or kisi > EN_COK_KISI:
        return varsayilan
    return kisi


def _yuvarla(miktar):
    """Ölçeklenen miktarı tam sayıya yuvarlar, en az 1.

    Adet: 1.5 yumurta -> 2, 2.4 -> 2, 0.3 soğan -> 1 (yarım soğan alınmaz).
    Gram: 37.5 g -> 38 g, çok küçük baharat miktarı 0'a inmez, 1 g olur.
    """
    yuvarlanmis = math.floor(miktar + 0.5)   # yarım ve üstü yukarı (Python'un round'u 2.5'i 2 yapar)
    if yuvarlanmis < 1:
        return 1
    return yuvarlanmis


def olcekle(miktar, tarif_porsiyonu, kisi):
    """Tarifteki miktarı kişi sayısına göre ölçekler.

    Örnek: 2 kişilik tarifte 3 yumurta, 3 kişi için 3 * 3 / 2 = 4.5 -> 5 adet.
    Kişi sayısı tarifin porsiyonuna eşitse miktar olduğu gibi döner (yuvarlanmaz).
    """
    if kisi == tarif_porsiyonu:
        return miktar
    return _yuvarla(miktar * kisi / tarif_porsiyonu)


def olcekli_malzemeler(tarif, kisi=None):
    """Tarifin malzemelerini kişi sayısına göre ölçekli liste olarak döndürür.

    Her eleman bir sözlük: {'malzeme': Malzeme, 'miktar': sayı, 'birim': 'adet'/'gram'}.
    kisi verilmezse tarifin kendi porsiyonu kullanılır (miktarlar değişmez).
    """
    if kisi is None:
        kisi = tarif.porsiyon

    liste = []
    for tarif_malzemesi in tarif.malzemeler.all():
        liste.append({
            'malzeme': tarif_malzemesi.malzeme,
            'miktar': olcekle(tarif_malzemesi.miktar, tarif.porsiyon, kisi),
            'birim': tarif_malzemesi.birim,
        })
    return liste
